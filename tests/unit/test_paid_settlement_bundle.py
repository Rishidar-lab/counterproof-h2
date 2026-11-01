"""Paid transport, receipt claims, chain reconciliation and bundle tamper detection."""

from __future__ import annotations

import base64
import json

import pytest

from counterproof.evidence.jobbundle import (
    JobBundleWriter,
    derive_verdict,
    patch_effect,
    verify_job_bundle,
)
from counterproof.procurement.telegraph import settlement as S
from counterproof.procurement.telegraph.http import HttpResponse
from counterproof.procurement.telegraph.paid import (
    NOT_PROVIDED,
    PRESENT,
    UNPARSEABLE,
    send_paid_once,
)

# --------------------------------------------------------------- transport


class FakeClient:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
        self.calls: list[tuple[str, str, bool]] = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0):
        paid = "PAYMENT-SIGNATURE" in {k.upper() for k in (headers or {})}
        self.calls.append((method, url, paid))
        return self.response


def test_exactly_one_submission_carrying_the_signature():
    client = FakeClient(HttpResponse(200, [("content-type", "application/json")], b'{"ok":true}'))
    out = send_paid_once(
        client,
        method="POST",
        url="https://n/engine/v1/ask/1",
        headers={"Content-Type": "application/json"},
        body=b"{}",
        payment_signature_header="SIG",
        timeout=5.0,
    )
    assert len(client.calls) == 1 and client.calls[0][2] is True
    assert out.delivered and out.response_sha256.startswith("sha256:")
    assert out.payment_response.status == NOT_PROVIDED
    assert any("UNKNOWN" in n for n in out.notes) is False


def test_402_after_submission_is_unknown_not_unpaid():
    client = FakeClient(HttpResponse(402, [], b"null"))
    out = send_paid_once(
        client,
        method="POST",
        url="u",
        headers={},
        body=b"{}",
        payment_signature_header="SIG",
        timeout=5.0,
    )
    assert not out.delivered
    assert any("indistinguishable from unpaid" in n for n in out.notes)


def test_receipts_are_claims_with_honest_presence_states():
    good = base64.b64encode(
        json.dumps({"tx_hash": "0x" + "ab" * 32, "success": True}).encode()
    ).decode()
    client = FakeClient(
        HttpResponse(
            200, [("payment-response", good), ("x-telegraph-receipt", "!!!notb64!!!")], b"{}"
        )
    )
    out = send_paid_once(
        client,
        method="POST",
        url="u",
        headers={},
        body=b"{}",
        payment_signature_header="S",
        timeout=5.0,
    )
    assert out.payment_response.status == PRESENT
    assert out.payment_response.decoded == {"tx_hash": "0x" + "ab" * 32, "success": True}
    assert out.telegraph_receipt.status == UNPARSEABLE
    # a receipt is never promoted to content proof
    ev = out.as_evidence()
    assert ev["payment_response"]["claim_only"] is True


# -------------------------------------------------------------- settlement

TX = "0x" + "cd" * 32
TOKEN = "0x" + "cc" * 20
PAYER = "0x" + "11" * 20
PAYEE = "0x" + "22" * 20
NONCE = "0x" + "33" * 32


def _topic(addr: str) -> str:
    return "0x" + "0" * 24 + addr.lower().removeprefix("0x")


def receipt(v, *, block="0x64", status="0x1", logs=None):
    return {
        "status": status,
        "blockNumber": block,
        "blockHash": "0x" + "aa" * 32,
        "logs": logs if logs is not None else [],
    }


def good_logs():
    return [
        {
            "address": TOKEN,
            "topics": [S.AUTHORIZATION_USED_TOPIC, _topic(PAYER), NONCE],
            "logIndex": "0x2",
            "data": "0x",
        },
        {
            "address": TOKEN,
            "topics": [S.TRANSFER_TOPIC, _topic(PAYER), _topic(PAYEE)],
            "logIndex": "0x3",
            "data": hex(10000),
        },
    ]


class FakeRpc:
    """Minimal stand-in for JsonRpc: records calls, answers from a dict."""

    def __init__(self, **kw):
        self.chain = kw.pop("chain", 11155111)
        self.head = kw.pop("head", (100, "0x" + "hh" * 32))
        self.rcpt = kw.pop("rcpt", None)

    def chain_id(self):
        return self.chain

    def finality_head(self):
        return self.head

    def receipt(self, tx):
        return self.rcpt


def run_settlement(monkeypatch, rpc, **over):
    monkeypatch.setattr(S, "JsonRpc", lambda url, timeout=5.0, observation=None: rpc)
    kw = dict(
        rpc_url="https://rpc",
        expected_chain_id=11155111,
        token=TOKEN,
        authorizer=PAYER,
        payee=PAYEE,
        amount_atomic=10000,
        nonce=NONCE,
        tx_hash=TX,
    )
    kw.update(over)
    return S.verify_settlement(**kw)


def test_settled_requires_matching_logs_AND_finality(monkeypatch):
    obs = run_settlement(monkeypatch, FakeRpc(rcpt=receipt(True, logs=good_logs())))
    assert obs.status == S.SETTLED
    assert obs.authorization_log_index == 2 and obs.transfer_log_index == 3


