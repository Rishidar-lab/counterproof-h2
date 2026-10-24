"""Origin classification (spec §10) and candidate classification (spec §12).

The property under test throughout: a failure may only be attributed to PROJECT
behaviour when a real assertion failed. Malformed candidates, infrastructure
breakage and timeouts must never become blocking project evidence.
"""

from __future__ import annotations

import pytest

from counterproof.properties import PropertyResolution
from counterproof.reproduction.classifier import (
    FLAKY,
    INVALID_CANDIDATE,
    NON_REPRODUCED,
    REPRODUCED_BEHAVIORAL,
    REPRODUCED_BLOCKING,
    classify,
)
from counterproof.sandbox.classify_origin import (
    CANDIDATE,
    ERROR,
    FAIL,
    INFRASTRUCTURE,
    NONE,
    PASS,
    PROJECT,
    TIMEOUT,
    RunOutcome,
    classify_from_report,
    junit_counts,
)


def junit(tests=1, failures=0, errors=0, skipped=0) -> bytes:
    return (
        f'<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="{tests}" '
        f'failures="{failures}" errors="{errors}" skipped="{skipped}">'
        f"</testsuite></testsuites>"
    ).encode()


# ------------------------------------------------- junit parsing / origin


def test_junit_counts_sums_suites():
    xml = (
        b'<testsuites><testsuite tests="2" failures="1" errors="0" skipped="0"/>'
        b'<testsuite tests="3" failures="0" errors="2" skipped="1"/></testsuites>'
    )
    assert junit_counts(xml) == {"tests": 5, "failures": 1, "errors": 2, "skipped": 1}


def test_junit_counts_handles_single_suite_root_and_garbage():
    assert junit_counts(b'<testsuite tests="1" failures="1"/>')["failures"] == 1
    assert junit_counts(b"not xml at all") is None
    assert junit_counts(None) is None


@pytest.mark.parametrize(
    ("pexit", "report", "outcome", "origin"),
    [
        (0, junit(1, 0, 0), PASS, NONE),
        (0, None, PASS, NONE),
        # a real assertion failure is the ONLY project-attributable case
        (1, junit(1, 1, 0), FAIL, PROJECT),
        (1, None, FAIL, PROJECT),
        # collection/setup errors belong to the candidate
        (1, junit(1, 0, 1), ERROR, CANDIDATE),
        (2, junit(0, 0, 1), ERROR, CANDIDATE),
        (5, junit(0, 0, 0), ERROR, CANDIDATE),
        (5, None, ERROR, CANDIDATE),
        # tool/infra problems belong to infrastructure
        (3, None, ERROR, INFRASTRUCTURE),
        (4, None, ERROR, INFRASTRUCTURE),
        (1, junit(1, 0, 0), ERROR, INFRASTRUCTURE),  # nonzero but nothing recorded
        (None, None, ERROR, INFRASTRUCTURE),
    ],
)
def test_classify_from_report(pexit, report, outcome, origin):
    r = classify_from_report(pexit, report)
    assert (r.outcome, r.origin) == (outcome, origin)


# ------------------------------------------------- candidate classification

BLOCKING = PropertyResolution(
    "R", "SECURITY_PROPERTY_REF", "SECURITY_PROPERTY_REF", True, "REGISTRY"
)
NONBLOCKING = PropertyResolution(
    "R", "SECURITY_PROPERTY_REF", "BEHAVIORAL_EXPECTATION", False, "DOWNGRADED"
)


def runs(spec):
    out = []
    for outcome, origin in spec:
        out.append(RunOutcome(outcome, origin, None, None, ""))
    return out


P3 = runs([(PASS, NONE)] * 3)
F3 = runs([(FAIL, PROJECT)] * 3)


def test_reproduced_blocking_requires_base_pass_head_fail_and_a_blocking_property():
    r = classify(True, True, P3, F3, BLOCKING)
    assert r.classification == REPRODUCED_BLOCKING
    assert r.origin == PROJECT
    assert r.differential == {
        "base_all_pass": True,
        "head_all_fail": True,
        "consistent": True,
        "reproduced": True,
    }


def test_same_differential_with_a_downgraded_property_is_only_behavioral():
    r = classify(True, True, P3, F3, NONBLOCKING)
    assert r.classification == REPRODUCED_BEHAVIORAL


@pytest.mark.parametrize(
    ("base", "head"),
    [
        (runs([(PASS, NONE), (PASS, NONE), (FAIL, PROJECT)]), F3),  # base inconsistent
        (P3, runs([(FAIL, PROJECT), (FAIL, PROJECT), (PASS, NONE)])),  # head inconsistent
        (P3, runs([(FAIL, PROJECT), (PASS, NONE), (FAIL, PROJECT)])),
    ],
)
def test_any_inconsistent_repeat_is_flaky(base, head):
    assert classify(True, True, base, head, BLOCKING).classification == FLAKY


@pytest.mark.parametrize(
    ("base", "head"),
    [
        (P3, runs([(TIMEOUT, INFRASTRUCTURE)] * 3)),
        (runs([(ERROR, INFRASTRUCTURE)] * 3), F3),
        (P3, runs([(FAIL, PROJECT), (FAIL, PROJECT), (TIMEOUT, INFRASTRUCTURE)])),
    ],
)
def test_timeout_or_infrastructure_never_blocks(base, head):
    r = classify(True, True, base, head, BLOCKING)
    assert r.classification == FLAKY
    assert r.classification != REPRODUCED_BLOCKING


def test_failed_preflight_is_invalid_and_runs_nothing():
    r = classify(False, True, [], [], BLOCKING)
    assert r.classification == INVALID_CANDIDATE
    assert r.differential["reproduced"] is False


def test_failed_validation_is_invalid():
    assert classify(True, False, [], [], BLOCKING).classification == INVALID_CANDIDATE


def test_candidate_that_cannot_run_on_base_is_invalid_not_blocking():
    base = runs([(ERROR, CANDIDATE)] * 3)
    head = runs([(ERROR, CANDIDATE)] * 3)
    r = classify(True, True, base, head, BLOCKING)
    assert r.classification == INVALID_CANDIDATE
    assert r.origin == CANDIDATE


def test_passing_on_both_sides_is_non_reproduced():
    r = classify(True, True, P3, P3, BLOCKING)
    assert r.classification == NON_REPRODUCED


def test_failing_on_both_sides_is_non_reproduced_not_a_regression():
    r = classify(True, True, F3, F3, BLOCKING)
    assert r.classification == NON_REPRODUCED


def test_candidate_only_crash_on_head_is_not_project_evidence():
    head = runs([(ERROR, CANDIDATE)] * 3)
    r = classify(True, True, P3, head, BLOCKING)
    assert r.classification == NON_REPRODUCED
    assert r.origin == CANDIDATE


def test_empty_run_lists_are_invalid():
    assert classify(True, True, [], F3, BLOCKING).classification == INVALID_CANDIDATE
    assert classify(True, True, P3, [], BLOCKING).classification == INVALID_CANDIDATE
