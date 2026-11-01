"""Deterministic, bounded execution of a reproduction specification (F1 Tasks 3, 4, 10).

Three concerns live here and nowhere else:

1. **ReproductionSpec** — the ONLY thing an executor will run. It is built from a
   canonical candidate plus its trusted oracle binding, never from provider
   prose. The command is a fixed argv template over a validated filename; there
   is no API through which caller-supplied argv, shell text or paths can reach
   the sandbox. ``PYTEST_FILE`` runs the candidate's pytest bytes
   (diagnostic). ``ORACLE_INPUT`` runs the BASE-pinned oracle bytes with the
   candidate's bounded JSON input written beside it — the same oracle bytes on
   both sides, so the candidate cannot choose the executable or the assertion.

2. **Strict per-run outcome** (ARCHITECTURE_SPEC §10): a run is ``PASS`` only
   with a parseable JUnit report that executed at least one non-skipped test of
   the expected module and exit 0; ``FAIL`` only with recorded assertion
   failures and exit 1. Everything else is ``ERROR`` with an explicit reason
   code: exit 0 with zero or all-skipped tests is not PASS; exit 1 without a
   report is not a proven failure; truncation and timeouts are never evidence.

3. **Normalization for evidence hashing** (Task 4): raw stream hashes are kept
   verbatim; a second, normalized hash strips volatile fields (pytest timings,
   temp paths, hostnames, timestamps, PIDs, hex run ids) so equivalent runs hash
   identically. Normalization never touches exit codes, statuses or report
   counts, so no semantically meaningful difference is discarded — it moves
   from the evidence hash to the retained raw hash.

Resource bounds: every execution has a wall timeout and output cap (from
``SandboxLimits``), a controlled working directory (a fresh ``git archive``
snapshot), a controlled environment (the sandbox clears it), and concurrency
bounded to one execution at a time per executor.
"""

from __future__ import annotations

import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from xml.etree import ElementTree as ET

from counterproof.candidates.canonical import (
    MAX_PAYLOAD_BYTES,
    MODE_ORACLE_INPUT,
    MODE_PYTEST_FILE,
    CanonicalCandidate,
)
from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes, hash_json
from counterproof.sandbox.classify_origin import junit_counts
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import RawResult, SandboxBackend
from counterproof.sandbox.workspace import git_snapshot, make_harness_dir, parse_harness
from counterproof.verification.oracles import (
    ORACLE_FILENAME,
    ORACLE_INPUT_FILENAME,
    OracleBinding,
)

_FILENAME = re.compile(r"^[A-Za-z0-9_]{1,64}\.py$")
SIDES = ("base", "head")

# strict statuses
PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"

# reason codes
ALL_PASSED = "ALL_PASSED"
ASSERTION_FAILURE = "ASSERTION_FAILURE"
TIMEOUT = "TIMEOUT"
OUTPUT_TRUNCATED = "OUTPUT_TRUNCATED"
NO_EXIT_CODE = "NO_EXIT_CODE"
NO_REPORT = "NO_REPORT"
NO_TESTS_COLLECTED = "NO_TESTS_COLLECTED"
ALL_SKIPPED = "ALL_SKIPPED"
COLLECTION_OR_SETUP_ERROR = "COLLECTION_OR_SETUP_ERROR"
REPORT_EXIT_MISMATCH = "REPORT_EXIT_MISMATCH"
UNEXPECTED_TEST_IDENTITY = "UNEXPECTED_TEST_IDENTITY"
HARNESS_ERROR = "HARNESS_ERROR"


class SpecError(ValueError):
    """The candidate cannot be turned into a safe, bounded reproduction spec."""


# ------------------------------------------------------------------ spec


