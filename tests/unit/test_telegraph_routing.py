"""Phase 3F — DIRECT vs ENGINE routing, and the escrow-accept parser robustness
fix surfaced by the 3N fact-check (all offline)."""

from __future__ import annotations

import base64
import json
from decimal import Decimal

from counterproof.procurement.telegraph.adapter import (
    STATUS_AUTHORIZED_NO_SIGNER,
    STATUS_PAYMENT_AUTH_REQUIRED,
    TelegraphProcurement,
    default_engine_spend_policy,
    default_spend_policy,
)
from counterproof.procurement.telegraph.challenge import parse_payment_required
from counterproof.procurement.telegraph.http import HttpResponse
from counterproof.procurement.telegraph.routing import (
    DIRECT,
    ENGINE,
    direct_request,
    engine_request,
    record_engine_result_metadata,
)
from counterproof.procurement.telegraph.service import (
    build_native_request,
    transmitted_intent,
)

NODE = "https://devnode.telegraphprotocol.com"
USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
PAY_TO = "0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8"

# An engine-style challenge WITH the asset-less escrow accept observed live in 3N.
ENGINE_CHALLENGE = base64.b64encode(
    json.dumps(
        {
            "x402Version": 2,
            "error": "Payment required",
            "resource": {"url": f"{NODE}/engine/v1/ask", "description": "LLM-routed inference"},
            "accepts": [
                {
                    "scheme": "exact",
                    "network": "eip155:84532",
                    "asset": USDC,
                    "amount": "10000",
                    "payTo": PAY_TO,
                    "extra": {"name": "USDC", "version": "2"},
                    "maxTimeoutSeconds": 60,
                },
                {
                    "scheme": "exact",
                    "network": "solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
                    "asset": "4zMMC9",
                    "amount": "10000",
                    "payTo": "G53Ebe",
                    "extra": {},
                },
                {
                    "scheme": "escrow",
                    "network": "eip155:84532",
                    "amount": "10000",
                    "payTo": PAY_TO,
                    "extra": {},
                },
            ],
        }
    ).encode()
).decode()


def test_escrow_accept_without_asset_does_not_break_parsing():
    ch = parse_payment_required(ENGINE_CHALLENGE)
    assert len(ch.accepts) == 3
    schemes = {a.scheme for a in ch.accepts}
    assert "escrow" in schemes
    # the supported exact+asset eip155 accept is still selectable
    sel = ch.accept_for_network("eip155:84532", scheme="exact", require_asset=True)
    assert sel is not None and sel.asset == USDC


def test_policy_selects_exact_and_ignores_escrow_sibling():
    ch = parse_payment_required(ENGINE_CHALLENGE)
    pol = default_engine_spend_policy(node_url=NODE, max_total_usdc=Decimal("0.01"))
    d = pol.authorize(ch, "ENGINE", f"{NODE}/engine/v1/ask")
    assert d.status == "AUTHORIZED"
    assert d.selected.scheme == "exact" and d.selected.asset == USDC


def test_routing_request_shapes():
    dr = direct_request(NODE, "901", "/chat", "ping")
    assert dr.mode == DIRECT and dr.resource_url.endswith("/miner-dispatcher/v1/901/chat")
    assert b"messages" in dr.request_bytes
    er = engine_request(NODE, "find a bug", "CODE_PATCH_VERIFY")
    assert er.mode == ENGINE and er.resource_url.endswith("/engine/v1/ask")
    assert b"CODE_PATCH_VERIFY" in er.request_bytes
    assert er.descriptor["selected_provider"] is None  # we never fabricate routing


def test_engine_result_metadata_never_fabricated():
    md = record_engine_result_metadata({"model": "x", "provider": None})
    assert md["model"] == "x"
    assert md["provider"] is None
    assert md["signal_hash"] is None  # absent -> null, not invented


