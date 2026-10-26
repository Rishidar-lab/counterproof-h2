"""F1 Tasks 3, 4, 10 — strict differential, deterministic evidence, execution bounds."""

from __future__ import annotations

import pytest
from tests.v2_helpers import (
    ScriptedExecutor,
    junit_xml,
    make_repo,
    oracle_candidate,
    pytest_candidate,
    regression_rule,
)

from counterproof.identity.revision import identify
from counterproof.verification import differential as D
from counterproof.verification import execution as X
from counterproof.verification.oracles import bind, load_base_registry
from counterproof.verification.orchestrator import freeze_inputs
from counterproof.verification.reproducer import (
    NON_SPECIFIC,
    NOT_CONTRADICTED,
    REPRODUCED_BEHAVIORAL,
    REPRODUCED_BLOCKING,
    SUPPORTIVE,
    UNRESOLVED,
    DifferentialVerifier,
)

# ------------------------------------------------------------- Task 3


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        ("PASS", "FAIL", D.REPRODUCED_CONTRADICTION),
        ("PASS", "PASS", D.NO_CONTRADICTION),
        ("FAIL", "FAIL", D.NON_SPECIFIC_FAILURE),
        ("FAIL", "PASS", D.SUPPORTIVE_PATCH_EVIDENCE),
        ("ERROR", "FAIL", D.REPRODUCTION_ERROR),
        ("PASS", "ERROR", D.REPRODUCTION_ERROR),
    ],
)
def test_pair_classification_covers_all_five_classes(base, head, expected):
    assert D.classify_statuses(base, head) == expected


def test_task_labels_map_explicitly_onto_canonical_outcomes():
    assert D.DIFFERENTIAL_ALIASES["BASE_PASS_HEAD_FAIL"] == D.REPRODUCED_CONTRADICTION
    assert D.DIFFERENTIAL_ALIASES["BASE_PASS_HEAD_PASS"] == D.NO_CONTRADICTION
    assert D.DIFFERENTIAL_ALIASES["BASE_FAIL_HEAD_FAIL"] == D.NON_SPECIFIC_FAILURE
    assert D.DIFFERENTIAL_ALIASES["BASE_FAIL_HEAD_PASS"] == D.SUPPORTIVE_PATCH_EVIDENCE
    assert D.DIFFERENTIAL_ALIASES["NOT_REPRODUCED"] == D.REPRODUCTION_ERROR
    assert set(D.DIFFERENTIAL_ALIASES.values()) == D.OUTCOMES


def test_strict_aggregate_requires_exactly_three_identical_complete_pairs():
    r = D.aggregate_strict(["PASS"] * 3, ["FAIL"] * 3)
    assert (r.outcome, r.stable, r.complete) == (D.REPRODUCED_CONTRADICTION, True, True)
    assert r.reason_codes == [D.R_STABLE]

    short = D.aggregate_strict(["PASS"] * 3, ["FAIL"] * 2)  # no min() truncation
    assert short.outcome == D.REPRODUCTION_ERROR and not short.complete
    assert D.R_REPEAT_COUNT in short.reason_codes

    mixed = D.aggregate_strict(["PASS"] * 3, ["FAIL", "PASS", "FAIL"])  # no majority vote
    assert mixed.outcome == D.REPRODUCTION_ERROR and not mixed.stable
    assert D.R_MIXED in mixed.reason_codes

    err = D.aggregate_strict(["PASS", "ERROR", "PASS"], ["FAIL"] * 3)
    assert err.outcome == D.REPRODUCTION_ERROR
    assert D.R_PAIR_ERROR in err.reason_codes

    empty = D.aggregate_strict([], [])
    assert empty.outcome == D.REPRODUCTION_ERROR and not empty.complete


# ------------------------------------------------------- strict outcomes


def so(**kw):
    kw.setdefault("timed_out", False)
    kw.setdefault("truncated", False)
    kw.setdefault("expected_module", "m")
    return X.strict_outcome(**kw)[:2]