@dataclass(frozen=True)
class ReproductionSpec:
    mode: str
    filename: str  # the test module the sandbox will run
    test_bytes: bytes  # what is written under ``filename``
    input_bytes: bytes | None  # ORACLE_INPUT: canonical JSON written beside the oracle
    payload_sha256: str  # the candidate payload hash (pytest bytes or canonical input)
    expected_module: str  # JUnit classname prefix every executed test must carry

    @property
    def argv(self) -> list[str]:
        # Fixed template: harness mode, read-only snapshot, writable work dir, test module.
        return ["pytest", "/src", "/work", self.filename]

    @property
    def input_sha256(self) -> str | None:
        return hash_bytes(self.input_bytes) if self.input_bytes is not None else None

    @property
    def test_sha256(self) -> str:
        return hash_bytes(self.test_bytes)

    def record(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "filename": self.filename,
            "payload_sha256": self.payload_sha256,
            "argv": self.argv,
            "input_sha256": self.input_sha256,
        }

    def materialize(self, snapshot_dir: str | Path) -> None:
        """Write the test module (and oracle input) into a snapshot directory."""
        root = Path(snapshot_dir)
        target = root / self.filename
        if target.exists():
            raise SpecError(f"snapshot already contains {self.filename!r}; refusing to overwrite")
        target.write_bytes(self.test_bytes)
        if self.input_bytes is not None:
            inp = root / ORACLE_INPUT_FILENAME
            if inp.exists():
                raise SpecError(f"snapshot already contains {ORACLE_INPUT_FILENAME!r}")
            inp.write_bytes(self.input_bytes)


def build_spec(candidate: CanonicalCandidate, binding: OracleBinding) -> ReproductionSpec:
    """Build the executable spec. Raises SpecError for anything unsafe or unbounded."""
    if candidate.mode != binding.mode:
        raise SpecError(f"candidate mode {candidate.mode} != binding mode {binding.mode}")

    if candidate.mode == MODE_PYTEST_FILE:
        fn = candidate.filename or ""
        if not _FILENAME.match(fn):
            raise SpecError(f"unsafe test filename {fn!r}")
        if fn in (ORACLE_FILENAME, ORACLE_INPUT_FILENAME):
            raise SpecError(f"candidate may not use reserved filename {fn!r}")
        payload = candidate.payload_bytes
        if not payload.strip() or len(payload) > MAX_PAYLOAD_BYTES:
            raise SpecError("pytest payload empty or over the size bound")
        pre = preflight_scan(payload, fn)
        if not pre.passed:
            raise SpecError(
                "preflight rejected candidate: " + "; ".join(f["construct"] for f in pre.findings)
            )
        return ReproductionSpec(
            mode=MODE_PYTEST_FILE,
            filename=fn,
            test_bytes=payload,
            input_bytes=None,
            payload_sha256=candidate.payload_sha256,
            expected_module=fn[:-3],
        )

    if candidate.mode == MODE_ORACLE_INPUT:
        if binding.oracle_bytes is None:
            raise SpecError("ORACLE_INPUT candidate has no BASE-pinned oracle to execute")
        if candidate.oracle_input is None:
            raise SpecError("ORACLE_INPUT candidate carries no input")
        errs = binding.validate_input(candidate.oracle_input)
        if errs:
            raise SpecError(
                "oracle input rejected by the oracle's input schema: " + "; ".join(errs)
            )
        return ReproductionSpec(
            mode=MODE_ORACLE_INPUT,
            filename=ORACLE_FILENAME,
            test_bytes=binding.oracle_bytes,
            input_bytes=canonical_json_bytes(candidate.oracle_input),
            payload_sha256=candidate.payload_sha256,
            expected_module=ORACLE_FILENAME[:-3],
        )
    raise SpecError(f"unknown mode {candidate.mode!r}")


# --------------------------------------------------------- normalization

_NORMALIZERS: tuple[tuple[re.Pattern[bytes], bytes], ...] = (
    # pytest summary timings: "in 0.03s", "0.12s call", "(0.00 durations)"
    (re.compile(rb"\b\d+\.\d+s\b"), b"<T>s"),
    (re.compile(rb"\bin \d+(\.\d+)?s\b"), b"in <T>s"),
    # JUnit volatile attributes
    (re.compile(rb'\btime="[^"]*"'), b'time="<T>"'),
    (re.compile(rb'\btimestamp="[^"]*"'), b'timestamp="<TS>"'),
    (re.compile(rb'\bhostname="[^"]*"'), b'hostname="<H>"'),
    # ISO-8601 timestamps
    (re.compile(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})?"), b"<TS>"),
    # temp/snapshot paths and container names
    (re.compile(rb"/tmp/[A-Za-z0-9._/-]+"), b"/tmp/<P>"),
    (re.compile(rb"cp_snap_[a-z]+_[A-Za-z0-9_]+"), b"cp_snap_<P>"),
    (re.compile(rb"cp_harness_[A-Za-z0-9_]+"), b"cp_harness_<P>"),
    (re.compile(rb"\bcp_[0-9a-f]{12}\b"), b"cp_<ID>"),
    # process ids
    (re.compile(rb"\b[Pp][Ii][Dd][=: ]+\d+\b"), b"pid=<PID>"),
    # memory addresses
    (re.compile(rb"0x[0-9a-fA-F]{6,16}\b"), b"0x<ADDR>"),
)


