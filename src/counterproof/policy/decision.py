"""V2 decision engine — the verdict boundary (ARCHITECTURE_SPEC §10, §12; F1 Task 9).

``compute_decision`` is a PURE function of ``DecisionInputs``. The inputs type
is the whole security boundary: it can only be constructed from locally
verified evidence (reproduction records that resolved to bytes and hashed
correctly, the DAG verification status, the context binding check, local
check results, and the operator's procurement plan). It has no field for
provider text, claimed verdicts, confidence, rankings or receipts, so no
external statement can reach the verdict except by first being reproduced.

Frozen precedence (spec §10):

1. discard invalid evidence (wrong context, incomplete, unstable);
2. REJECT for any remaining complete patch-attributable blocking result —
   a stable REPRODUCED_CONTRADICTION under a blocking BASE-pinned oracle, or a
   required local check that fails with ``on_fail=REJECT``;
3. otherwise HOLD for any required uncertainty: context binding failure,
   unverified/invalid evidence DAG, gate modification, behavioural
   contradiction, unresolved reproduction, incomplete procurement, incomplete
   evidence, non-rejecting local check failures;
4. otherwise MERGE with the bounded-checks disclaimer.

The disposition label stored on a record is a presentation cache; the
contribution is recomputed here from classification + oracle binding +
completeness.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_json
from counterproof.identity.revision import binding_blocks
from counterproof.schemas.validation import validate

MERGE = "MERGE"
HOLD = "HOLD"
REJECT = "REJECT"

SCHEMA_ID = "cp-decision-core-v2"

VERIFIED = "VERIFIED"
STRUCTURE_ONLY = "STRUCTURE_ONLY"
INVALID = "INVALID"

REPRODUCED_CONTRADICTION = "REPRODUCED_CONTRADICTION"
SOURCE_REGISTRY_BASE = "REGISTRY_BASE"

_MERGE_TEXT = (
    "MERGE. This is not a statement that the patch is correct. It records only that the patch "
    "survived the bounded local checks, reproductions and policy configured for this run "
    "({summary}). No exhaustive verification was performed, and the absence of a reproduced "
    "counterexample is not evidence of the absence of defects."
)
_HOLD_TEXT = (
    "HOLD. Counterproof did not reach a merge decision ({summary}). A HOLD is not a finding that "
    "the patch is defective; it records that at least one required condition is unresolved."
)
_REJECT_TEXT = (
    "REJECT. Locally reproduced evidence contradicts the patch: either a required deterministic "
    "check failed in a way attributable to the patch, or a blocking counterexample reproduced "
    "across the exact BASE and HEAD states under a trusted BASE-pinned oracle ({summary}). This "
    "states what was reproduced, not that the patch is the only possible cause."
)
_TEXT = {MERGE: _MERGE_TEXT, HOLD: _HOLD_TEXT, REJECT: _REJECT_TEXT}


@dataclass(frozen=True)
class VerifiedReproduction:
    """A reproduction record that resolved to bytes whose hash matched its node."""

    candidate_id: str
    candidate_hash: str
    context_hash: str
    base_sha: str
    head_sha: str
    classification: str
    complete: bool
    stable: bool
    oracle_blocking: bool
    oracle_source: str
    evidence_hash: str
    slot_id: str | None = None
    derived: bool = False

    def to_json(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "candidate_hash": self.candidate_hash,
            "context_hash": self.context_hash,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "classification": self.classification,
            "complete": self.complete,
            "stable": self.stable,
            "oracle_blocking": self.oracle_blocking,
            "oracle_source": self.oracle_source,
            "evidence_hash": self.evidence_hash,
            "slot_id": self.slot_id,
            "derived": self.derived,
        }


@dataclass(frozen=True)
class DispositionInput:
    candidate_id: str
    state: str  # MALFORMED | REPRODUCTION_ERROR | REPRODUCED
    slot_id: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {"candidate_id": self.candidate_id, "state": self.state, "slot_id": self.slot_id}


@dataclass(frozen=True)
class LocalCheckInput:
    tool: str
    required: bool
    status: str  # PASS | FAIL | FAIL_PREEXISTING | ERROR | SKIPPED
    on_fail: str  # REJECT | HOLD

    def to_json(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "required": self.required,
            "status": self.status,
            "on_fail": self.on_fail,
        }


@dataclass(frozen=True)
class DecisionInputs:
    context_hash: str
    base_sha: str
    head_sha: str
    binding_findings: tuple[str, ...]
    dag_status: str
    gate_modified: bool
    required_slots: int
    settled_slots: tuple[str, ...]
    local_checks: tuple[LocalCheckInput, ...]
    reproductions: tuple[VerifiedReproduction, ...]
    dispositions: tuple[DispositionInput, ...]
    evidence_complete: bool

    def to_json(self) -> dict[str, Any]:
        return {
            "schema_id": "cp-decision-inputs-v2",
            "context_hash": self.context_hash,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "binding_findings": sorted(self.binding_findings),
            "dag_status": self.dag_status,
            "gate_modified": self.gate_modified,
            "required_slots": self.required_slots,
            "settled_slots": sorted(self.settled_slots),
            "local_checks": [c.to_json() for c in sorted(self.local_checks, key=lambda c: c.tool)],
            "reproductions": [
                r.to_json()
                for r in sorted(self.reproductions, key=lambda r: (r.candidate_id, r.evidence_hash))
            ],
            "dispositions": [
                d.to_json() for d in sorted(self.dispositions, key=lambda d: d.candidate_id)
            ],
            "evidence_complete": self.evidence_complete,
        }

    @property
    def digest(self) -> str:
        return hash_json(self.to_json())


@dataclass(frozen=True)
class Decision:
    decision: str
    reasons: list[dict[str, str]]
    discarded: list[dict[str, str]]
    inputs_digest: str
    context_hash: str
    statement: str = field(default="")

    def core(self) -> dict[str, Any]:
        rec = {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "decision": self.decision,
            "reasons": self.reasons,
            "discarded": self.discarded,
            "inputs_digest": self.inputs_digest,
            "context_hash": self.context_hash,
            "statement": self.statement,
        }
        validate("decision-core", rec, version="2")
        return rec


def _r(code: str, detail: str) -> dict[str, str]:
    return {"code": code, "detail": detail}


def render_statement(decision: str, reasons: list[dict[str, str]]) -> str:
    summary = "; ".join(f"{r['code']}: {r['detail']}" for r in reasons) or "no conditions recorded"
    return _TEXT[decision].format(summary=summary)


def compute_decision(inputs: DecisionInputs) -> Decision:
    reject: list[dict[str, str]] = []
    hold: list[dict[str, str]] = []
    discarded: list[dict[str, str]] = []

    # ---- 1. discard invalid evidence first
    # Evidence that cannot be attributed to the repository/worktree at hand, or
    # that lives in an invalid DAG, is discarded wholesale: it can justify
    # neither REJECT nor MERGE.
    binding_failed = binding_blocks(list(inputs.binding_findings))
    dag_invalid = inputs.dag_status not in (VERIFIED, STRUCTURE_ONLY)
    admitted: list[VerifiedReproduction] = []
    for r in sorted(inputs.reproductions, key=lambda r: (r.candidate_id, r.evidence_hash)):
        ref = f"{r.candidate_id}:{r.evidence_hash[7:19]}"
        if binding_failed:
            discarded.append({"ref": ref, "code": "CONTEXT_BINDING_FAILED"})
            continue
        if dag_invalid:
            discarded.append({"ref": ref, "code": "EVIDENCE_DAG_INVALID"})
            continue
        if (
            r.context_hash != inputs.context_hash
            or r.base_sha != inputs.base_sha
            or r.head_sha != inputs.head_sha
        ):
            discarded.append({"ref": ref, "code": "CONTEXT_MISMATCH"})
            continue
        if not r.complete or not r.stable:
            discarded.append({"ref": ref, "code": "UNSTABLE_OR_INCOMPLETE"})
            continue
        admitted.append(r)

    # ---- 2. REJECT: complete, patch-attributable, blocking
    for r in admitted:
        if (
            r.classification == REPRODUCED_CONTRADICTION
            and r.oracle_blocking
            and r.oracle_source == SOURCE_REGISTRY_BASE
        ):
            reject.append(
                _r(
                    "REPRODUCED_BLOCKING",
                    f"candidate {r.candidate_id} reproduced a blocking counterexample across "
                    f"BASE/HEAD under a trusted BASE-pinned oracle",
                )
            )
    for c in sorted(inputs.local_checks, key=lambda c: c.tool):
        if c.status == "FAIL":
            if c.required and c.on_fail == REJECT:
                reject.append(
                    _r("LOCAL_CHECK_FAIL", f"required check {c.tool} FAIL (policy on_fail=REJECT)")
                )
            else:
                hold.append(
                    _r(
                        "LOCAL_CHECK_FAIL_HOLD",
                        f"check {c.tool} FAIL (policy on_fail={c.on_fail}, required={c.required})",
                    )
                )
        elif c.status == "FAIL_PREEXISTING":
            hold.append(_r("FAIL_PREEXISTING", f"check {c.tool} fails at base as well"))
        elif c.status == "ERROR" and c.required:
            hold.append(_r("REQUIRED_CHECK_ERROR", f"required check {c.tool} errored"))
        elif c.required and c.status in ("NOT_APPLICABLE", "SKIPPED"):
            hold.append(
                _r(
                    "REQUIRED_CHECK_NOT_DECISIVE",
                    f"required check {c.tool} reports {c.status}; the suite never ran",
                )
            )
        elif c.required and c.status not in (
            "PASS",
            "FAIL",
            "FAIL_PREEXISTING",
            "ERROR",
            "NOT_APPLICABLE",
            "SKIPPED",
        ):
            hold.append(
                _r(
                    "REQUIRED_CHECK_UNKNOWN_STATUS",
                    f"required check {c.tool} reports unrecognised status {c.status!r}",
                )
            )

    # ---- 3. HOLD conditions
    if binding_failed:
        hold.append(
            _r(
                "CONTEXT_BINDING_FAILED",
                "repository/worktree/revision binding findings: "
                + ",".join(sorted(inputs.binding_findings)),
            )
        )
    if inputs.dag_status == STRUCTURE_ONLY:
        hold.append(
            _r("EVIDENCE_UNVERIFIED", "evidence DAG validated STRUCTURE_ONLY; bytes not resolved")
        )
    elif inputs.dag_status != VERIFIED:
        hold.append(_r("EVIDENCE_INVALID", f"evidence DAG status {inputs.dag_status}"))
    if inputs.gate_modified:
        hold.append(_r("GATE_MODIFIED", "patch modifies the gate that is judging it"))
    for r in admitted:
        if r.classification == REPRODUCED_CONTRADICTION and not (
            r.oracle_blocking and r.oracle_source == SOURCE_REGISTRY_BASE
        ):
            hold.append(
                _r(
                    "REPRODUCED_BEHAVIORAL",
                    f"candidate {r.candidate_id} reproduced a behavioural contradiction without a "
                    f"blocking BASE-pinned oracle",
                )
            )
    for d in discarded:
        if d["code"] == "UNSTABLE_OR_INCOMPLETE":
            hold.append(
                _r("REPRODUCTION_UNRESOLVED", f"reproduction {d['ref']} is incomplete or unstable")
            )
        elif d["code"] == "CONTEXT_MISMATCH":
            hold.append(
                _r(
                    "REPRODUCTION_CONTEXT_MISMATCH",
                    f"reproduction {d['ref']} targets another context",
                )
            )
    for disp in sorted(inputs.dispositions, key=lambda x: x.candidate_id):
        if disp.state == "REPRODUCTION_ERROR":
            hold.append(
                _r(
                    "CANDIDATE_REPRODUCTION_ERROR",
                    f"candidate {disp.candidate_id} could not be executed",
                )
            )

    # procurement completeness: a slot is resolved only with verified settlement
    # (supplied by the payment layer, absent here) AND a complete trusted-oracle reproduction.
    resolved = {
        r.slot_id
        for r in admitted
        if r.slot_id is not None and r.oracle_source == SOURCE_REGISTRY_BASE and not r.derived
    } & set(inputs.settled_slots)
    if len(resolved) < inputs.required_slots:
        hold.append(
            _r(
                "PROCUREMENT_INCOMPLETE",
                f"{inputs.required_slots} verified purchase slot(s) required, {len(resolved)} resolved",
            )
        )
    if not inputs.evidence_complete:
        hold.append(
            _r("EVIDENCE_INCOMPLETE", "not every received candidate has a disposition and record")
        )

    if reject:
        decision, reasons = REJECT, reject + hold
    elif hold:
        decision, reasons = HOLD, hold
    else:
        decision = MERGE
        reasons = [
            _r("ALL_CONFIGURED_CHECKS_SATISFIED", "no reject or hold condition was triggered")
        ]
    return Decision(
        decision=decision,
        reasons=reasons,
        discarded=discarded,
        inputs_digest=inputs.digest,
        context_hash=inputs.context_hash,
        statement=render_statement(decision, reasons),
    )
