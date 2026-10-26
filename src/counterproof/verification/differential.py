"""Differential base/head reproduction as a first-class primitive (Phase 3B).

Every candidate reproduction T is executed against BASE and HEAD and classified
EXACTLY:

    base PASS / head PASS  -> NO_CONTRADICTION
    base FAIL / head FAIL  -> NON_SPECIFIC_FAILURE
    base FAIL / head PASS  -> SUPPORTIVE_PATCH_EVIDENCE
    base PASS / head FAIL  -> REPRODUCED_CONTRADICTION

Anything that is not a clean project-attributable PASS/FAIL on BOTH sides (a
sandbox/harness error, a timeout, a malformed-candidate error) is
REPRODUCTION_ERROR and is NEVER collapsed into evidence about the patch.

Repeated execution produces N paired runs. The v1 ``aggregate`` admits a
contradiction per an EXPLICIT policy threshold (``min_consistent_fraction``);
it is retained for diagnostics and historical v1 artifacts.

V2 ADMISSION (ARCHITECTURE_SPEC §10) uses ``aggregate_strict`` instead: exactly
``repeats`` executions per side, paired by index, every pair complete and in the
same class. There is no ``min(len(base), len(head))`` truncation, no majority
vote, no fractional admission and no outcome-dependent retry. Any missing,
mixed, errored or truncated pair makes the whole differential
``REPRODUCTION_ERROR`` / unstable, which the verdict engine treats as
unresolved (HOLD), never as evidence about the patch.

Name mapping (F1 Task 3 asked for these labels; the canonical names are the
existing ones, so semantics stay explicit):

    BASE_PASS_HEAD_FAIL -> REPRODUCED_CONTRADICTION
    BASE_PASS_HEAD_PASS -> NO_CONTRADICTION
    BASE_FAIL_HEAD_FAIL -> NON_SPECIFIC_FAILURE
    BASE_FAIL_HEAD_PASS -> SUPPORTIVE_PATCH_EVIDENCE
    NOT_REPRODUCED      -> REPRODUCTION_ERROR (no decisive, stable, complete pairing)
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from counterproof.sandbox.classify_origin import FAIL, PASS, PROJECT, RunOutcome

# differential outcome classes
NO_CONTRADICTION = "NO_CONTRADICTION"
NON_SPECIFIC_FAILURE = "NON_SPECIFIC_FAILURE"
SUPPORTIVE_PATCH_EVIDENCE = "SUPPORTIVE_PATCH_EVIDENCE"
REPRODUCED_CONTRADICTION = "REPRODUCED_CONTRADICTION"
REPRODUCTION_ERROR = "REPRODUCTION_ERROR"

# stability classes
DETERMINISTIC = "DETERMINISTIC"
FLAKY = "FLAKY"
UNREPRODUCED = "UNREPRODUCED"

# Task-3 label aliases -> canonical outcome names (explicit, documented above).
DIFFERENTIAL_ALIASES: dict[str, str] = {
    "BASE_PASS_HEAD_FAIL": REPRODUCED_CONTRADICTION,
    "BASE_PASS_HEAD_PASS": NO_CONTRADICTION,
    "BASE_FAIL_HEAD_FAIL": NON_SPECIFIC_FAILURE,
    "BASE_FAIL_HEAD_PASS": SUPPORTIVE_PATCH_EVIDENCE,
    "NOT_REPRODUCED": REPRODUCTION_ERROR,
}
OUTCOMES = frozenset(
    {
        REPRODUCED_CONTRADICTION,
        NO_CONTRADICTION,
        NON_SPECIFIC_FAILURE,
        SUPPORTIVE_PATCH_EVIDENCE,
        REPRODUCTION_ERROR,
    }
)

# V2 strict reason codes
R_REPEAT_COUNT = "REPEAT_COUNT_MISMATCH"
R_PAIR_ERROR = "PAIR_EXECUTION_ERROR"
R_MIXED = "MIXED_PAIR_CLASSES"
R_STABLE = "STABLE"

V2_REPEATS = 3


def classify_statuses(base_status: str, head_status: str) -> str:
    """Classify one pair from strict per-run statuses (``PASS``/``FAIL``/``ERROR``)."""
    if base_status not in ("PASS", "FAIL") or head_status not in ("PASS", "FAIL"):
        return REPRODUCTION_ERROR
    return {
        ("PASS", "PASS"): NO_CONTRADICTION,
        ("FAIL", "FAIL"): NON_SPECIFIC_FAILURE,
        ("FAIL", "PASS"): SUPPORTIVE_PATCH_EVIDENCE,
        ("PASS", "FAIL"): REPRODUCED_CONTRADICTION,
    }[(base_status, head_status)]


@dataclass(frozen=True)
class StrictDifferential:
    outcome: str
    stable: bool
    complete: bool
    pairs: list[dict[str, object]] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, object]:
        return {
            "outcome": self.outcome,
            "stable": self.stable,
            "complete": self.complete,
            "reason_codes": list(self.reason_codes),
        }


def aggregate_strict(
    base_statuses: list[str], head_statuses: list[str], *, repeats: int = V2_REPEATS
) -> StrictDifferential:
    """V2 admission: exactly ``repeats`` per side, all pairs complete and identical."""
    pairs: list[dict[str, object]] = []
    reasons: list[str] = []
    complete = len(base_statuses) == repeats and len(head_statuses) == repeats
    if not complete:
        reasons.append(R_REPEAT_COUNT)
    n = min(len(base_statuses), len(head_statuses))
    for i in range(n):
        cls = classify_statuses(base_statuses[i], head_statuses[i])
        pairs.append(
            {
                "repeat": i,
                "base_status": base_statuses[i],
                "head_status": head_statuses[i],
                "pair_class": cls,
            }
        )
    classes = [str(p["pair_class"]) for p in pairs]
    if any(c == REPRODUCTION_ERROR for c in classes):
        reasons.append(R_PAIR_ERROR)
    distinct = set(classes)
    if len(distinct) > 1:
        reasons.append(R_MIXED)
    stable = complete and len(distinct) == 1 and REPRODUCTION_ERROR not in distinct
    if stable:
        reasons.append(R_STABLE)
        outcome = classes[0]
    else:
        outcome = REPRODUCTION_ERROR
    return StrictDifferential(outcome, stable, complete, pairs, reasons)


@dataclass(frozen=True)
class DifferentialPolicy:
    """Explicit, tested stability policy (no hidden universal threshold)."""

    min_consistent_fraction: float = 1.0  # fraction of runs that must be the contradiction
    max_error_fraction: float = 0.0  # tolerated fraction of infrastructure-error runs


def _side(outcome: RunOutcome) -> str | None:
    """Reduce a run to 'pass'/'fail' when project-attributable, else None (error)."""
    if outcome.outcome == PASS:
        return "pass"
    if outcome.outcome == FAIL and outcome.origin == PROJECT:
        return "fail"
    return None  # ERROR / TIMEOUT / CANDIDATE-origin / anything non-decisive


def classify_pair(base: RunOutcome, head: RunOutcome) -> str:
    """Classify one paired (base, head) execution into one of the five classes."""
    b, h = _side(base), _side(head)
    if b is None or h is None:
        return REPRODUCTION_ERROR
    return {
        ("pass", "pass"): NO_CONTRADICTION,
        ("fail", "fail"): NON_SPECIFIC_FAILURE,
        ("fail", "pass"): SUPPORTIVE_PATCH_EVIDENCE,
        ("pass", "fail"): REPRODUCED_CONTRADICTION,
    }[(b, h)]


@dataclass(frozen=True)
class DifferentialResult:
    outcome: str
    stability: str
    admissible: bool
    total_runs: int
    consistent_runs: int
    contradiction_runs: int
    error_runs: int
    per_run: list[str] = field(default_factory=list)
    threshold: float = 1.0

    def to_json(self) -> dict[str, object]:
        return {
            "outcome": self.outcome,
            "stability": self.stability,
            "admissible": self.admissible,
            "total_runs": self.total_runs,
            "consistent_runs": self.consistent_runs,
            "contradiction_runs": self.contradiction_runs,
            "error_runs": self.error_runs,
            "per_run": list(self.per_run),
            "threshold": self.threshold,
        }


def aggregate(
    base_runs: list[RunOutcome],
    head_runs: list[RunOutcome],
    policy: DifferentialPolicy | None = None,
) -> DifferentialResult:
    """Pair base/head runs by index, classify each, and aggregate with the policy."""
    policy = policy or DifferentialPolicy()
    n = min(len(base_runs), len(head_runs))
    per_run = [classify_pair(base_runs[i], head_runs[i]) for i in range(n)]
    counts = Counter(per_run)
    total = len(per_run)
    error_runs = counts[REPRODUCTION_ERROR]
    contradiction_runs = counts[REPRODUCED_CONTRADICTION]
    decisive = [c for c in per_run if c != REPRODUCTION_ERROR]

    if total == 0:
        return DifferentialResult(
            REPRODUCTION_ERROR, UNREPRODUCED, False, 0, 0, 0, 0, [], policy.min_consistent_fraction
        )

    if contradiction_runs > 0:
        frac = contradiction_runs / total
        err_frac = error_runs / total
        admissible = (
            frac >= policy.min_consistent_fraction and err_frac <= policy.max_error_fraction
        )
        stability = DETERMINISTIC if contradiction_runs == total else FLAKY
        return DifferentialResult(
            REPRODUCED_CONTRADICTION,
            stability,
            admissible,
            total,
            contradiction_runs,
            contradiction_runs,
            error_runs,
            per_run,
            policy.min_consistent_fraction,
        )

    if not decisive:
        return DifferentialResult(
            REPRODUCTION_ERROR,
            UNREPRODUCED,
            False,
            total,
            0,
            0,
            error_runs,
            per_run,
            policy.min_consistent_fraction,
        )

    outcome = Counter(decisive).most_common(1)[0][0]
    consistent = counts[outcome]
    stability = DETERMINISTIC if consistent == total else FLAKY
    return DifferentialResult(
        outcome,
        stability,
        False,
        total,
        consistent,
        0,
        error_runs,
        per_run,
        policy.min_consistent_fraction,
    )
