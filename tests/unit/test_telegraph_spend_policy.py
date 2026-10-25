"""Phase 2B — HARD spend policy and x402 challenge parsing, from real U3 shapes."""

from __future__ import annotations

import base64
import json
from decimal import Decimal
from pathlib import Path

import pytest

from counterproof.procurement.telegraph.challenge import ChallengeError, parse_payment_required
from counterproof.procurement.telegraph.spend_policy import (
    AUTHORIZED,
    PAYMENT_AUTHORIZATION_REQUIRED,
    REJECTED,
    SpendPolicy,
)

FIX = Path(__file__).resolve().parents[1].parent / "fixtures" / "telegraph"
REAL_HEADER = (FIX / "challenge_402.payment-required.b64").read_text().strip()

# observed-authoritative values
NODE = "https://devnode.telegraphprotocol.com"
RESOURCE = f"{NODE}/miner-dispatcher/v1/901/chat"
NETWORK = "eip155:84532"
USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
PAY_TO = "0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8"


def b64_challenge(accepts, resource_url=RESOURCE, version=2):
    doc = {
        "accepts": accepts,
        "error": "Payment required",
        "resource": {"url": resource_url},
        "x402Version": version,
    }
    return base64.b64encode(json.dumps(doc).encode()).decode()


def evm_accept(amount="10000", asset=USDC, pay_to=PAY_TO, network=NETWORK, scheme="exact"):
    return {
        "amount": amount,
        "asset": asset,
        "network": network,
        "payTo": pay_to,
        "scheme": scheme,
        "extra": {"name": "USDC", "version": "2"},
        "maxTimeoutSeconds": 60,
    }


def policy(max_usdc="0", **kw):
    return SpendPolicy(
        selected_miner_id=kw.get("miner", "901"),
        expected_network=NETWORK,
        expected_asset=USDC,
        expected_pay_to=PAY_TO,
        intended_resource_url=RESOURCE,
        max_total_usdc=Decimal(str(max_usdc)),
    )


# ---------------------------------------------------- challenge parsing (real)


def test_real_captured_challenge_parses():
    ch = parse_payment_required(REAL_HEADER)
    assert ch.x402_version == 2
    assert ch.resource_url == RESOURCE
    evm = ch.accept_for_network(NETWORK)
    assert evm is not None
    assert evm.asset == USDC
    assert evm.amount == "10000"
    assert evm.pay_to == PAY_TO
    assert evm.scheme == "exact"
    assert evm.amount_base_units() == 10000


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "",
        "   ",
        "not+base64+!!!",
        base64.b64encode(b"not json").decode(),
        base64.b64encode(b'{"x402Version":2}').decode(),  # no accepts
        base64.b64encode(b'{"accepts":[],"x402Version":2}').decode(),  # empty accepts
        base64.b64encode(b'{"accepts":[{"scheme":"exact"}],"x402Version":2}').decode(),
    ],  # missing fields
)
def test_malformed_challenge_is_rejected(bad):
    with pytest.raises(ChallengeError):
        parse_payment_required(bad)


# ---------------------------------------------------- spend policy


def test_correct_challenge_authorized_when_ceiling_matches():
    ch = parse_payment_required(b64_challenge([evm_accept()]))
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == AUTHORIZED and d.authorized is True
    assert d.amount_base_units == 10000 and d.ceiling_base_units == 10000


def test_same_challenge_not_authorized_at_zero_ceiling():
    ch = parse_payment_required(b64_challenge([evm_accept()]))
    d = policy("0").authorize(ch, "901", RESOURCE)
    assert d.status == PAYMENT_AUTHORIZATION_REQUIRED
    assert d.authorized is False
    assert d.amount_base_units == 10000 and d.ceiling_base_units == 0


def test_amount_one_unit_over_ceiling_is_rejected():
    # 0.010001 USDC = 10001 base units > 10000 ceiling
    ch = parse_payment_required(b64_challenge([evm_accept(amount="10001")]))
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("exceeds ceiling" in r for r in d.reasons)


def test_decimal_ceiling_has_no_float_error():
    assert policy("0.01").ceiling_base_units() == 10000
    assert policy("0.1").ceiling_base_units() == 100000
    assert policy("1").ceiling_base_units() == 1000000


def test_wrong_asset_rejected_even_at_matching_ceiling():
    ch = parse_payment_required(
        b64_challenge([evm_accept(asset="0xdeadbeefdeadbeefdeadbeefdeadbeefdeadbeef")])
    )
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("wrong asset" in r for r in d.reasons)


def test_wrong_chain_rejected():
    ch = parse_payment_required(b64_challenge([evm_accept(network="eip155:1")]))
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("no accept for expected network" in r or "wrong network" in r for r in d.reasons)


def test_wrong_miner_rejected():
    ch = parse_payment_required(b64_challenge([evm_accept()]))
    d = policy("0.01").authorize(ch, "777", RESOURCE)
    assert d.status == REJECTED
    assert any("miner mismatch" in r for r in d.reasons)


def test_changed_pay_to_rejected():
    ch = parse_payment_required(
        b64_challenge([evm_accept(pay_to="0x0000000000000000000000000000000000000001")])
    )
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("payTo changed" in r for r in d.reasons)


def test_changed_resource_rejected():
    ch = parse_payment_required(
        b64_challenge([evm_accept()], resource_url=f"{NODE}/miner-dispatcher/v1/901/EVIL")
    )
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("resource mismatch" in r for r in d.reasons)


def test_unsupported_scheme_rejected():
    ch = parse_payment_required(b64_challenge([evm_accept(scheme="upto")]))
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("unsupported scheme" in r for r in d.reasons)


def test_wrong_asset_rejected_even_at_zero_ceiling():
    """A hard validation failure beats the zero-ceiling 'authorization required'."""
    ch = parse_payment_required(b64_challenge([evm_accept(asset="0x" + "ab" * 20)]))
    d = policy("0").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED  # not PAYMENT_AUTHORIZATION_REQUIRED


def test_solana_only_challenge_rejected_no_evm_accept():
    solana = {
        "amount": "10000",
        "asset": "4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU",
        "network": "solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
        "payTo": "G53EbeTZSNsAn7bj6iMFUQnq3zpDdEbHhKkPRywo8bix",
        "scheme": "exact",
        "extra": {},
    }
    ch = parse_payment_required(b64_challenge([solana]))
    d = policy("0.01").authorize(ch, "901", RESOURCE)
    assert d.status == REJECTED
    assert any("no accept for expected network" in r for r in d.reasons)
