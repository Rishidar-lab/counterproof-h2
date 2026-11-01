"""Verdict engine, fixed language, and input determinism (spec §14, §15)."""

from __future__ import annotations

import pytest

from counterproof.policy.verdict import (
    HOLD,
    MERGE,
    REJECT,
    build_inputs,
    compute_verdict,
    derive_evidence_complete,
    inputs_digest,
    render_statement,
    render_verdict_md,
    verdict_artifact,
)

FIXED_MERGE_SENTENCE = "This is not a statement that the patch is correct."
H = "sha256:" + "0" * 64


def mk_inputs(
    *,
    tier="LOW",
    gate_modified=False,
    proc_required=False,
    proc_live=False,
    adapter="none",
    candidates=0,
    diversity=0,
    checks=(("pytest", True, "PASS", "REJECT"),),
    repros=(),
    evidence_complete=True,
    telegraph_enabled=False,
    phase="1",
):
    return {
        "phase": phase,
        "tier": tier,
        "gate_modified": gate_modified,
        "procurement_required": {
            "required": proc_required,
            "min_candidates": 2,
            "min_provider_diversity": 2,
        },
        "procurement_observed": {
            "live": proc_live,
            "adapter": adapter,
            "candidates": candidates,
            "provider_diversity": diversity,
        },
        "local_checks": [
            {"tool": t, "required": r, "status": s, "on_fail": f} for t, r, s, f in checks
        ],
        "reproductions": [{"candidate_id": c, "classification": k} for c, k in repros],
        "evidence_complete": evidence_complete,
        "telegraph_enabled": telegraph_enabled,
    }


def codes(result):
    return {r["code"] for r in result.reasons}


# ------------------------------------------------------------------ MERGE


def test_low_risk_all_clean_merges():
    r = compute_verdict(mk_inputs())
    assert r.verdict == MERGE
    assert codes(r) == {"ALL_CONFIGURED_CHECKS_SATISFIED"}
    assert r.conditions == []


def test_merge_statement_always_carries_the_fixed_disclaimer():
    r = compute_verdict(mk_inputs())
    assert FIXED_MERGE_SENTENCE in r.statement
    assert "survived the checks, attempts and policy configured for this run" in r.statement
    assert "absence of defects" in r.statement


def test_every_verdict_statement_carries_the_local_test_clause():
    for inputs in (
        mk_inputs(),
        mk_inputs(gate_modified=True),
        mk_inputs(repros=[("c", "REPRODUCED_BLOCKING")]),
    ):
        assert "BUNDLE CLASS LOCAL_TEST" in compute_verdict(inputs).statement
        assert "telegraph_adapter=mock" in compute_verdict(inputs).statement


def test_not_applicable_checks_do_not_block_merge():
    r = compute_verdict(
        mk_inputs(
            checks=(
                ("pytest", True, "PASS", "REJECT"),
                ("mypy", False, "NOT_APPLICABLE", "HOLD"),
                ("ruff", False, "NOT_APPLICABLE", "HOLD"),
            )
        )
    )
    assert r.verdict == MERGE


def test_invalid_and_nonreproduced_candidates_do_not_block_merge():
    r = compute_verdict(
        mk_inputs(
            repros=[
                ("a", "INVALID_CANDIDATE"),
                ("b", "NON_REPRODUCED"),
            ],
            candidates=2,
            diversity=2,
            adapter="mock",
        )
    )
    assert r.verdict == MERGE


# ------------------------------------------------------------------ REJECT


def test_required_check_fail_with_on_fail_reject_rejects():
    r = compute_verdict(mk_inputs(checks=(("pytest", True, "FAIL", "REJECT"),)))
    assert r.verdict == REJECT
    assert "LOCAL_CHECK_FAIL" in codes(r)


def test_reproduced_blocking_rejects():
    r = compute_verdict(mk_inputs(repros=[("c1", "REPRODUCED_BLOCKING")]))
    assert r.verdict == REJECT
    assert "REPRODUCED_BLOCKING" in codes(r)