def test_strict_outcome_rules():
    assert so(exit_code=0, junit=junit_xml(module="m")) == (X.PASS, X.ALL_PASSED)
    assert so(exit_code=1, junit=junit_xml(module="m", failures=1)) == (X.FAIL, X.ASSERTION_FAILURE)
    # exit 0 without positive evidence is NOT a pass
    assert so(exit_code=0, junit=None) == (X.ERROR, X.NO_REPORT)
    assert so(exit_code=0, junit=junit_xml(module="m", tests=0)) == (X.ERROR, X.NO_TESTS_COLLECTED)
    assert so(exit_code=0, junit=junit_xml(module="m", skipped=1)) == (X.ERROR, X.ALL_SKIPPED)
    # exit 1 without a report is NOT a proven project failure
    assert so(exit_code=1, junit=None) == (X.ERROR, X.NO_REPORT)
    # report/exit disagreement is an error, never evidence
    assert so(exit_code=0, junit=junit_xml(module="m", failures=1)) == (
        X.ERROR,
        X.REPORT_EXIT_MISMATCH,
    )
    assert so(exit_code=1, junit=junit_xml(module="m")) == (X.ERROR, X.REPORT_EXIT_MISMATCH)
    assert so(exit_code=2, junit=junit_xml(module="m", errors=1)) == (
        X.ERROR,
        X.COLLECTION_OR_SETUP_ERROR,
    )
    # the executed tests must belong to the expected module (the trusted oracle)
    assert so(exit_code=0, junit=junit_xml(module="other")) == (X.ERROR, X.UNEXPECTED_TEST_IDENTITY)
    assert so(exit_code=0, junit=junit_xml(module="m"), timed_out=True) == (X.ERROR, X.TIMEOUT)
    assert so(exit_code=0, junit=junit_xml(module="m"), truncated=True) == (
        X.ERROR,
        X.OUTPUT_TRUNCATED,
    )
    assert so(exit_code=None, junit=junit_xml(module="m")) == (X.ERROR, X.NO_EXIT_CODE)
    assert so(exit_code=3, junit=junit_xml(module="m")) == (X.ERROR, "TOOL_EXIT_3")


# ---------------------------------------------------------------- Task 4


def test_normalization_strips_volatile_fields_only():
    a = b"1 failed in 0.03s /tmp/cp_snap_head_abc1/x.py pid=4242 2026-10-26T03:00:01Z 0xdeadbeef"
    b = b"1 failed in 1.97s /tmp/cp_snap_head_zzz9/x.py pid=7 2026-10-27T13:59:59Z 0x7fff1234"
    assert X.normalize_stream(a) == X.normalize_stream(b)
    assert X.normalize_stream(b"1 failed") != X.normalize_stream(b"2 failed")
    j1 = junit_xml(module="m", failures=1, t=0.01)
    j2 = junit_xml(module="m", failures=1, t=0.09)
    assert j1 != j2 and X.normalize_stream(j1) == X.normalize_stream(j2)


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    return make_repo(tmp_path_factory.mktemp("repo"))


@pytest.fixture
def ctx(repo):
    ident = identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    ex = ScriptedExecutor()
    frozen = freeze_inputs(
        repo["path"], ident, executor=ex, run_id="run-1", started_at="2026-10-26T00:00:00Z"
    )
    return frozen, ex


def _bind(repo, cand):
    reg = load_base_registry(repo["path"], repo["base"])
    return bind(
        repo["path"],
        reg,
        claimed_ref=cand.claimed_ref,
        claimed_kind=cand.claimed_kind,
        mode=cand.mode,
        oracle_ref=cand.oracle_ref,
    )


def test_equivalent_runs_produce_identical_evidence_hashes(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo)
    binding = _bind(repo, cand)
    v = DifferentialVerifier(ex, frozen.context)
    first = v.reproduce(cand, binding)
    second = v.reproduce(cand, binding)
    # raw streams differ (timings, temp paths, pids) ...
    assert [e.stdout for e in first.executions] != [e.stdout for e in second.executions]
    assert [e.record()["stdout_sha256"] for e in first.executions] != [
        e.record()["stdout_sha256"] for e in second.executions
    ]
    # ... but every evidence hash is identical
    assert [e.evidence_hash for e in first.executions] == [
        e.evidence_hash for e in second.executions
    ]
    assert first.evidence_hash == second.evidence_hash
    assert (
        first.record()["executions"][0]["normalized"]
        == second.record()["executions"][0]["normalized"]
    )
    # and the record validates against the V2 schema
    rec = first.record()
    assert rec["schema_id"] == "cp-reproduction-record-v2"
    assert rec["repeats"] == 3 and len(rec["executions"]) == 6


def test_semantically_different_runs_hash_differently(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo)
    binding = _bind(repo, cand)
    v = DifferentialVerifier(ex, frozen.context)
    a = v.reproduce(cand, binding)
    ex.rule = lambda side, spec: "PASS"
    b = v.reproduce(cand, binding)
    assert a.classification != b.classification
    assert a.evidence_hash != b.evidence_hash


def test_all_dispositions_from_strict_reproduction(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo)
    binding = _bind(repo, cand)
    v = DifferentialVerifier(ex, frozen.context)
    cases = {
        regression_rule: (D.REPRODUCED_CONTRADICTION, REPRODUCED_BLOCKING),
        (lambda s, p: "PASS"): (D.NO_CONTRADICTION, NOT_CONTRADICTED),
        (lambda s, p: "FAIL"): (D.NON_SPECIFIC_FAILURE, NON_SPECIFIC),
        (lambda s, p: "FAIL" if s == "base" else "PASS"): (D.SUPPORTIVE_PATCH_EVIDENCE, SUPPORTIVE),
        (lambda s, p: "ERROR"): (D.REPRODUCTION_ERROR, UNRESOLVED),
        (lambda s, p: "TIMEOUT" if s == "head" else "PASS"): (D.REPRODUCTION_ERROR, UNRESOLVED),
        (lambda s, p: "NOREPORT" if s == "head" else "PASS"): (D.REPRODUCTION_ERROR, UNRESOLVED),
    }
    for rule, (outcome, disp) in cases.items():
        ex.rule = rule
        rec = v.reproduce(cand, binding)
        assert (rec.classification, rec.disposition) == (outcome, disp), rule
        rec.record()  # schema-valid in every state


