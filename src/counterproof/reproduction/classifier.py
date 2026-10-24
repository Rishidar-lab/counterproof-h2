"""Classify a candidate from its base/head run outcomes (spec §12).

Pure logic over run outcomes, the static gates (preflight/validation), and the
trusted property resolution. The cautious direction is fixed: only a consistent
base-passes / head-fails differential, attributable to PROJECT behaviour, with a
registry-blocking property, yields REPRODUCED_BLOCKING. Everything uncertain
(flaky, infra, timeout) degrades to FLAKY/HOLD; everything malformed degrades to
INVALID_CANDIDATE; neither ever yields a REJECT.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from counterproof.properties import PropertyResolution
from counterproof.sandbox.classify_origin import (
    CANDIDATE,
    FAIL,
    INFRASTRUCTURE,
    NONE,
    PASS,
    PROJECT,
    TIMEOUT,
    RunOutcome,
)

REPRODUCED_BLOCKING = "REPRODUCED_BLOCKING"
REPRODUCED_BEHAVIORAL = "REPRODUCED_BEHAVIORAL"
FLAKY = "FLAKY"
INVALID_CANDIDATE = "INVALID_CANDIDATE"
NON_REPRODUCED = "NON_REPRODUCED"


@dataclass(frozen=True)
class ReproClassification:
    classification: str
    differential: dict[str, bool]
    origin: str


def _all(xs: list[RunOutcome], pred: Callable[[RunOutcome], bool]) -> bool:
    return len(xs) > 0 and all(pred(o) for o in xs)


def _consistent(xs: list[RunOutcome]) -> bool:
    return len({(o.outcome, o.origin) for o in xs}) == 1


def _diff(
    base_all_pass: bool, head_all_fail: bool, consistent: bool, reproduced: bool
) -> dict[str, bool]:
    return {
        "base_all_pass": base_all_pass,
        "head_all_fail": head_all_fail,
        "consistent": consistent,
        "reproduced": reproduced,
    }


def classify(
    preflight_ok: bool,
    validation_ok: bool,
    base: list[RunOutcome],
    head: list[RunOutcome],
    prop: PropertyResolution,
) -> ReproClassification:
    empty = _diff(False, False, False, False)

    if not preflight_ok or not validation_ok:
        return ReproClassification(INVALID_CANDIDATE, empty, NONE)
    if not base or not head:
        return ReproClassification(INVALID_CANDIDATE, empty, NONE)

    base_all_pass = _all(base, lambda o: o.outcome == PASS)
    head_all_fail = _all(head, lambda o: o.outcome == FAIL and o.origin == PROJECT)
    base_consistent = _consistent(base)
    head_consistent = _consistent(head)
    consistent = base_consistent and head_consistent
    reproduced = base_all_pass and head_all_fail and consistent
    diff = _diff(base_all_pass, head_all_fail, consistent, reproduced)

    # Malformed on base (can't even establish the pre-state) -> invalid.
    if _all(base, lambda o: o.origin == CANDIDATE):
        return ReproClassification(INVALID_CANDIDATE, diff, CANDIDATE)

    # Any infra/timeout makes the result indeterminate -> flaky (HOLD, never REJECT).
    if any(o.outcome == TIMEOUT or o.origin == INFRASTRUCTURE for o in base + head):
        return ReproClassification(FLAKY, diff, INFRASTRUCTURE)

    if not consistent:
        return ReproClassification(FLAKY, diff, _rep_origin(head))

    if reproduced:
        cls = REPRODUCED_BLOCKING if prop.blocking else REPRODUCED_BEHAVIORAL
        return ReproClassification(cls, diff, PROJECT)

    return ReproClassification(NON_REPRODUCED, diff, _rep_origin(head))


def _rep_origin(head: list[RunOutcome]) -> str:
    origins = {o.origin for o in head}
    if origins == {PROJECT}:
        return PROJECT
    if origins == {CANDIDATE}:
        return CANDIDATE
    if origins == {NONE}:
        return NONE
    if INFRASTRUCTURE in origins or any(o.outcome == TIMEOUT for o in head):
        return INFRASTRUCTURE
    return NONE
