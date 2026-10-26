"""V2 deterministic verification against the REAL sandbox (ARCHITECTURE_SPEC §10–§12).

A trusted oracle pinned at BASE, fed structured input, reproduces the
anonymous-write regression on exact BASE/HEAD snapshots; a purchased-style
pytest file reproduces it only as behavioural (HOLD). Bounded minimization
and expansion run against the sandbox with small budgets.
"""

from __future__ import annotations

import json

import pytest
from tests.v2_helpers import make_repo, oracle_candidate, pytest_candidate

from counterproof.evidence import dag as G
from counterproof.evidence.store import disk_resolver
from counterproof.identity.revision import identify
from counterproof.sandbox.limits import SandboxLimits
from counterproof.verification.execution import SandboxExecutor
from counterproof.verification.expand import ExpansionBudget
from counterproof.verification.minimize import ReductionBudget
from counterproof.verification.orchestrator import (
    DAG_PATH,
    VerificationPlan,
    Verifier,
    freeze_inputs,
    recompute_decision,
)

pytestmark = pytest.mark.sandbox


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    return make_repo(tmp_path_factory.mktemp("v2repo"))


@pytest.fixture(scope="module")
def executor(repo, sandbox_backend):
    ex = SandboxExecutor(
        sandbox_backend, SandboxLimits(wall_timeout_s=90, cpu_time_s=45), repo["path"]
    )
    yield ex
    ex.cleanup()


def _run(repo, executor, candidates, plan):
    ident = identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    frozen = freeze_inputs(repo["path"], ident, executor=executor, run_id="sbx-1")
    return Verifier(repo["path"], frozen, executor, plan).run(candidates)


def test_trusted_oracle_input_reproduces_blocking_regression_and_rejects(repo, executor, tmp_path):
    plan = VerificationPlan(
        reduction_budget=ReductionBudget(max_trials=1, max_seconds=120),
        expansion_budget=ExpansionBudget(max_variants=1, max_seconds=120),
    )
    res = _run(repo, executor, [oracle_candidate(repo)], plan)
    rep = res.reproductions[0]
    assert [e.status for e in rep.executions if e.side == "base"] == ["PASS"] * 3
    assert [e.status for e in rep.executions if e.side == "head"] == ["FAIL"] * 3
    assert all(e.reason_code in ("ALL_PASSED", "ASSERTION_FAILURE") for e in rep.executions)
    assert rep.classification == "REPRODUCED_CONTRADICTION"
    assert rep.disposition == "REPRODUCED_BLOCKING"
    assert rep.binding.source == "REGISTRY_BASE" and rep.binding.blocking
    assert res.verdict == "REJECT"
    # the same oracle bytes ran on both sides; the candidate supplied only input
    assert {e.argv for e in rep.executions} == {("pytest", "/src", "/work", "cp_oracle_test.py")}
    assert rep.spec.test_bytes == rep.binding.oracle_bytes
    # bounded enrichment executed and was recorded (accepted or not)
    red = res.reductions[0]
    assert red.trials_executed <= 2 and red.original_sha256 == oracle_candidate(repo).payload_sha256
    exp = res.expansions[0]
    assert exp.counts()["executed"] + exp.counts()["errors"] == 1
    # sealed DAG verifies from disk and the decision recomputes
    out = res.write(tmp_path / "out")
    graph = json.loads((out / DAG_PATH).read_bytes())
    rc = recompute_decision(graph, disk_resolver(out), plan=VerificationPlan(), binding_findings=[])
    assert rc.dag.status == G.VERIFIED and rc.authorizes and rc.stored_decision == "REJECT"
    # raw streams are retained next to their normalized hashes
    stdout_path = next(n for n in graph["nodes"] if n["type"] == "EXECUTION")["payload"]["raw"][
        "stdout"
    ]
    assert (out / stdout_path).is_file()


def test_pytest_file_candidate_is_behavioural_hold(repo, executor):
    plan = VerificationPlan(minimize=False, expand=False)
    res = _run(repo, executor, [pytest_candidate(repo)], plan)
    rep = res.reproductions[0]
    assert rep.classification == "REPRODUCED_CONTRADICTION"
    assert rep.disposition == "REPRODUCED_BEHAVIORAL"
    assert res.verdict == "HOLD"
    assert any(r["code"] == "REPRODUCED_BEHAVIORAL" for r in res.decision.reasons)


def test_host_repository_is_untouched(repo):
    import subprocess

    status = subprocess.run(
        ["git", "-C", repo["path"], "status", "--porcelain"], capture_output=True
    )
    assert status.stdout.decode() == ""
