"""Local-check registry and orchestration (spec §7).

Phase 1 executes pytest for real, inside the sandbox, against clean snapshots of
base and head. mypy and ruff are DETECTION HOOKS ONLY: Counterproof detects
whether the target configures them and says so, and never reports a PASS for a
tool it did not run.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

from counterproof.local import pytest_check
from counterproof.local.base import ERROR, NOT_APPLICABLE, ExecOutcome, check_record
from counterproof.policy.loader import PolicyModel
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxBackend
from counterproof.sandbox.workspace import git_snapshot, make_harness_dir, parse_harness
from counterproof.schemas.validation import validate

DETECTION_ONLY_NOTE = (
    "{tool} is configured by the target repository but was NOT executed in Phase 1 "
    "(the sandbox image provides pytest only). This is a detection hook, not a result: "
    "it is explicitly not a PASS."
)


def _tree_files(repo: str, sha: str) -> list[str]:
    out = subprocess.run(
        ["git", "-C", repo, "ls-tree", "-r", "--name-only", sha], capture_output=True
    )
    if out.returncode != 0:
        return []
    return out.stdout.decode("utf-8", "replace").splitlines()


def _file_at(repo: str, sha: str, path: str) -> bytes | None:
    out = subprocess.run(["git", "-C", repo, "show", f"{sha}:{path}"], capture_output=True)
    return out.stdout if out.returncode == 0 else None


def detect_test_suite(repo: str, sha: str) -> bool:
    files = _tree_files(repo, sha)
    for f in files:
        base = f.rsplit("/", 1)[-1]
        if base.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py")):
            return True
    return any(f.startswith("tests/") for f in files)


def detect_mypy(repo: str, sha: str) -> bool:
    files = set(_tree_files(repo, sha))
    if {"mypy.ini", ".mypy.ini"} & files:
        return True
    sc = _file_at(repo, sha, "setup.cfg")
    if sc and b"[mypy]" in sc:
        return True
    pp = _file_at(repo, sha, "pyproject.toml")
    return bool(pp and b"[tool.mypy]" in pp)


def detect_ruff(repo: str, sha: str) -> bool:
    files = set(_tree_files(repo, sha))
    if {"ruff.toml", ".ruff.toml"} & files:
        return True
    pp = _file_at(repo, sha, "pyproject.toml")
    return bool(pp and b"[tool.ruff]" in pp)


class SandboxSuiteRunner:
    """Runs the target repository's own pytest suite at a commit, in the sandbox."""

    def __init__(self, backend: SandboxBackend, limits: SandboxLimits, repo: str) -> None:
        self.backend = backend
        self.limits = limits
        self.repo = repo
        self._harness = make_harness_dir()
        self.logs: list[tuple[str, bytes]] = []

    def cleanup(self) -> None:
        shutil.rmtree(self._harness, ignore_errors=True)

    def run_suite(self, sha: str) -> ExecOutcome:
        from counterproof.sandbox.tmp import sandbox_mkdtemp

        snap = sandbox_mkdtemp("cp_suite_")
        try:
            git_snapshot(self.repo, sha, snap)
            raw = self.backend.run(
                self._harness,
                "_entry.py",
                ["pytest", "/src", "/work", "."],
                self.limits,
                src_dir=snap,
            )
        finally:
            shutil.rmtree(snap, ignore_errors=True)

        truncated = raw.stdout_truncated or raw.stderr_truncated
        if raw.timed_out:
            return ExecOutcome(True, None, True, raw.duration_s, b"", raw.stderr, None, truncated)

        parsed = parse_harness(raw.stdout)
        if parsed is None:
            return ExecOutcome(
                False, None, False, raw.duration_s, raw.stdout, raw.stderr, None, truncated
            )

        outcome = ExecOutcome(
            True,
            parsed["pexit"],
            False,
            raw.duration_s,
            parsed["pstdout"],
            parsed["pstderr"],
            parsed["junit"],
            truncated,
        )
        tag = f"local/pytest-{sha[:12]}"
        self.logs.append((f"{tag}.stdout", outcome.pstdout))
        self.logs.append((f"{tag}.stderr", outcome.pstderr))
        if outcome.junit:
            self.logs.append((f"{tag}.report.xml", outcome.junit))
        return outcome


def run_local_checks(
    policy: PolicyModel,
    repo: str,
    base_sha: str,
    head_sha: str,
    runner: Any,
) -> tuple[dict[str, Any], list[tuple[str, bytes]]]:
    checks: list[dict[str, Any]] = []

    pcfg = policy.local_checks.get("pytest")
    if pcfg is not None:
        checks.append(
            pytest_check.evaluate(
                runner,
                head_sha,
                base_sha,
                required=pcfg.required,
                applicable=detect_test_suite(repo, head_sha),
            )
        )

    for tool, detector in (("mypy", detect_mypy), ("ruff", detect_ruff)):
        cfg = policy.local_checks.get(tool)
        if cfg is None:
            continue
        if detector(repo, head_sha):
            checks.append(
                check_record(
                    tool,
                    cfg.required,
                    True,
                    ERROR,
                    None,
                    None,
                    DETECTION_ONLY_NOTE.format(tool=tool),
                )
            )
        else:
            checks.append(
                check_record(
                    tool,
                    cfg.required,
                    False,
                    NOT_APPLICABLE,
                    None,
                    None,
                    f"target repository does not configure {tool}",
                )
            )

    artifact = {"schema_version": "1", "checks": checks}
    validate("local-check", artifact)
    return artifact, list(getattr(runner, "logs", []))
