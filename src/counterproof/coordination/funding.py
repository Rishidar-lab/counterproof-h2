"""Funding Agent — bounded testnet resource provisioning.

Authority is deliberately narrower than "send money":

* one chain, one destination (the buyer wallet), one asset, one bounded amount;
* only two actions exist: ``mint`` the pinned test token to the buyer, or send a
  bounded native-ETH gas margin;
* the amount is **calculated** from the pinned per-call ceiling plus an explicit,
  recorded margin — never "faucet and hope";
* every route is attempted in a fixed order and every attempt is journaled,
  including the ones that fail.

Route ladder (stop at the first that works, record all that were tried):

    0 PREEXISTING_TESTNET_BALANCE   nothing to do
    1 SPONSOR_MINT                  sponsor mints the exact asset to the buyer
    1b SPONSOR_GAS_MARGIN           sponsor sends a bounded ETH margin (if needed)
    2 FAUCET_PROBE                  programmatic official/known faucets
    3 GAS_SPONSORSHIP_EVALUATION    does the protocol already sponsor gas?
    4 AUTONOMY_BOUNDARY             a human is legitimately required

The buyer needs **no** gas for the x402 ``exact`` scheme: the facilitator submits
the token transfer. That is why route 1b is optional and route 3 usually answers
"already sponsored by the protocol".
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.wallet import SignerRef
from counterproof.evidence.hashing import hash_bytes
from counterproof.identity.run import utc_now_iso
from counterproof.procurement.telegraph.config import TelegraphProfile
from counterproof.procurement.telegraph.settlement import JsonRpc, RpcError

MINT_SELECTOR = "0x40c10f19"  # mint(address,uint256)
SCHEMA = "cp-resource-requirements-v1"

ROUTE_PREEXISTING = "PREEXISTING_TESTNET_BALANCE"
ROUTE_SPONSOR_MINT = "SPONSOR_MINT"
ROUTE_SPONSOR_GAS = "SPONSOR_GAS_MARGIN"
ROUTE_FAUCET = "FAUCET_PROBE"
ROUTE_GAS_SPONSORSHIP = "GAS_SPONSORSHIP_EVALUATION"
ROUTE_BOUNDARY = "AUTONOMY_BOUNDARY"

STATUS_SUFFICIENT = "SUFFICIENT"
STATUS_REQUESTED = "FUNDING_REQUESTED"
STATUS_OBSERVED = "FUNDING_OBSERVED"
STATUS_CONFIRMED = "FUNDING_CONFIRMED"
STATUS_FAILED = "FAILED"
STATUS_SKIPPED = "SKIPPED"

#: token margin over the ceiling, justified: dynamic pricing can quote the miner's
#: floor times a demand multiplier, so a 0.01 ceiling may still be met exactly.
TOKEN_MARGIN_NUMERATOR = 1
TOKEN_MARGIN_DENOMINATOR = 5  # +20 %
GAS_MULTIPLIER = 1.5  # sponsor-side estimate safety
MIN_GAS_MARGIN_WEI = 20_000_000_000  # 20 gwei: ~1000 simple txs at 20 wei/gas

MAX_TX_POLLS = 25
TX_POLL_INTERVAL = 3.0


@dataclass(frozen=True)
class ResourceRequirements:
    """What the coordination needs, and *why* (both recorded)."""

    required_token_atomic: int
    buyer_gas_required_wei: int
    sponsor_gas_estimate_wei: int
    gas_units_assumed: int
    gas_price_wei: int
    margin_token_atomic: int
    rationale: dict[str, str]

    def as_evidence(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "required_token_atomic": str(self.required_token_atomic),
            "buyer_gas_required_wei": str(self.buyer_gas_required_wei),
            "sponsor_gas_estimate_wei": str(self.sponsor_gas_estimate_wei),
            "margin_token_atomic": str(self.margin_token_atomic),
            "gas_units_assumed": self.gas_units_assumed,
            "gas_price_wei": self.gas_price_wei,
            "rationale": self.rationale,
            "calculated_not_guessed": True,
        }


def calculate_requirements(
    profile: TelegraphProfile, *, gas_units_assumed: int = 70_000, gas_price_wei: int | None = None
) -> ResourceRequirements:
    ceiling = profile.per_call_cap_atomic()
    margin = ceiling * TOKEN_MARGIN_NUMERATOR // TOKEN_MARGIN_DENOMINATOR
    price = gas_price_wei
    if price is None:
        try:
            rpc = JsonRpc(profile.rpc_url or "", timeout=5.0)
            price = int(str(rpc.call("eth_gasPrice")), 16)
        except Exception:  # pragma: no cover - rpc dependent
            price = 1_000_000_000
    return ResourceRequirements(
        required_token_atomic=ceiling + margin,
        buyer_gas_required_wei=0,
        sponsor_gas_estimate_wei=int(gas_units_assumed * price * GAS_MULTIPLIER),
        gas_units_assumed=gas_units_assumed,
        gas_price_wei=price,
        margin_token_atomic=margin,
        rationale={
            "token": (
                "pinned per-call ceiling + 20% margin (dynamic pricing can quote above the "
                "miner floor; the ceiling is the maximum this run may ever pay)"
            ),
            "buyer_gas": (
                "0: the x402 'exact' scheme is settled by the facilitator, so the buyer only "
                "signs an EIP-3009 authorization and never submits a transaction"
            ),
            "sponsor_gas": (
                "one token-mint transaction at the observed gas price, times a 1.5 safety "
                "multiplier"
            ),
        },
    )


# --------------------------------------------------------------------- sponsor


@dataclass
class SponsorBinding:
    """The sponsor's *narrow* authority. Nothing else may be signed."""

    ref: SignerRef
    chain_id: int
    max_token_atomic: int
    max_eth_wei: int
    note: str = ""
    allow_mint: bool = True
    allow_gas_margin: bool = True

    def as_evidence(self) -> dict[str, Any]:
        return {
            "address": self.ref.address(),
            "source": self.ref.describe(),
            "chain_id": self.chain_id,
            "max_token_atomic": str(self.max_token_atomic),
            "max_eth_wei": str(self.max_eth_wei),
            "allow_mint": self.allow_mint,
            "allow_gas_margin": self.allow_gas_margin,
            "note": self.note,
        }


