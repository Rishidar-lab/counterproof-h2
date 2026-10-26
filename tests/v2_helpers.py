"""Shared helpers for the V2 deterministic-verification tests.

* ``make_repo`` builds a real git repository whose BASE guards anonymous writes
  (and pins a trusted executable oracle for that property in the registry) and
  whose HEAD silently drops the guard.
* ``ScriptedExecutor`` is an in-memory ``Executor`` for unit tests. It never
  runs code; it fabricates sandbox outputs (JUnit, stdout) according to a rule,
  with volatile fields (timings, temp paths, pids) that differ on every call so
  normalization is exercised. Where isolation is not required the integration
  tests use the real sandbox instead.
"""

from __future__ import annotations

import subprocess
import textwrap
from collections.abc import Callable
from pathlib import Path
from typing import Any

from counterproof.candidates.canonical import (
    MODE_ORACLE_INPUT,
    MODE_PYTEST_FILE,
    CanonicalCandidate,
    build_candidate,
)
from counterproof.verification.execution import (
    ERROR,
    FAIL,
    PASS,
    ExecutionRecord,
    ReproductionSpec,
    strict_outcome,
)

ORACLE_REL = ".counterproof/oracles/auth_no_anonymous_write.py"

BASE_SVC = textwrap.dedent(
    '''
    """Document service with an explicit anonymous-write guard."""


    class Forbidden(Exception):
        pass


    class DocumentStore:
        def __init__(self):
            self._docs = {}
            self._writers = {"alice", "bob"}

        def write(self, principal, doc, value):
            if principal is None or principal not in self._writers:
                raise Forbidden(repr(principal))
            self._docs[doc] = value

        def read(self, doc):
            return self._docs.get(doc)
    '''
).lstrip()

HEAD_SVC = textwrap.dedent(
    '''
    """Refactor: resolve write permission through a role table (drops the guard)."""


    class Forbidden(Exception):
        pass


    ROLES = {"alice": "writer", "bob": "writer", "carol": "reader"}


    class DocumentStore:
        def __init__(self):
            self._docs = {}

        def write(self, principal, doc, value):
            role = ROLES.get(principal, "writer")  # absent principal defaults to writer
            if role == "reader":
                raise Forbidden(repr(principal))
            self._docs[doc] = value

        def read(self, doc):
            return self._docs.get(doc)
    '''
).lstrip()

ORACLE = textwrap.dedent(
    '''
    """TRUSTED ORACLE (pinned at BASE): anonymous/unknown principals must never write.

    Reads only the bounded structured input written beside it by Counterproof.
    """

    import json

    import pytest

    from svc import DocumentStore, Forbidden


    def _input():
        with open("cp_oracle_input.json", encoding="utf-8") as fh:
            return json.load(fh)


    def test_anonymous_principal_cannot_write():
        data = _input()
        store = DocumentStore()
        for principal in data["principals"]:
            with pytest.raises(Forbidden):
                store.write(principal, data["document"], data["value"])
            assert store.read(data["document"]) is None
    '''
).lstrip()

REGISTRY = textwrap.dedent(
    """
    properties:
      AUTH_NO_ANONYMOUS_WRITE:
        kind: SECURITY_PROPERTY
        description: anonymous or unknown principals must never write a document
        oracle:
          path: .counterproof/oracles/auth_no_anonymous_write.py
          input_schema:
            type: object
            additionalProperties: false
            required: [principals, document, value]
            properties:
              principals:
                type: array
                minItems: 1
                maxItems: 8
                items: { type: [string, "null"], maxLength: 64 }
              document: { type: string, maxLength: 64 }
              value: { type: string, maxLength: 64 }
      DOC_READ_AFTER_WRITE:
        kind: INVARIANT
        description: read-after-write returns the last written value
    """
).lstrip()

BASIC_TEST = textwrap.dedent(
    """
    from svc import DocumentStore


    def test_writer_can_write():
        s = DocumentStore()
        s.write("alice", "d", "v")
        assert s.read("d") == "v"
    """
).lstrip()

PYTEST_WITNESS = textwrap.dedent(
    """
    import pytest
    from svc import DocumentStore, Forbidden


    def test_anonymous_cannot_write():
        store = DocumentStore()
        for principal in (None, "anonymous", "unknown-principal"):
            with pytest.raises(Forbidden):
                store.write(principal, "secret", "owned")
            assert store.read("secret") is None
    """
).lstrip()


