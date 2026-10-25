"""Phase 2.5 Part C — offline EIP-3009 signer verification (throwaway key, no RPC)."""

from __future__ import annotations

import base64
import json
import time
from decimal import Decimal
from pathlib import Path

import pytest

from counterproof.procurement.telegraph.challenge import parse_payment_required
from counterproof.procurement.telegraph.payer import eip3009
from counterproof.procurement.telegraph.payer.exact_evm import (
    SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED,
    ExactEvmPayer,
    KeyProvider,
    PayerError,
)
from counterproof.procurement.telegraph.spend_policy import SpendPolicy

FIX = Path(__file__).resolve().parents[1].parent / "fixtures" / "telegraph"
REAL_HEADER = (FIX / "challenge_402.payment-required.b64").read_text().strip()
NODE = "https://devnode.telegraphprotocol.com"
RESOURCE = f"{NODE}/miner-dispatcher/v1/901/chat"
USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
PAY_TO = "0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8"


def policy(max_usdc="0.01"):
    return SpendPolicy(
        "901", "eip155:84532", USDC, PAY_TO, RESOURCE, max_total_usdc=Decimal(max_usdc)
    )


def authorized_decision():
    ch = parse_payment_required(REAL_HEADER)
    return ch, policy().authorize(ch, "901", RESOURCE)


# ---------------------------------------------------- key provider hygiene


def test_key_provider_repr_never_leaks_the_key():
    kp = KeyProvider.ephemeral_throwaway()
    key = kp.private_key()
    assert key not in repr(kp) and key not in str(kp)
    assert "redacted" in repr(kp)


def test_env_key_provider_reads_only_from_env(monkeypatch):
    acct_key = KeyProvider.ephemeral_throwaway().private_key()
    monkeypatch.setenv("CP_TEST_SIGNER", acct_key)
    kp = KeyProvider(env_var="CP_TEST_SIGNER")
    assert kp.address().startswith("0x")
    monkeypatch.delenv("CP_TEST_SIGNER")
    with pytest.raises(PayerError):
        kp.private_key()


# ---------------------------------------------------- signing + recovery


def test_full_signer_path_offline():
    ch, dec = authorized_decision()
    kp = KeyProvider.ephemeral_throwaway()
    payer = ExactEvmPayer(kp, allow_broadcast=False)
    prep = payer.prepare(
        challenge=ch, decision=dec, request_bytes=b'{"messages":[]}', run_id="r", git_commit="c"
    )

    assert prep.status == SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED
    payload = json.loads(base64.b64decode(prep.payment_signature_header))
    auth = payload["payload"]["authorization"]

    # address consistency: signature recovers to the signer
    a = eip3009.Authorization(
        auth["from"],
        auth["to"],
        auth["value"],
        auth["validAfter"],
        auth["validBefore"],
        auth["nonce"],
    )
    td = eip3009.typed_data(
        domain_name="USDC",
        domain_version="2",
        chain_id=84532,
        verifying_contract=USDC,
        authorization=a,
    )
    assert (
        eip3009.recover(td, payload["payload"]["signature"]).lower() == prep.signer_address.lower()
    )

    # amount / asset / recipient consistency
    assert auth["value"] == "10000"
    assert auth["to"].lower() == PAY_TO.lower()
    assert payload["accepted"]["asset"].lower() == USDC.lower()
    assert payload["accepted"]["network"] == "eip155:84532"
    assert payload["accepted"]["extra"]["assetTransferMethod"] == "eip3009"

    # expiry window bounded and in the future
    assert auth["validAfter"] == "0"
    assert 0 < int(auth["validBefore"]) - int(time.time()) <= eip3009.MAX_WINDOW_SECONDS + 5

    # nonce is 32 bytes
    assert len(bytes.fromhex(auth["nonce"][2:])) == 32


