"""Frozen Telegraph protocol profiles (Season II spec §6).

A profile is the *pinned* protocol contract Counterproof signs against: network,
token, EIP-712 domain, recipient, origins, RPC, caps and route mappings. It is
loaded from an explicit YAML file — never inferred from the environment and never
silently updated from a challenge.

The distinction that matters:

* **Discovery / the 402 challenge are observations.** They may drift.
* **The profile is the pin.** A challenge that disagrees with the profile is a
  STOP (``ProfileMismatch``), not an automatic adoption of the new value.

That is why the live surface drift of 2026-10-31 (Base Sepolia -> Ethereum
Sepolia, new token and payee) is representable: it produced a *new profile file*
with its own hash, recorded in every evidence bundle, instead of a silent
behaviour change.

A profile contains **no secrets**. ``signer_env`` / ``signer_file`` are only
*references* to where a key lives; ``rpc_url`` is stored, and redacted
separately for export if it ever embeds credentials.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from counterproof.evidence.hashing import hash_json

SCHEMA = "cp-telegraph-profile-v1"

_ADDR = re.compile(r"^0x[0-9a-fA-F]{40}$")
_HEX32 = re.compile(r"^0x[0-9a-fA-F]{64}$")
_NETWORK = re.compile(r"^eip155:[0-9]{1,10}$")
_INTENT = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")

DEFAULT_PROFILE_DIR = Path("config/telegraph")


class ProfileError(ValueError):
    """The profile file is missing, malformed, or internally inconsistent."""


class ProfileMismatch(ValueError):
    """A live observation disagrees with the pinned profile. STOP; do not adopt."""


def _req(cond: bool, msg: str) -> None:
    if not cond:
        raise ProfileError(msg)


@dataclass(frozen=True)
class RouteMapping:
    """How Counterproof builds a provider's *native* request.

    ``mapper`` is a versioned builder name resolved in ``mapper_names``. The
    profile never contains a provider-supplied base URL: only the dispatcher route
    or the engine route are used.
    """

    provider_id: str
    mapper: str
    endpoint: str
    intent_argument: str | None = None
    notes: str = ""


@dataclass(frozen=True)
class TelegraphProfile:
    name: str
    label: str
    chain_id: int
    network: str
    node_url: str
    allowed_origins: tuple[str, ...]
    token_address: str
    token_decimals: int
    token_symbol: str
    domain_name: str
    domain_version: str
    pay_to: str
    observed_at: str
    explorer_tx_prefix: str | None
    rpc_url: str | None
    finality: str
    # intent + provider selection
    intent_preference: tuple[str, ...]
    provider_priority: tuple[str, ...]
    route_mappings: tuple[RouteMapping, ...] = ()
    # money and bounds
    per_call_cap_usdc: Decimal = Decimal("0.01")
    wallet_epoch_cap_usdc: Decimal = Decimal("0.10")
    challenge_ttl_seconds: int = 60
    max_signing_lifetime_seconds: int = 120
    min_remaining_seconds: int = 10
    request_timeout_seconds: float = 30.0
    #: The PAID request waits for facilitator + miner; it needs a longer bound than
    #: an unpaid challenge, and a slow read must not be mistaken for "nothing was paid".
    paid_request_timeout_seconds: float = 90.0
    connect_timeout_seconds: float = 5.0
    catalogue_max_age_seconds: int = 300
    max_response_bytes: int = 1_048_576
    # signer + ledger references (no secrets)
    signer_env: str = "COUNTERPROOF_PAYER_KEY"
    signer_file: str | None = None
    ledger_path: str = "evidence/ledger/payments.sqlite3"
    purchase_mode_default: str = "dry-run"
    notes: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    # ---------------------------------------------------------------- derived
    def node_origin(self) -> str:
        return self.node_url.rstrip("/")

    def engine_ask_url(self, provider_id: int | str) -> str:
        return f"{self.node_origin()}/engine/v1/ask/{provider_id}"

    def engine_url(self) -> str:
        return f"{self.node_origin()}/engine/v1/ask"

    def dispatch_url(self, provider_id: int | str, endpoint: str) -> str:
        ep = endpoint if endpoint.startswith("/") else "/" + endpoint
        return f"{self.node_origin()}/miner-dispatcher/v1/{provider_id}{ep}"

    def explorer_tx_url(self, tx_hash: str) -> str | None:
        if not self.explorer_tx_prefix:
            return None
        return f"{self.explorer_tx_prefix.rstrip('/')}/{tx_hash}"

    def per_call_cap_atomic(self) -> int:
        return int((self.per_call_cap_usdc * (10**self.token_decimals)).to_integral_value())

    def wallet_epoch_cap_atomic(self) -> int:
        return int((self.wallet_epoch_cap_usdc * (10**self.token_decimals)).to_integral_value())

    def mapper_for(self, provider_id: int | str) -> RouteMapping | None:
        for m in self.route_mappings:
            if str(m.provider_id) == str(provider_id):
                return m
        return None

    def provenance_commit(self) -> str:
        """HEAD commit of the Counterproof checkout running this profile."""
        import subprocess

        try:
            out = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                timeout=5,
                cwd=Path(__file__).parent,
            )
            return out.stdout.decode().strip() if out.returncode == 0 else "unknown"
        except Exception:  # pragma: no cover - environment dependent
            return "unknown"

    # ------------------------------------------------------------------ hash
    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "name": self.name,
            "label": self.label,
            "chain_id": self.chain_id,
            "network": self.network,
            "node_url": self.node_url,
            "allowed_origins": list(self.allowed_origins),
            "token_address": self.token_address.lower(),
            "token_decimals": self.token_decimals,
            "token_symbol": self.token_symbol,
            "domain_name": self.domain_name,
            "domain_version": self.domain_version,
            "pay_to": self.pay_to.lower(),
            "observed_at": self.observed_at,
            "explorer_tx_prefix": self.explorer_tx_prefix,
            "rpc_url": self.rpc_url,
            "finality": self.finality,
            "intent_preference": list(self.intent_preference),
            "provider_priority": [str(p) for p in self.provider_priority],
            "route_mappings": [
                {
                    "provider_id": str(m.provider_id),
                    "mapper": m.mapper,
                    "endpoint": m.endpoint,
                    "intent_argument": m.intent_argument,
                }
                for m in self.route_mappings
            ],
            "per_call_cap_usdc": str(self.per_call_cap_usdc),
            "wallet_epoch_cap_usdc": str(self.wallet_epoch_cap_usdc),
            "challenge_ttl_seconds": self.challenge_ttl_seconds,
            "max_signing_lifetime_seconds": self.max_signing_lifetime_seconds,
            "min_remaining_seconds": self.min_remaining_seconds,
            "request_timeout_seconds": self.request_timeout_seconds,
            "paid_request_timeout_seconds": self.paid_request_timeout_seconds,
            "catalogue_max_age_seconds": self.catalogue_max_age_seconds,
        }

    def profile_hash(self) -> str:
        return hash_json(self.as_dict())

    def redacted(self) -> dict[str, Any]:
        """Export-safe: drops a credentialed RPC URL's userinfo, keeps a hash."""
        d = self.as_dict()
        rpc = d.get("rpc_url")
        if isinstance(rpc, str) and "@" in rpc:
            scheme, rest = rpc.split("://", 1)
            _cred, host = rest.split("@", 1)
            d["rpc_url"] = f"{scheme}://{host}"
            d["rpc_url_has_credentials"] = True
        else:
            d["rpc_url_has_credentials"] = False
        d["signer_env"] = self.signer_env
        d["signer_file_set"] = bool(self.signer_file)
        return d


