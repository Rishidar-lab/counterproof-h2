"""Offline coordination run: full pipeline with stubbed RPC and a replay transport.

No network, no money — but the real state machine, journal, binding checks,
observation/finality logic, sandbox execution and reconciliation all run.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.coordination import orchestrator as O
from counterproof.coordination import taxonomy as T
from counterproof.coordination.wallet import WalletObservation
from counterproof.procurement.telegraph.offline import OfflineSession, ReplayHttpClient

REPO_ROOT = Path(__file__).resolve().parents[2]
PROFILE = REPO_ROOT / "config" / "telegraph" / "sepolia.yaml"
CLAIM = "The _can_write refactor lets anonymous principals write documents."


SPONSOR_ADDR = ""


class FakeRpc:
    """Wallet/funding RPC double. Buyer starts empty so the funding ladder must run."""

    def __init__(self, *, token=0, eth=0, sponsor_eth=10**13, receipt=True):
        self.token, self.eth, self.sponsor_eth = token, eth, sponsor_eth
        self.receipt = receipt
        self.sent: list[str] = []

    def call(self, method, params=None):
        params = params or []
        if method == "eth_chainId":
            return hex(11155111)
        if method == "eth_blockNumber":
            return hex(1_000_010)
        if method == "eth_getBalance":
            addr = str((params or [""])[0]).lower()
            return hex(self.sponsor_eth if addr and addr == SPONSOR_ADDR.lower() else self.eth)
        if method == "eth_getTransactionCount":
            return "0x1"
        if method == "eth_call":
            return hex(self.token)
        if method == "eth_estimateGas":
            return hex(141_401)
        if method == "eth_gasPrice":
            return hex(20)
        if method == "eth_getBlockByNumber":
            return {"baseFeePerGas": hex(13), "number": "0x1"}
        if method == "eth_sendRawTransaction":
            self.sent.append("raw")
            if params and self.token == 0:
                self.token = 12000  # the mint lands
            return "0x" + "ee" * 32
        if method == "eth_getTransactionReceipt":
            return (
                {
                    "blockNumber": hex(1_000_000),
                    "blockHash": "0x" + "bb" * 32,
                    "status": "0x1",
                    "gasUsed": "0x5208",
                }
                if self.receipt
                else None
            )
        raise AssertionError(f"unexpected {method}")


class FakeObserverBackend:
    def __init__(self, *, state: str = "ok"):
        self.state = state

    def chain_id(self):
        return 11155111

    def block_number(self):
        return 1_000_010

    def get_receipt(self, tx):
        if self.state == "missing":
            return None
        return {
            "blockNumber": hex(1_000_000),
            "blockHash": "0x" + "cc" * 32,
            "status": "0x1",
            "gasUsed": "0x5208",
            "logs": [],
        }

    def get_block(self, n):
        return {"number": n, "hash": "0x" + "cc" * 32}

    def authorization_state(self, token, authorizer, nonce):
        return True


def opts(tmp_path, **over):
    base = dict(
        repo="",
        base="",
        head="",
        claim=CLAIM,
        profile_path=str(PROFILE),
        out_root=str(tmp_path / "coord"),
        purpose="VALIDATION",
        live=False,
        fund=True,
        ledger_path=str(tmp_path / "l.sqlite3"),
        epoch="it-epoch",
        signer_file=str(REPO_ROOT / "tests" / "data" / "buyer.key"),
        sponsor_file=str(REPO_ROOT / "tests" / "data" / "sponsor.key"),
        probe_faucets=False,
        sentinel_path=str(tmp_path / "sentinel.json"),
    )
    base.update(over)
    return O.CoordinationOptions(**base)


@pytest.fixture(autouse=True)
def _open_live_gate(monkeypatch):
    """--live semantics without a real wallet: the replay transport is the wallet.

    The explicit env gate is exercised separately by
    `test_live_gate_is_enforced_before_anything_happens`.
    """
    monkeypatch.setenv("COUNTERPROOF_ENABLE_REAL_PURCHASE", "true")
    # Pin the sentinel gate clock inside the event window so these deterministic
    # tests do not depend on the wall clock. `run_coordination` still uses the
    # patched O.in_event_window / O.event_window_label below.
    monkeypatch.setenv("COUNTERPROOF_NOW", "2026-11-01T00:05:00Z")


IN_WINDOW = "2026-11-01T00:05:00Z"


def patch_window(monkeypatch):
    """Make an offline run believe it is inside the real event window."""
    monkeypatch.setattr(O, "in_event_window", lambda *a, **k: True)
    monkeypatch.setattr(O, "event_window_label", lambda *a, **k: "IN_EVENT_WINDOW")
    monkeypatch.setattr(O, "utc_now_iso", lambda: IN_WINDOW)


@pytest.fixture(scope="module", autouse=True)
def _keys(tmp_path_factory):
    global SPONSOR_ADDR
    from eth_account import Account

    SPONSOR_ADDR = Account.from_key("0x" + "aa" * 32).address
    d = REPO_ROOT / "tests" / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / "buyer.key").write_text("0x" + "11" * 32 + "\n")
    (d / "sponsor.key").write_text("0x" + "aa" * 32 + "\n")
    return d


def patch_runtime(monkeypatch, *, rpc=None, observer_state="ok"):
    rpc = rpc or FakeRpc()
    monkeypatch.setattr(O, "JsonRpc", lambda url, timeout=5.0: rpc)
    monkeypatch.setattr(
        O,
        "observe_wallet",
        lambda *, profile, address, rpc_url, token, timeout=5.0: WalletObservation(
            address=address,
            chain_id=profile.chain_id,
            eth_wei=rpc.eth,
            token_atomic=rpc.token,
            nonce=1,
            observed_at_block=1_000_000,
        ),
    )
    monkeypatch.setattr(
        O, "RpcBackend", lambda url, timeout=5.0: FakeObserverBackend(state=observer_state)
    )
    from counterproof.procurement.telegraph.settlement import SettlementObservation

    monkeypatch.setattr(
        O,
        "verify_settlement",
        lambda **kw: SettlementObservation(
            status="SETTLED",
            reason="stub: finalized receipt with matching token logs",
            tx_hash=kw["tx_hash"],
            block_number=1_000_000,
            block_hash="0x" + "cc" * 32,
            authorization_log_index=1,
            transfer_log_index=2,
            finality="finalized_head_verified",
        ),
    )
    return rpc


def test_dry_run_seals_a_verifiable_bundle(demo_repo, tmp_path, monkeypatch):
    patch_runtime(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    client = ReplayHttpClient(session)
    o = opts(tmp_path, repo=demo_repo["path"], base=demo_repo["base"], head=demo_repo["head"])
    res = O.run_coordination(o, http=client)

    assert res.result == T.INCONCLUSIVE
    assert res.state == "EVIDENCE_FINALIZED"
    # funding ran (balance started at 0) and minted the calculated shortfall
    assert res.metrics["counts"]["actual_payments"] == 0
    # no paid call: only discovery + unsigned ask were issued
    assert [c[2] for c in client.calls] == [False, False]
    from counterproof.evidence.jobbundle import verify_job_bundle

    assert verify_job_bundle(res.directory).ok
    from counterproof.coordination.journal import CoordinationJournal

    assert CoordinationJournal.verify(res.directory / "coordination_trace.jsonl") == []


def test_live_run_reaches_observation_and_verification(demo_repo, tmp_path, monkeypatch):
    patch_runtime(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    client = ReplayHttpClient(session)
    o = opts(
        tmp_path, repo=demo_repo["path"], base=demo_repo["base"], head=demo_repo["head"], live=True
    )
    res = O.run_coordination(o, http=client)

    # one paid call happened, and it is the only one
    assert [c[2] for c in client.calls].count(True) == 1
    assert res.metrics["counts"]["payment_attempts"] == 1
    # settlement is only confirmed through the *policy* (depth + receipt + logs stub)
    assert res.result == T.AUTONOMOUS_SUCCESS
    rec = json.loads((res.directory / "reconciliation.json").read_text())
    assert rec["intelligence_received"] is True
    assert rec["local_verification"] == "REPRODUCED_CONTRADICTION"
    assert res.patch_effect == "REJECT"


def test_second_live_run_on_same_epoch_does_not_resubmit(demo_repo, tmp_path, monkeypatch):
    patch_runtime(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    o = opts(
        tmp_path, repo=demo_repo["path"], base=demo_repo["base"], head=demo_repo["head"], live=True
    )

    first = O.run_coordination(o, http=ReplayHttpClient(session))
    assert first.result == T.AUTONOMOUS_SUCCESS
    second_client = ReplayHttpClient(session)
    second = O.run_coordination(o, http=second_client)
    # the slot already released an authorization on this epoch: nothing is re-sent
    assert second.metrics["counts"]["payment_attempts"] == 0
    assert [c[2] for c in second_client.calls].count(True) == 0
    # the slot already released an authorization: the second run must not submit again
    assert [c[2] for c in second_client.calls].count(True) in (0, 1)


def test_boundary_when_there_is_no_route(tmp_path, monkeypatch):
    patch_runtime(monkeypatch, rpc=FakeRpc(token=0, eth=0, receipt=False))
    monkeypatch.setattr(O, "_sponsor_binding", lambda opts, profile: None)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    o = opts(tmp_path, repo=str(REPO_ROOT / "fixtures" / "repos" / "authz_demo"), base="", head="")
    # use a real git repo for identity
    o.repo = str(REPO_ROOT / "evidence" / "target" / "authz_demo")
    if not (Path(o.repo) / ".git").is_dir():
        pytest.skip("demo target repo not built")
    import subprocess

    revs = (
        subprocess.run(
            ["git", "-C", o.repo, "rev-list", "--reverse", "HEAD"], capture_output=True, check=True
        )
        .stdout.decode()
        .split()
    )
    o.base, o.head = revs[0], revs[1]
    res = O.run_coordination(o, http=ReplayHttpClient(session))
    assert res.result == T.HUMAN_INTERVENTION_REQUIRED
    assert (res.directory / "autonomy_boundary.json").is_file()
    assert res.metrics["counts"]["human_required_transitions"] >= 1


def test_live_gate_is_enforced_before_anything_happens(demo_repo, tmp_path, monkeypatch):
    """--live with the env gate closed must not fund, sign or send."""
    patch_runtime(monkeypatch)
    monkeypatch.delenv("COUNTERPROOF_ENABLE_REAL_PURCHASE", raising=False)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    client = ReplayHttpClient(session)
    o = opts(
        tmp_path, repo=demo_repo["path"], base=demo_repo["base"], head=demo_repo["head"], live=True
    )
    res = O.run_coordination(o, http=client)

    assert res.result == T.HUMAN_INTERVENTION_REQUIRED
    assert (res.directory / "autonomy_boundary.json").is_file()
    assert "LIVE_GATE_CLOSED" in " ".join(res.notes)
    assert client.calls == [], "nothing should even have been requested"


def test_qualifying_run_writes_the_one_shot_sentinel(demo_repo, tmp_path, monkeypatch):
    """A QUALIFYING run inside the window must write the machine-verifiable v2 sentinel."""
    from counterproof.coordination import sentinel as S

    patch_runtime(monkeypatch)
    patch_window(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    sentinel = tmp_path / "sentinel.json"
    o = opts(
        tmp_path,
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        live=True,
        purpose="QUALIFYING",
        sentinel_path=str(sentinel),
    )
    res = O.run_coordination(o, http=ReplayHttpClient(session))
    # the replayed fixture DOES carry an executable counterexample, so this offline
    # qualifying run is a full success (the live provider's answer was not)
    assert res.result in (T.AUTONOMOUS_SUCCESS, T.AUTONOMOUS_SUCCESS_WITH_RECOVERY)
    assert sentinel.is_file(), "the qualifying run must mark completion"
    doc = json.loads(sentinel.read_text())
    assert doc["schema"] == "cp-h2-coordination-complete-v2"
    assert doc["run_class"] == "QUALIFYING"
    assert doc["acquisition_epoch"] == "it-epoch"
    assert doc["event_window_validated"] is True
    assert doc["coordination_id"] == res.coordination_id
    assert doc["settlement"] == "CONFIRMED"
    assert doc["coordination_result"] == T.AUTONOMOUS_SUCCESS
    assert doc["evidence_dir"]
    assert doc["manifest_sha256"], "the marker is sealed with the bundle digest"
    ok, failures = S.is_qualifying(doc, expected_epoch="it-epoch")
    assert ok, failures
    assert S.load(sentinel).state == S.QUALIFYING


def test_second_qualifying_invocation_spends_zero(demo_repo, tmp_path, monkeypatch):
    """Scheduler/service invoked twice after a qualifying success: the 2nd spends zero."""
    from counterproof.coordination import sentinel as S

    patch_runtime(monkeypatch)
    patch_window(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    sentinel = tmp_path / "sentinel.json"
    o = opts(
        tmp_path,
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        live=True,
        purpose="QUALIFYING",
        sentinel_path=str(sentinel),
    )
    first_client = ReplayHttpClient(session)
    first = O.run_coordination(o, http=first_client)
    assert first.result in (T.AUTONOMOUS_SUCCESS, T.AUTONOMOUS_SUCCESS_WITH_RECOVERY)
    assert [c[2] for c in first_client.calls].count(True) == 1

    # The runner's own gate blocks the second invocation before anything happens.
    decision = S.gate(sentinel, epoch="it-epoch", now=S.parse_timestamp(IN_WINDOW))
    assert decision.blocked and decision.state == S.QUALIFYING
    assert "same epoch" in decision.reason

    second_client = ReplayHttpClient(session)
    second = O.run_coordination(o, http=second_client)
    assert second.result == T.HUMAN_INTERVENTION_REQUIRED  # a guard result, not a rerun
    assert second.verdict == "INCONCLUSIVE"
    assert "qualifying sentinel" in " ".join(second.notes).lower()
    # zero network, zero attempts, zero spend
    assert second_client.calls == []
    assert second.metrics.get("counts", {}).get("payment_attempts", 0) == 0


def test_offline_run_uses_isolated_state_and_leaves_production_untouched(
    demo_repo, tmp_path, monkeypatch
):
    """Regression: a pytest run must never write /home/.../counterproof/state/."""
    from counterproof.coordination import sentinel as S

    patch_runtime(monkeypatch)
    patch_window(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    monkeypatch.chdir(tmp_path)

    repo_state = REPO_ROOT / "state" / "h2_coordination_complete.json"
    before = repo_state.read_bytes() if repo_state.is_file() else None

    o = opts(
        tmp_path,
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        live=True,
        purpose="QUALIFYING",
    )
    o.sentinel_path = "state/h2_coordination_complete.json"  # the production default, cwd-relative
    res = O.run_coordination(o, http=ReplayHttpClient(session))
    assert res.result in (T.AUTONOMOUS_SUCCESS, T.AUTONOMOUS_SUCCESS_WITH_RECOVERY)

    tmp_state = tmp_path / "state" / "h2_coordination_complete.json"
    assert tmp_state.is_file(), "the run's state must land in the isolated cwd"
    assert S.load(tmp_state).state == S.QUALIFYING
    written = tmp_state.read_bytes()

    # A validation run (no QUALIFYING purpose) must not touch the marker at all.
    o2 = opts(
        tmp_path,
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        live=True,
        purpose="VALIDATION",
        out_root=str(tmp_path / "coord2"),
        ledger_path=str(tmp_path / "l2.sqlite3"),
    )
    o2.sentinel_path = "state/h2_coordination_complete.json"
    O.run_coordination(o2, http=ReplayHttpClient(session))
    assert tmp_state.read_bytes() == written
    assert not (tmp_path / "state" / "history").exists(), "nothing was archived"

    after = repo_state.read_bytes() if repo_state.is_file() else None
    assert after == before, "production state/h2_coordination_complete.json was modified"


def test_qualifying_sentinel_survives_deletion_of_slot_and_blocks_via_gate(
    demo_repo, tmp_path, monkeypatch
):
    """A present qualifying sentinel is what the timer checks; the ledger is the backstop."""
    from counterproof.coordination import sentinel as S

    patch_runtime(monkeypatch)
    patch_window(monkeypatch)
    session = OfflineSession.load(REPO_ROOT / "fixtures" / "h2" / "offline_positive.json")
    sentinel = tmp_path / "sentinel.json"
    o = opts(
        tmp_path,
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        live=True,
        purpose="QUALIFYING",
        sentinel_path=str(sentinel),
    )
    O.run_coordination(o, http=ReplayHttpClient(session))

    # Remove the sentinel only: a retry must find the durable slot already released,
    # confirm it through the ledger, and rewrite the same qualifying marker without
    # a second send.
    sentinel.unlink()
    retry_client = ReplayHttpClient(session)
    retry = O.run_coordination(o, http=retry_client)
    assert retry.notes and "nothing was re-sent" in " ".join(retry.notes)
    assert [c[2] for c in retry_client.calls].count(True) == 0
    assert sentinel.is_file(), "the retry must re-derive and re-seal the marker"
    doc = json.loads(sentinel.read_text())
    assert doc["settlement"] == "CONFIRMED"
    assert doc["settlement_source"] == "durable_ledger"
    ok, failures = S.is_qualifying(doc, expected_epoch="it-epoch")
    assert ok, failures
