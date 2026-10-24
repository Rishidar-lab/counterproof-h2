"""The pytest local check (spec §7) — fully supported in Phase 1.

FAIL vs FAIL_PREEXISTING is decided by comparing the SET of failing test ids at
head against base, not merely by exit codes: a patch that introduces a NEW
failure while base already had an unrelated one is FAIL (patch-attributable),
not FAIL_PREEXISTING.
"""

from __future__ import annotations

from typing import Any
from xml.etree import ElementTree as ET

from counterproof.local.base import (
    ERROR,
    FAIL,
    FAIL_PREEXISTING,
    NOT_APPLICABLE,
    PASS,
    SuiteRunner,
    check_record,
)

TOOL = "pytest"


def failing_testcases(junit: bytes | None) -> set[str]:
    """Ids of testcases with a <failure> or <error> child."""
    if not junit:
        return set()
    try:
        root = ET.fromstring(junit)
    except Exception:
        return set()
    out: set[str] = set()
    for tc in root.iter("testcase"):
        if tc.find("failure") is not None or tc.find("error") is not None:
            cls = tc.get("classname", "")
            name = tc.get("name", "")
            out.add(f"{cls}::{name}" if cls else name)
    return out


def evaluate(
    runner: SuiteRunner,
    head_sha: str,
    base_sha: str,
    *,
    required: bool,
    applicable: bool,
) -> dict[str, Any]:
    if not applicable:
        return check_record(
            TOOL,
            required,
            False,
            NOT_APPLICABLE,
            None,
            None,
            "no test suite detected in the target repository at head",
        )

    head = runner.run_suite(head_sha)

    if not head.harness_ok:
        return check_record(
            TOOL,
            required,
            True,
            ERROR,
            head,
            None,
            "sandbox/harness failure running the suite at head; "
            "infrastructure failure is not evidence about the patch",
        )
    if head.timed_out:
        return check_record(
            TOOL,
            required,
            True,
            ERROR,
            head,
            None,
            "test suite timed out at head; indeterminate, not attributed to the patch",
        )
    if head.exit_code == 0:
        return check_record(TOOL, required, True, PASS, head, None, "suite passed at head")
    if head.exit_code == 5:
        return check_record(
            TOOL,
            required,
            True,
            NOT_APPLICABLE,
            head,
            None,
            "pytest collected no tests at head",
        )
    if head.exit_code != 1:
        return check_record(
            TOOL,
            required,
            True,
            ERROR,
            head,
            None,
            f"pytest exited {head.exit_code} (not a test-failure exit); treated as tool error",
        )

    # head has genuine test failures -> establish whether base already had them.
    base = runner.run_suite(base_sha)
    if not base.harness_ok or base.timed_out:
        return check_record(
            TOOL,
            required,
            True,
            ERROR,
            head,
            base,
            "head failed but the base run was indeterminate; cannot attribute the failure",
        )

    head_failing = failing_testcases(head.junit)
    base_failing = failing_testcases(base.junit)
    new_failures = sorted(head_failing - base_failing)

    if new_failures:
        return check_record(
            TOOL,
            required,
            True,
            FAIL,
            head,
            base,
            "new failing test(s) at head not failing at base: " + ", ".join(new_failures),
        )
    if base.exit_code == 1 and head_failing and head_failing <= base_failing:
        return check_record(
            TOOL,
            required,
            True,
            FAIL_PREEXISTING,
            head,
            base,
            "every failing test at head also fails at base; requires human judgement",
        )
    if base.exit_code == 0:
        return check_record(
            TOOL,
            required,
            True,
            FAIL,
            head,
            base,
            "suite passes at base and fails at head (patch-attributable)",
        )
    return check_record(
        TOOL,
        required,
        True,
        ERROR,
        head,
        base,
        "head failed but failing-test sets could not be compared (no usable report)",
    )
