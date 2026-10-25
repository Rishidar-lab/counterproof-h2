"""Phase 3 — verification primitives: differential, minimize, expand, voi,
aggregate, economics, dashboard (all pure; no sandbox, no network)."""

from __future__ import annotations

import pytest

from counterproof.sandbox.classify_origin import (
    CANDIDATE,
    FAIL,
    INFRASTRUCTURE,
    NONE,
    PASS,
    PROJECT,
    RunOutcome,
)
from counterproof.verification import differential as D
from counterproof.verification import expand as X
from counterproof.verification import minimize as M
from counterproof.verification import voi as V
from counterproof.verification.aggregate import ClaimResult, aggregate_claims
from counterproof.verification.dashboard import build_status
from counterproof.verification.economics import MIN_MEANINGFUL_SAMPLE, EconomicsLedger


def run(outcome, origin):
    return RunOutcome(outcome, origin, None, None, "")


PASS_R = run(PASS, NONE)
FAIL_R = run(FAIL, PROJECT)
ERR_R = run("ERROR", INFRASTRUCTURE)
CAND_R = run("ERROR", CANDIDATE)


# ----------------------------------------------- 3B differential


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        (PASS_R, PASS_R, D.NO_CONTRADICTION),
        (FAIL_R, FAIL_R, D.NON_SPECIFIC_FAILURE),
        (FAIL_R, PASS_R, D.SUPPORTIVE_PATCH_EVIDENCE),
        (PASS_R, FAIL_R, D.REPRODUCED_CONTRADICTION),
        (ERR_R, PASS_R, D.REPRODUCTION_ERROR),
        (PASS_R, ERR_R, D.REPRODUCTION_ERROR),
        (PASS_R, CAND_R, D.REPRODUCTION_ERROR),  # candidate-origin error is not a project fail
    ],
)
def test_classify_pair(base, head, expected):
    assert D.classify_pair(base, head) == expected


def test_stable_contradiction_is_admissible():
    r = D.aggregate([PASS_R, PASS_R, PASS_R], [FAIL_R, FAIL_R, FAIL_R])
    assert r.outcome == D.REPRODUCED_CONTRADICTION
    assert r.stability == D.DETERMINISTIC
    assert r.admissible is True
    assert r.contradiction_runs == 3 and r.total_runs == 3


def test_flaky_contradiction_not_admissible_at_default_threshold():
    r = D.aggregate([PASS_R, PASS_R, PASS_R], [FAIL_R, PASS_R, FAIL_R])
    assert r.outcome == D.REPRODUCED_CONTRADICTION
    assert r.stability == D.FLAKY
    assert r.admissible is False  # 2/3 < default 1.0


def test_threshold_is_explicit_and_policy_driven():
    pol = D.DifferentialPolicy(min_consistent_fraction=0.66)
    r = D.aggregate([PASS_R, PASS_R, PASS_R], [FAIL_R, PASS_R, FAIL_R], pol)
    assert r.admissible is True  # 2/3 >= 0.66


def test_infrastructure_error_never_becomes_evidence():
    r = D.aggregate([ERR_R, ERR_R, ERR_R], [FAIL_R, FAIL_R, FAIL_R])
    assert r.outcome == D.REPRODUCTION_ERROR
    assert r.admissible is False


def test_supportive_and_no_contradiction_are_not_admissible():
    assert D.aggregate([FAIL_R] * 3, [PASS_R] * 3).outcome == D.SUPPORTIVE_PATCH_EVIDENCE
    assert D.aggregate([PASS_R] * 3, [PASS_R] * 3).outcome == D.NO_CONTRADICTION
    assert D.aggregate([FAIL_R] * 3, [PASS_R] * 3).admissible is False


# ----------------------------------------------- 3C minimize


