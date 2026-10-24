"""Classify a single sandbox run's outcome AND the origin of any failure.

The origin distinction is load-bearing: only a failure attributable to PROJECT
behaviour (a genuine test assertion failing) may contribute to a blocking
verdict. A malformed candidate (collection/import error, nothing collected) is
CANDIDATE-origin and must never be read as the patch being defective. Sandbox or
harness breakage, and timeouts, are INFRASTRUCTURE and also never blocking.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from counterproof.sandbox.runner import RawResult

# outcomes
PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
TIMEOUT = "TIMEOUT"
# origins
PROJECT = "PROJECT"
CANDIDATE = "CANDIDATE"
INFRASTRUCTURE = "INFRASTRUCTURE"
NONE = "NONE"


@dataclass(frozen=True)
class RunOutcome:
    outcome: str
    origin: str
    pytest_exit: int | None
    junit_counts: dict[str, int] | None
    note: str


def junit_counts(xml: bytes | None) -> dict[str, int] | None:
    """Aggregate tests/failures/errors/skipped from a JUnit XML report."""
    if not xml:
        return None
    try:
        root = ET.fromstring(xml)
    except Exception:
        return None
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for s in suites:
        for k in counts:
            try:
                counts[k] += int(s.get(k, "0"))
            except ValueError:
                pass
    return counts


def classify_run(raw: RawResult) -> RunOutcome:
    """Classify a sandbox run from its raw result (harness JSON on stdout)."""
    if raw.timed_out:
        return RunOutcome(TIMEOUT, INFRASTRUCTURE, None, None, "wall-clock timeout; indeterminate")

    try:
        doc = json.loads(raw.stdout.decode("utf-8"))
    except Exception:
        return RunOutcome(
            ERROR,
            INFRASTRUCTURE,
            None,
            None,
            f"harness produced no JSON (sandbox exit {raw.exit_code}); stderr={raw.stderr[:200]!r}",
        )
    if not isinstance(doc, dict) or doc.get("kind") != "pytest":
        return RunOutcome(
            ERROR, INFRASTRUCTURE, None, None, f"unexpected harness output: {doc!r:.200}"
        )

    junit_b64 = doc.get("junit_b64")
    junit = base64.b64decode(junit_b64) if junit_b64 else None
    return classify_from_report(doc.get("pytest_exit"), junit)


def classify_from_report(pexit: int | None, junit: bytes | None) -> RunOutcome:
    """Classify from a tool exit code plus its JUnit report.

    Shared by the live run and by the offline verifier, so the verifier re-derives
    outcome/origin with the identical rules rather than trusting stored labels.
    """
    counts = junit_counts(junit)

    if pexit is None:
        return RunOutcome(
            ERROR, INFRASTRUCTURE, None, counts, "no tool exit code recorded; indeterminate"
        )

    if pexit == 0:
        return RunOutcome(PASS, NONE, 0, counts, "all tests passed")

    if counts is not None:
        if counts["failures"] > 0:
            return RunOutcome(
                FAIL,
                PROJECT,
                pexit,
                counts,
                "assertion failure(s) attributable to project behaviour",
            )
        if counts["errors"] > 0:
            return RunOutcome(
                ERROR, CANDIDATE, pexit, counts, "collection/setup error(s): malformed candidate"
            )
        if counts["tests"] == 0:
            return RunOutcome(
                ERROR, CANDIDATE, pexit, counts, "no tests collected: malformed candidate"
            )
        return RunOutcome(
            ERROR, INFRASTRUCTURE, pexit, counts, "non-zero exit with no recorded failures/errors"
        )

    # No JUnit report to disambiguate.
    if pexit == 1:
        return RunOutcome(
            FAIL, PROJECT, pexit, None, "pytest reported failures (no report to disambiguate)"
        )
    if pexit == 5:
        return RunOutcome(ERROR, CANDIDATE, pexit, None, "no tests collected")
    return RunOutcome(ERROR, INFRASTRUCTURE, pexit, None, f"pytest exit {pexit}; no report")