class FundingError(RuntimeError):
    pass


@dataclass
class TxResult:
    tx_hash: str
    status: str  # OBSERVED | UNKNOWN | REVERTED
    block_number: int | None = None
    block_hash: str | None = None
    gas_used: int | None = None
    confirmations: int | None = None
    receipt_status: int | None = None
    raw_receipt_sha256: str | None = None

    def as_evidence(self) -> dict[str, Any]:
        return {
            "tx_hash": self.tx_hash,
            "status": self.status,
            "block_number": self.block_number,
            "block_hash": self.block_hash,
            "gas_used": self.gas_used,
            "confirmations": self.confirmations,
            "receipt_status": self.receipt_status,
            "receipt_sha256": self.raw_receipt_sha256,
        }


def _word(addr: str) -> str:
    """A single ABI word (64 hex chars, NO 0x prefix) for an address."""
    return "0" * 24 + addr.lower().removeprefix("0x")


def sponsor_call_mint(to: str, amount: int) -> str:
    """ABI-encode mint(address,uint256) — deterministic, no ABI dependency."""
    return MINT_SELECTOR + _word(to) + f"{amount:064x}"


@dataclass
class FundingAgent:
    profile: TelegraphProfile
    sponsor: SponsorBinding | None
    rpc: JsonRpc
    buyer_address: str = ""
    faucets_enabled: bool = True
    poll_interval: float = TX_POLL_INTERVAL
    max_polls: int = MAX_TX_POLLS

    # ---------------------------------------------------------------- helpers
    def _send_raw(self, tx: dict[str, Any], key: str, *, max_value_wei: int) -> TxResult:
        """Sign one bounded transaction and send it. Returns an observation."""
        from eth_account import Account

        if int(tx.get("value", 0)) > max_value_wei:
            raise FundingError(
                f"tx value {tx.get('value')} exceeds sponsor authority {max_value_wei}"
            )
        signed = Account.sign_transaction(tx, key)
        raw = signed.raw_transaction.hex()
        if not raw.startswith("0x"):
            raw = "0x" + raw
        tx_hash = self.rpc.call("eth_sendRawTransaction", [raw])
        return self._observe(str(tx_hash))

    def _observe(self, tx_hash: str) -> TxResult:
        for _ in range(self.max_polls):
            try:
                rcpt = self.rpc.call("eth_getTransactionReceipt", [tx_hash])
            except RpcError:
                rcpt = None
            if isinstance(rcpt, dict) and rcpt.get("blockNumber"):
                head = int(str(self.rpc.call("eth_blockNumber")), 16)
                block = int(str(rcpt["blockNumber"]), 16)
                status = int(str(rcpt.get("status", "0x0")), 16)
                return TxResult(
                    tx_hash=tx_hash,
                    status="OBSERVED" if status == 1 else "REVERTED",
                    block_number=block,
                    block_hash=str(rcpt.get("blockHash")),
                    gas_used=int(str(rcpt.get("gasUsed", "0x0")), 16),
                    confirmations=head - block,
                    receipt_status=status,
                    raw_receipt_sha256=hash_bytes(json.dumps(rcpt, sort_keys=True).encode()),
                )
            time.sleep(self.poll_interval)
        return TxResult(tx_hash=tx_hash, status="UNKNOWN")

    def _build_tx(
        self, *, to: str, data: str, value: int, from_addr: str, gas_floor: int = 30_000
    ) -> dict[str, Any]:
        """Estimate gas with a safety multiplier and a floor.

        Lesson learned on Sepolia: a value transfer to a zero-balance, code-less
        account is estimated at ~207k gas while a funded account is 21k. Clamping
        to 21k (or 30k) produces an out-of-gas *revert*, so the estimate is used
        as-is (times a multiplier) and only *affordability* is checked.
        """
        nonce = int(str(self.rpc.call("eth_getTransactionCount", [from_addr, "pending"])), 16)
        try:
            est = self.rpc.call(
                "eth_estimateGas", [{"from": from_addr, "to": to, "data": data, "value": value}]
            )
            gas = int(int(str(est), 16) * GAS_MULTIPLIER)
        except RpcError:
            gas = gas_floor * 3
        gas = max(gas, gas_floor)
        latest = self.rpc.call("eth_getBlockByNumber", ["latest", False])
        base = int(str(latest.get("baseFeePerGas", "0x0")), 16) if isinstance(latest, dict) else 0
        tip = int(str(self.rpc.call("eth_gasPrice")), 16)
        max_fee = base * 3 + tip
        balance = int(str(self.rpc.call("eth_getBalance", [from_addr, "latest"])), 16)
        needed = gas * max_fee + value
        if needed > balance:
            raise FundingError(
                f"sponsor cannot afford the tx: needs {needed} wei (gas {gas} x maxFee {max_fee} "
                f"+ value {value}) but holds {balance} wei"
            )
        return {
            "to": to,
            "data": data,
            "value": value,
            "gas": gas,
            "nonce": nonce,
            "chainId": self.profile.chain_id,
            "maxFeePerGas": max_fee,
            "maxPriorityFeePerGas": min(tip, 2_000_000_000),
            "type": 2,
        }

    # ----------------------------------------------------------------- routes
    def route_preexisting(
        self, observation: Any, requirements: ResourceRequirements
    ) -> dict[str, Any]:
        ok = (observation.token_atomic or 0) >= requirements.required_token_atomic
        return {
            "route": ROUTE_PREEXISTING,
            "available": ok,
            "reason": (
                "existing balance covers the requirement"
                if ok
                else f"balance {observation.token_atomic} < required {requirements.required_token_atomic}"
            ),
        }

    def route_sponsor_mint(self, requirements: ResourceRequirements) -> dict[str, Any]:
        if self.sponsor is None:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": "no sponsor configured",
            }
        if not self.sponsor.allow_mint:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": "mint disabled by policy",
            }
        if requirements.required_token_atomic > self.sponsor.max_token_atomic:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": "required amount exceeds sponsor authority",
            }
        if self.sponsor.chain_id != self.profile.chain_id:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": "sponsor chain mismatch",
            }
        addr = self.sponsor.ref.address()
        sponsor_eth = int(str(self.rpc.call("eth_getBalance", [addr, "latest"])), 16)
        need = requirements.sponsor_gas_estimate_wei
        if sponsor_eth < need:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": f"sponsor gas {sponsor_eth} < estimated {need}",
            }
        # Rehearse the exact call before signing anything: a revert here means the
        # sponsor would pay gas for a failed mint.
        try:
            self.rpc.call(
                "eth_call",
                [
                    {
                        "from": addr,
                        "to": self.profile.token_address,
                        "data": sponsor_call_mint(
                            self.buyer_address, requirements.required_token_atomic
                        ),
                    },
                    "latest",
                ],
            )
        except RpcError as exc:
            return {
                "route": ROUTE_SPONSOR_MINT,
                "available": False,
                "reason": f"mint rehearsal reverted: {exc}",
            }
        return {
            "route": ROUTE_SPONSOR_MINT,
            "available": True,
            "reason": "sponsor holds gas and the mint call rehearses clean",
            "sponsor_eth_wei": sponsor_eth,
            "sponsor_gas_estimate_wei": need,
        }

    _buyer_address: str = ""

    def route_gas_margin(
        self, observation: Any, requirements: ResourceRequirements
    ) -> dict[str, Any]:
        if self.sponsor is None or not self.sponsor.allow_gas_margin:
            return {
                "route": ROUTE_SPONSOR_GAS,
                "available": False,
                "reason": "no sponsor gas route",
            }
        target = max(requirements.buyer_gas_required_wei, MIN_GAS_MARGIN_WEI)
        have = observation.eth_wei or 0
        if have >= target:
            return {
                "route": ROUTE_SPONSOR_GAS,
                "available": False,
                "reason": "buyer already has gas margin",
            }
        if target > self.sponsor.max_eth_wei:
            return {
                "route": ROUTE_SPONSOR_GAS,
                "available": False,
                "reason": "margin exceeds authority",
            }
        return {"route": ROUTE_SPONSOR_GAS, "available": True, "reason": "buyer below gas margin"}

    def route_gas_sponsorship(self) -> dict[str, Any]:
        return {
            "route": ROUTE_GAS_SPONSORSHIP,
            "available": True,
            "reason": (
                "the x402 'exact' scheme already sponsors buyer gas: the facilitator submits "
                "transferWithAuthorization, so the buyer's EIP-3009 signature needs no ETH"
            ),
            "changes_boundary": False,
        }

    # -------------------------------------------------------------- execution
    def execute_mint(self, to: str, amount_atomic: int) -> dict[str, Any]:
        assert self.sponsor is not None
        addr = self.sponsor.ref.address()
        before_buyer = self._token_balance(to)
        before_sponsor_eth = int(str(self.rpc.call("eth_getBalance", [addr, "latest"])), 16)
        data = sponsor_call_mint(to, amount_atomic)
        tx = self._build_tx(
            to=self.profile.token_address, data=data, value=0, from_addr=addr, gas_floor=90_000
        )
        res = self._send_raw(tx, self.sponsor.ref.private_key(), max_value_wei=0)
        after_buyer = self._token_balance(to) if res.status == "OBSERVED" else None
        return {
            "route": ROUTE_SPONSOR_MINT,
            "action": "mint(address,uint256)",
            "chain_id": self.profile.chain_id,
            "token": self.profile.token_address,
            "destination": to,
            "amount_atomic": str(amount_atomic),
            "sponsor": addr,
            "buyer_token_before": str(before_buyer),
            "buyer_token_after": None if after_buyer is None else str(after_buyer),
            "sponsor_eth_before_wei": str(before_sponsor_eth),
            "tx": res.as_evidence(),
            "started_at": utc_now_iso(),
            "signed_by": "sponsor (bounded: single mint call, fixed destination, fixed chain)",
        }

    def execute_gas_margin(self, to: str, amount_wei: int) -> dict[str, Any]:
        assert self.sponsor is not None
        addr = self.sponsor.ref.address()
        before = int(str(self.rpc.call("eth_getBalance", [to, "latest"])), 16)
        tx = self._build_tx(to=to, data="0x", value=amount_wei, from_addr=addr, gas_floor=21_000)
        res = self._send_raw(
            tx, self.sponsor.ref.private_key(), max_value_wei=self.sponsor.max_eth_wei
        )
        after = (
            int(str(self.rpc.call("eth_getBalance", [to, "latest"])), 16)
            if res.status == "OBSERVED"
            else None
        )
        return {
            "route": ROUTE_SPONSOR_GAS,
            "action": "native transfer",
            "chain_id": self.profile.chain_id,
            "destination": to,
            "amount_wei": str(amount_wei),
            "buyer_eth_before": str(before),
            "buyer_eth_after": None if after is None else str(after),
            "tx": res.as_evidence(),
            "signed_by": "sponsor (bounded: fixed destination, capped value)",
        }

    def _token_balance(self, address: str) -> int:
        data = "0x70a08231" + _word(address)
        v = self.rpc.call("eth_call", [{"to": self.profile.token_address, "data": data}, "latest"])
        return int(str(v), 16) if v and v != "0x" else 0


