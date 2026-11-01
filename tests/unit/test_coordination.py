"""Coordination layer: encoding, funding, observation, recovery, metrics, reconciling.

Every test here targets a guard that the live experiment depends on — the two bugs
that a first live attempt actually hit (ABI double-prefix and gas clamping) have
regression tests so they cannot come back.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.coordination import funding as F
from counterproof.coordination import taxonomy as T
from counterproof.coordination.intent import Bindings, BindingViolation, build_intent
from counterproof.coordination.journal import BUYER, CoordinationJournal
from counterproof.coordination.metrics import compute_metrics
from counterproof.coordination.observer import (
    CONFIRMED,
    FAILED,
    INCLUDED,
    REORGED,
    UNKNOWN,
    ChainObserver,
    FinalityPolicy,
    PaymentObservation,
)
from counterproof.coordination.recovery import FUNDING as FUNDING_STAGE
from counterproof.coordination.recovery import (
    OBSERVATION,
    POLICIES,
    reorg_scenarios,
    run_with_policy,
)
from counterproof.coordination.state import CoordinationMachine, IllegalCoordinationTransition
from counterproof.coordination.wallet import (
    AuthorityViolation,
    WalletObservation,
    authority_for,
)
from counterproof.procurement.telegraph.config import load_profile

PROFILE = "config/telegraph/sepolia.yaml"
BUYER_ADDR = "0x" + "11" * 20


# --------------------------------------------------------------------- encoding


def test_mint_calldata_is_exactly_one_0x_prefix():
    """Regression: `0x40c10f19` + `0x0000…` produced an invalid hex string."""
    data = F.sponsor_call_mint("0x" + "ab" * 20, 12000)
    assert data.startswith("0x40c10f19")
    assert data.count("0x") == 1, "exactly one 0x prefix"
    assert len(data) == 2 + 8 + 64 + 64
    assert data[10:74] == "0" * 24 + "ab" * 20
    assert data[74:] == f"{12000:064x}"


def test_requirements_are_calculated_and_justified():
    profile = load_profile(PROFILE)
    req = F.calculate_requirements(profile, gas_price_wei=20)
    assert req.required_token_atomic == profile.per_call_cap_atomic() * 6 // 5
    assert req.margin_token_atomic == profile.per_call_cap_atomic() // 5
    # the buyer needs no gas for the x402 exact scheme
    assert req.buyer_gas_required_wei == 0
    assert req.sponsor_gas_estimate_wei == int(req.gas_units_assumed * 20 * F.GAS_MULTIPLIER)
    assert set(req.rationale) == {"token", "buyer_gas", "sponsor_gas"}


# ---------------------------------------------------------------------- wallet


def test_wallet_authority_is_narrow():
    profile = load_profile(PROFILE)
    auth = authority_for(profile)
    assert auth.testnet_only and auth.chain_id == 11155111
    auth.check_action(
        "PURCHASE_TELEGRAPH_INTELLIGENCE",
        chain_id=profile.chain_id,
        asset=profile.token_address,
        amount_atomic=profile.per_call_cap_atomic(),
    )
    with pytest.raises(AuthorityViolation):
        auth.check_action(
            "PURCHASE_TELEGRAPH_INTELLIGENCE",
            chain_id=8453,  # mainnet
            asset=profile.token_address,
            amount_atomic=1,
        )
    with pytest.raises(AuthorityViolation):
        auth.check_action(
            "ARBITRARY_TRANSFER",
            chain_id=profile.chain_id,
            asset=profile.token_address,
            amount_atomic=1,
        )
    with pytest.raises(AuthorityViolation):
        auth.check_action(
            "PURCHASE_TELEGRAPH_INTELLIGENCE",
            chain_id=profile.chain_id,
            asset=profile.token_address,
            amount_atomic=profile.per_call_cap_atomic() + 1,
        )


def test_authority_declaration_has_no_secret():
    doc = authority_for(load_profile(PROFILE)).as_dict()
    assert "forbidden" in doc and "mainnet" in doc["forbidden"]
    assert isinstance(doc["per_call_max_atomic"], str)


# --------------------------------------------------------------------- journal


def test_journal_is_hash_chained_and_detects_edits(tmp_path):
    j = CoordinationJournal(tmp_path / "trace.jsonl", "coord-1")
    j.append(actor=BUYER, event="A")
    j.append(actor=BUYER, event="B", state_before="X", state_after="Y")
    assert CoordinationJournal.verify(j.path) == []

    lines = (tmp_path / "trace.jsonl").read_text().splitlines()
    doc = json.loads(lines[0])
    doc["event"] = "TAMPERED"
    lines[0] = json.dumps(doc, sort_keys=True)
    (tmp_path / "trace.jsonl").write_text("\n".join(lines) + "\n")
    findings = CoordinationJournal.verify(tmp_path / "trace.jsonl")
    assert any("hash mismatch" in f for f in findings)


def test_journal_rejects_unknown_labels(tmp_path):
    j = CoordinationJournal(tmp_path / "t.jsonl", "c")
    with pytest.raises(ValueError):
        j.append(actor=BUYER, event="X", human_intervention="NOT_A_CATEGORY")
    with pytest.raises(ValueError):
        j.append(actor=BUYER, event="X", failure_class="NOT_A_CLASS")


# ---------------------------------------------------------------------- intent


def _intent(**over):
    base = dict(
        job_id="job-1",
        purpose="VALIDATION",
        buyer=BUYER_ADDR,
        provider="5530",
        mission="Model Economy",
        intent="SECURITY_REVIEW_GENERAL",
        chain_id=11155111,
        asset="0x" + "cc" * 20,
        pay_to="0x" + "36" * 20,
        maximum_payment_atomic=10000,
        maximum_gas_wei=0,
        valid_after_unix=1000,
        valid_before_unix=2000,
        profile_name="sepolia",
        profile_hash="sha256:" + "ab" * 32,
        epoch="e1",
        registry_ref="AUTH_NO_ANONYMOUS_WRITE",
    )
    base.update(over)
    return build_intent(**base)


def test_intent_is_deterministic_and_hashes_stably():
    a, b = _intent(), _intent()
    assert a.coordination_id == b.coordination_id
    assert a.intent_hash() == b.intent_hash()
    assert a.intent_hash() != _intent(provider="901").intent_hash()
    assert a.intent_hash() != _intent(epoch="e2").intent_hash()


def test_bindings_fail_closed_on_any_drift():
    intent = _intent()
    b = Bindings.of(intent)
    b.require(provider="5530", chain_id=11155111, asset="0x" + "CC" * 20)
    for bad in (
        {"provider": "901"},
        {"chain_id": 8453},
        {"asset": "0x" + "dd" * 20},
        {"recipient": "0x" + "99" * 20},
        {"job_id": "job-2"},
    ):
        with pytest.raises(BindingViolation):
            b.require(**bad)


def test_amount_and_expiry_bounds():
    b = Bindings.of(_intent())
    b.amount_within_ceiling(10000)
    with pytest.raises(BindingViolation):
        b.amount_within_ceiling(10001)
    with pytest.raises(BindingViolation):
        b.amount_within_ceiling(0)
    b.not_expired(1999)
    with pytest.raises(BindingViolation):
        b.not_expired(2000)


# -------------------------------------------------------------- coordination FSM


def machine(tmp_path):
    j = CoordinationJournal(tmp_path / "t.jsonl", "coord-1")
    return CoordinationMachine(coordination_id="coord-1", journal=j)


def walk(m, *states, **ev):
    for s in states:
        m.move(s, "walk", **ev)


def test_illegal_coordination_transition_fails_closed(tmp_path):
    m = machine(tmp_path)
    with pytest.raises(IllegalCoordinationTransition):
        m.move("QUOTE_OBTAINED", "skipping everything")


def test_payment_cannot_precede_authorization(tmp_path):
    m = machine(tmp_path)
    m.move("RESOURCE_REQUIREMENTS_CALCULATED", "r", requirements={})
    m.move("WALLET_DISCOVERED", "w", wallet={})
    m.move("BALANCE_CHECKED", "b", balances={})
    m.move("FUNDING_SUFFICIENT", "f")
    with pytest.raises(IllegalCoordinationTransition):
        m.move("PAYMENT_SUBMITTED", "no quote, no authorization")


def test_evidence_is_required_to_enter_guarded_states(tmp_path):
    from counterproof.coordination.state import CoordinationStateError

    m = machine(tmp_path)
    with pytest.raises(CoordinationStateError):
        m.move("RESOURCE_REQUIREMENTS_CALCULATED", "no requirements evidence")


def test_observation_loop_may_repeat_without_resubmitting(tmp_path):
    m = machine(tmp_path)
    m.move("RESOURCE_REQUIREMENTS_CALCULATED", "r", requirements={})
    m.move("WALLET_DISCOVERED", "w", wallet={})
    m.move("BALANCE_CHECKED", "b", balances={})
    m.move("FUNDING_SUFFICIENT", "f")
    m.move("PROVIDER_DISCOVERY", "d")
    m.move("QUOTE_OBTAINED", "q", quote={})
    m.move("AUTHORIZATION_CREATED", "a", authorization={})
    m.move("PAYMENT_SUBMITTED", "s", submission={})
    m.move("PAYMENT_OBSERVED", "o", payment_observation={})
    m.move("PAYMENT_OBSERVED", "still not confirmed", payment_observation={})
    assert m.state == "PAYMENT_OBSERVED"


def test_autonomy_boundary_is_a_result_not_a_failure(tmp_path):
    m = machine(tmp_path)
    m.move("RESOURCE_REQUIREMENTS_CALCULATED", "r", requirements={})
    m.move("WALLET_DISCOVERED", "w", wallet={})
    m.move("BALANCE_CHECKED", "b", balances={})
    m.move("AUTONOMY_BOUNDARY", "no funding route", human_intervention=T.FUNDING)
    m.move("EVIDENCE_FINALIZED", "sealed")
    assert m.human_required


# --------------------------------------------------------------------- funding


class FakeRpc:
    """Minimal RPC double: enough for the funding ladder."""

    def __init__(
        self, *, eth=10**18, token=0, estimate=141_401, call_ok=True, base_fee=13, price=20
    ):
        self.eth, self.token, self.estimate = eth, token, estimate
        self.call_ok, self.base_fee, self.price = call_ok, base_fee, price
        self.sent: list[dict] = []

    def call(self, method, params=None):
        params = params or []
        if method == "eth_getBalance":
            return hex(self.eth)
        if method == "eth_getTransactionCount":
            return "0x5"
        if method == "eth_call":
            return hex(self.token)
        if method == "eth_estimateGas":
            return hex(self.estimate)
        if method == "eth_gasPrice":
            return hex(self.price)
        if method == "eth_getBlockByNumber":
            return {"baseFeePerGas": hex(self.base_fee), "number": "0x1"}
        if method == "eth_sendRawTransaction":
            return "0x" + "ab" * 32
        if method == "eth_getTransactionReceipt":
            return {
                "blockNumber": "0x64",
                "blockHash": "0x" + "cd" * 32,
                "status": "0x1",
                "gasUsed": "0x5208",
            }
        if method == "eth_blockNumber":
            return "0x65"
        raise AssertionError(f"unexpected method {method}")


def agent(**kw):
    profile = load_profile(PROFILE)
    return F.FundingAgent(
        profile=profile,
        sponsor=kw.pop("sponsor", None),
        rpc=kw.pop("rpc", FakeRpc()),
        buyer_address=BUYER_ADDR,
        poll_interval=0.0,
    )


def sponsor_binding(tmp_path=None, **over):
    from counterproof.coordination.wallet import SignerRef

    key_file = Path(tmp_path or "/tmp") / "sponsor.key"
    key_file.write_text("0x" + "aa" * 32 + "\n")
    ref = SignerRef("file", str(key_file))
    return F.SponsorBinding(
        ref=ref,
        chain_id=11155111,
        max_token_atomic=100_000,
        max_eth_wei=10**12,
        **over,
    )


def test_route0_when_balance_is_sufficient():
    profile = load_profile(PROFILE)
    req = F.calculate_requirements(profile, gas_price_wei=20)
    a = agent()
    route = a.route_preexisting(
        WalletObservation(BUYER_ADDR, 11155111, 0, req.required_token_atomic, 0, 1), req
    )
    assert route["available"] is True


def test_route1_requires_rehearsal_and_gas(tmp_path):
    profile = load_profile(PROFILE)
    req = F.calculate_requirements(profile, gas_price_wei=20)
    a = agent(sponsor=sponsor_binding(tmp_path), rpc=FakeRpc(eth=0))
    assert a.route_sponsor_mint(req)["available"] is False  # sponsor cannot pay gas
    a = agent(sponsor=sponsor_binding(tmp_path), rpc=FakeRpc(eth=10**15))
    ok = a.route_sponsor_mint(req)
    assert ok["available"] is True


def test_build_tx_does_not_clamp_below_the_estimate():
    """Regression: clamping 207k -> 30k produced an out-of-gas revert on chain."""
    a = agent(rpc=FakeRpc(estimate=207_391, eth=10**15))
    tx = a._build_tx(
        to=BUYER_ADDR, data="0x", value=1, from_addr="0x" + "22" * 20, gas_floor=21_000
    )
    assert tx["gas"] >= 207_391, "must not clamp below the node's estimate"
    assert tx["maxFeePerGas"] > 0 and tx["type"] == 2


def test_build_tx_refuses_when_unaffordable():
    a = agent(rpc=FakeRpc(estimate=207_391, eth=1000))  # 1000 wei cannot cover gas
    with pytest.raises(F.FundingError):
        a._build_tx(to=BUYER_ADDR, data="0x", value=1, from_addr="0x" + "22" * 20)


def test_faucet_classification():
    assert F._classify_faucet(200, '{"success":true}') == "ACCEPTED"
    assert F._classify_faucet(200, '{"failedCode":"INVALID_CAPTCHA"}') == T.CAPTCHA_REQUIRED
    assert (
        F._classify_faucet(403, '{"errors":{"message":"Invalid Request"}}')
        == T.NO_MACHINE_INTERFACE
    )
    assert F._classify_faucet(429, "") == T.RATE_LIMIT
    assert F._classify_faucet(503, "") == "UNAVAILABLE"


def test_boundary_document_is_written(tmp_path):
    doc = F.write_boundary(
        tmp_path / "autonomy_boundary.json",
        stage="RESOURCE_PROVISIONING",
        reason=T.CAPTCHA_REQUIRED,
        limitation=T.POLICY,
        tried=[{"route": "FAUCET_PROBE"}],
        capability_required="an API without captcha",
    )
    assert doc["is_a_result"] is True
    assert (tmp_path / "autonomy_boundary.json").is_file()


# -------------------------------------------------------------------- observer


def policy(**over):
    base = dict(min_confirmations=2, require_finalized_tag=False, require_authorization_used=False)
    base.update(over)
    return FinalityPolicy(**base)


def test_shallow_inclusion_is_not_confirmed_and_is_retried():
    """'included' must not be reported as confirmed, and the observer must wait."""
    backend = reorg_scenarios()["DEPTH_THEN_OK"]
    obs = ChainObserver(backend=backend, token="0x" + "cc" * 20, retry_delay=0)
    # round 1 has 1 confirmation; the fixture advances, so a retry can satisfy depth
    obs_result = obs.observe("0x" + "ab" * 32, policy=policy(min_confirmations=2))
    assert obs_result.state == CONFIRMED
    assert obs_result.rounds == 2, "the observer must have retried, not accepted depth 1"

    # a fixture that never gets deeper stays INCLUDED
    backend2 = reorg_scenarios()["RECEIPT_DELAYED"]
    obs2 = ChainObserver(backend=backend2, token="0x" + "cc" * 20, max_rounds=3, retry_delay=0)
    r2 = obs2.observe("0x" + "ab" * 32, policy=policy(min_confirmations=99))
    assert r2.state == INCLUDED and "confirmation" in r2.reason


def test_receipt_delayed_then_observed():
    backend = reorg_scenarios()["RECEIPT_DELAYED"]
    obs = ChainObserver(backend=backend, token="0x" + "cc" * 20, retry_delay=0)
    # the observer retries by itself until a receipt appears (no resubmission)
    out = obs.observe("0x" + "ab" * 32, policy=policy())
    assert out.state in (INCLUDED, CONFIRMED)
    assert out.rounds >= 2, "must have retried rather than accepting 'no receipt'"
    assert backend.calls.count("get_receipt:0xabababab") >= 2


def test_block_hash_change_is_reorged_and_not_finalized():
    backend = reorg_scenarios()["REORG_BLOCK_HASH_CHANGED"]
    obs = ChainObserver(backend=backend, token="0x" + "cc" * 20, retry_delay=0)
    # an observation recorded BEFORE the block was re-mined (hash 0x11..)
    prior = PaymentObservation(
        state="CONFIRMED",
        reason="",
        block_number=1_000_000,
        block_hash="0x" + "11" * 32,
    )
    backend.advance()  # the block is re-mined with a different hash
    out = obs.observe("0x" + "ab" * 32, policy=policy(), prior=prior)
    assert out.state == REORGED
    assert "hash changed" in out.reason


def test_height_decrease_is_reorged():
    backend = reorg_scenarios()["REORG_HEIGHT_DECREASED"]
    obs = ChainObserver(backend=backend, token="0x" + "cc" * 20, retry_delay=0)
    prior = PaymentObservation(
        state="CONFIRMED",
        reason="",
        block_number=1_000_001,
        block_hash="0x" + "33" * 32,
    )
    backend.advance()  # inclusion moves backwards
    out = obs.observe("0x" + "ab" * 32, policy=policy(), prior=prior)
    assert out.state == REORGED
    assert "back to" in out.reason or "decreased" in out.reason


def test_rpc_unavailable_is_unknown_not_failure():
    obs = ChainObserver(backend=reorg_scenarios()["RPC_UNAVAILABLE"], token="0x" + "cc" * 20)
    o = obs.observe("0x" + "ab" * 32, policy=policy())
    assert o.state == UNKNOWN
    assert "chain" in o.reason


def test_reverted_receipt_is_failed_but_not_proof_of_no_settlement():
    obs = ChainObserver(backend=reorg_scenarios()["RECEIPT_REVERTED"], token="0x" + "cc" * 20)
    o = obs.observe("0x" + "ab" * 32, policy=policy())
    assert o.state == FAILED
    assert "may still settle" in o.reason


def test_receipt_disappearing_after_observation_is_visibility_loss():
    obs = ChainObserver(backend=reorg_scenarios()["RECEIPT_DISAPPEARS"], token="0x" + "cc" * 20)
    first = obs.observe("0x" + "ab" * 32, policy=policy())
    second = obs.observe("0x" + "ab" * 32, policy=policy(), prior=first)
    assert second.state in (UNKNOWN, CONFIRMED, INCLUDED)
    assert second.state != FAILED


# -------------------------------------------------------------------- recovery


def test_retry_policy_is_bounded_and_journaled(tmp_path):
    j = CoordinationJournal(tmp_path / "t.jsonl", "c")
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("boom")
        return "ok"

    res = run_with_policy(policy=POLICIES[OBSERVATION], fn=flaky, journal=j, sleep=lambda _s: None)
    assert res.ok and res.attempts == 3
    res2 = run_with_policy(
        policy=POLICIES[OBSERVATION],
        fn=lambda: (_ for _ in ()).throw(RuntimeError("always")),
        journal=j,
        sleep=lambda _s: None,
    )
    assert not res2.ok and res2.exhausted


def test_no_post_release_stage_may_spend():
    assert POLICIES[OBSERVATION].may_spend is False
    assert POLICIES[OBSERVATION].reconcile_first is True
    assert POLICIES[FUNDING_STAGE].may_spend is True  # provisioning happens before release


# --------------------------------------------------------------------- metrics


def test_metrics_count_autonomy_and_ratio(tmp_path):
    j = CoordinationJournal(tmp_path / "t.jsonl", "c")
    j.append(actor=BUYER, event="A", state_before=None, state_after="JOB_CREATED")
    j.append(actor=BUYER, event="B", state_before="JOB_CREATED", state_after="WALLET_DISCOVERED")
    j.append(
        actor="FUNDING_AGENT",
        event="C",
        state_before="BALANCE_CHECKED",
        state_after="AUTONOMY_BOUNDARY",
        human_intervention=T.FUNDING,
    )
    j.append(actor=BUYER, event="PAYMENT_SUBMITTING")
    j.append(actor=BUYER, event="PAYMENT_SUBMITTED", data={"delivered": True})
    j.append(actor=BUYER, event="OBSERVATION_ATTEMPT_FAILED", failure_class=T.NETWORK)
    j.append(actor=BUYER, event="DUPLICATE_SUBMISSION_AVOIDED")
    m = compute_metrics(j.path)
    doc = m.as_evidence()
    assert doc["counts"]["transitions"] == 3
    assert doc["counts"]["autonomous_transitions"] == 2
    assert doc["counts"]["human_required_transitions"] == 1
    assert doc["counts"]["actual_payments"] == 1
    assert doc["counts"]["duplicate_payments"] == 1
    assert doc["transition_autonomy_ratio"] == pytest.approx(2 / 3)
    assert doc["failure_classes"][T.NETWORK] == 1
    assert m.autonomy_boundaries == []


def test_metrics_report_a_confirmed_purchase_as_spend(tmp_path):
    """A settled purchase must not be reported as `purchase_atomic: "0"`.

    Regression: `compute_metrics` read only `reconciliation["spend_atomic"]`, a key
    the reconciliation record never writes, so every confirmed payment was recorded
    as zero spend in the sealed autonomy metrics.
    """
    j = CoordinationJournal(tmp_path / "t.jsonl", "c")
    j.append(actor=BUYER, event="PAYMENT_SUBMITTED", data={"delivered": True})

    rec = {"payment_status": "CONFIRMED", "observed_amount": "10000", "mismatches": []}
    doc = compute_metrics(j.path, reconciliation=rec).as_evidence()
    assert doc["spend"]["purchase_atomic"] == "10000"

    # an explicit spend_atomic still wins, and an unconfirmed payment stays at zero
    rec_explicit = dict(rec, spend_atomic="7")
    assert (
        compute_metrics(j.path, reconciliation=rec_explicit).as_evidence()["spend"][
            "purchase_atomic"
        ]
        == "7"
    )
    rec_pending = {"payment_status": "PENDING", "observed_amount": "10000", "mismatches": []}
    assert (
        compute_metrics(j.path, reconciliation=rec_pending).as_evidence()["spend"][
            "purchase_atomic"
        ]
        == "0"
    )


# ---------------------------------------------------------------------- result


def test_result_classification_truth_table():
    assert (
        T.classify_result(
            completed_chain=True,
            autonomous=True,
            required_human=False,
            recoveries=0,
            failed_recoveries=0,
        )
        == T.AUTONOMOUS_SUCCESS
    )
    assert (
        T.classify_result(
            completed_chain=True,
            autonomous=True,
            required_human=False,
            recoveries=2,
            failed_recoveries=0,
        )
        == T.AUTONOMOUS_SUCCESS_WITH_RECOVERY
    )
    assert (
        T.classify_result(
            completed_chain=True,
            autonomous=True,
            required_human=True,
            recoveries=0,
            failed_recoveries=0,
        )
        == T.PARTIAL_AUTONOMY
    )
    assert (
        T.classify_result(
            completed_chain=False,
            autonomous=False,
            required_human=True,
            recoveries=0,
            failed_recoveries=0,
        )
        == T.HUMAN_INTERVENTION_REQUIRED
    )
