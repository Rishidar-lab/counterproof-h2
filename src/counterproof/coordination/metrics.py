"""Autonomy metrics — counted from the journal, not asserted.

Simple, transparent, experiment-specific engineering metrics:

* transitions and how many were autonomous vs human-required;
* recovery attempts / successes / failures;
* payment attempts vs actual payments vs duplicates;
* reconciliation mismatches, wall-clock duration, gas and asset spend.

``transition_autonomy_ratio`` is the headline number and is explicitly *not* a
measure of intelligence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.journal import CoordinationJournal
from counterproof.identity.run import utc_now_iso

SCHEMA = "cp-autonomy-metrics-v1"

_STATE_EVENT_PREFIX = "STATE_"


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


@dataclass
class AutonomyMetrics:
    coordination_id: str = ""
    total_events: int = 0
    total_transitions: int = 0
    autonomous_transitions: int = 0
    human_required_transitions: int = 0
    human_interventions: list[dict[str, Any]] = field(default_factory=list)
    recovery_attempts: int = 0
    recovery_successes: int = 0
    recovery_failures: int = 0
    payment_attempts: int = 0
    actual_payments: int = 0
    duplicate_payments: int = 0
    mismatches: int = 0
    started_at: str | None = None
    finished_at: str | None = None
    duration_seconds: float | None = None
    spend_atomic: int = 0
    funding_spend_atomic: int = 0
    funding_gas_wei: int = 0
    final_state: str | None = None
    failure_classes: dict[str, int] = field(default_factory=dict)
    autonomy_boundaries: list[dict[str, Any]] = field(default_factory=list)

    def as_evidence(self) -> dict[str, Any]:
        ratio = (
            self.autonomous_transitions / self.total_transitions if self.total_transitions else None
        )
        return {
            "schema": SCHEMA,
            "coordination_id": self.coordination_id,
            "generated_at": utc_now_iso(),
            "counts": {
                "events": self.total_events,
                "transitions": self.total_transitions,
                "autonomous_transitions": self.autonomous_transitions,
                "human_required_transitions": self.human_required_transitions,
                "recovery_attempts": self.recovery_attempts,
                "recovery_successes": self.recovery_successes,
                "recovery_failures": self.recovery_failures,
                "payment_attempts": self.payment_attempts,
                "actual_payments": self.actual_payments,
                "duplicate_payments": self.duplicate_payments,
                "reconciliation_mismatches": self.mismatches,
            },
            "timing": {
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "duration_seconds": self.duration_seconds,
            },
            "spend": {
                "purchase_atomic": str(self.spend_atomic),
                "funding_provisioned_atomic": str(self.funding_spend_atomic),
                "funding_gas_wei": str(self.funding_gas_wei),
                "note": "testnet only; no production revenue implied",
            },
            "transition_autonomy_ratio": ratio,
            "ratio_definition": (
                "autonomous_transitions / total_transitions over journaled state changes; "
                "an experiment-specific engineering metric, not a measure of intelligence"
            ),
            "final_state": self.final_state,
            "failure_classes": dict(sorted(self.failure_classes.items())),
            "human_interventions": self.human_interventions,
            "autonomy_boundaries": self.autonomy_boundaries,
        }


def compute_metrics(
    journal_path: str | Path, *, reconciliation: dict[str, Any] | None = None
) -> AutonomyMetrics:
    events = CoordinationJournal.read(journal_path)
    m = AutonomyMetrics()
    for ev in events:
        m.total_events += 1
        if m.started_at is None:
            m.started_at = ev.get("timestamp_utc")
        m.finished_at = ev.get("timestamp_utc")
        if m.coordination_id == "":
            m.coordination_id = str(ev.get("coordination_id", ""))

        event = str(ev.get("event", ""))
        transitioned = ev.get("state_after") != ev.get("state_before")
        if transitioned:
            m.total_transitions += 1
            if ev.get("human_intervention", T.NONE) != T.NONE:
                m.human_required_transitions += 1
            else:
                m.autonomous_transitions += 1
        if ev.get("human_intervention", T.NONE) != T.NONE:
            m.human_interventions.append(
                {
                    "sequence": ev.get("sequence"),
                    "category": ev.get("human_intervention"),
                    "event": event,
                    "detail": ev.get("detail"),
                }
            )
        if event.endswith("_ATTEMPT_OK") or event.endswith("_ATTEMPT_FAILED"):
            m.recovery_attempts += 1
            if event.endswith("_ATTEMPT_FAILED"):
                m.recovery_failures += 1
            elif event.endswith("_ATTEMPT_OK"):
                m.recovery_successes += 1
        if event == "PAYMENT_SUBMITTING":
            m.payment_attempts += 1
        if event == "PAYMENT_SUBMITTED" and ev.get("data", {}).get("delivered"):
            m.actual_payments += 1
        if event == "DUPLICATE_SUBMISSION_AVOIDED":
            m.duplicate_payments += 1
        if event == "AUTONOMY_BOUNDARY_RECORDED":
            m.autonomy_boundaries.append(ev.get("data") or {})
        fclass = ev.get("failure_class")
        if fclass:
            m.failure_classes[fclass] = m.failure_classes.get(fclass, 0) + 1
        if event.startswith(_STATE_EVENT_PREFIX):
            m.final_state = ev.get("state_after") or m.final_state

    start, end = _parse(m.started_at or ""), _parse(m.finished_at or "")
    if start and end:
        m.duration_seconds = round((end - start).total_seconds(), 2)

    if reconciliation:
        m.mismatches = len(reconciliation.get("mismatches") or [])
        ps, fs, vs = (
            reconciliation.get("payment_status"),
            reconciliation.get("funding_spend_atomic"),
            reconciliation.get("spend_atomic"),
        )
        if fs is not None:
            m.funding_spend_atomic = int(fs)
        if vs is not None:
            m.spend_atomic = int(vs)
        elif ps in ("CONFIRMED", "CONFIRMED_UNDER_POLICY"):
            # `spend_atomic` is not a key the reconciliation record ever writes, so
            # reading only it reported a *settled* purchase as `purchase_atomic: "0"`.
            # `observed_amount` is the amount the chain actually moved, recomputed
            # from the receipt; use it whenever the payment is confirmed.
            observed = reconciliation.get("observed_amount")
            if observed is not None:
                m.spend_atomic = int(observed)
    return m
