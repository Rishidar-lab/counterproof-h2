"""Real base/head reproduction in the sandbox (spec §11, §12).

Each fixture candidate is executed for real, three times per side, against clean
`git archive` snapshots of the demo repository.
"""

from __future__ import annotations

import pytest
from tests.conftest import candidate_fixture

from counterproof.candidates.extract import extract_from_fixture
from counterproof.properties import load_registry
from counterproof.reproduction.engine import REPEATS, ReproductionEngine
from counterproof.sandbox.limits import SandboxLimits
from counterproof.schemas.validation import validate

pytestmark = pytest.mark.sandbox


@pytest.fixture(scope="module")
def engine(demo_repo, sandbox_backend):
    eng = ReproductionEngine(
        sandbox_backend,
        SandboxLimits(wall_timeout_s=90, cpu_time_s=45),
        demo_repo["path"],
        demo_repo["base"],
        demo_repo["head"],
        load_registry(demo_repo["path"]),
    )
    yield eng
    eng.cleanup()


def run_fixture(engine, name):
    result = engine.run(extract_from_fixture(candidate_fixture(name)))
    validate("reproduction", result.artifact)
    return result


def test_registered_security_property_reproduces_as_blocking(engine):
    res = run_fixture(engine, "authz_anonymous_write.json")
    art = res.artifact
    assert art["classification"] == "REPRODUCED_BLOCKING"
    assert art["origin"] == "PROJECT"
    assert art["differential"] == {
        "base_all_pass": True,
        "head_all_fail": True,
        "consistent": True,
        "reproduced": True,
    }
    assert len(art["base_runs"]) == len(art["head_runs"]) == REPEATS
    assert [r["outcome"] for r in art["base_runs"]] == ["PASS"] * REPEATS
    assert [r["outcome"] for r in art["head_runs"]] == ["FAIL"] * REPEATS
    assert all(r["origin"] == "PROJECT" for r in art["head_runs"])
    assert art["property_resolution"]["source"] == "REGISTRY"
    assert art["property_resolution"]["blocking"] is True
    assert art["preflight"]["passed"] is True


def test_every_run_records_hashes_and_a_stable_environment_digest(engine):
    art = run_fixture(engine, "authz_anonymous_write.json").artifact
    digests = {r["env_digest"] for r in art["base_runs"] + art["head_runs"]}
    assert len(digests) == 1, "environment digest should be stable across repeats"
    for r in art["base_runs"] + art["head_runs"]:
        assert r["stdout_hash"].startswith("sha256:")
        assert r["stderr_hash"].startswith("sha256:")
        assert r["report_hash"].startswith("sha256:")
        assert r["truncated"] is False
        assert r["duration_s"] > 0


def test_raw_logs_are_emitted_for_every_run(engine):
    res = run_fixture(engine, "authz_anonymous_write.json")
    paths = [p for p, _b in res.raw_logs]
    for side in ("base", "head"):
        for i in range(REPEATS):
            assert any(p.endswith(f"{side}-{i}.stdout") for p in paths)
            assert any(p.endswith(f"{side}-{i}.stderr") for p in paths)
            assert any(p.endswith(f"{side}-{i}.report.xml") for p in paths)


def test_unregistered_property_downgrades_to_behavioral(engine):
    art = run_fixture(engine, "behavioral_unknown_property.json").artifact
    assert art["differential"]["reproduced"] is True
    assert art["classification"] == "REPRODUCED_BEHAVIORAL"
    assert art["property_resolution"]["source"] == "DOWNGRADED"
    assert art["property_resolution"]["resolved_kind"] == "BEHAVIORAL_EXPECTATION"
    assert art["property_resolution"]["blocking"] is False


def test_forbidden_candidate_is_invalid_and_never_executed(engine):
    res = run_fixture(engine, "malformed_forbidden.json")
    art = res.artifact
    assert art["classification"] == "INVALID_CANDIDATE"
    assert art["preflight"]["passed"] is False
    assert any(
        f["construct"] in ("import", "subprocess_call") for f in art["preflight"]["findings"]
    )
    # not executed at all, so no runs and no logs
    assert art["base_runs"] == [] and art["head_runs"] == []
    assert res.raw_logs == []
    # and it claimed a REAL blocking property, which must not save it
    assert art["property_resolution"]["ref"] == "AUTH_NO_ANONYMOUS_WRITE"


def test_candidate_that_passes_both_sides_is_non_reproduced(engine):
    art = run_fixture(engine, "nonreproduced_passes_both.json").artifact
    assert art["classification"] == "NON_REPRODUCED"
    assert [r["outcome"] for r in art["base_runs"]] == ["PASS"] * REPEATS
    assert [r["outcome"] for r in art["head_runs"]] == ["PASS"] * REPEATS


def test_candidate_only_crash_is_invalid_not_project_evidence(engine):
    art = run_fixture(engine, "candidate_crash_importerror.json").artifact
    assert art["classification"] == "INVALID_CANDIDATE"
    assert art["origin"] == "CANDIDATE"
    # the crash is attributed to the candidate on every run, never to the project
    for r in art["base_runs"] + art["head_runs"]:
        assert r["origin"] == "CANDIDATE"
        assert r["outcome"] == "ERROR"


def test_reproduction_does_not_modify_the_host_repository(engine, demo_repo):
    import subprocess

    run_fixture(engine, "authz_anonymous_write.json")
    status = subprocess.run(
        ["git", "-C", demo_repo["path"], "status", "--porcelain"], capture_output=True
    ).stdout.decode()
    assert status == "", f"host repository was modified: {status!r}"
    head_now = (
        subprocess.run(["git", "-C", demo_repo["path"], "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    assert head_now == demo_repo["docs"]


def test_blocking_reproduction_is_deterministic_across_engine_runs(engine):
    """The VERDICT-RELEVANT result is reproducible across independent runs.

    Note what is deliberately NOT asserted: byte-equality of captured stdout.
    pytest embeds elapsed time in its own output ("1 failed in 0.03s"), so raw
    streams are not byte-stable across runs and Counterproof makes no such
    claim. Nothing depends on it — the verifier compares recorded hashes against
    the streams inside a single bundle, never across runs.
    """
    first = run_fixture(engine, "authz_anonymous_write.json").artifact
    second = run_fixture(engine, "authz_anonymous_write.json").artifact

    assert first["classification"] == second["classification"] == "REPRODUCED_BLOCKING"
    assert first["differential"] == second["differential"]
    assert first["origin"] == second["origin"]
    assert first["property_resolution"] == second["property_resolution"]
    for side in ("base_runs", "head_runs"):
        assert [(r["outcome"], r["origin"], r["exit_code"]) for r in first[side]] == [
            (r["outcome"], r["origin"], r["exit_code"]) for r in second[side]
        ]
    # the environment digest is stable, so the two runs are comparable at all
    assert first["base_runs"][0]["env_digest"] == second["base_runs"][0]["env_digest"]
