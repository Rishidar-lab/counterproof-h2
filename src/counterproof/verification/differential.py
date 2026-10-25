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

Repeated execution produces N paired runs. A reproduced contradiction is
admissible only if it is stable enough per an EXPLICIT policy threshold
(``min_consistent_fraction``), not a hardcoded universal constant.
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