def test_ddmin_reduces_to_the_failing_line():
    # witness: many no-op lines + one decisive marker; oracle requires the marker.
    lines = [f"x{i} = {i}" for i in range(20)] + ["assert False  # MARKER"]
    payload = ("\n".join(lines) + "\n").encode()

    def oracle(candidate: bytes) -> bool:
        return b"MARKER" in candidate

    res = M.ddmin(payload, oracle)
    assert b"MARKER" in res.minimal_witness
    assert res.minimal_size < res.original_size
    assert 0.0 < res.reduction_ratio <= 1.0
    assert res.reproduction_count >= 1


def test_ddmin_rejects_nonparsing_reductions():
    payload = b"def test():\n    assert False  # MARKER\n"

    def oracle(candidate: bytes) -> bool:
        return b"MARKER" in candidate

    res = M.ddmin(payload, oracle)
    # whatever remains must still parse
    import ast

    ast.parse(res.minimal_witness)


def test_ddmin_no_reduction_when_full_witness_does_not_reproduce():
    payload = b"a = 1\nb = 2\n"
    res = M.ddmin(payload, lambda c: False)
    assert res.reduction_ratio == 0.0
    assert res.minimal_size == res.original_size


# ----------------------------------------------- 3D expand


def test_expansion_is_deterministic_for_a_seed():
    payload = b"def test():\n    assert f(5) == 'hello'\n    assert g([1, 2, 3])\n"
    a = X.expand(payload, seed=42)
    b = X.expand(payload, seed=42)
    assert [(v.kind, v.value) for v in a.variants] == [(v.kind, v.value) for v in b.variants]
    assert a.seed == 42


def test_expansion_amplifies_and_records_seed():
    payload = b"assert h(10) == 'x'\n"
    r = X.expand(payload, seed=1, paid_claims=1)
    assert r.derived_local_cases > 1
    assert r.intelligence_amplification() == r.derived_local_cases  # /1
    kinds = {v.kind for v in r.variants}
    assert {"off_by_one", "empty", "very_long"} & kinds


def test_expansion_uses_no_external_model():
    # literal extraction is pure AST; empty/garbage yields nothing, never calls out
    assert X.expand(b"not python !!!", seed=0).derived_local_cases == 0


# ----------------------------------------------- 3E voi


def test_trivial_docs_change_does_not_warrant_purchase():
    r = V.assess(
        tier="LOW", changed_paths=["README.md"], insertions=3, deletions=1, baseline_failed=False
    )
    assert r.decision == V.NO_PURCHASE_NEEDED
    assert r.score < 0.25


def test_auth_change_warrants_purchase_and_is_explainable():
    r = V.assess(
        tier="HIGH",
        changed_paths=["app/auth.py"],
        insertions=40,
        deletions=10,
        baseline_failed=False,
    )
    assert r.decision == V.PURCHASE_COUNTEREVIDENCE
    # every factor explainable in JSON
    j = r.to_json()
    assert j["procurement_decision"] == V.PURCHASE_COUNTEREVIDENCE
    assert {f["factor"] for f in j["factors"]} == set(V.WEIGHTS)
    assert all("contribution" in f for f in j["factors"])


def test_score_is_bounded_and_no_hidden_scoring():
    r = V.assess(
        tier="HIGH",
        changed_paths=["app/auth.py", "lib/parser.py", "net/retry.py", "pyproject.toml"],
        insertions=5000,
        deletions=5000,
        baseline_failed=True,
    )
    assert 0.0 <= r.score <= 1.0
    assert "no LLM scoring" in r.to_json()["note"]


# ----------------------------------------------- 3G aggregate


