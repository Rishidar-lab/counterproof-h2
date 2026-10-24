"""Local-check semantics (spec §7).

Driven through a fake suite runner so FAIL vs FAIL_PREEXISTING vs ERROR is tested
deterministically, without a sandbox.
"""

from __future__ import annotations

import subprocess

import pytest

from counterproof.local import pytest_check
from counterproof.local.base import ExecOutcome
from counterproof.local.pytest_check import failing_testcases
from counterproof.local.registry import (
    detect_mypy,
    detect_ruff,
    detect_test_suite,
    run_local_checks,
)
from counterproof.schemas.validation import validate

HEAD = "h" * 40
BASE = "b" * 40


def oc(exit_code=0, junit=None, harness_ok=True, timed_out=False) -> ExecOutcome:
    return ExecOutcome(harness_ok, exit_code, timed_out, 0.1, b"stdout", b"stderr", junit, False)


def junit_with(failing=(), errors=()) -> bytes:
    cases = "".join(
        f'<testcase classname="{c}" name="{n}"><failure/></testcase>' for c, n in failing
    )
    cases += "".join(f'<testcase classname="{c}" name="{n}"><error/></testcase>' for c, n in errors)
    total = len(failing) + len(errors)
    return (
        f'<testsuites><testsuite tests="{total}" failures="{len(failing)}" '
        f'errors="{len(errors)}" skipped="0">{cases}</testsuite></testsuites>'
    ).encode()


class FakeRunner:
    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    def run_suite(self, sha):
        self.calls.append(sha)
        return self.outcomes[sha]


def evaluate(outcomes, *, applicable=True, required=True):
    runner = FakeRunner(outcomes)
    rec = pytest_check.evaluate(runner, HEAD, BASE, required=required, applicable=applicable)
    return rec, runner


# ---------------------------------------------------------------- statuses


def test_not_applicable_when_no_suite_detected():
    rec, runner = evaluate({}, applicable=False)
    assert rec["status"] == "NOT_APPLICABLE"
    assert runner.calls == []
    assert rec["head"] is None


def test_pass_does_not_run_base():
    rec, runner = evaluate({HEAD: oc(0)})
    assert rec["status"] == "PASS"
    assert runner.calls == [HEAD]
    assert rec["base"] is None


def test_new_failure_at_head_is_patch_attributable_fail():
    rec, runner = evaluate(
        {
            HEAD: oc(1, junit_with(failing=[("t", "test_broken")])),
            BASE: oc(0, junit_with()),
        }
    )
    assert rec["status"] == "FAIL"
    assert runner.calls == [HEAD, BASE]
    assert "test_broken" in rec["note"]


def test_identical_failures_at_base_are_preexisting():
    j = junit_with(failing=[("t", "test_already_broken")])
    rec, _ = evaluate({HEAD: oc(1, j), BASE: oc(1, j)})
    assert rec["status"] == "FAIL_PREEXISTING"
    assert "human judgement" in rec["note"]


def test_a_new_failure_alongside_a_preexisting_one_is_still_fail():
    rec, _ = evaluate(
        {
            HEAD: oc(1, junit_with(failing=[("t", "test_old"), ("t", "test_new")])),
            BASE: oc(1, junit_with(failing=[("t", "test_old")])),
        }
    )
    assert rec["status"] == "FAIL"
    assert "test_new" in rec["note"]
    assert "test_old" not in rec["note"]


def test_no_tests_collected_is_not_applicable():
    rec, _ = evaluate({HEAD: oc(5)})
    assert rec["status"] == "NOT_APPLICABLE"


@pytest.mark.parametrize("code", [2, 3, 4])
def test_non_failure_exit_codes_are_tool_errors(code):
    rec, _ = evaluate({HEAD: oc(code)})
    assert rec["status"] == "ERROR"


def test_harness_failure_is_error_and_not_patch_evidence():
    rec, _ = evaluate({HEAD: oc(None, harness_ok=False)})
    assert rec["status"] == "ERROR"
    assert "infrastructure failure is not evidence about the patch" in rec["note"]


def test_timeout_is_error_and_not_attributed():
    rec, _ = evaluate({HEAD: oc(None, timed_out=True)})
    assert rec["status"] == "ERROR"
    assert "not attributed to the patch" in rec["note"]


def test_indeterminate_base_prevents_attribution():
    rec, _ = evaluate(
        {
            HEAD: oc(1, junit_with(failing=[("t", "x")])),
            BASE: oc(None, harness_ok=False),
        }
    )
    assert rec["status"] == "ERROR"
    assert "cannot attribute" in rec["note"]


def test_exec_records_hash_raw_streams():
    rec, _ = evaluate({HEAD: oc(0)})
    assert rec["head"]["stdout_hash"].startswith("sha256:")
    assert rec["head"]["stderr_hash"].startswith("sha256:")
    assert rec["head"]["truncated"] is False


# ------------------------------------------------------- junit extraction


def test_failing_testcases_collects_failures_and_errors():
    j = junit_with(failing=[("a", "t1")], errors=[("b", "t2")])
    assert failing_testcases(j) == {"a::t1", "b::t2"}


def test_failing_testcases_on_garbage_is_empty():
    assert failing_testcases(b"not xml") == set()
    assert failing_testcases(None) == set()


# ------------------------------------------------------------- detection


def test_detects_the_demo_repos_suite(demo_repo):
    assert detect_test_suite(demo_repo["path"], demo_repo["head"]) is True
    assert detect_mypy(demo_repo["path"], demo_repo["head"]) is False
    assert detect_ruff(demo_repo["path"], demo_repo["head"]) is False


@pytest.fixture
def repo_with_tool_config(tmp_path):
    d = tmp_path / "cfg"
    d.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@t.t"], ["config", "user.name", "t"]):
        subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True)
    (d / "pyproject.toml").write_text(
        "[tool.mypy]\nstrict = true\n\n[tool.ruff]\nline-length = 100\n"
    )
    subprocess.run(["git", "-C", str(d), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(d), "commit", "-q", "-m", "cfg"], check=True, capture_output=True
    )
    sha = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    return str(d), sha


def test_configured_typechecker_and_linter_are_detected(repo_with_tool_config):
    path, sha = repo_with_tool_config
    assert detect_mypy(path, sha) is True
    assert detect_ruff(path, sha) is True


def test_configured_but_unexecuted_tools_never_report_pass(policy, repo_with_tool_config):
    """Phase 1 does not run mypy/ruff. It must say so, not claim success."""
    path, sha = repo_with_tool_config
    runner = FakeRunner({sha: oc(5)})
    artifact, _logs = run_local_checks(policy, path, sha, sha, runner)
    validate("local-check", artifact)
    by_tool = {c["tool"]: c for c in artifact["checks"]}
    for tool in ("mypy", "ruff"):
        assert by_tool[tool]["status"] == "ERROR"
        assert by_tool[tool]["status"] != "PASS"
        assert "not a PASS" in by_tool[tool]["note"]
        assert by_tool[tool]["applicable"] is True


def test_unconfigured_tools_are_not_applicable(policy, demo_repo):
    runner = FakeRunner({demo_repo["head"]: oc(0)})
    artifact, _logs = run_local_checks(
        policy, demo_repo["path"], demo_repo["base"], demo_repo["head"], runner
    )
    validate("local-check", artifact)
    by_tool = {c["tool"]: c for c in artifact["checks"]}
    assert by_tool["pytest"]["status"] == "PASS"
    assert by_tool["mypy"]["status"] == "NOT_APPLICABLE"
    assert by_tool["ruff"]["status"] == "NOT_APPLICABLE"
