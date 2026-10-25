"""Phase 2B — adapter gate, binding, receipt handling, at-most-once (no network, no money)."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest

from counterproof.evidence.hashing import hash_bytes
from counterproof.procurement.telegraph.adapter import (
    STATUS_AUTHORIZED_NO_SIGNER,
    STATUS_PAYMENT_AUTH_REQUIRED,
    STATUS_PROTOCOL_ERROR,
    STATUS_REJECTED,
    PaymentAlreadyMade,
    PaymentNotAuthorized,
    TelegraphProcurement,
    default_spend_policy,
)
from counterproof.procurement.telegraph.binding import (
    build_delivery_binding,
    extract_receipt,
    verify_delivery_binding,
)
from counterproof.procurement.telegraph.http import HttpResponse

FIX = Path(__file__).resolve().parents[1].parent / "fixtures" / "telegraph"
REAL_HEADER = (FIX / "challenge_402.payment-required.b64").read_text().strip()
MINERS = (FIX / "miners.sample.json").read_bytes()
NODE = "https://devnode.telegraphprotocol.com"
RESOURCE = f"{NODE}/miner-dispatcher/v1/901/chat"


class FakeHttp:
    """Serves the captured /api/miners and a real-shaped 402; records calls."""

    def __init__(
        self, *, miners=MINERS, challenge_header=REAL_HEADER, post_status=402, post_headers=None
    ):
        self.miners = miners
        self.challenge_header = challenge_header
        self.post_status = post_status
        self.post_headers = post_headers
        self.calls: list[tuple[str, str]] = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0):
        self.calls.append((method, url))
        if method == "GET" and url.endswith("/api/miners"):
            return HttpResponse(200, [("content-type", "application/json")], self.miners)
        if method == "POST" and url.endswith("/v1/901/chat"):
            hdrs = self.post_headers
            if hdrs is None:
                hdrs = [
                    ("content-type", "application/json"),
                    ("payment-required", self.challenge_header),
                ]
            return HttpResponse(self.post_status, hdrs, b"null")
        raise AssertionError(f"unexpected request {method} {url}")


def make_adapter(http, max_usdc="0", miner="901"):
    policy = default_spend_policy(node_url=NODE, miner_id=miner, max_total_usdc=max_usdc)
    return TelegraphProcurement(
        node_url=NODE, miner_id=miner, spend_policy=policy, prompt="ping", http=http
    )


# ---------------------------------------------------- the gate (no money)


def test_zero_ceiling_reaches_402_and_stops_at_authorization_required():
    http = FakeHttp()
    gate = make_adapter(http, max_usdc="0").run_until_gate()
    assert gate.status == STATUS_PAYMENT_AUTH_REQUIRED
    assert gate.http_status == 402
    assert gate.resource_url == RESOURCE
    assert gate.decision.amount_base_units == 10000
    assert gate.decision.ceiling_base_units == 0
    # it discovered then made exactly one unpaid POST; no retry, no payment header sent
    assert ("GET", f"{NODE}/api/miners") in http.calls
    assert ("POST", RESOURCE) in http.calls
    assert sum(1 for m, _ in http.calls if m == "POST") == 1


def test_nonzero_ceiling_authorized_but_still_no_signer_so_no_payment():
    gate = make_adapter(FakeHttp(), max_usdc="0.01").run_until_gate()
    assert gate.status == STATUS_AUTHORIZED_NO_SIGNER
    assert gate.decision.authorized is True


def test_unknown_miner_discovery_failure_not_substituted():
    gate = make_adapter(FakeHttp(), miner="99999").run_until_gate()
    assert gate.status == "DISCOVERY_FAILED"
    assert any("not present" in r for r in gate.reasons)


def test_non_402_from_unpaid_request_is_protocol_error_not_payment():
    http = FakeHttp(post_status=200, post_headers=[("content-type", "application/json")])
    gate = make_adapter(http).run_until_gate()
    assert gate.status == STATUS_PROTOCOL_ERROR


def test_missing_payment_required_header_is_protocol_error():
    http = FakeHttp(
        post_headers=[("content-type", "application/json")]
    )  # 402 but no challenge header
    gate = make_adapter(http).run_until_gate()
    assert gate.status == STATUS_PROTOCOL_ERROR


def test_wrong_miner_challenge_rejected_at_policy():
    # discovery includes 302; point the adapter at 302 but keep a 901 payTo challenge
    http = FakeHttp()

    def req(method, url, *, headers=None, body=None, timeout=20.0):
        http.calls.append((method, url))
        if method == "GET":
            return HttpResponse(200, [], MINERS)
        return HttpResponse(402, [("payment-required", REAL_HEADER)], b"null")

    http.request = req  # type: ignore[assignment]
    gate = make_adapter(http, max_usdc="0.01", miner="302").run_until_gate()
    # resource_url for 302 differs from the challenge's 901 resource -> rejected
    assert gate.status == STATUS_REJECTED


# ---------------------------------------------------- delivery binding


def _gate_authorized():
    return make_adapter(FakeHttp(), max_usdc="0.01").run_until_gate()


def test_execute_paid_requires_authorization():
    adapter = make_adapter(FakeHttp(), max_usdc="0")  # zero ceiling -> not authorized
    gate = adapter.run_until_gate()
    with pytest.raises(PaymentNotAuthorized):
        adapter.execute_paid(gate, payer=lambda rb, d: HttpResponse(200, [], b"{}"))


def test_execute_paid_is_at_most_once_no_automatic_retry():
    adapter = make_adapter(FakeHttp(), max_usdc="0.01")
    gate = adapter.run_until_gate()
    paid = {"n": 0}

    def payer(req_bytes, decision):
        paid["n"] += 1
        return HttpResponse(
            200,
            [("content-type", "application/json")],
            (FIX / "paid_response.SYNTHETIC.json").read_bytes(),
        )

    first = adapter.execute_paid(gate, payer=payer)
    assert first["response_status"] == 200
    assert paid["n"] == 1
    with pytest.raises(PaymentAlreadyMade):
        adapter.execute_paid(gate, payer=payer)
    assert paid["n"] == 1  # the second attempt never called the payer


def test_delivery_binding_captures_digests_and_honest_receipt_absence():
    adapter = make_adapter(FakeHttp(), max_usdc="0.01")
    gate = adapter.run_until_gate()
    body = (FIX / "paid_response.SYNTHETIC.json").read_bytes()
    result = adapter.execute_paid(
        gate, payer=lambda rb, d: HttpResponse(200, [("content-type", "application/json")], body)
    )
    b = result["delivery_binding"]
    assert b["request"]["sha256"] == hash_bytes(gate.request_bytes)
    assert b["response"]["sha256"] == hash_bytes(body)
    assert b["purchase_intent"]["amount_base_units"] == 10000
    # no receipt headers were present -> honest absence, not invented
    assert b["payment_receipt"]["payment_response_present"] is False
    assert b["payment_receipt"]["x_telegraph_receipt_present"] is False
    assert b["payment_receipt"]["payment_response"] is None
    assert b["payment_receipt"]["x_telegraph_receipt"] is None
    assert "does NOT prove the response bytes" in b["binding_statement"]
    assert verify_delivery_binding(b, gate.request_bytes, body) == []


def test_receipt_headers_are_captured_when_present():
    headers = [
        ("content-type", "application/json"),
        ("PAYMENT-RESPONSE", "eyJzZXR0bGVkIjp0cnVlfQ=="),
        ("X-TELEGRAPH-RECEIPT", "tg-receipt-abc123"),
    ]
    r = extract_receipt(headers)
    assert r["payment_response_present"] is True
    assert r["x_telegraph_receipt_present"] is True
    assert r["payment_response"] == "eyJzZXR0bGVkIjp0cnVlfQ=="
    assert r["x_telegraph_receipt"] == "tg-receipt-abc123"


def test_response_digest_mutation_is_detected():
    adapter = make_adapter(FakeHttp(), max_usdc="0.01")
    gate = adapter.run_until_gate()
    body = b'{"output":"original"}'
    result = adapter.execute_paid(gate, payer=lambda rb, d: HttpResponse(200, [], body))
    b = result["delivery_binding"]
    tampered = b'{"output":"swapped after capture"}'
    errs = verify_delivery_binding(b, gate.request_bytes, tampered)
    assert "response digest mismatch" in errs


def test_receipt_cannot_substitute_for_response_digest():
    """A binding with a receipt but the wrong response bytes still fails verification."""
    adapter = make_adapter(FakeHttp(), max_usdc="0.01")
    gate = adapter.run_until_gate()
    body = b'{"output":"real"}'
    result = adapter.execute_paid(
        gate,
        payer=lambda rb, d: HttpResponse(
            200, [("PAYMENT-RESPONSE", base64.b64encode(b'{"settled":true}').decode())], body
        ),
    )
    b = result["delivery_binding"]
    assert b["payment_receipt"]["payment_response_present"] is True
    # presence of a receipt does not make a mismatched response verify
    assert "response digest mismatch" in verify_delivery_binding(
        b, gate.request_bytes, b"different"
    )


def test_build_delivery_binding_only_retains_safe_headers():
    adapter = make_adapter(FakeHttp(), max_usdc="0.01")
    gate = adapter.run_until_gate()
    headers = [
        ("content-type", "application/json"),
        ("set-cookie", "session=SECRET"),
        ("authorization", "Bearer SECRET"),
        ("x-request-id", "req-1"),
    ]
    b = build_delivery_binding(
        run_id="r",
        git_commit="c",
        captured_at="t",
        miner_id="901",
        node_url=NODE,
        resource_url=RESOURCE,
        request_bytes=gate.request_bytes,
        response_status=200,
        response_headers=headers,
        response_bytes=b"{}",
        challenge=gate.challenge,
        decision=gate.decision,
    )
    assert "content-type" in b["response"]["safe_headers"]
    assert "x-request-id" in b["response"]["safe_headers"]
    assert "set-cookie" not in b["response"]["safe_headers"]
    assert "authorization" not in b["response"]["safe_headers"]
