"""Coordination state machine — extends the job machine with provisioning.

The order encodes the experiment's central claim: **resources are provisioned
before a counterparty is chosen, and settlement is proven before intelligence is
trusted**. Illegal moves fail closed, and entering a state can require evidence
(e.g. ``SETTLEMENT_CONFIRMED`` needs an observation record).

Every transition is journaled by :meth:`CoordinationMachine.move`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.journal import ORCHESTRATOR, CoordinationJournal

JOB_CREATED = "JOB_CREATED"
RESOURCE_REQUIREMENTS_CALCULATED = "RESOURCE_REQUIREMENTS_CALCULATED"
WALLET_DISCOVERED = "WALLET_DISCOVERED"
BALANCE_CHECKED = "BALANCE_CHECKED"
FUNDING_SUFFICIENT = "FUNDING_SUFFICIENT"
FUNDING_REQUIRED = "FUNDING_REQUIRED"
FUNDING_ROUTE_DISCOVERED = "FUNDING_ROUTE_DISCOVERED"
FUNDING_REQUESTED = "FUNDING_REQUESTED"
FUNDING_OBSERVED = "FUNDING_OBSERVED"
FUNDING_CONFIRMED = "FUNDING_CONFIRMED"
PROVIDER_DISCOVERY = "PROVIDER_DISCOVERY"
QUOTE_OBTAINED = "QUOTE_OBTAINED"
AUTHORIZATION_CREATED = "AUTHORIZATION_CREATED"
PAYMENT_SUBMITTED = "PAYMENT_SUBMITTED"
PAYMENT_OBSERVED = "PAYMENT_OBSERVED"
SETTLEMENT_CONFIRMED = "SETTLEMENT_CONFIRMED"
INTELLIGENCE_RECEIVED = "INTELLIGENCE_RECEIVED"
LOCAL_VERIFICATION = "LOCAL_VERIFICATION"
RECONCILIATION = "RECONCILIATION"
EVIDENCE_FINALIZED = "EVIDENCE_FINALIZED"
AUTONOMY_BOUNDARY = "AUTONOMY_BOUNDARY"
FAILED = "FAILED"

STATES = (
    JOB_CREATED,
    RESOURCE_REQUIREMENTS_CALCULATED,
    WALLET_DISCOVERED,
    BALANCE_CHECKED,
    FUNDING_SUFFICIENT,
    FUNDING_REQUIRED,
    FUNDING_ROUTE_DISCOVERED,
    FUNDING_REQUESTED,
    FUNDING_OBSERVED,
    FUNDING_CONFIRMED,
    PROVIDER_DISCOVERY,
    QUOTE_OBTAINED,
    AUTHORIZATION_CREATED,
    PAYMENT_SUBMITTED,
    PAYMENT_OBSERVED,
    SETTLEMENT_CONFIRMED,
    INTELLIGENCE_RECEIVED,
    LOCAL_VERIFICATION,
    RECONCILIATION,
    EVIDENCE_FINALIZED,
    AUTONOMY_BOUNDARY,
    FAILED,
)

LEGAL: dict[str, tuple[str, ...]] = {
    JOB_CREATED: (RESOURCE_REQUIREMENTS_CALCULATED, AUTONOMY_BOUNDARY, FAILED),
    RESOURCE_REQUIREMENTS_CALCULATED: (WALLET_DISCOVERED, FAILED),
    WALLET_DISCOVERED: (BALANCE_CHECKED, AUTONOMY_BOUNDARY, FAILED),
    BALANCE_CHECKED: (FUNDING_SUFFICIENT, FUNDING_REQUIRED, AUTONOMY_BOUNDARY, FAILED),
    FUNDING_SUFFICIENT: (PROVIDER_DISCOVERY, FAILED),
    FUNDING_REQUIRED: (FUNDING_ROUTE_DISCOVERED, AUTONOMY_BOUNDARY, FAILED),
    FUNDING_ROUTE_DISCOVERED: (FUNDING_REQUESTED, AUTONOMY_BOUNDARY, FAILED),
    FUNDING_REQUESTED: (FUNDING_OBSERVED, FAILED),
    FUNDING_OBSERVED: (FUNDING_CONFIRMED, FUNDING_REQUIRED, FAILED),
    FUNDING_CONFIRMED: (PROVIDER_DISCOVERY, FAILED),
    PROVIDER_DISCOVERY: (QUOTE_OBTAINED, FAILED),
    QUOTE_OBTAINED: (AUTHORIZATION_CREATED, RECONCILIATION, AUTONOMY_BOUNDARY, FAILED),
    AUTHORIZATION_CREATED: (PAYMENT_SUBMITTED, RECONCILIATION, FAILED),
    PAYMENT_SUBMITTED: (PAYMENT_OBSERVED, FAILED),
    # A payment that cannot be observed yet is still progress, not failure: the
    # machine may only re-observe (it may NOT send again from here).
    # Delivery can arrive before settlement is provable; verification of the
    # intelligence must not be blocked on confirmation (nor the reverse).
    PAYMENT_OBSERVED: (
        SETTLEMENT_CONFIRMED,
        PAYMENT_OBSERVED,
        INTELLIGENCE_RECEIVED,
        RECONCILIATION,
        FAILED,
    ),
    SETTLEMENT_CONFIRMED: (INTELLIGENCE_RECEIVED, RECONCILIATION, FAILED),
    # A delivered answer may not be executable at all (semantic gap) — that must
    # still reach reconciliation, not dead-end.
    INTELLIGENCE_RECEIVED: (SETTLEMENT_CONFIRMED, LOCAL_VERIFICATION, RECONCILIATION, FAILED),
    LOCAL_VERIFICATION: (RECONCILIATION, FAILED),
    RECONCILIATION: (EVIDENCE_FINALIZED, FAILED),
    EVIDENCE_FINALIZED: (),
    AUTONOMY_BOUNDARY: (EVIDENCE_FINALIZED,),
    FAILED: (EVIDENCE_FINALIZED,),
}

TERMINAL = (EVIDENCE_FINALIZED,)

#: States whose entry requires the named evidence key to be present.
EVIDENCE_REQUIRED: dict[str, tuple[str, ...]] = {
    RESOURCE_REQUIREMENTS_CALCULATED: ("requirements",),
    WALLET_DISCOVERED: ("wallet",),
    BALANCE_CHECKED: ("balances",),
    FUNDING_REQUIRED: ("funding_gap",),
    FUNDING_ROUTE_DISCOVERED: ("funding_route",),
    FUNDING_REQUESTED: ("funding_request",),
    FUNDING_OBSERVED: ("funding_observation",),
    QUOTE_OBTAINED: ("quote",),
    AUTHORIZATION_CREATED: ("authorization",),
    PAYMENT_SUBMITTED: ("submission",),
    PAYMENT_OBSERVED: ("payment_observation",),
    SETTLEMENT_CONFIRMED: ("settlement",),
    INTELLIGENCE_RECEIVED: ("provider_response",),
    RECONCILIATION: ("reconciliation",),
}


class IllegalCoordinationTransition(RuntimeError):
    pass


class CoordinationStateError(RuntimeError):
    pass


@dataclass
class CoordinationMachine:
    coordination_id: str
    journal: CoordinationJournal
    state: str = JOB_CREATED
    evidence: dict[str, Any] = field(default_factory=dict)
    human_required: bool = False

    def __post_init__(self) -> None:
        self.journal.append(
            actor=ORCHESTRATOR,
            event="COORDINATION_CREATED",
            state_before=None,
            state_after=JOB_CREATED,
            detail=f"coordination {self.coordination_id} created",
        )

    # ------------------------------------------------------------------- moves
    def move(
        self,
        to_state: str,
        detail: str,
        *,
        actor: str = ORCHESTRATOR,
        human_intervention: str = T.NONE,
        failure_class: str | None = None,
        **evidence: Any,
    ) -> str:
        if to_state not in STATES:
            raise CoordinationStateError(f"unknown coordination state {to_state!r}")
        if to_state != self.state and to_state not in LEGAL.get(self.state, ()):
            raise IllegalCoordinationTransition(
                f"{self.coordination_id}: {self.state} -> {to_state} illegal "
                f"(legal: {LEGAL.get(self.state, ())}); detail={detail!r}"
            )
        self._require_evidence(to_state, evidence)

        before = self.state
        self.state = to_state
        self.evidence.update(evidence)
        if human_intervention != T.NONE:
            self.human_required = True

        self.journal.append(
            actor=actor,
            event=f"STATE_{to_state}",
            state_before=before,
            state_after=to_state,
            human_intervention=human_intervention,
            failure_class=failure_class,
            detail=detail,
            input_hash=_hash_of(evidence),
        )
        return to_state

    def _require_evidence(self, to_state: str, new: dict[str, Any]) -> None:
        for key in EVIDENCE_REQUIRED.get(to_state, ()):
            if new.get(key) is None and self.evidence.get(key) is None:
                raise CoordinationStateError(
                    f"{self.coordination_id}: cannot enter {to_state} without {key!r} evidence"
                )

    # -------------------------------------------------------------- accessors
    def record(
        self,
        *,
        actor: str,
        event: str,
        human_intervention: str = T.NONE,
        failure_class: str | None = None,
        detail: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Journal something that is not a state change (attempt, decision, retry)."""
        if human_intervention != T.NONE:
            self.human_required = True
        self.journal.append(
            actor=actor,
            event=event,
            state_before=self.state,
            state_after=self.state,
            human_intervention=human_intervention,
            failure_class=failure_class,
            detail=detail,
            data=data,
        )

    def as_evidence(self) -> dict[str, Any]:
        return {
            "final_state": self.state,
            "human_required": self.human_required,
            "transitions": [
                {
                    "sequence": e.sequence,
                    "from": e.state_before,
                    "to": e.state_after,
                    "event": e.event,
                }
                for e in self.journal.events()
                if e.state_after != e.state_before
            ],
        }


def _hash_of(evidence: dict[str, Any]) -> str | None:
    from counterproof.evidence.hashing import hash_json

    safe = {
        k: (v if isinstance(v, str | int | float | bool | type(None)) else str(v))
        for k, v in evidence.items()
    }
    return hash_json(safe) if safe else None