# --------------------------------------------------------------------- load


def _s(doc: dict[str, Any], key: str, default: Any = None) -> Any:
    v = doc.get(key, default)
    return v


def load_profile(path: str | Path) -> TelegraphProfile:
    p = Path(path)
    if not p.is_file():
        raise ProfileError(f"profile not found: {p}")
    try:
        doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:  # pragma: no cover - malformed yaml path
        raise ProfileError(f"profile {p} is not valid YAML: {exc}") from exc
    _req(isinstance(doc, dict), f"profile {p} must be a YAML mapping")

    def required(key: str) -> Any:
        _req(key in doc, f"profile {p}: missing required key {key!r}")
        return doc[key]

    chain_id = required("chain_id")
    _req(isinstance(chain_id, int) and not isinstance(chain_id, bool), "chain_id must be int")
    network = str(required("network"))
    _req(bool(_NETWORK.match(network)), f"network {network!r} is not CAIP-2 eip155:<id>")
    _req(int(network.split(":")[1]) == chain_id, "network CAIP-2 id disagrees with chain_id")

    token = str(required("token_address"))
    pay_to = str(required("pay_to"))
    _req(bool(_ADDR.match(token)), f"token_address {token!r} is not 20-byte hex")
    _req(bool(_ADDR.match(pay_to)), f"pay_to {pay_to!r} is not 20-byte hex")
    _req(token.lower() != pay_to.lower(), "token and payee must differ")

    decimals = int(required("token_decimals"))
    _req(0 < decimals <= 18, "token_decimals out of range")

    node_url = str(required("node_url")).rstrip("/")
    _req(node_url.startswith("https://"), "node_url must be https")
    origins = tuple(str(o).rstrip("/") for o in _s(doc, "allowed_origins", [node_url]))
    _req(node_url in origins, "node_url must be listed in allowed_origins")

    intents = tuple(str(i) for i in _s(doc, "intent_preference", []))
    _req(bool(intents), "intent_preference must not be empty")
    for i in intents:
        _req(bool(_INTENT.match(i)), f"intent {i!r} is not an uppercase intent label")

    mappings = tuple(
        RouteMapping(
            provider_id=str(m["provider_id"]),
            mapper=str(m["mapper"]),
            endpoint=str(m["endpoint"]),
            intent_argument=(str(m["intent_argument"]) if m.get("intent_argument") else None),
            notes=str(m.get("notes", "")),
        )
        for m in _s(doc, "route_mappings", [])
    )

    expiry = _s(doc, "rpc_url")
    if expiry is not None:
        _req(str(expiry).startswith("https://"), "rpc_url must be https")

    return TelegraphProfile(
        name=str(required("name")),
        label=str(_s(doc, "label", "")),
        chain_id=chain_id,
        network=network,
        node_url=node_url,
        allowed_origins=origins,
        token_address=token,
        token_decimals=decimals,
        token_symbol=str(_s(doc, "token_symbol", "")),
        domain_name=str(required("domain_name")),
        domain_version=str(required("domain_version")),
        pay_to=pay_to,
        observed_at=str(_s(doc, "observed_at", "")),
        explorer_tx_prefix=(
            str(doc["explorer_tx_prefix"]) if doc.get("explorer_tx_prefix") else None
        ),
        rpc_url=(str(expiry) if expiry else None),
        finality=str(_s(doc, "finality", "rpc_finalized_tag")),
        intent_preference=intents,
        provider_priority=tuple(str(x) for x in _s(doc, "provider_priority", [])),
        route_mappings=mappings,
        per_call_cap_usdc=Decimal(str(_s(doc, "per_call_cap_usdc", "0.01"))),
        wallet_epoch_cap_usdc=Decimal(str(_s(doc, "wallet_epoch_cap_usdc", "0.10"))),
        challenge_ttl_seconds=int(_s(doc, "challenge_ttl_seconds", 60)),
        max_signing_lifetime_seconds=int(_s(doc, "max_signing_lifetime_seconds", 120)),
        min_remaining_seconds=int(_s(doc, "min_remaining_seconds", 10)),
        request_timeout_seconds=float(_s(doc, "request_timeout_seconds", 30.0)),
        paid_request_timeout_seconds=float(_s(doc, "paid_request_timeout_seconds", 90.0)),
        connect_timeout_seconds=float(_s(doc, "connect_timeout_seconds", 5.0)),
        catalogue_max_age_seconds=int(_s(doc, "catalogue_max_age_seconds", 300)),
        max_response_bytes=int(_s(doc, "max_response_bytes", 1_048_576)),
        signer_env=str(_s(doc, "signer_env", "COUNTERPROOF_PAYER_KEY")),
        signer_file=(str(doc["signer_file"]) if doc.get("signer_file") else None),
        ledger_path=str(_s(doc, "ledger_path", "evidence/ledger/payments.sqlite3")),
        purchase_mode_default=str(_s(doc, "purchase_mode_default", "dry-run")),
        notes=str(_s(doc, "notes", "")),
        extra=dict(_s(doc, "extra", {})),
    )


def load_default_profiles(root: str | Path = DEFAULT_PROFILE_DIR) -> dict[str, TelegraphProfile]:
    """Load every `*.yaml` profile in *root*, keyed by profile name."""
    d = Path(root)
    out: dict[str, TelegraphProfile] = {}
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.yaml")):
        prof = load_profile(f)
        out[prof.name] = prof
    return out


def profile_file_hash(path: str | Path) -> str:
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()
