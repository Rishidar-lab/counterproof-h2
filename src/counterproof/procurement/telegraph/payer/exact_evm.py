"""x402 exact-EVM payer (Phase 2.5).

Transforms a validated 402 challenge into a locally-verified, signed EIP-3009
payment authorization and the PAYMENT-SIGNATURE header — then STOPS. With
``allow_broadcast=False`` it never performs any network/RPC call, never spends,
and its terminal state is SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED.

A private key is read only via a ``KeyProvider`` (env var or explicit runtime
value). The key is never logged, echoed, serialized, or written to evidence; the
provider's repr is redacted.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from typing import Any

from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.procurement.telegraph.challenge import Accept, X402Challenge
from counterproof.procurement.telegraph.payer import eip3009
from counterproof.procurement.telegraph.spend_policy import AUTHORIZED, SpendDecision

BASE_SEPOLIA_CHAIN_ID = 84532
EXPECTED_ASSET = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"  # Base Sepolia USDC

# payment state (shared vocabulary with the payment machine)
SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED = "SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED"


class PayerError(ValueError):
    pass


class KeyProvider:
    """Supplies a private key without ever exposing it in logs/reprs/serialization."""

    def __init__(self, *, env_var: str | None = None, runtime_key: str | None = None) -> None:
        self._env_var = env_var
        self._runtime_key = runtime_key

    @classmethod
    def ephemeral_throwaway(cls) -> KeyProvider:
        """Generate a fresh, unfunded, in-memory test key. Never persisted."""
        from eth_account import Account

        acct = Account.create()
        return cls(runtime_key=acct.key.hex())

    def private_key(self) -> str:
        if self._runtime_key is not None:
            return self._runtime_key
        if self._env_var is not None:
            val = os.environ.get(self._env_var)
            if not val:
                raise PayerError(f"no key in environment variable {self._env_var!r}")
            return val
        raise PayerError("no key source configured")

    def address(self) -> str:
        return eip3009.address_from_key(self.private_key())

    def __repr__(self) -> str:  # never leak the key
        src = (
            f"env:{self._env_var}"
            if self._env_var
            else ("runtime" if self._runtime_key else "none")
        )
        return f"KeyProvider(source={src}, key=<redacted>)"

    __str__ = __repr__


@dataclass(frozen=True)
class PreparedPayment:
    status: str
    payment_signature_header: str  # base64 PAYMENT-SIGNATURE payload (no secret)
    signer_address: str
    safe_metadata: dict[str, Any]  # explicitly non-secret; safe to persist


def _normalized_challenge(challenge: X402Challenge, accept: Accept) -> dict[str, Any]:
    return {
        "x402_version": challenge.x402_version,
        "resource_url": challenge.resource_url,
        "accept": {
            "scheme": accept.scheme,
            "network": accept.network,
            "asset": accept.asset,
            "amount": accept.amount,
            "payTo": accept.pay_to,
            "extra": accept.extra,
        },
    }


class ExactEvmPayer:
    def __init__(self, key_provider: KeyProvider, *, allow_broadcast: bool = False) -> None:
        self.keys = key_provider
        self.allow_broadcast = allow_broadcast

    def prepare(
        self,
        *,
        challenge: X402Challenge,
        decision: SpendDecision,
        request_bytes: bytes,
        run_id: str,
        git_commit: str,
        now: int | None = None,
        nonce: bytes | None = None,
        expected_chain_id: int | None = None,
        expected_asset: str | None = None,
        expected_domain: tuple[str, str] | None = None,
    ) -> PreparedPayment:
        if decision.status != AUTHORIZED or decision.selected is None:
            raise PayerError(f"cannot prepare payment: spend decision status is {decision.status}")
        accept = decision.selected

        want_chain = expected_chain_id if expected_chain_id is not None else BASE_SEPOLIA_CHAIN_ID
        want_asset = expected_asset if expected_asset is not None else EXPECTED_ASSET

        # Independent re-validation (defense in depth; never trust a single gate).
        chain_id = eip3009.chain_id_from_network(accept.network)
        if chain_id != want_chain:
            raise PayerError(f"refusing: chain {chain_id} is not the expected chain {want_chain}")
        if accept.asset.lower() != want_asset.lower():
            raise PayerError(
                f"refusing: asset {accept.asset} is not the expected token {want_asset}"
            )
        amount = accept.amount_base_units()
        if amount != decision.amount_base_units:
            raise PayerError(
                "refusing: accept amount disagrees with the authorized decision amount"
            )
        if decision.ceiling_base_units <= 0 or amount > decision.ceiling_base_units:
            raise PayerError("refusing: amount exceeds the authorized ceiling")

        name = str(accept.extra.get("name", ""))
        version = str(accept.extra.get("version", ""))
        if not name or not version:
            raise PayerError("refusing: challenge extra lacks EIP-712 domain name/version")
        if expected_domain is not None:
            if (name, version) != expected_domain:
                raise PayerError(
                    f"refusing: domain {(name, version)!r} != pinned {expected_domain!r}"
                )

        signer_addr = self.keys.address()
        auth = eip3009.build_authorization(
            from_addr=signer_addr,
            to=accept.pay_to,
            value_base_units=amount,
            max_timeout_seconds=accept.max_timeout_seconds,
            now=now,
            nonce=nonce,
        )
        td = eip3009.typed_data(
            domain_name=name,
            domain_version=version,
            chain_id=chain_id,
            verifying_contract=accept.asset,
            authorization=auth,
        )
        signature = eip3009.sign(self.keys.private_key(), td)

        # Local verification: the signature MUST recover to our signer.
        recovered = eip3009.recover(td, signature)
        if recovered.lower() != signer_addr.lower():
            raise PayerError("refusing: signature does not recover to the signer address")
        if auth.wire()["to"].lower() != accept.pay_to.lower():
            raise PayerError("refusing: authorization recipient != challenge payTo")
        if int(auth.value) != amount:
            raise PayerError("refusing: authorization value != challenged amount")

        payload = {
            "x402Version": challenge.x402_version,
            "resource": challenge.resource,
            "accepted": {
                "scheme": accept.scheme,
                "network": accept.network,
                "amount": accept.amount,
                "asset": accept.asset,
                "payTo": accept.pay_to,
                "maxTimeoutSeconds": accept.max_timeout_seconds,
                "extra": {**accept.extra, "assetTransferMethod": "eip3009"},
            },
            "payload": {"signature": signature, "authorization": auth.wire()},
        }
        header = base64.b64encode(json.dumps(payload).encode()).decode()

        # typed-data digest from an all-string projection (JCS-safe; non-secret)
        td_safe = {
            "domain": {
                "name": name,
                "version": version,
                "chainId": chain_id,
                "verifyingContract": accept.asset,
            },
            "primaryType": eip3009.PRIMARY_TYPE,
            "message": auth.wire(),
        }
        safe_metadata = {
            "signer_address": signer_addr,
            "chain_id": chain_id,
            "challenge_digest": hash_json(_normalized_challenge(challenge, accept)),
            "signed_authorization_digest": hash_json(td_safe),
            "request_digest": hash_bytes(request_bytes),
            "payment_signature_header_digest": hash_bytes(header.encode()),
            "amount_base_units": amount,
            "network": accept.network,
            "asset": accept.asset,
            "recipient": accept.pay_to,
            "valid_after": auth.valid_after,
            "valid_before": auth.valid_before,
            "nonce_hex": auth.nonce_hex,
            "nonce_sha256": hash_bytes(bytes.fromhex(auth.nonce_hex[2:])),
            "git_commit": git_commit,
            "run_id": run_id,
            "allow_broadcast": self.allow_broadcast,
        }

        if self.allow_broadcast:
            # Broadcast is out of scope for this phase; the machine, not the payer,
            # performs and persists any attempt. Signal readiness explicitly.
            status = "SIGNED_PAYMENT_READY"
        else:
            status = SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED

        return PreparedPayment(
            status=status,
            payment_signature_header=header,
            signer_address=signer_addr,
            safe_metadata=safe_metadata,
        )