class _FakeHttp:
    def __init__(self, challenge_header):
        self.header = challenge_header
        self.calls = []

    def request(self, method, url, *, headers=None, body=None, timeout=20.0):
        self.calls.append((method, url))
        return HttpResponse(402, [("payment-required", self.header)], b"null")


def test_engine_gate_reaches_402_and_stops_at_zero_ceiling():
    http = _FakeHttp(ENGINE_CHALLENGE)
    pol = default_engine_spend_policy(node_url=NODE, max_total_usdc=Decimal("0"))
    ad = TelegraphProcurement(
        node_url=NODE, miner_id="ENGINE", spend_policy=pol, prompt="x", http=http
    )
    gate = ad.run_engine_until_gate(query="find a bug", intent="CODE_PATCH_VERIFY")
    assert gate.status == STATUS_PAYMENT_AUTH_REQUIRED
    assert gate.resource_url.endswith("/engine/v1/ask")
    assert ("POST", f"{NODE}/engine/v1/ask") in http.calls
    assert gate.decision.amount_base_units == 10000


def test_engine_gate_authorizes_with_ceiling_but_no_signer():
    http = _FakeHttp(ENGINE_CHALLENGE)
    pol = default_engine_spend_policy(node_url=NODE, max_total_usdc=Decimal("0.01"))
    ad = TelegraphProcurement(
        node_url=NODE, miner_id="ENGINE", spend_policy=pol, prompt="x", http=http
    )
    gate = ad.run_engine_until_gate(query="q", intent="CODE_PATCH_VERIFY")
    assert gate.status == STATUS_AUTHORIZED_NO_SIGNER


# ------------------------------------------- direct body: native, not chat-shaped


def _direct(body_intent=None, mapper="verity_intent_v1"):
    pol = default_spend_policy(node_url=NODE, miner_id="5530", max_total_usdc=Decimal("0"))
    return TelegraphProcurement(
        node_url=NODE,
        miner_id="5530",
        spend_policy=pol,
        prompt="fn add(a,b){return a+b;}",
        http=_FakeHttp(ENGINE_CHALLENGE),
        native_mapper=mapper,
        intent_argument=body_intent,
    )


def test_direct_body_uses_the_provider_contract_and_honours_the_intent():
    body = json.loads(_direct("CODE_PATCH_VERIFY_GENERAL").request_body())
    assert body["intent"] == "CODE_PATCH_VERIFY_GENERAL"
    assert body["input"]["code"] == "fn add(a,b){return a+b;}"


def test_direct_body_intent_defaults_to_the_mapper_argument():
    # No --intent and no profile intent_argument -> the mapper's own default.
    assert json.loads(_direct(None).request_body())["intent"] == "SECURITY_REVIEW"


def test_direct_body_is_unchanged_chat_shape_without_a_route():
    body = json.loads(_direct("CODE_PATCH_VERIFY_GENERAL", mapper=None).request_body())
    assert "messages" in body  # the historical miner-901 shape is preserved
    assert "intent" not in body


# ------------------------------- the wire intent must equal the bound intent


def test_transmitted_intent_falls_back_to_the_bound_intent():
    # No profile pin -> transmit exactly what we bound (no silent divergence).
    assert transmitted_intent(None, "CODE_PATCH_VERIFY_GENERAL") == "CODE_PATCH_VERIFY_GENERAL"
    assert transmitted_intent("", "SECURITY_REVIEW_GENERAL") == "SECURITY_REVIEW_GENERAL"


def test_transmitted_intent_honours_an_explicit_profile_pin():
    assert transmitted_intent("SECURITY_REVIEW", "CODE_PATCH_VERIFY_GENERAL") == "SECURITY_REVIEW"


def test_native_payload_carries_the_transmitted_intent():
    _, _, payload = build_native_request(
        "verity_intent_v1",
        "fn f() {}",
        intent_argument=transmitted_intent(None, "CODE_PATCH_VERIFY_GENERAL"),
    )
    assert payload["intent"] == "CODE_PATCH_VERIFY_GENERAL"
    assert payload["input"]["code"] == "fn f() {}"