def test_nonce_is_unique_per_authorization():
    ch, dec = authorized_decision()
    payer = ExactEvmPayer(KeyProvider.ephemeral_throwaway(), allow_broadcast=False)
    n1 = json.loads(
        base64.b64decode(
            payer.prepare(
                challenge=ch, decision=dec, request_bytes=b"x", run_id="r", git_commit="c"
            ).payment_signature_header
        )
    )["payload"]["authorization"]["nonce"]
    n2 = json.loads(
        base64.b64decode(
            payer.prepare(
                challenge=ch, decision=dec, request_bytes=b"x", run_id="r", git_commit="c"
            ).payment_signature_header
        )
    )["payload"]["authorization"]["nonce"]
    assert n1 != n2


def test_validity_window_is_narrowly_bounded():
    now = 1_000_000
    auth = eip3009.build_authorization(
        from_addr="0x" + "11" * 20,
        to="0x" + "22" * 20,
        value_base_units=10000,
        max_timeout_seconds=100000,
        now=now,  # miner asks for a huge window
    )
    # capped to MAX_WINDOW_SECONDS regardless of what the challenge requested
    assert int(auth.valid_before) - now == eip3009.MAX_WINDOW_SECONDS


def test_signature_is_bound_to_the_exact_message():
    """Recovering the real signature against a TAMPERED message must not yield the
    signer: the authorization is cryptographically bound to the exact amount.

    (Deterministic: tampering the message, not the recovery-id byte, so it does not
    depend on whether v happens to be 0x1b or 0x1c.)
    """
    ch, dec = authorized_decision()
    payer = ExactEvmPayer(KeyProvider.ephemeral_throwaway(), allow_broadcast=False)
    prep = payer.prepare(challenge=ch, decision=dec, request_bytes=b"x", run_id="r", git_commit="c")
    payload = json.loads(base64.b64decode(prep.payment_signature_header))
    auth = payload["payload"]["authorization"]
    signature = payload["payload"]["signature"]

    # the honest message recovers to the signer
    honest = eip3009.Authorization(
        auth["from"],
        auth["to"],
        auth["value"],
        auth["validAfter"],
        auth["validBefore"],
        auth["nonce"],
    )
    td_honest = eip3009.typed_data(
        domain_name="USDC",
        domain_version="2",
        chain_id=84532,
        verifying_contract=USDC,
        authorization=honest,
    )
    assert eip3009.recover(td_honest, signature).lower() == prep.signer_address.lower()

    # a message with a different value does NOT recover to the signer
    tampered = eip3009.Authorization(
        auth["from"],
        auth["to"],
        "999999999",
        auth["validAfter"],
        auth["validBefore"],
        auth["nonce"],
    )
    td_tampered = eip3009.typed_data(
        domain_name="USDC",
        domain_version="2",
        chain_id=84532,
        verifying_contract=USDC,
        authorization=tampered,
    )
    assert eip3009.recover(td_tampered, signature).lower() != prep.signer_address.lower()


# ---------------------------------------------------- payer refusals (defense in depth)


def test_payer_refuses_unauthorized_decision():
    ch = parse_payment_required(REAL_HEADER)
    dec = policy("0").authorize(ch, "901", RESOURCE)  # zero ceiling -> not authorized
    payer = ExactEvmPayer(KeyProvider.ephemeral_throwaway(), allow_broadcast=False)
    with pytest.raises(PayerError):
        payer.prepare(challenge=ch, decision=dec, request_bytes=b"x", run_id="r", git_commit="c")


def test_safe_metadata_contains_no_private_key():
    ch, dec = authorized_decision()
    kp = KeyProvider.ephemeral_throwaway()
    key = kp.private_key()
    payer = ExactEvmPayer(kp, allow_broadcast=False)
    prep = payer.prepare(challenge=ch, decision=dec, request_bytes=b"x", run_id="r", git_commit="c")
    blob = json.dumps(prep.safe_metadata)
    assert key not in blob
    assert key.removeprefix("0x") not in blob
    assert "nonce_sha256" in prep.safe_metadata  # nonce stored only as a hash
