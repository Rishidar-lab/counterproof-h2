"""Both sandbox backends execute the harness equivalently (spec §10)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from counterproof.sandbox.classify_origin import classify_run
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.tmp import sandbox_mkdtemp
from counterproof.sandbox.workspace import make_harness_dir, parse_harness

pytestmark = pytest.mark.sandbox

LIMITS = SandboxLimits(wall_timeout_s=90, cpu_time_s=45)


@pytest.fixture(params=["docker", "bubblewrap"])
def backend(request):
    from counterproof.sandbox.runner import BubblewrapBackend, DockerBackend

    b = DockerBackend() if request.param == "docker" else BubblewrapBackend()
    ok, why = b.available()
    if not ok:
        pytest.skip(f"{request.param} unavailable: {why}")
    return b


@pytest.fixture
def harness():
    d = make_harness_dir()
    yield d
    shutil.rmtree(d, ignore_errors=True)


def make_src(body: str) -> str:
    d = sandbox_mkdtemp("cp_src_")
    (Path(d) / "cp_candidate_test.py").write_text(body, encoding="utf-8")
    return d


def run_pytest(backend, harness, body):
    src = make_src(body)
    try:
        raw = backend.run(
            harness,
            "_entry.py",
            ["pytest", "/src", "/work", "cp_candidate_test.py"],
            LIMITS,
            src_dir=src,
        )
    finally:
        shutil.rmtree(src, ignore_errors=True)
    return raw


def test_harness_emits_one_parseable_json_document(backend, harness):
    raw = run_pytest(backend, harness, "def test_ok():\n    assert True\n")
    doc = parse_harness(raw.stdout)
    assert doc is not None, f"stdout={raw.stdout[:300]!r} stderr={raw.stderr[:300]!r}"
    assert doc["pexit"] == 0
    assert doc["junit"] is not None
    assert raw.timed_out is False


def test_passing_test_classifies_as_pass(backend, harness):
    outcome = classify_run(run_pytest(backend, harness, "def test_ok():\n    assert True\n"))
    assert (outcome.outcome, outcome.origin) == ("PASS", "NONE")


def test_failing_assertion_classifies_as_project_attributable_fail(backend, harness):
    outcome = classify_run(run_pytest(backend, harness, "def test_bad():\n    assert 1 == 2\n"))
    assert (outcome.outcome, outcome.origin) == ("FAIL", "PROJECT")
    assert outcome.junit_counts["failures"] == 1


def test_import_error_classifies_as_candidate_origin(backend, harness):
    outcome = classify_run(
        run_pytest(backend, harness, "import nope_not_a_module\n\ndef test_x():\n    pass\n")
    )
    assert outcome.origin == "CANDIDATE"
    assert outcome.outcome == "ERROR"


def test_no_tests_collected_is_candidate_origin(backend, harness):
    outcome = classify_run(run_pytest(backend, harness, "x = 1  # no tests here\n"))
    assert (outcome.outcome, outcome.origin) == ("ERROR", "CANDIDATE")


def test_candidate_can_import_the_snapshot_source(backend, harness):
    """The injected test must be able to import the target repo's modules."""
    src = sandbox_mkdtemp("cp_src_")
    try:
        (Path(src) / "conftest.py").write_text("")
        (Path(src) / "mymod.py").write_text("VALUE = 41\n")
        (Path(src) / "cp_candidate_test.py").write_text(
            "from mymod import VALUE\n\ndef test_value():\n    assert VALUE == 41\n"
        )
        raw = backend.run(
            harness,
            "_entry.py",
            ["pytest", "/src", "/work", "cp_candidate_test.py"],
            LIMITS,
            src_dir=src,
        )
    finally:
        shutil.rmtree(src, ignore_errors=True)
    outcome = classify_run(raw)
    assert outcome.outcome == "PASS", f"{raw.stdout[:400]!r}"


def test_both_backends_report_a_descriptor_and_availability(backend):
    ok, why = backend.available()
    assert ok is True and why == ""
    assert backend.descriptor()["backend"] == backend.name