def normalize_stream(data: bytes) -> bytes:
    """Strip volatile fields. Semantics (statuses, counts, exit codes) are unaffected."""
    out = data
    for pat, rep in _NORMALIZERS:
        out = pat.sub(rep, out)
    return out


# ------------------------------------------------------- strict outcome


def _testcase_modules(junit: bytes | None) -> set[str] | None:
    """Module names (JUnit classname first segment) of executed testcases, or None."""
    if not junit:
        return None
    try:
        root = ET.fromstring(junit)
    except ET.ParseError:
        return None
    mods: set[str] = set()
    for tc in root.iter("testcase"):
        cn = tc.get("classname", "")
        mods.add(cn.split(".")[0] if cn else "")
    return mods


def strict_outcome(
    *,
    exit_code: int | None,
    junit: bytes | None,
    timed_out: bool,
    truncated: bool,
    expected_module: str,
) -> tuple[str, str, dict[str, int] | None]:
    """(status, reason_code, report counts) under the V2 admission rules."""
    counts = junit_counts(junit)
    if timed_out:
        return ERROR, TIMEOUT, counts
    if truncated:
        return ERROR, OUTPUT_TRUNCATED, counts
    if exit_code is None:
        return ERROR, NO_EXIT_CODE, counts
    if counts is None:
        return ERROR, NO_REPORT, None
    if counts["tests"] == 0:
        return ERROR, NO_TESTS_COLLECTED, counts
    if counts["errors"] > 0:
        return ERROR, COLLECTION_OR_SETUP_ERROR, counts
    if counts["skipped"] >= counts["tests"]:
        return ERROR, ALL_SKIPPED, counts
    mods = _testcase_modules(junit)
    if not mods or any(m != expected_module for m in mods):
        return ERROR, UNEXPECTED_TEST_IDENTITY, counts
    if exit_code == 0:
        if counts["failures"] == 0:
            return PASS, ALL_PASSED, counts
        return ERROR, REPORT_EXIT_MISMATCH, counts
    if exit_code == 1:
        if counts["failures"] > 0:
            return FAIL, ASSERTION_FAILURE, counts
        return ERROR, REPORT_EXIT_MISMATCH, counts
    return ERROR, f"TOOL_EXIT_{abs(int(exit_code))}", counts


# ---------------------------------------------------------- record


@dataclass(frozen=True)
class ExecutionRecord:
    side: str
    repeat: int
    sha: str
    argv: tuple[str, ...]
    exit_code: int | None
    timed_out: bool
    truncated: bool
    status: str
    reason_code: str
    report: dict[str, int] | None
    stdout: bytes
    stderr: bytes
    junit: bytes | None
    duration_s: float
    env_digest: str
    backend: str

    def _evidence_view(self) -> dict[str, Any]:
        """Fields that identify the run semantically; durations and raw hashes excluded."""
        return {
            "side": self.side,
            "repeat": self.repeat,
            "sha": self.sha,
            "argv": list(self.argv),
            "exit_code": self.exit_code,
            "timed_out": self.timed_out,
            "truncated": self.truncated,
            "status": self.status,
            "reason_code": self.reason_code,
            "report": self.report,
            "normalized": self.normalized_hashes(),
            "env_digest": self.env_digest,
            "backend": self.backend,
        }

    def normalized_hashes(self) -> dict[str, str | None]:
        return {
            "stdout_sha256": hash_bytes(normalize_stream(self.stdout)),
            "stderr_sha256": hash_bytes(normalize_stream(self.stderr)),
            "report_sha256": (
                hash_bytes(normalize_stream(self.junit)) if self.junit is not None else None
            ),
        }

    @property
    def evidence_hash(self) -> str:
        return hash_json(self._evidence_view())

    def record(self) -> dict[str, Any]:
        return {
            **self._evidence_view(),
            "stdout_sha256": hash_bytes(self.stdout),
            "stderr_sha256": hash_bytes(self.stderr),
            "report_sha256": hash_bytes(self.junit) if self.junit is not None else None,
            "duration_s": round(self.duration_s, 4),
            "evidence_hash": self.evidence_hash,
        }

    def raw_logs(self, prefix: str) -> list[tuple[str, bytes]]:
        out = [(f"{prefix}.stdout", self.stdout), (f"{prefix}.stderr", self.stderr)]
        if self.junit is not None:
            out.append((f"{prefix}.report.xml", self.junit))
        return out