def test_reject_takes_priority_over_every_hold_condition():
    r = compute_verdict(
        mk_inputs(
            tier="HIGH",
            gate_modified=True,
            proc_required=True,
            adapter="mock",
            evidence_complete=False,
            checks=(("pytest", True, "FAIL_PREEXISTING", "REJECT"),),
            repros=[("c1", "REPRODUCED_BLOCKING"), ("c2", "FLAKY")],
        )
    )
    assert r.verdict == REJECT
    assert r.priority_reason.startswith("REPRODUCED_BLOCKING")
    # the hold conditions are still recorded, not discarded
    assert {
        "GATE_MODIFIED",
        "PROCUREMENT_NOT_LIVE",
        "FLAKY_CANDIDATE",
        "EVIDENCE_INCOMPLETE",
    } <= codes(r)


# ------------------------------------------------------------------ HOLD


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"checks": (("pytest", True, "ERROR", "REJECT"),)}, "REQUIRED_CHECK_ERROR"),
        ({"checks": (("pytest", True, "FAIL_PREEXISTING", "REJECT"),)}, "FAIL_PREEXISTING"),
        ({"checks": (("mypy", False, "FAIL", "HOLD"),)}, "LOCAL_CHECK_FAIL_HOLD"),
        ({"gate_modified": True}, "GATE_MODIFIED"),
        ({"proc_required": True, "tier": "HIGH"}, "PROCUREMENT_NOT_LIVE"),
        ({"repros": [("c", "FLAKY")]}, "FLAKY_CANDIDATE"),
        ({"repros": [("c", "REPRODUCED_BEHAVIORAL")]}, "REPRODUCED_BEHAVIORAL"),
        ({"evidence_complete": False}, "EVIDENCE_INCOMPLETE"),
        ({"telegraph_enabled": True}, "TELEGRAPH_ENABLED_UNSUPPORTED"),
    ],
)
def test_each_hold_condition_holds(kwargs, code):
    base = {"checks": (("pytest", True, "PASS", "REJECT"),)}
    base.update(kwargs)
    r = compute_verdict(mk_inputs(**base))
    assert r.verdict == HOLD
    assert code in codes(r)
    assert any(code in c for c in r.conditions)


def test_hold_statement_does_not_claim_a_defect():
    r = compute_verdict(mk_inputs(gate_modified=True))
    assert "not a finding that the patch is defective" in r.statement


def test_a_gate_modifying_patch_cannot_merge():
    """A patch may not weaken the gate that judges it."""
    assert compute_verdict(mk_inputs(gate_modified=True)).verdict == HOLD


# ---------------------------- Phase 1 procurement semantics (Amendment 2)


@pytest.mark.parametrize("tier", ["MEDIUM", "HIGH"])
def test_phase1_medium_and_high_hold_because_procurement_is_not_live(tier):
    r = compute_verdict(
        mk_inputs(tier=tier, proc_required=True, adapter="mock", candidates=2, diversity=2)
    )
    assert r.verdict == HOLD
    assert "PROCUREMENT_NOT_LIVE" in codes(r)


def test_mock_candidates_meeting_the_counts_still_do_not_satisfy_procurement():
    r = compute_verdict(
        mk_inputs(tier="HIGH", proc_required=True, adapter="mock", candidates=99, diversity=99)
    )
    assert r.verdict == HOLD
    assert "PROCUREMENT_NOT_LIVE" in codes(r)


def test_a_bundle_claiming_live_procurement_fails_closed_rather_than_verifying():
    r = compute_verdict(mk_inputs(tier="HIGH", proc_required=True, proc_live=True, adapter="mock"))
    assert r.verdict == HOLD
    assert "PROCUREMENT_LIVE_UNSUPPORTED" in codes(r)


def test_low_tier_needs_no_procurement_to_merge():
    assert compute_verdict(mk_inputs(tier="LOW", proc_required=False)).verdict == MERGE


# ------------------------------------------------------- determinism


def test_evidence_complete_is_a_pure_count_comparison():
    assert derive_evidence_complete(0, 0) is True
    assert derive_evidence_complete(3, 3) is True
    assert derive_evidence_complete(3, 2) is False