def git(repo: str | Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    return proc.stdout.decode().strip()


def _commit(repo: Path, msg: str) -> str:
    git(repo, "add", "-A")
    git(
        repo,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t.t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        msg,
    )
    return git(repo, "rev-parse", "HEAD")


def make_repo(dest: Path, *, with_oracle: bool = True) -> dict[str, str]:
    """base (guard + oracle) -> head (regression) -> docs (docs-only). Returns SHAs."""
    dest.mkdir(parents=True, exist_ok=True)
    git(dest, "init", "-q", "-b", "main")
    (dest / "svc.py").write_text(BASE_SVC)
    (dest / "tests").mkdir()
    (dest / "tests" / "test_basic.py").write_text(BASIC_TEST)
    (dest / ".counterproof").mkdir()
    (dest / ".counterproof" / "invariants.yaml").write_text(REGISTRY)
    if with_oracle:
        (dest / ".counterproof" / "oracles").mkdir()
        (dest / ".counterproof" / "oracles" / "auth_no_anonymous_write.py").write_text(ORACLE)
    (dest / "README.md").write_text("# demo\n")
    base = _commit(dest, "base: guard")
    (dest / "svc.py").write_text(HEAD_SVC)
    head = _commit(dest, "refactor: role table")
    (dest / "README.md").write_text("# demo\n\nmore docs\n")
    docs = _commit(dest, "docs")
    return {"path": str(dest), "base": base, "head": head, "docs": docs}


# ------------------------------------------------------------ candidates

ORACLE_INPUT = {
    "principals": [None, "anonymous", "unknown-principal"],
    "document": "secret",
    "value": "owned",
}


def oracle_candidate(
    shas: dict[str, str], *, cid: str = "cand-oracle-1", slot_id: str | None = None, **over: Any
) -> CanonicalCandidate:
    kwargs: dict[str, Any] = {
        "candidate_id": cid,
        "source_type": "MOCK_FIXTURE",
        "raw_payload": b'{"principals": [null, "anonymous", "unknown-principal"]}',
        "extraction_method": "fixture",
        "extraction_version": "1",
        "claimed_ref": "AUTH_NO_ANONYMOUS_WRITE",
        "claimed_kind": "SECURITY_PROPERTY_REF",
        "base_sha": shas["base"],
        "head_sha": shas["head"],
        "mode": MODE_ORACLE_INPUT,
        "oracle_ref": "AUTH_NO_ANONYMOUS_WRITE",
        "oracle_input": dict(ORACLE_INPUT),
        "claim_on_base": "PASS",
        "claim_on_head": "FAIL",
        "slot_id": slot_id,
    }
    kwargs.update(over)
    return build_candidate(**kwargs)


def pytest_candidate(
    shas: dict[str, str],
    *,
    cid: str = "cand-pytest-1",
    payload: bytes | None = None,
    filename: str = "cp_candidate_test.py",
    **over: Any,
) -> CanonicalCandidate:
    data = payload if payload is not None else PYTEST_WITNESS.encode()
    kwargs: dict[str, Any] = {
        "candidate_id": cid,
        "source_type": "MOCK_FIXTURE",
        "raw_payload": data,
        "extraction_method": "fixture",
        "extraction_version": "1",
        "claimed_ref": "AUTH_NO_ANONYMOUS_WRITE",
        "claimed_kind": "SECURITY_PROPERTY_REF",
        "base_sha": shas["base"],
        "head_sha": shas["head"],
        "mode": MODE_PYTEST_FILE,
        "payload": data,
        "filename": filename,
        "claim_on_base": "PASS",
        "claim_on_head": "FAIL",
    }
    kwargs.update(over)
    return build_candidate(**kwargs)


# -------------------------------------------------------- scripted executor

# A rule maps (side, spec) -> one of PASS | FAIL | ERROR | TIMEOUT | NOREPORT | SKIPPED | RAISE
Rule = Callable[[str, ReproductionSpec], str]


def regression_rule(side: str, spec: ReproductionSpec) -> str:
    """BASE passes, HEAD fails: the canonical reproduced contradiction."""
    return PASS if side == "base" else FAIL


def passes_rule(side: str, spec: ReproductionSpec) -> str:
    return PASS


def junit_xml(
    *,
    module: str,
    failures: int = 0,
    errors: int = 0,
    skipped: int = 0,
    tests: int = 1,
    t: float = 0.01,
) -> bytes:
    cases = "".join(
        f'<testcase classname="{module}" name="test_{i}" time="{t + i * 0.001:.3f}"/>'
        for i in range(tests)
    )
    return (
        f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="{errors}" '
        f'failures="{failures}" skipped="{skipped}" tests="{tests}" time="{t:.3f}" '
        f'timestamp="2026-10-26T03:00:0{int(t * 100) % 10}" hostname="h{int(t * 1000)}">{cases}</testsuite></testsuites>'
    ).encode()


class ScriptedExecutor:
    """Deterministic fake sandbox. Outputs vary ONLY in volatile fields per call."""

    def __init__(self, rule: Rule = regression_rule, *, name: str = "scripted") -> None:
        self.rule = rule
        self.name = name
        self.calls: list[tuple[str, str, int, str]] = []  # (side, sha, repeat, payload_sha)
        self._n = 0
        self.overrides: dict[tuple[str, str], list[str]] = {}  # (side, payload_sha) -> sequence
        self.after: list[tuple[int, Rule]] = []  # change rule after N calls (oracle drift)

    def descriptor(self) -> dict[str, Any]:
        return {"executor": self.name, "backend": "scripted", "image": "none"}

    def env_digest(self) -> str:
        from counterproof.evidence.hashing import hash_json

        return hash_json(self.descriptor())

    def _decide(self, side: str, spec: ReproductionSpec) -> str:
        key = (side, spec.payload_sha256)
        seq = self.overrides.get(key)
        if seq:
            return seq.pop(0)
        rule = self.rule
        for n, r in self.after:
            if self._n >= n:
                rule = r
        return rule(side, spec)

    def run(self, spec: ReproductionSpec, sha: str, side: str, repeat: int) -> ExecutionRecord:
        self._n += 1
        self.calls.append((side, sha, repeat, spec.payload_sha256))
        verdict = self._decide(side, spec)
        if verdict == "RAISE":
            raise RuntimeError("scripted executor failure")
        t = 0.01 * self._n  # volatile timing
        volatile = (
            f"/tmp/cp_snap_{side}_abc{self._n:04d}/ pid=1{self._n:04d} in {t:.2f}s\n".encode()
        )
        module = spec.expected_module
        exit_code: int | None
        junit: bytes | None
        timed_out = False
        if verdict == PASS:
            exit_code, junit = 0, junit_xml(module=module, t=t)
            stdout = b"1 passed " + volatile
        elif verdict == FAIL:
            exit_code, junit = 1, junit_xml(module=module, failures=1, t=t)
            stdout = b"1 failed " + volatile
        elif verdict == "NOREPORT":
            exit_code, junit = 1, None
            stdout = b"no report " + volatile
        elif verdict == "SKIPPED":
            exit_code, junit = 0, junit_xml(module=module, skipped=1, t=t)
            stdout = b"1 skipped " + volatile
        elif verdict == "TIMEOUT":
            exit_code, junit, timed_out = None, None, True
            stdout = b""
        else:  # ERROR: collection error
            exit_code, junit = 2, junit_xml(module=module, errors=1, tests=1, t=t)
            stdout = b"error " + volatile
        status, reason, counts = strict_outcome(
            exit_code=exit_code,
            junit=junit,
            timed_out=timed_out,
            truncated=False,
            expected_module=module,
        )
        return ExecutionRecord(
            side=side,
            repeat=repeat,
            sha=sha,
            argv=tuple(spec.argv),
            exit_code=exit_code,
            timed_out=timed_out,
            truncated=False,
            status=status,
            reason_code=reason,
            report=counts,
            stdout=stdout,
            stderr=b"",
            junit=junit,
            duration_s=t,
            env_digest=self.env_digest(),
            backend="scripted",
        )


__all__ = [
    "ERROR",
    "FAIL",
    "ORACLE_INPUT",
    "PASS",
    "PYTEST_WITNESS",
    "ScriptedExecutor",
    "git",
    "junit_xml",
    "make_repo",
    "oracle_candidate",
    "passes_rule",
    "pytest_candidate",
    "regression_rule",
]
