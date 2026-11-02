"""Independent on-chain re-check of a bundle's settlement claim.

The re-check must be fail-closed in three directions that must never be
confusable:

* an endpoint answers and agrees        -> INDEPENDENTLY_CONFIRMED (exit 0)
* an endpoint answers and disagrees     -> MISMATCH (exit 1)
* no endpoint could answer              -> UNVERIFIED_* (exit 3), never confirmed
                                           and never reported as a refutation

The third case is the one that matters in practice: a public endpoint that does
not serve a historical receipt returns ``result: null``, which looks exactly like
a transaction that never happened. Calling that a mismatch would make a **true**
claim look refuted.

No test here touches the network: ``JsonRpc`` is replaced by a stub.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.evidence import onchain as O
from counterproof.procurement.telegraph import settlement as S

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_BUNDLE = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b"

PAYER = "0xeA426bDBfA2f10f95E56199C0360eBF254285254"
PAYEE = "0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b"
TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
NONCE = "0x" + "ab" * 32
TX = "0x" + "cd" * 32
BLOCK_HASH = "0x" + "ef" * 32
BLOCK = 12037311
AMOUNT = 10000

A = "https://endpoint-a.invalid"
B = "https://endpoint-b.invalid"


def _topic(addr: str) -> str:
    return "0x" + "00" * 12 + addr.lower().removeprefix("0x")


def _logs(amount: int = AMOUNT, payee: str = PAYEE) -> list[dict[str, object]]:
    return [
        {
            "address": TOKEN,
            "topics": [S.AUTHORIZATION_USED_TOPIC, _topic(PAYER), NONCE],
            "logIndex": "0x19",
            "data": "0x",
        },
        {
            "address": TOKEN,
            "topics": [S.TRANSFER_TOPIC, _topic(PAYER), _topic(payee)],
            "logIndex": "0x1a",
            "data": hex(amount),
        },
    ]


def receipt(logs: list[dict[str, object]] | None = None, status: str = "0x1") -> dict[str, object]:
    return {
        "status": status,
        "blockNumber": hex(BLOCK),
        "blockHash": BLOCK_HASH,
        "logs": logs if logs is not None else _logs(),
    }


class FakeRpc:
    """Answers the three read-only calls the re-check issues.

    ``behaviour`` mirrors what real public endpoints do:
      "serve"      - returns the receipt
      "null"       - returns no receipt (the load-balancer case)
      "down"       - transport failure
      "wrongchain" - serves a different chain
    """

    def __init__(self, behaviour: str = "serve", *, rcpt: object | None = None) -> None:
        self.behaviour = behaviour
        self.rcpt = receipt() if rcpt is None else rcpt

    def chain_id(self) -> int:
        if self.behaviour == "down":
            raise S.RpcError("eth_chainId transport failure: [Errno -3] Temporary failure")
        return 1 if self.behaviour == "wrongchain" else 11155111

    def finality_head(self) -> tuple[int, str]:
        return (BLOCK + 10_000, "0x" + "11" * 32)

    def receipt(self, tx: str) -> object:
        return None if self.behaviour == "null" else self.rcpt


def patch_rpcs(monkeypatch, mapping: dict[str, FakeRpc]) -> None:
    """Route each endpoint URL to its own stub, as a real failover would."""

    def factory(url, timeout=5.0, observation=None):
        if url not in mapping:
            raise AssertionError(f"unexpected endpoint {url}")
        return mapping[url]

    monkeypatch.setattr(S, "JsonRpc", factory)


def write_bundle(
    root: Path,
    *,
    block: int = BLOCK,
    block_hash: str = BLOCK_HASH,
    amount: int = AMOUNT,
    auth_idx: int = 25,
    xfer_idx: int = 26,
    status: str = "SETTLED",
    nonce: str = NONCE,
    auth_nonce: str | None = None,
    network: str = "eip155:11155111",
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "settlement_proof.json").write_text(
        json.dumps(
            {
                "status": status,
                "tx_hash": TX,
                "block_number": block,
                "block_hash": block_hash,
                "authorization_log_index": auth_idx,
                "transfer_log_index": xfer_idx,
                "finality": "depth_2_confirmations",
                "fields": {
                    "authorizer": PAYER,
                    "payee": PAYEE,
                    "token": TOKEN,
                    "amount_atomic": str(amount),
                    "nonce": nonce,
                    "confirmations": 2,
                },
            }
        )
    )
    (root / "authorization.json").write_text(
        json.dumps({"nonce_hex": auth_nonce if auth_nonce is not None else nonce})
    )
    (root / "run_context.json").write_text(json.dumps({"chain": network}))
    return root


def run(monkeypatch, bundle: Path, mapping: dict[str, FakeRpc], **over) -> dict:
    patch_rpcs(monkeypatch, mapping)
    kw: dict = {
        "bundle": bundle,
        "rpc_urls": tuple(mapping),
        "attempts": 2,
        "profile": None,
    }
    kw.update(over)
    return O.recheck(**kw)


# ----------------------------------------------------------------- agreement


def test_matching_chain_state_is_independently_confirmed(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("serve")})
    assert rep["result"] == "INDEPENDENTLY_CONFIRMED"
    assert rep["findings"] == []
    assert rep["observed"]["status"] == S.SETTLED
    assert rep["deciding_rpc"] == A
    # the re-check reports which finality rule it satisfied, and never upgrades it
    assert rep["observed"]["finality"] == "finalized_head"
    assert rep["claim"]["finality_at_capture"] == "depth_2_confirmations"
    # the only mention of irreversibility in the report is the sentence denying it
    assert "does not mean irreversible" in rep["terms"]


def test_it_fails_over_to_a_second_endpoint_and_says_which_one_decided(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("null"), B: FakeRpc("serve")})
    assert rep["result"] == "INDEPENDENTLY_CONFIRMED"
    assert rep["deciding_rpc"] == B
    # every attempt is recorded verbatim, including the ones that could not answer
    outcomes = [(e["rpc_url"], e["outcome"]) for e in rep["attempt_log"]]
    assert (A, O.NOT_SERVED) in outcomes
    assert (B, "SETTLEMENT_ESTABLISHED") in outcomes


# ------------------------------------------------- "could not learn" is not "false"


def test_an_endpoint_that_does_not_serve_the_receipt_is_unverified_not_a_mismatch(
    tmp_path, monkeypatch
):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("null"), B: FakeRpc("null")})
    assert rep["result"] == "UNVERIFIED_NO_ENDPOINT_SERVED_THE_RECEIPT"
    assert O.is_unverified(rep["result"])
    assert rep["findings"] == []  # an outage is never dressed up as a refutation
    assert rep["result"] != "INDEPENDENTLY_CONFIRMED"


def test_every_endpoint_down_is_unverified(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("down"), B: FakeRpc("down")})
    assert rep["result"] == "UNVERIFIED_RPC_ERROR"
    assert rep["findings"] == []


def test_an_endpoint_on_the_wrong_chain_is_our_problem_not_a_refutation(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("wrongchain")})
    assert O.is_unverified(rep["result"])
    assert rep["findings"] == []


def test_each_endpoint_is_retried_before_moving_on(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("null"), B: FakeRpc("null")}, attempts=3)
    per_endpoint = [e["rpc_url"] for e in rep["attempt_log"]]
    assert per_endpoint.count(A) == 3 and per_endpoint.count(B) == 3


# -------------------------------------------------------------- disagreement


@pytest.mark.parametrize(
    "kwargs,expect",
    [
        ({"block": BLOCK + 1}, "block_number"),
        ({"block_hash": "0x" + "99" * 32}, "block_hash"),
        ({"auth_idx": 7}, "authorization_log_index"),
        ({"xfer_idx": 7}, "transfer_log_index"),
    ],
)
def test_a_bundle_that_claims_different_chain_coordinates_is_a_mismatch(
    tmp_path, monkeypatch, kwargs, expect
):
    b = write_bundle(tmp_path / "b", **kwargs)
    rep = run(monkeypatch, b, {A: FakeRpc("serve")})
    assert rep["result"] == "MISMATCH"
    assert any(expect in f for f in rep["findings"]), rep["findings"]


def test_a_bundle_that_claims_a_different_amount_cannot_confirm(tmp_path, monkeypatch):
    # The chain carries 10000; the bundle claims 99999, so no Transfer log matches.
    b = write_bundle(tmp_path / "b", amount=99999)
    rep = run(monkeypatch, b, {A: FakeRpc("serve")})
    assert rep["result"] == "MISMATCH"
    assert any("Transfer" in f or "amount" in f for f in rep["findings"]), rep["findings"]


def test_missing_authorization_log_is_a_mismatch_not_a_pass(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("serve", rcpt=receipt(logs=[_logs()[1]]))})
    assert rep["result"] == "MISMATCH"
    assert any("AuthorizationUsed" in f for f in rep["findings"])


def test_a_reverted_receipt_is_a_real_answer_and_refutes(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    rep = run(monkeypatch, b, {A: FakeRpc("serve", rcpt=receipt(status="0x0"))})
    assert rep["result"] == "MISMATCH"


def test_a_mismatch_is_not_retried_at_another_endpoint(tmp_path, monkeypatch):
    """A real answer decides. Shopping for a friendlier endpoint would be dishonest."""
    b = write_bundle(tmp_path / "b")
    rep = run(
        monkeypatch, b, {A: FakeRpc("serve", rcpt=receipt(status="0x0")), B: FakeRpc("serve")}
    )
    assert rep["result"] == "MISMATCH"
    assert rep["deciding_rpc"] == A
    assert all(e["rpc_url"] == A for e in rep["attempt_log"])


# ----------------------------------------------------------------- classifier


def test_classifier_separates_outage_from_answer():
    def obs(reason: str) -> S.SettlementObservation:
        return S.SettlementObservation(S.UNKNOWN, reason)

    assert O.classify(obs("chain id unavailable: eth_chainId transport failure: x")) == O.ENDPOINT
    assert O.classify(obs("receipt unavailable: boom")) == O.ENDPOINT
    assert O.classify(obs("RPC exposes no finalized head; not downgrading")) == O.ENDPOINT
    assert O.classify(obs("RPC chain id 1 != expected 11155111")) == O.ENDPOINT
    assert O.classify(obs("no receipt yet (pending or unknown)")) == O.NOT_SERVED
    assert O.classify(obs("receipt block 9 is above finalized head 8")) == O.NOT_FINAL
    assert O.classify(obs("only 1 confirmation(s) < policy minimum 2")) == O.NOT_FINAL
    assert O.classify(obs("no matching Transfer(authorizer, payee, amount) log")) == O.ANSWERED
    assert O.classify(obs("receipt status '0x0' is not success")) == O.ANSWERED


# -------------------------------------------------------------- claim defects


def test_a_bundle_that_disagrees_with_itself_about_the_nonce_is_refused(tmp_path):
    b = write_bundle(tmp_path / "b", auth_nonce="0x" + "01" * 32)
    with pytest.raises(O.ClaimError, match="disagrees with itself"):
        O.read_claim(b)


def test_a_bundle_claiming_no_settlement_is_refused(tmp_path):
    b = write_bundle(tmp_path / "b", status="UNKNOWN")
    with pytest.raises(O.ClaimError, match="does not claim a settlement"):
        O.read_claim(b)


def test_an_unsupported_network_identifier_is_refused_not_guessed(tmp_path):
    b = write_bundle(tmp_path / "b", network="solana:mainnet")
    with pytest.raises(O.ClaimError, match="unsupported network"):
        O.read_claim(b)
    b2 = write_bundle(tmp_path / "b2", network="eip155:abc")
    with pytest.raises(O.ClaimError, match="non-numeric chain id"):
        O.read_claim(b2)


def test_a_bundle_without_a_settlement_proof_is_refused(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(O.ClaimError, match="missing artifact"):
        O.read_claim(empty)


# --------------------------------------------------------------- profile note


def test_profile_drift_is_a_note_and_never_a_failure(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    prof = tmp_path / "p.yaml"
    prof.write_text(
        'chain_id: 11155111\ntoken_address: "0x' + "11" * 20 + '"\npay_to: "' + PAYEE + '"\n'
    )
    rep = run(monkeypatch, b, {A: FakeRpc("serve")}, profile=prof)
    assert rep["result"] == "INDEPENDENTLY_CONFIRMED"
    assert any("profile drift: token" in n for n in rep["profile_notes"])
    assert rep["findings"] == []


def test_an_unreadable_profile_cannot_break_the_check(tmp_path, monkeypatch):
    b = write_bundle(tmp_path / "b")
    prof = tmp_path / "bad.yaml"
    prof.write_text("this: [is: not: yaml\n")
    rep = run(monkeypatch, b, {A: FakeRpc("serve")}, profile=prof)
    assert rep["result"] == "INDEPENDENTLY_CONFIRMED"
    assert rep["profile_notes"] == []


# ------------------------------------------------------- the real sealed bundle


@pytest.mark.skipif(
    not (LIVE_BUNDLE / "settlement_proof.json").is_file(),
    reason="qualifying bundle not present",
)
def test_the_sealed_qualifying_bundle_exposes_a_recheckable_claim():
    """Offline: the shipped bundle must parse into a claim without any network."""
    claim = O.read_claim(LIVE_BUNDLE)
    assert claim["chain_id"] == 11155111
    assert claim["tx_hash"].startswith("0x") and len(claim["tx_hash"]) == 66
    assert claim["amount_atomic"] == 10000
    assert claim["block_number"] == 12037311
    assert claim["nonce"].startswith("0x")
