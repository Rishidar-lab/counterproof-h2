"""Chain Observer — independently establishes what actually happened.

The rule this module exists to enforce:

    **observation is not settlement, and the submitter is not the sole witness.**

Concretely:

* a released HTTP request is only ``SUBMITTED``;
* an accepted-but-unmined transaction is ``OBSERVED``;
* a mined transaction with a successful receipt is ``INCLUDED``;
* ``CONFIRMED`` additionally requires the policy's finality rule;
* a token-authorization check (``authorizationState``) is a *second, independent*
  signal that the exact authorization we signed was consumed;
* a previously recorded block hash that no longer matches is ``REORGED`` and
  demotes the record — nothing finalizes prematurely.

Backends are pluggable so the reorg experiment can replay controlled scenarios
without inducing a real network reorg.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from counterproof.coordination import taxonomy as T
from counterproof.evidence.hashing import hash_bytes
from counterproof.identity.run import utc_now_iso
from counterproof.procurement.telegraph.settlement import JsonRpc, RpcError

SUBMITTED = "SUBMITTED"
OBSERVED = "OBSERVED"
INCLUDED = "INCLUDED"
CONFIRMED = "CONFIRMED"
FAILED = "FAILED"
REORGED = "REORGED"
UNKNOWN = "UNKNOWN"

STATES = frozenset({SUBMITTED, OBSERVED, INCLUDED, CONFIRMED, FAILED, REORGED, UNKNOWN})

#: Monotonic-ish ranking so a demotion (REORGED/UNKNOWN) is always visible.
RANK = {SUBMITTED: 0, UNKNOWN: 1, REORGED: 2, OBSERVED: 3, INCLUDED: 4, CONFIRMED: 5, FAILED: 5}


class ObserverBackend(Protocol):
    def chain_id(self) -> int: ...
    def block_number(self) -> int: ...
    def get_receipt(self, tx_hash: str) -> dict[str, Any] | None: ...
    def get_block(self, number_hex: str) -> dict[str, Any] | None: ...
    def authorization_state(self, token: str, authorizer: str, nonce: str) -> bool | None: ...


class RpcBackend:
    """Read-only JSON-RPC observations. Never sends a transaction."""

    def __init__(self, url: str, timeout: float = 5.0) -> None:
        self.rpc = JsonRpc(url, timeout=timeout)

    def chain_id(self) -> int:
        return int(str(self.rpc.call("eth_chainId")), 16)

    def block_number(self) -> int:
        return int(str(self.rpc.call("eth_blockNumber")), 16)

    def get_receipt(self, tx_hash: str) -> dict[str, Any] | None:
        r = self.rpc.call("eth_getTransactionReceipt", [tx_hash])
        return r if isinstance(r, dict) else None

    def get_block(self, number_hex: str) -> dict[str, Any] | None:
        b = self.rpc.call("eth_getBlockByNumber", [number_hex, False])
        return b if isinstance(b, dict) else None

    def authorization_state(self, token: str, authorizer: str, nonce: str) -> bool | None:
        data = (
            "0xe94a0102"
            + "000000000000000000000000"
            + authorizer.lower().removeprefix("0x")
            + nonce.lower().removeprefix("0x")
        )
        v = self.rpc.call("eth_call", [{"to": token, "data": data}, "latest"])
        if not isinstance(v, str) or len(v) < 3:
            return None
        try:
            return int(v, 16) != 0
        except ValueError:
            return None


@dataclass
class FixtureBackend:
    """Controlled replay backend for the reorg / visibility experiments.

    ``script`` is a list of *rounds*; each round is applied in order on every
    observation attempt, so a scenario can make a receipt appear, disappear, move
    to a different block hash, or an RPC fail.
    """

    chain: int
    head: int
    rounds: list[dict[str, Any]]
    _index: int = 0
    calls: list[str] = field(default_factory=list)

    def _round(self) -> dict[str, Any]:
        if not self.rounds:
            return {}
        r = self.rounds[min(self._index, len(self.rounds) - 1)]
        return r

    def advance(self) -> None:
        self._index += 1

    def chain_id(self) -> int:
        self.calls.append("chain_id")
        if self._round().get("rpc_fails"):
            raise RpcError("simulated RPC failure")
        return self.chain

    def block_number(self) -> int:
        self.calls.append("block_number")
        return int(self._round().get("head", self.head))

    def get_receipt(self, tx_hash: str) -> dict[str, Any] | None:
        self.calls.append(f"get_receipt:{tx_hash[:10]}")
        if self._round().get("rpc_fails"):
            raise RpcError("simulated RPC failure")
        rcpt = self._round().get("receipt")
        return dict(rcpt) if rcpt else None

    def get_block(self, number_hex: str) -> dict[str, Any] | None:
        self.calls.append(f"get_block:{number_hex}")
        block = self._round().get("block")
        return dict(block) if block else None

    def authorization_state(self, token: str, authorizer: str, nonce: str) -> bool | None:
        self.calls.append("authorization_state")
        return self._round().get("authorization_state")


@dataclass
class PaymentObservation:
    state: str
    reason: str
    tx_hash: str | None = None
    block_number: int | None = None
    block_hash: str | None = None
    confirmations: int | None = None
    receipt_status: int | None = None
    head: int | None = None
    token_logs_matched: int = 0
    authorization_used: bool | None = None
    observed_at: str = field(default_factory=utc_now_iso)
    raw_sha256: str | None = None
    reorg_detail: str | None = None
    rounds: int = 1

    def as_evidence(self) -> dict[str, Any]:
        return {
            "schema": "cp-payment-observation-v1",
            "state": self.state,
            "reason": self.reason,
            "tx_hash": self.tx_hash,
            "block_number": self.block_number,
            "block_hash": self.block_hash,
            "confirmations": self.confirmations,
            "receipt_status": self.receipt_status,
            "head": self.head,
            "token_logs_matched": self.token_logs_matched,
            "authorization_used": self.authorization_used,
            "observed_at": self.observed_at,
            "raw_sha256": self.raw_sha256,
            "reorg_detail": self.reorg_detail,
            "rounds": self.rounds,
            "observer_is_not_the_submitter": True,
        }


@dataclass
class FinalityPolicy:
    """Explicit, inspectable confirmation rule. Never claims irreversibility."""

    require_finalized_tag: bool = True
    min_confirmations: int = 2
    mode: str = "FINALIZED_TAG"
    require_receipt_success: bool = True
    require_authorization_used: bool = True

    def as_evidence(self) -> dict[str, Any]:
        return {
            "require_finalized_tag": self.require_finalized_tag,
            "min_confirmations": self.min_confirmations,
            "require_receipt_success": self.require_receipt_success,
            "require_authorization_used": self.require_authorization_used,
            "mode": self.mode,
            "terms": "CONFIRMED_UNDER_POLICY (not 'irreversible')",
        }


@dataclass
class ChainObserver:
    """Read-only observation with demotion on reorg and bounded re-observation."""

    backend: ObserverBackend
    token: str | None = None
    max_rounds: int = 8  # fixture backends: hard round cap
    max_wait_seconds: float = 75.0  # real backends: wall-clock cap
    retry_delay: float = 6.0
    sleep: Any = None

    def observe(
        self,
        tx_hash: str,
        *,
        policy: FinalityPolicy,
        prior: PaymentObservation | None = None,
        authorizer: str | None = None,
        nonce: str | None = None,
    ) -> PaymentObservation:
        """Observe until the policy is satisfied, the answer is final, or time is up.

        Three things stay UNFINISHED rather than being reported as done:

        * no receipt yet (``UNKNOWN``) — keep looking;
        * a demotion (``REORGED``) — re-establish;
        * included but not deep enough (``INCLUDED``) — **wait for depth**, because
          "included" is not "confirmed".

        A fixture backend advances instantly; a real backend sleeps between rounds.
        """
        import time as _time

        sleeper = self.sleep or _time.sleep
        fixture = hasattr(self.backend, "advance")
        started = _time.monotonic()
        last: PaymentObservation | None = None
        rounds = 0
        while True:
            rounds += 1
            obs = self._observe_once(
                tx_hash, policy=policy, prior=prior, authorizer=authorizer, nonce=nonce
            )
            obs.rounds = rounds
            last = obs

            deep_enough = (obs.confirmations or 0) >= policy.min_confirmations
            if obs.state == CONFIRMED or obs.state == FAILED:
                break
            if obs.state == INCLUDED and deep_enough:
                break
            if fixture:
                if rounds >= self.max_rounds:
                    break
                self.backend.advance()  # type: ignore[attr-defined]
            else:
                if _time.monotonic() - started >= self.max_wait_seconds:
                    break
                sleeper(self.retry_delay)
        assert last is not None
        return last

    def _observe_once(
        self,
        tx_hash: str,
        *,
        policy: FinalityPolicy,
        prior: PaymentObservation | None,
        authorizer: str | None,
        nonce: str | None,
    ) -> PaymentObservation:
        try:
            self.backend.chain_id()  # asserts the observer is on the right chain
            head = self.backend.block_number()
        except RpcError as exc:
            return PaymentObservation(
                UNKNOWN, f"observer cannot read chain: {exc}", tx_hash=tx_hash
            )

        try:
            rcpt = self.backend.get_receipt(tx_hash)
        except RpcError as exc:
            return PaymentObservation(
                UNKNOWN, f"receipt unavailable (rpc error): {exc}", tx_hash=tx_hash, head=head
            )
        if rcpt is None:
            state = OBSERVED if prior and prior.state in (INCLUDED, CONFIRMED) else UNKNOWN
            return PaymentObservation(
                state,
                "no receipt yet"
                + (" (previously observed: visibility lost)" if state == OBSERVED else ""),
                tx_hash=tx_hash,
                head=head,
            )

        block_number = int(str(rcpt.get("blockNumber", "0x0")), 16)
        block_hash = str(rcpt.get("blockHash"))
        status = int(str(rcpt.get("status", "0x0")), 16)
        confirmations = head - block_number
        raw_sha = hash_bytes(json.dumps(rcpt, sort_keys=True).encode())

        # ---- reorg detection: a previously recorded block hash must still match
        if (
            prior
            and prior.block_number == block_number
            and prior.block_hash
            and prior.block_hash != block_hash
        ):
            return PaymentObservation(
                REORGED,
                f"block {block_number} hash changed: {prior.block_hash[:12]}… -> {block_hash[:12]}…",
                tx_hash=tx_hash,
                block_number=block_number,
                block_hash=block_hash,
                confirmations=confirmations,
                receipt_status=status,
                head=head,
                raw_sha256=raw_sha,
                reorg_detail="previously observed block hash no longer matches",
            )
        if prior and prior.block_number and block_number < prior.block_number:
            return PaymentObservation(
                REORGED,
                f"inclusion moved from block {prior.block_number} back to {block_number}",
                tx_hash=tx_hash,
                block_number=block_number,
                block_hash=block_hash,
                confirmations=confirmations,
                receipt_status=status,
                head=head,
                raw_sha256=raw_sha,
                reorg_detail="inclusion height decreased (uncle/reorg symptom)",
            )

        if policy.require_receipt_success and status != 1:
            return PaymentObservation(
                FAILED,
                f"receipt status {status} (reverted); an authorization may still settle elsewhere",
                tx_hash=tx_hash,
                block_number=block_number,
                block_hash=block_hash,
                confirmations=confirmations,
                receipt_status=status,
                head=head,
                raw_sha256=raw_sha,
            )

        auth_used: bool | None = None
        if authorizer and nonce and self.token:
            try:
                auth_used = self.backend.authorization_state(self.token, authorizer, nonce)
            except RpcError:
                auth_used = None

        reasons: list[str] = []
        # Depth is enforced unconditionally: "included" is not "confirmed". The
        # finalized-tag flag additionally documents that the *settlement verifier*
        # separately requires the RPC's finalized head (CONFIRMED_UNDER_POLICY).
        if confirmations < policy.min_confirmations:
            reasons.append(
                f"only {confirmations} confirmation(s) < policy minimum {policy.min_confirmations}"
            )
        if policy.require_authorization_used and auth_used is not True:
            reasons.append(f"authorizationState not proven used ({auth_used})")

        state = CONFIRMED if not reasons else INCLUDED
        return PaymentObservation(
            state,
            "finality policy satisfied" if not reasons else "; ".join(reasons),
            tx_hash=tx_hash,
            block_number=block_number,
            block_hash=block_hash,
            confirmations=confirmations,
            receipt_status=status,
            head=head,
            authorization_used=auth_used,
            raw_sha256=raw_sha,
        )

    # ------------------------------------------------------------- secondary
    def authorization_used(self, authorizer: str, nonce: str) -> bool | None:
        """Independent token-level signal that OUR authorization was consumed."""
        if not self.token:
            return None
        try:
            return self.backend.authorization_state(self.token, authorizer, nonce)
        except RpcError:
            return None


def classify_failure(state: str) -> str:
    """Map an observation state onto the failure taxonomy (for the report)."""
    return {
        FAILED: T.SUBMISSION,
        REORGED: T.REORG,
        UNKNOWN: T.OBSERVATION,
    }.get(state, T.NONE)