def test_flaky_head_is_unresolved_not_evidence(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo)
    binding = _bind(repo, cand)
    ex.overrides[("head", cand.payload_sha256)] = ["FAIL", "PASS", "FAIL"]
    rec = DifferentialVerifier(ex, frozen.context).reproduce(cand, binding)
    assert rec.classification == D.REPRODUCTION_ERROR
    assert rec.disposition == UNRESOLVED
    assert D.R_MIXED in rec.differential.reason_codes
    assert [p["pair_class"] for p in rec.differential.pairs] == [
        D.REPRODUCED_CONTRADICTION,
        D.NO_CONTRADICTION,
        D.REPRODUCED_CONTRADICTION,
    ]


def test_pytest_file_candidate_is_diagnostic_never_blocking(repo, ctx):
    frozen, ex = ctx
    cand = pytest_candidate(repo)  # claims the registered blocking property by name
    binding = _bind(repo, cand)
    assert binding.source == "DIAGNOSTIC" and binding.blocking is False
    rec = DifferentialVerifier(ex, frozen.context).reproduce(cand, binding)
    assert rec.classification == D.REPRODUCED_CONTRADICTION
    assert rec.disposition == REPRODUCED_BEHAVIORAL  # HOLD, not REJECT


def test_candidate_for_other_revisions_is_refused(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo, head_sha="c" * 40)
    binding = _bind(repo, cand)
    from counterproof.verification.reproducer import ReproductionError

    with pytest.raises(ReproductionError):
        DifferentialVerifier(ex, frozen.context).reproduce(cand, binding)
    assert ex.calls == []  # nothing executed


def test_record_binds_exact_shas_and_six_fresh_executions(repo, ctx):
    frozen, ex = ctx
    cand = oracle_candidate(repo)
    rec = DifferentialVerifier(ex, frozen.context).reproduce(cand, _bind(repo, cand))
    assert {e.sha for e in rec.executions if e.side == "base"} == {repo["base"]}
    assert {e.sha for e in rec.executions if e.side == "head"} == {repo["head"]}
    assert [(c[0], c[2]) for c in ex.calls] == [
        ("base", 0),
        ("base", 1),
        ("base", 2),
        ("head", 0),
        ("head", 1),
        ("head", 2),
    ]
    assert all(e.argv == ("pytest", "/src", "/work", "cp_oracle_test.py") for e in rec.executions)


# --------------------------------------------------------------- Task 10


def test_command_is_a_fixed_template_over_a_validated_filename(repo):
    cand = oracle_candidate(repo)
    spec = X.build_spec(cand, _bind(repo, cand))
    assert spec.argv == ["pytest", "/src", "/work", "cp_oracle_test.py"]
    assert spec.test_bytes == _bind(repo, cand).oracle_bytes  # the BASE oracle, not the candidate


def test_candidate_cannot_use_reserved_oracle_filenames(repo):
    cand = pytest_candidate(repo, filename="cp_oracle_test.py")
    with pytest.raises(X.SpecError):
        X.build_spec(cand, _bind(repo, cand))


def test_oracle_input_is_validated_against_the_pinned_schema(repo):
    cand = oracle_candidate(
        repo, oracle_input={"principals": [None], "document": "d", "value": "v", "extra": 1}
    )
    with pytest.raises(X.SpecError):
        X.build_spec(cand, _bind(repo, cand))
    cand2 = oracle_candidate(repo, oracle_input={"principals": [], "document": "d", "value": "v"})
    with pytest.raises(X.SpecError):
        X.build_spec(cand2, _bind(repo, cand2))


def test_preflight_rejects_forbidden_constructs_before_execution(repo):
    bad = b"import subprocess\n\ndef test_x():\n    subprocess.run(['id'])\n"
    cand = pytest_candidate(repo, payload=bad)
    with pytest.raises(X.SpecError):
        X.build_spec(cand, _bind(repo, cand))


def test_spec_refuses_to_overwrite_snapshot_files(repo, tmp_path):
    cand = oracle_candidate(repo)
    spec = X.build_spec(cand, _bind(repo, cand))
    (tmp_path / "cp_oracle_test.py").write_text("x")
    with pytest.raises(X.SpecError):
        spec.materialize(tmp_path)
