"""Local-check interface and status semantics (spec §7).

Statuses are exactly: PASS, FAIL, FAIL_PREEXISTING, ERROR, NOT_APPLICABLE.

The load-bearing rule: infrastructure failure is NEVER evidence that the patch
is defective. A tool crash or an un-runnable tool is ERROR (never FAIL, never
PASS); a failure that also exists at base is FAIL_PREEXISTING, not FAIL.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from counterproof.evidence.hashing import hash_bytes

PASS = "PASS"
FAIL = "FAIL"
FAIL_PREEXISTING = "FAIL_PREEXISTING"
ERROR = "ERROR"
NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass
class ExecOutcome:
    """One execution of a check tool against one commit."""

    harness_ok: bool  # False => sandbox/harness itself failed
    exit_code: int | None  # the TOOL's exit code when harness_ok
    timed_out: bool
    duration_s: float
    pstdout: bytes
    pstderr: bytes
    junit: bytes | None
    truncated: bool


def exec_record(o: ExecOutcome) -> dict[str, Any]:
    """Schema fragment for one execution (raw bytes hashed, never normalized)."""
    return {
        "exit_code": o.exit_code,
        "duration_s": round(o.duration_s, 4),
        "stdout_hash": hash_bytes(o.pstdout),
        "stderr_hash": hash_bytes(o.pstderr),
        "truncated": o.truncated,
    }


class SuiteRunner(Protocol):
    """Runs a repository's own test suite at a given commit, in the sandbox."""

    def run_suite(self, sha: str) -> ExecOutcome: ...


def check_record(
    tool: str,
    required: bool,
    applicable: bool,
    status: str,
    head: ExecOutcome | None,
    base: ExecOutcome | None,
    note: str,
) -> dict[str, Any]:
    return {
        "tool": tool,
        "required": required,
        "applicable": applicable,
        "status": status,
        "head": exec_record(head) if head is not None else None,
        "base": exec_record(base) if base is not None else None,
        "note": note,
    }
