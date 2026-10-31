"""Buyer wallet: explicit, narrow authority + read-only observation.

The agent must not expose a generic signing oracle. Everything it can do is
enumerated here and validated before a signature exists:

* **chain constrained** (one chain id),
* **asset constrained** (the pinned test token, or native test ETH),
* **amount constrained** (per-call and per-session ceilings),
* **purpose constrained** (purchase approved Telegraph intelligence; optionally one
  bounded mint/gas provisioning action),
* **testnet constrained** (refuses a profile whose chain is not the intended one).

Key material is referenced, never printed: a file path or an env var name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.procurement.telegraph.config import TelegraphProfile
from counterproof.procurement.telegraph.settlement import JsonRpc, RpcError

OWNER = "Counterproof H2 Agent"
PURPOSE = "Telegraph testnet purchase only"


class AuthorityViolation(RuntimeError):
    pass


@dataclass(frozen=True)
class WalletAuthority:
    owner: str
    purpose: str
    chain_id: int
    allowed_assets: tuple[str, ...]
    per_call_max_atomic: int
    session_max_atomic: int
    allowed_actions: tuple[str, ...]
    forbidden: tuple[str, ...]
    testnet_only: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "owner": self.owner,
            "purpose": self.purpose,
            "chain_id": self.chain_id,
            "allowed_assets": [a.lower() for a in self.allowed_assets],
            "per_call_max_atomic": str(self.per_call_max_atomic),
            "session_max_atomic": str(self.session_max_atomic),
            "allowed_actions": list(self.allowed_actions),
            "forbidden": list(self.forbidden),
            "testnet_only": self.testnet_only,
        }

    def check_action(self, action: str, *, chain_id: int, asset: str, amount_atomic: int) -> None:
        if self.testnet_only and chain_id != self.chain_id:
            raise AuthorityViolation(
                f"action {action!r} on chain {chain_id} but wallet is bound to {self.chain_id}"
            )
        if action not in self.allowed_actions:
            raise AuthorityViolation(f"action {action!r} not in {self.allowed_actions}")
        if asset.lower() not in {a.lower() for a in self.allowed_assets}:
            raise AuthorityViolation(f"asset {asset} not in {self.allowed_assets}")
        if amount_atomic > self.per_call_max_atomic:
            raise AuthorityViolation(
                f"amount {amount_atomic} exceeds per-call authority {self.per_call_max_atomic}"
            )


def authority_for(profile: TelegraphProfile) -> WalletAuthority:
    """Derive the authority declaration from the pinned profile (single source)."""
    return WalletAuthority(
        owner=OWNER,
        purpose=PURPOSE,
        chain_id=profile.chain_id,
        allowed_assets=(profile.token_address, "native"),
        per_call_max_atomic=profile.per_call_cap_atomic(),
        session_max_atomic=profile.wallet_epoch_cap_atomic(),
        allowed_actions=("PURCHASE_TELEGRAPH_INTELLIGENCE", "PROVISION_TEST_ASSET", "GAS_MARGIN"),
        forbidden=(
            "arbitrary transfer",
            "mainnet",
            "unrestricted signing",
            "contract deployment",
        ),
    )


# ------------------------------------------------------------------- signer


@dataclass(frozen=True)
class SignerRef:
    source: str  # "file" | "env"
    value: str  # path or variable NAME (never the key itself)

    def describe(self) -> str:
        return f"{self.source}:{self.value}"

    def has_key(self) -> bool:
        if self.source == "file":
            return Path(self.value).expanduser().is_file()
        import os

        return bool(os.environ.get(self.value))

    def private_key(self) -> str:
        if self.source == "file":
            p = Path(self.value).expanduser()
            if not p.is_file():
                raise AuthorityViolation(f"signer file missing: {p}")
            return p.read_text(encoding="utf-8").strip().splitlines()[0]
        import os

        key = os.environ.get(self.value)
        if not key:
            raise AuthorityViolation(f"no key in environment variable {self.value!r}")
        return key

    def address(self) -> str:
        from counterproof.procurement.telegraph.payer.eip3009 import address_from_key

        return address_from_key(self.private_key())


def signer_ref(*, file: str | None, env: str | None) -> SignerRef | None:
    if file:
        return SignerRef("file", file)
    if env:
        return SignerRef("env", env)
    return None


# ---------------------------------------------------------------- observation


@dataclass
class WalletObservation:
    address: str
    chain_id: int
    eth_wei: int | None
    token_atomic: int | None
    nonce: int | None
    observed_at_block: int | None
    voucher: dict[str, Any] = field(default_factory=dict)

    def as_evidence(self) -> dict[str, Any]:
        return {
            "address": self.address,
            "chain_id": self.chain_id,
            "eth_wei": self.eth_wei,
            "token_atomic": self.token_atomic,
            "nonce": self.nonce,
            "observed_at_block": self.observed_at_block,
            "read_only": True,
            "holds_key": False,
        }


def observe_wallet(
    *, profile: TelegraphProfile, address: str, rpc_url: str, token: str, timeout: float = 5.0
) -> WalletObservation:
    """Read-only balance/nonce observation. Never signs anything."""
    rpc = JsonRpc(rpc_url, timeout=timeout)
    try:
        chain = rpc.chain_id()
    except RpcError as exc:
        raise AuthorityViolation(f"cannot read chain id: {exc}") from exc
    if chain != profile.chain_id:
        raise AuthorityViolation(f"RPC chain {chain} != profile chain {profile.chain_id}")

    block = rpc.call("eth_blockNumber")
    block_number = int(str(block), 16) if isinstance(block, str) else None
    eth = rpc.call("eth_getBalance", [address, "latest"])
    nonce = rpc.call("eth_getTransactionCount", [address, "latest"])
    data = "0x70a08231" + "000000000000000000000000" + address.lower().removeprefix("0x")
    tok = rpc.call("eth_call", [{"to": token, "data": data}, "latest"])
    return WalletObservation(
        address=address,
        chain_id=chain,
        eth_wei=int(str(eth), 16) if eth else 0,
        token_atomic=int(str(tok), 16) if tok and tok != "0x" else 0,
        nonce=int(str(nonce), 16) if nonce else 0,
        observed_at_block=block_number,
        voucher={"rpc": "pinned locale profile rpc_url", "method": "eth_getBalance/eth_call"},
    )