class Executor(Protocol):
    """Runs ONE spec against ONE immutable revision, one repeat at a time."""

    def descriptor(self) -> dict[str, Any]: ...

    def run(self, spec: ReproductionSpec, sha: str, side: str, repeat: int) -> ExecutionRecord: ...


def _validate_side_repeat(side: str, repeat: int) -> None:
    if side not in SIDES:
        raise ValueError(f"side must be base|head, got {side!r}")
    if not (0 <= repeat <= 2):
        raise ValueError(f"repeat out of range: {repeat}")


def record_from_raw(
    raw: RawResult,
    *,
    spec: ReproductionSpec,
    sha: str,
    side: str,
    repeat: int,
    env_digest: str,
) -> ExecutionRecord:
    """Turn a sandbox RawResult into a strict ExecutionRecord."""
    _validate_side_repeat(side, repeat)
    parsed = parse_harness(raw.stdout) if not raw.timed_out else None
    truncated = raw.stdout_truncated or raw.stderr_truncated
    if parsed is None:
        status, reason, counts = (
            (ERROR, TIMEOUT, None) if raw.timed_out else (ERROR, HARNESS_ERROR, None)
        )
        return ExecutionRecord(
            side=side,
            repeat=repeat,
            sha=sha,
            argv=tuple(spec.argv),
            exit_code=None,
            timed_out=raw.timed_out,
            truncated=truncated,
            status=status,
            reason_code=reason,
            report=counts,
            stdout=raw.stdout,
            stderr=raw.stderr,
            junit=None,
            duration_s=raw.duration_s,
            env_digest=env_digest,
            backend=raw.backend,
        )
    pexit = parsed["pexit"]
    exit_code = int(pexit) if isinstance(pexit, int) else None
    junit = parsed["junit"]
    status, reason, counts = strict_outcome(
        exit_code=exit_code,
        junit=junit,
        timed_out=False,
        truncated=truncated,
        expected_module=spec.expected_module,
    )
    return ExecutionRecord(
        side=side,
        repeat=repeat,
        sha=sha,
        argv=tuple(spec.argv),
        exit_code=exit_code,
        timed_out=False,
        truncated=truncated,
        status=status,
        reason_code=reason,
        report=counts,
        stdout=parsed["pstdout"],
        stderr=parsed["pstderr"],
        junit=junit,
        duration_s=raw.duration_s,
        env_digest=env_digest,
        backend=raw.backend,
    )


class SandboxExecutor:
    """Executes specs in the existing sandbox: fresh ``git archive`` snapshot per run."""

    def __init__(self, backend: SandboxBackend, limits: SandboxLimits, repo: str | Path) -> None:
        self.backend = backend
        self.limits = limits
        self.repo = str(repo)
        self._harness = make_harness_dir()
        self._lock = threading.Lock()  # bounded concurrency: one execution at a time
        self.env_digest = hash_json(self.descriptor())

    def descriptor(self) -> dict[str, Any]:
        from dataclasses import asdict

        return {
            "executor": "sandbox",
            **self.backend.descriptor(),
            "limits": asdict(self.limits),
        }

    def cleanup(self) -> None:
        shutil.rmtree(self._harness, ignore_errors=True)

    def run(self, spec: ReproductionSpec, sha: str, side: str, repeat: int) -> ExecutionRecord:
        _validate_side_repeat(side, repeat)
        with self._lock:
            from counterproof.sandbox.tmp import sandbox_mkdtemp

            snap = sandbox_mkdtemp(f"cp_snap_{side}_")
            try:
                git_snapshot(self.repo, sha, snap)
                spec.materialize(snap)
                raw = self.backend.run(
                    self._harness, "_entry.py", spec.argv, self.limits, src_dir=snap
                )
            finally:
                shutil.rmtree(snap, ignore_errors=True)
        return record_from_raw(
            raw, spec=spec, sha=sha, side=side, repeat=repeat, env_digest=self.env_digest
        )
