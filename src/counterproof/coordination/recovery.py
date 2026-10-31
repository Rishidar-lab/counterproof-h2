"""Bounded recovery: retry policies, re-observation, and reorg fixtures.

Two rules dominate:

1. **No infinite retry.** Every retryable stage has a finite attempt count and a
   delay; exhaustion is a recorded outcome, not a hang.
2. **Reconcile before paying again.** After a release, recovery never re-signs —
   it re-observes. ``may_spend`` is therefore ``False`` for every post-release
   stage.

The reorg fixtures here let the experiment exercise demotion/recovery without
inducing a real network reorg.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from counterproof.coordination import taxonomy as T
from counterproof.coordination.journal import ORCHESTRATOR, CoordinationJournal
from counterproof.coordination.observer import FixtureBackend

R = TypeVar("R")

# ---- stages
OBSERVATION = "OBSERVATION"
FUNDING = "FUNDING"
DISCOVERY = "DISCOVERY"
PROVIDER_REQUEST = "PROVIDER_REQUEST"
RECONCILIATION = "RECONCILIATION"


@dataclass(frozen=True)
class RetryPolicy:
    stage: str
    max_attempts: int
    delay_seconds: float
    may_spend: bool
    reconcile_first: bool
    note: str = ""

    def as_evidence(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "max_attempts": self.max_attempts,
            "delay_seconds": self.delay_seconds,
            "may_spend": self.may_spend,
            "reconcile_first": self.reconcile_first,
            "note": self.note,
        }


POLICIES: dict[str, RetryPolicy] = {
    OBSERVATION: RetryPolicy(
        OBSERVATION,
        max_attempts=3,  # each attempt itself waits for depth (<=75s)
        delay_seconds=6.0,
        may_spend=False,
        reconcile_first=True,
        note="re-observe only; the submitter must never re-send",
    ),
    FUNDING: RetryPolicy(
        FUNDING,
        max_attempts=2,
        delay_seconds=3.0,
        may_spend=True,
        reconcile_first=True,
        note="a funding tx has its own hash; re-observation before any resend",
    ),
    DISCOVERY: RetryPolicy(
        DISCOVERY, max_attempts=2, delay_seconds=1.0, may_spend=False, reconcile_first=False
    ),
    PROVIDER_REQUEST: RetryPolicy(
        PROVIDER_REQUEST,
        max_attempts=2,
        delay_seconds=1.0,
        may_spend=False,
        reconcile_first=False,
        note="the unsigned 402 request is free to repeat",
    ),
    RECONCILIATION: RetryPolicy(
        RECONCILIATION, max_attempts=3, delay_seconds=0.5, may_spend=False, reconcile_first=False
    ),
}

#: Failure classes that justify another attempt.
RETRYABLE = frozenset({T.NETWORK, T.OBSERVATION, T.PROVIDER, T.SUBMISSION, T.REORG, T.RESOURCE})


@dataclass
class AttemptResult:
    ok: bool
    value: Any = None
    attempts: int = 0
    failures: list[dict[str, Any]] | None = None
    exhausted: bool = False


def run_with_policy(
    *,
    policy: RetryPolicy,
    fn: Callable[[], R],
    journal: CoordinationJournal,
    classify: Callable[[BaseException], str] | None = None,
    sleep: Callable[[float], None] | None = None,
    actor: str = ORCHESTRATOR,
) -> AttemptResult:
    """Run ``fn`` under a bounded policy, journaling every attempt."""
    failures: list[dict[str, Any]] = []
    sleeper = sleep or time.sleep
    for attempt in range(1, policy.max_attempts + 1):
        try:
            value = fn()
            journal.append(
                actor=actor,
                event=f"{policy.stage}_ATTEMPT_OK",
                detail=f"attempt {attempt}/{policy.max_attempts} succeeded",
                data={"stage": policy.stage, "attempt": attempt, "may_spend": policy.may_spend},
            )
            return AttemptResult(True, value, attempt, failures)
        except Exception as exc:
            klass = classify(exc) if classify else T.NETWORK
            failures.append({"attempt": attempt, "type": type(exc).__name__, "class": klass})
            journal.append(
                actor=actor,
                event=f"{policy.stage}_ATTEMPT_FAILED",
                failure_class=klass,
                detail=f"attempt {attempt}/{policy.max_attempts}: {type(exc).__name__}: {exc}",
                data={"stage": policy.stage, "attempt": attempt},
            )
            if attempt < policy.max_attempts:
                sleeper(policy.delay_seconds)
    journal.append(
        actor=actor,
        event=f"{policy.stage}_EXHAUSTED",
        failure_class=T.RECOVERY,
        detail=f"{policy.max_attempts} attempts exhausted",
        data={"stage": policy.stage},
    )
    return AttemptResult(False, None, policy.max_attempts, failures, exhausted=True)


# --------------------------------------------------------------------- reorg


def reorg_scenarios() -> dict[str, FixtureBackend]:
    """Controlled observation scenarios (no real reorg required)."""
    b1 = {"number": hex(1_000_000), "hash": "0x" + "11" * 32}
    b2 = {"number": hex(1_000_000), "hash": "0x" + "22" * 32}

    def receipt(
        block: dict[str, str], status: str = "0x1", log_index: str = "0x2"
    ) -> dict[str, Any]:
        return {
            "blockNumber": block["number"],
            "blockHash": block["hash"],
            "status": status,
            "gasUsed": "0x5208",
            "logs": [
                {
                    "address": "0x" + "cc" * 20,
                    "topics": [
                        "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
                        "0x" + "0" * 24 + "11" * 20,
                        "0x" + "0" * 24 + "22" * 20,
                    ],
                    "logIndex": log_index,
                    "data": hex(10000),
                }
            ],
        }

    return {
        # receipt never appears, then appears
        "RECEIPT_DELAYED": FixtureBackend(
            chain=11155111,
            head=1_000_001,
            rounds=[
                {"head": 1_000_001, "receipt": None},
                {"head": 1_000_002, "receipt": receipt(b1)},
            ],
        ),
        # included, then the block hash changes under us
        "REORG_BLOCK_HASH_CHANGED": FixtureBackend(
            chain=11155111,
            head=1_000_002,
            rounds=[
                {"head": 1_000_002, "receipt": receipt(b1)},
                {"head": 1_000_002, "receipt": receipt(b2)},
            ],
        ),
        # included, then inclusion height decreases
        "REORG_HEIGHT_DECREASED": FixtureBackend(
            chain=11155111,
            head=1_000_002,
            rounds=[
                {
                    "head": 1_000_002,
                    "receipt": receipt({"number": hex(1_000_001), "hash": "0x" + "33" * 32}),
                },
                {
                    "head": 1_000_002,
                    "receipt": receipt({"number": hex(999_990), "hash": "0x" + "44" * 32}),
                },
            ],
        ),
        # receipt disappears: previously observed, now invisible
        "RECEIPT_DISAPPEARS": FixtureBackend(
            chain=11155111,
            head=1_000_002,
            rounds=[
                {"head": 1_000_002, "receipt": receipt(b1)},
                {"head": 1_000_002, "receipt": None},
            ],
        ),
        # accounting/unavailable rpc
        "RPC_UNAVAILABLE": FixtureBackend(
            chain=11155111, head=1_000_002, rounds=[{"rpc_fails": True}]
        ),
        # reverted transaction
        "RECEIPT_REVERTED": FixtureBackend(
            chain=11155111,
            head=1_000_002,
            rounds=[{"head": 1_000_002, "receipt": receipt(b1, status="0x0")}],
        ),
        # confirmation depth below policy, then satisfied
        "DEPTH_THEN_OK": FixtureBackend(
            chain=11155111,
            head=1_000_001,
            rounds=[
                {"head": 1_000_001, "receipt": receipt(b1)},
                {"head": 1_000_005, "receipt": receipt(b1)},
            ],
        ),
    }
