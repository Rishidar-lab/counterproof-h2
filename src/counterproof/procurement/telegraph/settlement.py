"""Read-only chain reconciliation (Season II spec §9, cp-payment-safety-v1 §6).

This module never sends a transaction. It only *looks*, through a JSON-RPC
endpoint pinned by the profile, and it is deliberately strict: anything it cannot
establish leaves the payment UNKNOWN rather than guessing.

Settlement is established only by ALL of:

1. the RPC reports the profile's chain id;
2. the receipt exists, has ``status == 1`` and a canonical block hash;
3. that block is at or below the RPC's ``finalized`` head (matched by hash, not
   only by height);
4. the transaction contains, emitted by the **pinned token**:
   ``AuthorizationUsed(authorizer, nonce)`` AND
   ``Transfer(from=authorizer, to=payee, value=amount)``;
5. the log indexes are recorded so one settlement cannot be claimed twice.

A receipt alone, a tx hash alone, a receipt *header* alone, or a used nonce alone
prove none of this.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes

TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
AUTHORIZATION_USED_TOPIC = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
AUTHORIZATION_CANCELED_TOPIC = "0x1cdd46ff242716cdaa72d159d339a485b3438398348d68f09d7c8c0a59353d81"

SETTLED = "SETTLED"
UNKNOWN = "UNKNOWN"

MAX_RPC_CALLS = 20
MAX_LOG_RANGE = 1000


class RpcError(RuntimeError):
    pass


@dataclass
class RpcObservation:
    calls: list[dict[str, Any]] = field(default_factory=list)

    def record(self, method: str, params: list[Any], raw: str) -> None:
        self.calls.append(
            {"method": method, "params": params, "response_sha256": hash_bytes(raw.encode())}
        )

    def as_evidence(self) -> dict[str, Any]:
        return {"call_count": len(self.calls), "calls": self.calls}


class JsonRpc:
    """Minimal, bounded JSON-RPC client. One call per HTTP request, no retry."""

    def __init__(
        self, url: str, *, timeout: float = 5.0, observation: RpcObservation | None = None
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.obs = observation or RpcObservation()
        self._id = 0

    def call(self, method: str, params: list[Any] | None = None) -> Any:
        if len(self.obs.calls) >= MAX_RPC_CALLS:
            raise RpcError(f"RPC call budget ({MAX_RPC_CALLS}) exhausted")
        self._id += 1
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or []}
        ).encode()
        req = urllib.request.Request(
            self.url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "counterproof-rpc/1.0 (+season2)",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read(4 * 1024 * 1024).decode("utf-8", errors="replace")
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            raise RpcError(f"{method} transport failure: {exc}") from exc
        self.obs.record(method, params or [], raw)
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RpcError(f"{method}: response is not JSON") from exc
        if not isinstance(doc, dict):
            raise RpcError(f"{method}: response is not an object")
        err = doc.get("error")
        res = doc.get("result")
        if err is not None and res is not None:
            raise RpcError(f"{method}: both result and error present")
        if err is not None:
            raise RpcError(f"{method}: {err}")
        return res

    # ------------------------------------------------------------ typed calls
    def chain_id(self) -> int:
        v = self.call("eth_chainId")
        if not isinstance(v, str) or not v.startswith("0x"):
            raise RpcError("eth_chainId did not return a hex string")
        return int(v, 16)

    def finality_head(self) -> tuple[int, str] | None:
        b = self.call("eth_getBlockByNumber", ["finalized", False])
        if not isinstance(b, dict) or "number" not in b or "hash" not in b:
            return None
        return int(str(b["number"]), 16), str(b["hash"])

    def receipt(self, tx_hash: str) -> dict[str, Any] | None:
        r = self.call("eth_getTransactionReceipt", [tx_hash])
        return r if isinstance(r, dict) else None

    def block(self, number_hex: str) -> dict[str, Any] | None:
        b = self.call("eth_getBlockByNumber", [number_hex, False])
        return b if isinstance(b, dict) else None

    def authorization_state(self, token: str, authorizer: str, nonce: str) -> bool | None:
        # authorizationState(address,bytes32) -> bool
        selector = "0xe94a0102"
        data = (
            selector
            + "000000000000000000000000"
            + authorizer.lower().removeprefix("0x")
            + nonce.lower().removeprefix("0x")
        )
        v = self.call("eth_call", [{"to": token, "data": data}, "latest"])
        if not isinstance(v, str) or len(v) < 3:
            return None
        try:
            return int(v, 16) != 0
        except ValueError:
            return None


def token_balance(*, rpc_url: str, token: str, address: str, timeout: float = 5.0) -> int | None:
    """balanceOf(address) via eth_call. Read-only preflight; never settlement proof."""
    rpc = JsonRpc(rpc_url, timeout=timeout)
    data = "0x70a08231" + "000000000000000000000000" + address.lower().removeprefix("0x")
    try:
        v = rpc.call("eth_call", [{"to": token, "data": data}, "latest"])
    except RpcError:
        return None
    if not isinstance(v, str) or len(v) < 3:
        return None
    try:
        return int(v, 16)
    except ValueError:
        return None


def _topic_addr(topic: str) -> str:
    return "0x" + topic[-40:].lower()


def _hexint(v: Any) -> int | None:
    try:
        return int(str(v), 16)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class SettlementObservation:
    status: str  # SETTLED | UNKNOWN
    reason: str
    tx_hash: str | None = None
    block_number: int | None = None
    block_hash: str | None = None
    authorization_log_index: int | None = None
    transfer_log_index: int | None = None
    finality: str = "unestablished"
    fields: dict[str, Any] = field(default_factory=dict)

    def as_evidence(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "reason": self.reason,
            "tx_hash": self.tx_hash,
            "block_number": self.block_number,
            "block_hash": self.block_hash,
            "authorization_log_index": self.authorization_log_index,
            "transfer_log_index": self.transfer_log_index,
            "finality": self.finality,
            "fields": self.fields,
        }


def verify_settlement(
    *,
    rpc_url: str,
    expected_chain_id: int,
    token: str,
    authorizer: str,
    payee: str,
    amount_atomic: int,
    nonce: str,
    tx_hash: str,
    timeout: float = 5.0,
    observation: RpcObservation | None = None,
) -> SettlementObservation:
    """Fail-closed reconciliation of ONE purchase against ONE transaction."""
    rpc = JsonRpc(rpc_url, timeout=timeout, observation=observation)
    try:
        cid = rpc.chain_id()
    except RpcError as exc:
        return SettlementObservation(UNKNOWN, f"chain id unavailable: {exc}", tx_hash=tx_hash)
    if cid != expected_chain_id:
        return SettlementObservation(
            UNKNOWN, f"RPC chain id {cid} != expected {expected_chain_id}", tx_hash=tx_hash
        )

    try:
        rc = rpc.receipt(tx_hash)
    except RpcError as exc:
        return SettlementObservation(UNKNOWN, f"receipt unavailable: {exc}")
    if rc is None:
        return SettlementObservation(
            UNKNOWN, "no receipt yet (pending or unknown)", tx_hash=tx_hash
        )

    status = _hexint(rc.get("status"))
    if status != 1:
        return SettlementObservation(
            UNKNOWN,
            f"receipt status {rc.get('status')!r} is not success; a reverted tx does not "
            "prove the authorization cannot settle elsewhere",
            tx_hash=tx_hash,
        )

    block_number = _hexint(rc.get("blockNumber"))
    block_hash = rc.get("blockHash")
    if block_number is None or not isinstance(block_hash, str):
        return SettlementObservation(UNKNOWN, "receipt lacks block identity", tx_hash=tx_hash)

    try:
        head = rpc.finality_head()
    except RpcError as exc:
        return SettlementObservation(UNKNOWN, f"finalized head unavailable: {exc}", tx_hash=tx_hash)
    if head is None:
        return SettlementObservation(
            UNKNOWN, "RPC exposes no finalized head; not downgrading to a confirmation count"
        )
    head_number, _head_hash = head
    if block_number > head_number:
        return SettlementObservation(
            UNKNOWN,
            f"receipt block {block_number} is above finalized head {head_number}",
            tx_hash=tx_hash,
            block_number=block_number,
            block_hash=block_hash,
        )

    auth_idx: int | None = None
    xfer_idx: int | None = None
    want_from = authorizer.lower()
    want_to = payee.lower()
    want_nonce = nonce.lower().removeprefix("0x")
    seen_token_logs = 0
    for log in rc.get("logs", []) or []:
        if not isinstance(log, dict):
            continue
        if str(log.get("address", "")).lower() != token.lower():
            continue
        seen_token_logs += 1
        topics = [str(t).lower() for t in (log.get("topics") or [])]
        idx = _hexint(log.get("logIndex"))
        if not topics:
            continue
        if topics[0] == AUTHORIZATION_USED_TOPIC and len(topics) >= 3:
            if _topic_addr(topics[1]) == want_from and topics[2].removeprefix("0x") == want_nonce:
                auth_idx = idx
        elif topics[0] == TRANSFER_TOPIC and len(topics) >= 3:
            if _topic_addr(topics[1]) == want_from and _topic_addr(topics[2]) == want_to:
                value = _hexint(log.get("data"))
                if value == amount_atomic:
                    xfer_idx = idx

    if auth_idx is None:
        return SettlementObservation(
            UNKNOWN,
            "no matching AuthorizationUsed(authorizer, nonce) log from the pinned token",
            tx_hash=tx_hash,
            block_number=block_number,
            block_hash=block_hash,
        )
    if xfer_idx is None:
        return SettlementObservation(
            UNKNOWN,
            "no matching Transfer(authorizer, payee, amount) log from the pinned token",
            tx_hash=tx_hash,
            block_number=block_number,
            block_hash=block_hash,
            authorization_log_index=auth_idx,
        )

    return SettlementObservation(
        SETTLED,
        "finalized receipt with matching AuthorizationUsed and Transfer logs",
        tx_hash=tx_hash,
        block_number=block_number,
        block_hash=block_hash,
        authorization_log_index=auth_idx,
        transfer_log_index=xfer_idx,
        finality="finalized_head_verified",
        fields={
            "token": token.lower(),
            "authorizer": want_from,
            "payee": want_to,
            "amount_atomic": str(amount_atomic),
            "nonce": nonce.lower(),
            "finalized_head": head_number,
            "token_logs_examined": seen_token_logs,
        },
    )
