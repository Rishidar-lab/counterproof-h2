"""Delivery binding (Phase 2) — Counterproof's OWN evidence of delivered bytes.

The critical invariant: a settlement receipt is NOT proof of delivered content. A
receipt (if present) proves a payment to ``payTo``; it says nothing about which
bytes the miner returned. Counterproof therefore binds the locally-captured
request and response digests itself, and records receipt metadata honestly —
present or absent, never invented.
"""

from __future__ import annotations

from typing import Any

from counterproof.evidence.hashing import hash_bytes
from counterproof.procurement.telegraph.challenge import X402Challenge
from counterproof.procurement.telegraph.spend_policy import SpendDecision

# Response headers we are willing to retain. Never store cookies/auth.
SAFE_RESPONSE_HEADERS = frozenset(
    {
        "content-type",
        "content-length",
        "date",
        "x-request-id",
        "cf-ray",
        "payment-response",
        "x-telegraph-receipt",
        "server",
    }
)

BINDING_STATEMENT = (
    "This record is Counterproof's own local capture. The settlement receipt, if present, proves "
    "only that a payment was made to pay_to; it does NOT prove the response bytes recorded here. "
    "The response sha256 below is Counterproof's sole evidence of what content was delivered."
)


def _safe_headers(headers: list[tuple[str, str]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in headers:
        if k.lower() in SAFE_RESPONSE_HEADERS:
            out[k.lower()] = v
    return out


def extract_receipt(headers: list[tuple[str, str]]) -> dict[str, Any]:
    """Honest receipt presence. Supports PAYMENT-RESPONSE and X-TELEGRAPH-RECEIPT."""
    lower = {k.lower(): v for k, v in headers}
    pr = lower.get("payment-response")
    tg = lower.get("x-telegraph-receipt")
    return {
        "payment_response_present": pr is not None,
        "x_telegraph_receipt_present": tg is not None,
        "payment_response": pr,  # verbatim or null; never fabricated
        "x_telegraph_receipt": tg,  # verbatim or null; never fabricated
        "note": (
            "A receipt proves payment, not delivered content. Absence is recorded as null, "
            "not inferred or invented."
        ),
    }


def build_delivery_binding(
    *,
    run_id: str,
    git_commit: str,
    captured_at: str,
    miner_id: str,
    node_url: str,
    resource_url: str,
    request_bytes: bytes,
    response_status: int,
    response_headers: list[tuple[str, str]],
    response_bytes: bytes,
    challenge: X402Challenge,
    decision: SpendDecision,
) -> dict[str, Any]:
    sel = decision.selected
    purchase_intent = (
        {
            "network": sel.network,
            "asset": sel.asset,
            "amount_base_units": decision.amount_base_units,
            "pay_to": sel.pay_to,
            "scheme": sel.scheme,
        }
        if sel is not None
        else None
    )
    return {
        "schema": "cp-delivery-binding-1",
        "counterproof_run_id": run_id,
        "git_commit": git_commit,
        "captured_at": captured_at,
        "miner_id": miner_id,
        "node_url": node_url,
        "resource_url": resource_url,
        "x402_version": challenge.x402_version,
        "purchase_intent": purchase_intent,
        "request": {"sha256": hash_bytes(request_bytes), "size": len(request_bytes)},
        "response": {
            "http_status": response_status,
            "sha256": hash_bytes(response_bytes),
            "size": len(response_bytes),
            "safe_headers": _safe_headers(response_headers),
        },
        "payment_receipt": extract_receipt(response_headers),
        "binding_statement": BINDING_STATEMENT,
    }


def verify_delivery_binding(
    binding: dict[str, Any], request_bytes: bytes, response_bytes: bytes
) -> list[str]:
    """Recompute digests from the raw bytes; a receipt can never substitute for them."""
    errors: list[str] = []
    if binding.get("request", {}).get("sha256") != hash_bytes(request_bytes):
        errors.append("request digest mismatch")
    if binding.get("response", {}).get("sha256") != hash_bytes(response_bytes):
        errors.append("response digest mismatch")
    return errors