def test_aggregate_consumes_reproduced_facts_not_votes():
    claims = [
        ClaimResult("A", "p1", D.NO_CONTRADICTION, False, 10000),  # discard
        ClaimResult("B", "p2", D.REPRODUCTION_ERROR, False, 10000),  # discard
        ClaimResult(
            "C", "p3", D.REPRODUCED_CONTRADICTION, True, 10000, witness_sha256="sha256:" + "a" * 64
        ),
        ClaimResult("D", "p4", D.NON_SPECIFIC_FAILURE, False, 10000),  # discard
        ClaimResult("E", "p5", D.SUPPORTIVE_PATCH_EVIDENCE, False, 10000),  # supportive
    ]
    r = aggregate_claims(claims)
    assert r.claims_purchased == 5
    assert r.unique_contradictions == 1
    assert r.supportive_reproductions == 1
    assert r.claims_discarded == 3
    assert r.counterexample_yield == round(1 / 5, 4)
    assert r.cost_per_verified_contradiction_base_units == 50000.0


def test_aggregate_dedups_identical_contradictions():
    w = "sha256:" + "b" * 64
    claims = [
        ClaimResult("C1", "p1", D.REPRODUCED_CONTRADICTION, True, 10000, witness_sha256=w),
        ClaimResult("C2", "p2", D.REPRODUCED_CONTRADICTION, True, 10000, witness_sha256=w),
    ]
    r = aggregate_claims(claims)
    assert r.unique_contradictions == 1  # same witness


def test_aggregate_reports_undefined_cost_honestly_when_no_contradiction():
    claims = [ClaimResult("A", "p", D.NO_CONTRADICTION, False, 10000)]
    r = aggregate_claims(claims)
    assert r.unique_contradictions == 0
    assert r.cost_per_verified_contradiction_base_units is None  # not 0, not inf


def test_aggregate_zero_claims_yield_is_null():
    r = aggregate_claims([])
    assert r.counterexample_yield is None


# ----------------------------------------------- 3J economics


def test_economics_marks_low_sample_and_refuses_meaningless_ranking():
    ledger = EconomicsLedger()
    s = ledger.stats("DIRECT:901")
    s.calls = 1
    s.claims_returned = 1
    s.unique_reproduced_contradictions = 1
    rep = ledger.report()
    assert rep["providers"][0]["low_sample"] is True
    assert rep["providers"][0]["empirical_yield"] == 1.0
    assert rep["providers"][0]["sample_count"] == 1
    assert rep["ranking"] == []  # single observation is not ranked


def test_economics_ranks_only_with_meaningful_sample():
    ledger = EconomicsLedger()
    a = ledger.stats("A")
    a.claims_returned = MIN_MEANINGFUL_SAMPLE
    a.unique_reproduced_contradictions = 5
    b = ledger.stats("B")
    b.claims_returned = MIN_MEANINGFUL_SAMPLE
    b.unique_reproduced_contradictions = 10
    rep = ledger.report()
    assert rep["ranking"] == ["B", "A"]


# ----------------------------------------------- 3K dashboard


def test_dashboard_separates_purchased_from_verified():
    status = build_status(
        patch={"patch_hash": "sha256:" + "0" * 64},
        baseline={"pytest": "PASS"},
        verification_need={"verification_need_score": 0.7},
        procurement={"procurement_decision": "PURCHASE_COUNTEREVIDENCE"},
        telegraph={"mode": "DIRECT", "miner_id": "901"},
        spend={"total_usdc_base_units": 10000},
        purchased_claims=[{"claim_id": "A"}],
        reproduction_results=[{"outcome": "REPRODUCED_CONTRADICTION"}],
        minimized_witnesses=[{"reduction_ratio": 0.8}],
        derived_tests={"derived_local_cases": 20},
        evidence_root="sha256:" + "1" * 64,
        final_decision={"verdict": "REJECT"},
    )
    assert "purchased_intelligence" in status and "locally_verified_evidence" in status
    assert "telegraph" in status["purchased_intelligence"]
    assert "reproduction_results" in status["locally_verified_evidence"]
    assert status["boundary"] == "Intelligence is purchased. Truth is reproduced."
    # the telegraph/purchased block must NOT leak into the verified block
    assert "telegraph" not in status["locally_verified_evidence"]