def test_build_inputs_is_order_independent(policy):
    risk = {
        "tier": "HIGH",
        "gate_modified": False,
        "procurement": {"required": True, "min_candidates": 2, "min_provider_diversity": 2},
    }
    checks_a = {
        "schema_version": "1",
        "checks": [
            {"tool": "ruff", "required": False, "status": "NOT_APPLICABLE"},
            {"tool": "pytest", "required": True, "status": "PASS"},
        ],
    }
    checks_b = {"schema_version": "1", "checks": list(reversed(checks_a["checks"]))}
    repros_a = [
        {"candidate_id": "b", "classification": "FLAKY"},
        {"candidate_id": "a", "classification": "NON_REPRODUCED"},
    ]
    repros_b = list(reversed(repros_a))
    observed = {"live": False, "adapter": "mock", "candidates": 2, "provider_diversity": 2}

    kw = dict(
        risk=risk,
        procurement_observed=observed,
        policy=policy,
        evidence_complete=True,
        telegraph_enabled=False,
        phase="1",
    )
    one = build_inputs(local_checks=checks_a, reproductions=repros_a, **kw)
    two = build_inputs(local_checks=checks_b, reproductions=repros_b, **kw)
    assert inputs_digest(one) == inputs_digest(two)


def test_inputs_digest_changes_when_a_classification_changes():
    a = mk_inputs(repros=[("c", "NON_REPRODUCED")])
    b = mk_inputs(repros=[("c", "REPRODUCED_BLOCKING")])
    assert inputs_digest(a) != inputs_digest(b)


def test_statement_is_a_deterministic_function_of_its_fields():
    reasons = [{"code": "X", "detail": "d"}]
    assert render_statement(MERGE, reasons, "LOCAL_TEST") == render_statement(
        MERGE, reasons, "LOCAL_TEST"
    )
    assert render_statement(MERGE, reasons, "LOCAL_TEST") != render_statement(
        HOLD, reasons, "LOCAL_TEST"
    )


def test_verdict_artifact_is_schema_valid_and_carries_the_digest(policy):
    inputs = mk_inputs()
    result = compute_verdict(inputs)
    art = verdict_artifact(
        inputs=inputs,
        result=result,
        policy=policy,
        evidence_index_hash=H,
        phase="1",
    )
    assert art["verdict"] == MERGE
    assert art["inputs_digest"] == inputs_digest(inputs)
    assert art["bundle_class"] == "LOCAL_TEST"
    assert art["policy"]["hash"] == policy.semantic_hash


def test_verdict_md_is_built_only_from_trusted_structured_fields(policy):
    inputs = mk_inputs(repros=[("c1", "REPRODUCED_BLOCKING")])
    result = compute_verdict(inputs)
    art = verdict_artifact(
        inputs=inputs, result=result, policy=policy, evidence_index_hash=H, phase="1"
    )
    manifest = {
        "run_id": "cp-x",
        "repository": "/r",
        "base_sha": "a" * 40,
        "head_sha": "b" * 40,
        "patch_hash": H,
        "telegraph_enabled": False,
        "telegraph_adapter": "mock",
    }
    risk = {"tier": "HIGH", "gate_modified": False}
    md = render_verdict_md(manifest, risk, art)
    assert "# Counterproof verdict: REJECT" in md
    assert "REPRODUCED_BLOCKING" in md
    assert H in md
    # no provider/candidate free text is interpolated anywhere
    assert "mock-provider" not in md


# --------------------------------------------------- fail closed (security F5)


def test_a_required_check_that_could_not_be_applied_holds_instead_of_merging():
    """A required pytest on a repo whose suite was never detected is not a pass.

    Before the security review this produced MERGE with the suite never run,
    because every status other than FAIL/FAIL_PREEXISTING/ERROR was treated as
    satisfied.
    """
    result = compute_verdict(
        mk_inputs(
            checks=(
                ("pytest", True, "NOT_APPLICABLE", "REJECT"),
                ("ruff", False, "NOT_APPLICABLE", "HOLD"),
            )
        )
    )
    assert result.verdict == HOLD
    assert "REQUIRED_CHECK_NOT_APPLICABLE" in codes(result)


def test_an_unknown_required_status_holds():
    result = compute_verdict(mk_inputs(checks=(("pytest", True, "WEIRD", "REJECT"),)))
    assert result.verdict == HOLD
    assert "REQUIRED_CHECK_UNKNOWN_STATUS" in codes(result)


def test_a_non_required_not_applicable_check_still_merges():
    result = compute_verdict(
        mk_inputs(
            checks=(
                ("pytest", True, "PASS", "REJECT"),
                ("mypy", False, "NOT_APPLICABLE", "HOLD"),
            )
        )
    )
    assert result.verdict == MERGE