def test_missing_authorization_log_is_unknown(monkeypatch):
    logs = [good_logs()[1]]
    obs = run_settlement(monkeypatch, FakeRpc(rcpt=receipt(True, logs=logs)))
    assert obs.status == S.UNKNOWN and "AuthorizationUsed" in obs.reason


def test_wrong_amount_or_payee_is_unknown(monkeypatch):
    logs = good_logs()
    logs[1]["data"] = hex(9999)
    assert run_settlement(monkeypatch, FakeRpc(rcpt=receipt(True, logs=logs))).status == S.UNKNOWN
    logs = good_logs()
    logs[1]["topics"][2] = _topic("0x" + "99" * 20)
    assert run_settlement(monkeypatch, FakeRpc(rcpt=receipt(True, logs=logs))).status == S.UNKNOWN


def test_reverted_and_unfinalized_and_pending_are_unknown(monkeypatch):
    assert (
        run_settlement(monkeypatch, FakeRpc(rcpt=receipt(True, status="0x0"))).status == S.UNKNOWN
    )
    assert (
        run_settlement(
            monkeypatch, FakeRpc(rcpt=receipt(True, block="0x999", logs=good_logs()))
        ).status
        == S.UNKNOWN
    )
    assert run_settlement(monkeypatch, FakeRpc(rcpt=None)).status == S.UNKNOWN


def test_wrong_chain_and_missing_finalized_head_are_unknown(monkeypatch):
    assert run_settlement(monkeypatch, FakeRpc(chain=8453, rcpt=receipt(True))).status == S.UNKNOWN
    assert (
        run_settlement(monkeypatch, FakeRpc(head=None, rcpt=receipt(True, logs=good_logs()))).status
        == S.UNKNOWN
    )


# ------------------------------------------------------------------ verdict


def test_verdict_derivation_is_pure_and_patch_effect_is_conservative():
    assert derive_verdict("REPRODUCED_CONTRADICTION", verification_ran=True)[0] == "CONFIRMED"
    assert derive_verdict("UNREPRODUCED_CLAIM", verification_ran=True)[0] == "REJECTED"
    assert derive_verdict("IRRELEVANT_CLAIM", verification_ran=True)[0] == "REJECTED"
    assert derive_verdict("MALFORMED_CLAIM", verification_ran=True)[0] == "INCONCLUSIVE"
    assert derive_verdict("REPRODUCTION_ERROR", verification_ran=True)[0] == "ERROR"
    assert derive_verdict(None, verification_ran=False)[0] == "INCONCLUSIVE"

    assert patch_effect("REPRODUCED_CONTRADICTION", blocking=True) == "REJECT"
    assert patch_effect("REPRODUCED_CONTRADICTION", blocking=False) == "HOLD"
    assert patch_effect("UNREPRODUCED_CLAIM", blocking=True) == "NO_EFFECT"


# ------------------------------------------------------------------- bundle


def test_bundle_verifies_and_detects_edits(tmp_path):
    w = JobBundleWriter(root=tmp_path / "job", job_id="job-1")
    w.add(
        "verification/result.json",
        json.dumps({"ran": True, "disposition": "REPRODUCED_CONTRADICTION"}).encode(),
        role="r",
    )
    w.add_json("verdict.json", {"verdict": "CONFIRMED"}, role="verdict")
    w.flush()
    assert verify_job_bundle(tmp_path / "job").ok

    # tamper the body only: hash mismatch
    p = tmp_path / "job" / "verification" / "result.json"
    p.write_text(json.dumps({"ran": True, "disposition": "MALFORMED_CLAIM"}))
    rep = verify_job_bundle(tmp_path / "job")
    assert not rep.ok
    assert any("hash mismatch" in f for f in rep.findings)
    assert any("verdict mismatch" in f for f in rep.findings)


def test_hashes_file_is_checkable_with_sha256sum(tmp_path):
    """Every `hashes.sha256` line must be the digest of the file as written.

    Regression: the manifest line used to carry the manifest *self*-hash (taken
    before `manifest_sha256` is inserted), so `sha256sum -c hashes.sha256`
    reported `manifest.json: FAILED` on every sealed bundle — a reviewer cannot
    tell that apart from tampering.
    """
    import hashlib

    root = tmp_path / "job"
    w = JobBundleWriter(root=root, job_id="job-1")
    w.add("verification/result.json", json.dumps({"ran": False}).encode(), role="r")
    w.add_json("verdict.json", {"verdict": "INCONCLUSIVE"}, role="verdict")
    manifest = w.flush()

    lines = (root / "hashes.sha256").read_text(encoding="utf-8").strip().splitlines()
    assert lines, "hashes.sha256 is empty"
    for line in lines:
        want, path = line.split("  ", 1)
        got = hashlib.sha256((root / path).read_bytes()).hexdigest()
        assert got == want, f"{path}: {got} != {want}"

    # the manifest self-hash is a *different* value, and is still recorded and checked
    assert (
        manifest["manifest_sha256"]
        != hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest()
    )
    assert verify_job_bundle(root).ok


def test_bundle_refuses_double_add(tmp_path):
    w = JobBundleWriter(root=tmp_path, job_id="j")
    w.add("a", b"1", role="x")
    with pytest.raises(ValueError):
        w.add("a", b"2", role="x")