# ---------------------------------------------------------------------- faucet


@dataclass(frozen=True)
class FaucetProbe:
    name: str
    url: str
    method: str
    body_template: str | None
    note: str


FAUCET_CANDIDATES: tuple[FaucetProbe, ...] = (
    FaucetProbe(
        "faucet.triangleplatform.com",
        "https://faucet.triangleplatform.com/ethereum/sepolia",
        "POST",
        '{"address":"{address}"}',
        "documented address-only POST; no login",
    ),
    FaucetProbe(
        "sepolia-faucet.pk910.de",
        "https://sepolia-faucet.pk910.de/api/startSession",
        "POST",
        '{"cliver":"2.6.0","address":"{address}"}',
        "PoW faucet; session start needs a browser-fingerprint captcha token",
    ),
    FaucetProbe(
        "api.faucet.quicknode.com",
        "https://api.faucet.quicknode.com/v1/faucet/sepolia",
        "POST",
        '{"address":"{address}"}',
        "multi-chain faucet API surface; shape undocumented, site uses reCAPTCHA",
    ),
)


def _classify_faucet(status: int, body: str) -> str:
    low = body.lower()
    if status == 200 and ("success" in low or "txhash" in low or "tx_hash" in low):
        return "ACCEPTED"
    if "captcha" in low:
        return T.CAPTCHA_REQUIRED
    if status in (401, 403) and "invalid request" in low:
        return T.NO_MACHINE_INTERFACE
    if status == 429:
        return T.RATE_LIMIT
    if status in (502, 503, 504):
        return "UNAVAILABLE"
    if status == 200:
        return "UNKNOWN_RESPONSE"
    return T.OTHER_BOUNDARY


