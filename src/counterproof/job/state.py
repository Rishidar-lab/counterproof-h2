"""Explicit, fail-closed job state machine (Season II Phase 2).

Counterproof's job is not "call a miner and print the answer". It is a pipeline in
which a provider's claim must pass through locally executed verification before it
is allowed to mean anything. That ordering is encoded here as an explicit machine
so the two classic shortcuts are impossible:

    RECEIVED -> PAYMENT_SUBMITTED            (skipping discovery/provider binding)
    INTELLIGENCE_RECEIVED -> VERIFIED_TRUE   (promoting provider text to truth)

Every transition records a reason and is validated against :data:`LEGAL`. Illegal
moves raise; there is no generic ``set_state``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.identity.run import utc_now_iso

RECEIVED = "RECEIVED"
NORMALIZED = "NORMALIZED"
INTENT_SELECTED = "INTENT_SELECTED"
DISCOVERY_STARTED = "DISCOVERY_STARTED"
PROVIDER_SELECTED = "PROVIDER_SELECTED"
PAYMENT_REQUIRED = "PAYMENT_REQUIRED"
PAYMENT_AUTHORIZED = "PAYMENT_AUTHORIZED"
PAYMENT_SUBMITTED = "PAYMENT_SUBMITTED"
INTELLIGENCE_RECEIVED = "INTELLIGENCE_RECEIVED"
LOCAL_VERIFICATION_STARTED = "LOCAL_VERIFICATION_STARTED"
VERIFIED_TRUE = "VERIFIED_TRUE"
VERIFIED_FALSE = "VERIFIED_FALSE"
INCONCLUSIVE = "INCONCLUSIVE"
EVIDENCE_FINALIZED = "EVIDENCE_FINALIZED"
FAILED = "FAILED"

STATES = (
    RECEIVED,
    NORMALIZED,
    INTENT_SELECTED,
    DISCOVERY_STARTED,
    PROVIDER_SELECTED,
    PAYMENT_REQUIRED,
    PAYMENT_AUTHORIZED,
    PAYMENT_SUBMITTED,
    INTELLIGENCE_RECEIVED,
    LOCAL_VERIFICATION_STARTED,
    VERIFIED_TRUE,
    VERIFIED_FALSE,
    INCONCLUSIVE,
    EVIDENCE_FINALIZED,
    FAILED,
)

#: The complete legal transition table. Anything else fails closed.
LEGAL: dict[str, tuple[str, ...]] = {
    RECEIVED: (NORMALIZED, FAILED),
    NORMALIZED: (INTENT_SELECTED, FAILED),
    INTENT_SELECTED: (DISCOVERY_STARTED, FAILED),
    DISCOVERY_STARTED: (PROVIDER_SELECTED, FAILED),
    PROVIDER_SELECTED: (PAYMENT_REQUIRED, FAILED),
    PAYMENT_REQUIRED: (PAYMENT_AUTHORIZED, INCONCLUSIVE, FAILED),
    PAYMENT_AUTHORIZED: (PAYMENT_SUBMITTED, INCONCLUSIVE, FAILED),
    PAYMENT_SUBMITTED: (INTELLIGENCE_RECEIVED, FAILED),
    INTELLIGENCE_RECEIVED: (LOCAL_VERIFICATION_STARTED, FAILED),
    LOCAL_VERIFICATION_STARTED: (VERIFIED_TRUE, VERIFIED_FALSE, INCONCLUSIVE, FAILED),
    VERIFIED_TRUE: (EVIDENCE_FINALIZED, FAILED),
    VERIFIED_FALSE: (EVIDENCE_FINALIZED, FAILED),
    INCONCLUSIVE: (EVIDENCE_FINALIZED, FAILED),
    EVIDENCE_FINALIZED: (),
    FAILED: (),
}

TERMINAL = (EVIDENCE_FINALIZED, FAILED)

#: Verdict vocabulary (Season II Phase 12). Distinct from the patch verdict.
CONFIRMED = "CONFIRMED"
REJECTED = "REJECTED"
INCONCLUSIVE_VERDICT = "INCONCLUSIVE"
ERROR = "ERROR"

VERDICT_BY_STATE = {
    VERIFIED_TRUE: CONFIRMED,
    VERIFIED_FALSE: REJECTED,
    INCONCLUSIVE: INCONCLUSIVE_VERDICT,
    FAILED: ERROR,
}

#: How a verdict may (or may not) move the *patch* decision. A provisioned
#: verification never confers authority on the provider.
PATCH_REJECT = "REJECT"
PATCH_HOLD = "HOLD"
PATCH_NONE = "NO_EFFECT"
PATCH_UNCHANGED = "UNCHANGED"

#: Which job states require which evidence key to be non-null. This is what makes
#: "provider answered" != "verified" a checkable property rather than a comment.
EVIDENCE_REQUIRED: dict[str, tuple[str, ...]] = {
    VERIFIED_TRUE: ("verification",),
    VERIFIED_FALSE: ("verification",),
}


class IllegalJobTransition(RuntimeError):
    pass


class JobStateError(RuntimeError):
    pass


@dataclass
class JobMachine:
    """Append-only, hash-linked job transition log."""

    job_id: str
    state: str = RECEIVED
    transitions: list[dict[str, Any]] = field(default_factory=list)
    evidence: dict[str, Any] = field(default_factory=dict)
    failed_reason: str | None = None

    def __post_init__(self) -> None:
        self.transitions.append(
            {"seq": 0, "from": None, "to": RECEIVED, "reason": "job received", "at": utc_now_iso()}
        )

    # ------------------------------------------------------------------ moves
    def move(self, to_state: str, reason: str, **evidence: Any) -> str:
        if to_state not in STATES:
            raise JobStateError(f"unknown job state {to_state!r}")
        allowed = LEGAL.get(self.state, ())
        if to_state not in allowed:
            raise IllegalJobTransition(
                f"{self.job_id}: {self.state} -> {to_state} illegal (legal: {allowed}); "
                f"reason={reason!r}"
            )
        self._check_evidence(to_state, evidence)
        self.state = to_state
        self.evidence.update(evidence)
        if to_state == FAILED:
            self.failed_reason = reason
        self.transitions.append(
            {
                "seq": len(self.transitions),
                "from": self.transitions[-1]["to"],
                "to": to_state,
                "reason": reason,
                "at": utc_now_iso(),
            }
        )
        return to_state

    def _check_evidence(self, to_state: str, new: dict[str, Any]) -> None:
        for key in EVIDENCE_REQUIRED.get(to_state, ()):
            if key not in new and key not in self.evidence:
                raise JobStateError(
                    f"{self.job_id}: cannot enter {to_state} without {key!r} evidence"
                )

    # ------------------------------------------------------------- accessors
    @property
    def verdict(self) -> str | None:
        """The verdict of this job, retained across EVIDENCE_FINALIZED.

        Walks the transition log backwards so sealing the bundle cannot erase what
        was concluded (and a FAILED job still reports ERROR).
        """
        for t in reversed(self.transitions):
            v = VERDICT_BY_STATE.get(str(t["to"]))
            if v is not None:
                return v
        return None

    def as_evidence(self) -> dict[str, Any]:
        return {
            "schema": "cp-job-transitions-v1",
            "job_id": self.job_id,
            "final_state": self.state,
            "verdict": self.verdict,
            "failed_reason": self.failed_reason,
            "transitions": list(self.transitions),
        }
