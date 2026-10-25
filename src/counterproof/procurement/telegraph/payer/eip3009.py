"""EIP-3009 TransferWithAuthorization construction, signing, and local recovery.

Every signed field is documented with its origin. The typed data is the EIP-3009
standard; the x402 exact-EVM wire payload matches the authoritative spec
(x402-foundation specs/schemes/exact/scheme_exact_evm.md).

Field origins:
  domain.name              <- challenge accept.extra.name  (token EIP-712 domain name)
  domain.version           <- challenge accept.extra.version
  domain.chainId           <- challenge accept.network "eip155:<chainId>"
  domain.verifyingContract <- challenge accept.asset       (the token contract)
  message.from             <- the signer's own address (derived from the key)
  message.to               <- challenge accept.payTo
  message.value            <- challenge accept.amount (exact; base units)
  message.validAfter       <- 0  (valid immediately)
  message.validBefore      <- now + bounded window (<= accept.maxTimeoutSeconds, capped)
  message.nonce            <- fresh os.urandom(32) per authorization (EIP-3009 is one-time-use)
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils import to_checksum_address

PRIMARY_TYPE = "TransferWithAuthorization"
_TYPES = {
    "EIP712Domain": [
        {"name": "name", "type": "string"},
        {"name": "version", "type": "string"},
        {"name": "chainId", "type": "uint256"},
        {"name": "verifyingContract", "type": "address"},
    ],
    "TransferWithAuthorization": [
        {"name": "from", "type": "address"},
        {"name": "to", "type": "address"},
        {"name": "value", "type": "uint256"},
        {"name": "validAfter", "type": "uint256"},
        {"name": "validBefore", "type": "uint256"},
        {"name": "nonce", "type": "bytes32"},
    ],
}

# Hard cap on the authorization validity window regardless of what the challenge
# offers, so a signed authorization cannot linger.
MAX_WINDOW_SECONDS = 120


class SignerError(ValueError):
    pass


def chain_id_from_network(network: str) -> int:
    if not network.startswith("eip155:"):
        raise SignerError(f"not an eip155 network: {network!r}")
    try:
        return int(network.split(":", 1)[1])
    except ValueError as exc:
        raise SignerError(f"bad eip155 chain id in {network!r}") from exc


def address_from_key(private_key: str) -> str:
    """Derive the checksummed address. The key never leaves this call."""
    return str(to_checksum_address(Account.from_key(private_key).address))


@dataclass(frozen=True)
class Authorization:
    from_addr: str
    to: str
    value: str
    valid_after: str
    valid_before: str
    nonce_hex: str  # 0x + 64 hex

    def as_message(self) -> dict[str, Any]:
        return {
            "from": to_checksum_address(self.from_addr),
            "to": to_checksum_address(self.to),
            "value": int(self.value),
            "validAfter": int(self.valid_after),
            "validBefore": int(self.valid_before),
            "nonce": bytes.fromhex(self.nonce_hex[2:]),
        }

    def wire(self) -> dict[str, str]:
        """The authorization block as it appears in the PAYMENT-SIGNATURE payload."""
        return {
            "from": to_checksum_address(self.from_addr),
            "to": to_checksum_address(self.to),
            "value": str(self.value),
            "validAfter": str(self.valid_after),
            "validBefore": str(self.valid_before),
            "nonce": self.nonce_hex,
        }


def build_authorization(
    *,
    from_addr: str,
    to: str,
    value_base_units: int,
    max_timeout_seconds: int | None,
    now: int | None = None,
    nonce: bytes | None = None,
) -> Authorization:
    now = int(time.time()) if now is None else now
    window = min(max_timeout_seconds or MAX_WINDOW_SECONDS, MAX_WINDOW_SECONDS)
    nonce = nonce if nonce is not None else os.urandom(32)
    if len(nonce) != 32:
        raise SignerError("nonce must be 32 bytes")
    return Authorization(
        from_addr=to_checksum_address(from_addr),
        to=to_checksum_address(to),
        value=str(int(value_base_units)),
        valid_after="0",
        valid_before=str(now + window),
        nonce_hex="0x" + nonce.hex(),
    )


def typed_data(
    *,
    domain_name: str,
    domain_version: str,
    chain_id: int,
    verifying_contract: str,
    authorization: Authorization,
) -> dict[str, Any]:
    return {
        "types": _TYPES,
        "primaryType": PRIMARY_TYPE,
        "domain": {
            "name": domain_name,
            "version": domain_version,
            "chainId": chain_id,
            "verifyingContract": to_checksum_address(verifying_contract),
        },
        "message": authorization.as_message(),
    }


@dataclass(frozen=True)
class SignedAuthorization:
    authorization: Authorization
    signature: str  # 0x + 130 hex (65 bytes)
    typed_data_digest: str  # sha256 of the canonical typed-data JSON (non-secret)
    signer_address: str


def sign(private_key: str, td: dict[str, Any]) -> str:
    """Return the 0x-prefixed 65-byte signature. The key is used only here."""
    signable = encode_typed_data(full_message=td)
    signed = Account.sign_message(signable, private_key=private_key)
    sig = str(signed.signature.hex())
    return sig if sig.startswith("0x") else "0x" + sig


def recover(td: dict[str, Any], signature: str) -> str:
    """Local signature recovery → checksummed address (offline verification)."""
    signable = encode_typed_data(full_message=td)
    return str(to_checksum_address(Account.recover_message(signable, signature=signature)))