ADDRESS_PLACEHOLDER = "{address}"


def render_body_template(template: str, address: str) -> str:
    """Substitute the faucet address placeholder.

    ``str.format`` is the obvious choice and was the original one, but the
    templates are literal JSON whose own braces (``{"address": ...}``) are then
    read as format fields, so ``.format(address=...)`` raised
    ``KeyError: '"address"'`` for **every** candidate and the faucet route could
    never have worked. A plain replace is brace-safe and is what the documented
    bodies actually mean. Pure function, so it is directly testable.
    """
    return template.replace(ADDRESS_PLACEHOLDER, address)


def probe_faucets(
    address: str, *, timeout: float = 15.0, enabled: bool = True
) -> list[dict[str, Any]]:
    """One bounded attempt per candidate. Records raw status + body head."""
    if not enabled:
        return []
    out: list[dict[str, Any]] = []
    for cand in FAUCET_CANDIDATES:
        entry: dict[str, Any] = {
            "name": cand.name,
            "url": cand.url,
            "method": cand.method,
            "note": cand.note,
            "attempted_at": utc_now_iso(),
        }
        try:
            data = None
            headers = {"User-Agent": "counterproof-funding-agent/1.0", "Accept": "application/json"}
            if cand.body_template:
                data = render_body_template(cand.body_template, address).encode()
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(cand.url, data=data, method=cand.method, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(4096).decode("utf-8", errors="replace")
                entry["http_status"] = resp.status
                entry["body_head"] = raw[:300]
                entry["body_sha256"] = hash_bytes(raw.encode())
                entry["classification"] = _classify_faucet(resp.status, raw)
        except urllib.error.HTTPError as exc:
            raw = exc.read(4096).decode("utf-8", errors="replace") if hasattr(exc, "read") else ""
            entry["http_status"] = exc.code
            entry["body_head"] = raw[:300]
            entry["classification"] = _classify_faucet(exc.code, raw)
        except Exception as exc:  # transport level
            entry["http_status"] = None
            entry["body_head"] = None
            entry["classification"] = T.NETWORK
            entry["error"] = f"{type(exc).__name__}: {exc}"
        out.append(entry)
    return out


def write_boundary(
    path: str | Path,
    *,
    stage: str,
    reason: str,
    limitation: str,
    tried: list[dict[str, Any]],
    capability_required: str,
) -> dict[str, Any]:
    """Record an autonomy boundary: what was needed, tried, and would remove it."""
    doc = {
        "schema": "cp-autonomy-boundary-v1",
        "recorded_at": utc_now_iso(),
        "stage": stage,
        "reason": reason,
        "limitation": limitation,
        "attempts": tried,
        "capability_required": capability_required,
        "is_a_result": True,
        "note": (
            "an external system legitimately requires human interaction; this is recorded as a "
            "research result, not worked around"
        ),
    }
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")
    return doc
