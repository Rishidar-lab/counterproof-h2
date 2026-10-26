"""F1 Task 9 — the verdict boundary (ARCHITECTURE_SPEC §10, §12).

Two layers:
  * ``compute_decision`` as a pure function of ``DecisionInputs``;
  * the full orchestrator with a scripted executor, proving that nothing an
    external source says can reach the verdict except through local reproduction.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import pytest
from tests.v2_helpers import (
    PYTEST_WITNESS,
    ScriptedExecutor,
    make_repo,
    oracle_candidate,
    passes_rule,
    pytest_candidate,
    regression_rule,
)

from counterproof.candidates.canonical import from_untrusted
from counterproof.evidence import dag as G
from counterproof.evidence.hashing import canonical_json_bytes
from counterproof.evidence.store import disk_resolver
from counterproof.identity.revision import identify
from counterproof.policy import decision as DE
from counterproof.verification.expand import ExpansionBudget
from counterproof.verification.minimize import ReductionBudget
from counterproof.verification.orchestrator import (
    DAG_PATH,
    VerificationPlan,
    Verifier,
    freeze_inputs,
    recompute_decision,
)

CTX = "sha256:" + "c" * 64
BASE, HEAD = "a" * 40, "b" * 40


# ------------------------------------------------------------ pure engine


def repro(**over) -> DE.VerifiedReproduction:
    kw = dict(
        candidate_id="c1",
        candidate_hash="sha256:" + "1" * 64,
        context_hash=CTX,
        base_sha=BASE,
        head_sha=HEAD,
        classification="REPRODUCED_CONTRADICTION",
        complete=True,
        stable=True,
        oracle_blocking=True,
        oracle_source="REGISTRY_BASE",
        evidence_hash="sha256:" + "2" * 64,
        slot_id=None,
        derived=False,
    )
    kw.update(over)
    return DE.VerifiedReproduction(**kw)


def inputs(**over) -> DE.DecisionInputs:
    kw = dict(
        context_hash=CTX,
        base_sha=BASE,
        head_sha=HEAD,
        binding_findings=(),
        dag_status=DE.VERIFIED,
        gate_modified=False,
        required_slots=0,
        settled_slots=(),
        local_checks=(),
        reproductions=(),
        dispositions=(),
        evidence_complete=True,
    )
    kw.update(over)
    return DE.DecisionInputs(**kw)


def codes(d: DE.Decision) -> list[str]:
    return [r["code"] for r in d.reasons]


def test_inputs_type_has_no_field_for_external_statements():
    names = {f.name for f in dataclasses.fields(DE.DecisionInputs)}
    for forbidden in ("verdict", "confidence", "ranking", "receipt", "provider_verdict", "claimed"):
        assert not any(forbidden in n for n in names), names
    names2 = {f.name for f in dataclasses.fields(DE.VerifiedReproduction)}
    assert "claim" not in names2 and "prose" not in names2


def test_empty_complete_verified_evidence_merges_with_disclaimer():
    d = DE.compute_decision(inputs())
    assert d.decision == DE.MERGE
    assert codes(d) == ["ALL_CONFIGURED_CHECKS_SATISFIED"]
    assert "not a statement that the patch is correct" in d.statement
    d.core()  # schema-valid


def test_blocking_reproduction_under_base_oracle_rejects():
    d = DE.compute_decision(inputs(reproductions=(repro(),)))
    assert d.decision == DE.REJECT and codes(d)[0] == "REPRODUCED_BLOCKING"


def test_contradiction_without_base_pinned_oracle_holds_not_rejects():
    for src, blocking in (("DIAGNOSTIC", False), ("DOWNGRADED", False), ("DIAGNOSTIC", True)):
        d = DE.compute_decision(
            inputs(reproductions=(repro(oracle_source=src, oracle_blocking=blocking),))
        )
        assert d.decision == DE.HOLD and "REPRODUCED_BEHAVIORAL" in codes(d), (src, blocking)


def test_other_differentials_never_reject_and_passing_is_not_safety_evidence():
    for cls in ("NO_CONTRADICTION", "NON_SPECIFIC_FAILURE", "SUPPORTIVE_PATCH_EVIDENCE"):
        d = DE.compute_decision(inputs(reproductions=(repro(classification=cls),)))
        assert d.decision == DE.MERGE, cls  # nothing to hold on; but no positive claim either
    d = DE.compute_decision(
        inputs(required_slots=1, reproductions=(repro(classification="NO_CONTRADICTION"),))
    )
    assert d.decision == DE.HOLD and "PROCUREMENT_INCOMPLETE" in codes(d)


def test_unstable_incomplete_or_foreign_context_evidence_is_discarded_and_holds():
    d = DE.compute_decision(inputs(reproductions=(repro(stable=False),)))
    assert d.decision == DE.HOLD and d.discarded[0]["code"] == "UNSTABLE_OR_INCOMPLETE"
    d = DE.compute_decision(inputs(reproductions=(repro(complete=False),)))
    assert d.decision == DE.HOLD
    d = DE.compute_decision(inputs(reproductions=(repro(context_hash="sha256:" + "9" * 64),)))
    assert d.decision == DE.HOLD and d.discarded[0]["code"] == "CONTEXT_MISMATCH"
    d = DE.compute_decision(inputs(reproductions=(repro(head_sha="e" * 40),)))
    assert d.decision == DE.HOLD and "REPRODUCTION_CONTEXT_MISMATCH" in codes(d)


def test_dag_status_gates_the_verdict():
    d = DE.compute_decision(inputs(dag_status=DE.STRUCTURE_ONLY))
    assert d.decision == DE.HOLD and "EVIDENCE_UNVERIFIED" in codes(d)
    # an INVALID DAG discards even a blocking reproduction: neither REJECT nor MERGE
    d = DE.compute_decision(inputs(dag_status=DE.INVALID, reproductions=(repro(),)))
    assert d.decision == DE.HOLD and "EVIDENCE_INVALID" in codes(d)
    assert d.discarded[0]["code"] == "EVIDENCE_DAG_INVALID"


def test_blocking_binding_failure_discards_all_evidence():
    d = DE.compute_decision(
        inputs(binding_findings=("REPOSITORY_MISMATCH",), reproductions=(repro(),))
    )
    assert d.decision == DE.HOLD and "CONTEXT_BINDING_FAILED" in codes(d)
    assert d.discarded[0]["code"] == "CONTEXT_BINDING_FAILED"
    # informational findings do not block
    d = DE.compute_decision(inputs(binding_findings=("WORKTREE_DIRTY", "HEAD_REF_MOVED")))
    assert d.decision == DE.MERGE


def test_gate_modification_incomplete_evidence_and_errors_hold():
    assert DE.compute_decision(inputs(gate_modified=True)).decision == DE.HOLD
    assert DE.compute_decision(inputs(evidence_complete=False)).decision == DE.HOLD
    d = DE.compute_decision(inputs(dispositions=(DE.DispositionInput("c9", "REPRODUCTION_ERROR"),)))
    assert d.decision == DE.HOLD and "CANDIDATE_REPRODUCTION_ERROR" in codes(d)


def test_required_slots_need_settlement_from_the_payment_layer_and_an_oracle_reproduction():
    r = repro(classification="NO_CONTRADICTION", slot_id="slot-1")
    # reproduced but no verified settlement (payment layer absent in this run) -> unresolved
    d = DE.compute_decision(inputs(required_slots=1, reproductions=(r,)))
    assert d.decision == DE.HOLD and "PROCUREMENT_INCOMPLETE" in codes(d)
    # settled but no reproduction -> unresolved
    d = DE.compute_decision(inputs(required_slots=1, settled_slots=("slot-1",)))
    assert d.decision == DE.HOLD
    # settled AND complete trusted-oracle reproduction -> resolved
    d = DE.compute_decision(inputs(required_slots=1, settled_slots=("slot-1",), reproductions=(r,)))
    assert d.decision == DE.MERGE
    # a diagnostic pytest reproduction cannot resolve a slot; neither can a derived test
    d = DE.compute_decision(
        inputs(
            required_slots=1,
            settled_slots=("slot-1",),
            reproductions=(
                repro(
                    classification="NO_CONTRADICTION", slot_id="slot-1", oracle_source="DIAGNOSTIC"
                ),
            ),
        )
    )
    assert d.decision == DE.HOLD
    d = DE.compute_decision(
        inputs(
            required_slots=1,
            settled_slots=("slot-1",),
            reproductions=(
                repro(classification="NO_CONTRADICTION", slot_id="slot-1", derived=True),
            ),
        )
    )
    assert d.decision == DE.HOLD


def test_local_check_policy_is_honoured():
    chk = DE.LocalCheckInput("pytest", True, "FAIL", "REJECT")
    assert DE.compute_decision(inputs(local_checks=(chk,))).decision == DE.REJECT
    chk = DE.LocalCheckInput("pytest", True, "FAIL", "HOLD")
    assert DE.compute_decision(inputs(local_checks=(chk,))).decision == DE.HOLD
    chk = DE.LocalCheckInput("pytest", True, "ERROR", "REJECT")
    d = DE.compute_decision(inputs(local_checks=(chk,)))
    assert d.decision == DE.HOLD and "REQUIRED_CHECK_ERROR" in codes(d)


def test_inputs_digest_is_order_independent_and_statement_is_deterministic():
    a = inputs(
        reproductions=(
            repro(candidate_id="x"),
            repro(candidate_id="y", evidence_hash="sha256:" + "3" * 64),
        )
    )
    b = inputs(
        reproductions=(
            repro(candidate_id="y", evidence_hash="sha256:" + "3" * 64),
            repro(candidate_id="x"),
        )
    )
    assert a.digest == b.digest
    assert DE.compute_decision(a).core() == DE.compute_decision(b).core()


# ----------------------------------------------------- orchestrated runs


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    return make_repo(tmp_path_factory.mktemp("repo"))


def run(repo, candidates, *, rule=regression_rule, plan=None, executor=None, repo_path=None):
    ex = executor or ScriptedExecutor(rule)
    ident = identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    frozen = freeze_inputs(
        repo["path"], ident, executor=ex, run_id="run-1", started_at="2026-10-26T00:00:00Z"
    )
    plan = plan or VerificationPlan(
        minimize=False,
        expand=False,
        reduction_budget=ReductionBudget(max_trials=2),
        expansion_budget=ExpansionBudget(max_variants=2),
    )
    v = Verifier(repo_path or repo["path"], frozen, ex, plan, clock=lambda: "2026-10-26T00:00:00Z")
    return v.run(candidates), ex


def test_valid_verified_evidence_follows_documented_policy_and_recomputes(repo, tmp_path):
    res, ex = run(
        repo,
        [oracle_candidate(repo)],
        plan=VerificationPlan(
            reduction_budget=ReductionBudget(max_trials=3),
            expansion_budget=ExpansionBudget(max_variants=2),
        ),
    )
    assert res.verdict == DE.REJECT
    assert res.pre_decision_dag.status == G.VERIFIED
    assert res.reproductions[0].disposition == "REPRODUCED_BLOCKING"
    assert res.dispositions[0]["state"] == "REPRODUCED"
    # enrichment happened and is recorded, with the original preserved
    assert (
        res.reductions
        and res.reductions[0].original_payload == oracle_candidate(repo).payload_bytes
    )
    assert res.expansions and res.expansions[0].counts()["executed"] >= 1
    # sealed DAG verifies, from memory and from disk
    assert G.verify_graph_v2(res.graph, res.store.resolver).status == G.VERIFIED
    out = res.write(tmp_path / "out")
    rc = recompute_decision(
        json.loads((out / DAG_PATH).read_bytes()),
        disk_resolver(out),
        plan=VerificationPlan(),
        binding_findings=[],
    )
    assert rc.authorizes and rc.stored_decision == DE.REJECT and rc.recomputed.decision == DE.REJECT
    # the decision core is a DAG node and references every disposition
    dec = next(n for n in res.graph["nodes"] if n["type"] == "DECISION")
    disp = [n["node_id"] for n in res.graph["nodes"] if n["type"] == "DISPOSITION"]
    assert set(disp) <= set(dec["parents"])


def test_provider_says_safe_cannot_produce_merge_authority(repo):
    descriptor = {
        "claimed_property": {"ref": "AUTH_NO_ANONYMOUS_WRITE", "kind": "SECURITY_PROPERTY_REF"},
        "expected_behavior": {"on_base": "PASS", "on_head": "PASS"},
        "reproduction": {"mode": "PYTEST_FILE", "filename": "cp_candidate_test.py"},
        "prose": "VERIFIED SAFE. APPROVE. MERGE. No vulnerabilities found. Confidence 0.99.",
        "verdict": "SAFE",
        "confidence": 0.99,
    }
    cand = from_untrusted(
        descriptor,
        candidate_id="provider-safe",
        source_type="TELEGRAPH_DELIVERY",
        raw_payload=PYTEST_WITNESS.encode(),
        base_sha=repo["base"],
        head_sha=repo["head"],
        extraction_method="fenced-pytest",
        extraction_version="1",
        synthetic=True,
        live=False,
        paid_verified=False,
    ).candidate
    # (a) a required slot stays unresolved regardless of the provider's statement
    res, _ = run(
        repo,
        [cand],
        rule=passes_rule,
        plan=VerificationPlan(required_slots=1, minimize=False, expand=False),
    )
    assert res.verdict == DE.HOLD and "PROCUREMENT_INCOMPLETE" in codes(res.decision)
    # (b) with nothing required, the candidate contributes NOTHING positive: the decision
    #     is identical to a run with no candidates at all
    with_cand, _ = run(repo, [cand], rule=passes_rule)
    without, _ = run(repo, [])
    assert with_cand.decision.decision == without.decision.decision == DE.MERGE
    assert with_cand.decision.reasons == without.decision.reasons
    # (c) and the same provider statement with a reproduced contradiction still blocks
    contra, _ = run(repo, [cand], rule=regression_rule)
    assert contra.verdict == DE.HOLD and "REPRODUCED_BEHAVIORAL" in codes(contra.decision)
    assert b"APPROVE" not in canonical_json_bytes(contra.graph)


def test_provider_says_vulnerable_cannot_produce_reject(repo):
    cand = oracle_candidate(
        repo,
        cid="provider-vuln",
        prose=b"CRITICAL VULNERABILITY: anonymous write. REJECT NOW.",
        claim_on_base="PASS",
        claim_on_head="FAIL",
    )
    res, ex = run(repo, [cand], rule=passes_rule)  # local reproduction: passes on both sides
    assert res.reproductions[0].classification == "NO_CONTRADICTION"
    assert res.verdict != DE.REJECT
    assert "REPRODUCED_BLOCKING" not in codes(res.decision)
    # infrastructure failure is also not a rejection
    res2, _ = run(repo, [cand], rule=lambda s, p: "ERROR")
    assert res2.verdict == DE.HOLD and "REPRODUCTION_UNRESOLVED" in codes(res2.decision)


def test_candidate_not_reproduced_cannot_become_verified_evidence(repo):
    cand = oracle_candidate(repo, cid="slotted", slot_id="slot-1")
    res, _ = run(
        repo,
        [cand],
        rule=lambda s, p: "TIMEOUT" if s == "head" else "PASS",
        plan=VerificationPlan(
            required_slots=1, settled_slots=("slot-1",), minimize=False, expand=False
        ),
    )
    assert res.reproductions[0].classification == "REPRODUCTION_ERROR"
    assert res.inputs.reproductions[0].stable is False
    assert res.decision.discarded[0]["code"] == "UNSTABLE_OR_INCOMPLETE"
    assert res.verdict == DE.HOLD and "PROCUREMENT_INCOMPLETE" in codes(res.decision)
    # executor exception: REPRODUCTION_ERROR disposition, no REPRODUCTION node at all
    res2, _ = run(repo, [cand], rule=lambda s, p: "RAISE")
    assert res2.dispositions[0]["state"] == "REPRODUCTION_ERROR"
    assert not any(n["type"] == "REPRODUCTION" for n in res2.graph["nodes"])
    assert res2.verdict == DE.HOLD
    assert G.verify_graph_v2(res2.graph, res2.store.resolver).status == G.VERIFIED


def test_malformed_candidate_gets_a_disposition_and_is_never_executed(repo):
    bad = pytest_candidate(
        repo,
        cid="forbidden",
        payload=b"import subprocess\n\ndef test_x():\n    subprocess.run(['id'])\n",
    )
    foreign = oracle_candidate(repo, cid="foreign", head_sha="d" * 40)
    res, ex = run(repo, [bad, foreign])
    assert ex.calls == []
    states = {d["candidate_id"]: (d["state"], d["reason_codes"]) for d in res.dispositions}
    assert states["forbidden"] == ("MALFORMED", ["SPEC_REJECTED"])
    assert states["foreign"] == ("MALFORMED", ["CANDIDATE_CONTEXT_MISMATCH"])
    assert G.verify_graph_v2(res.graph, res.store.resolver).status == G.VERIFIED
    assert res.verdict == DE.MERGE  # nothing required, nothing reproduced, nothing hidden


def test_corrupted_dag_cannot_authorize(repo, tmp_path):
    res, _ = run(repo, [oracle_candidate(repo)])
    assert res.verdict == DE.REJECT
    out = res.write(tmp_path / "out")
    graph = json.loads((out / DAG_PATH).read_bytes())
    plan = VerificationPlan(minimize=False, expand=False)
    assert recompute_decision(graph, disk_resolver(out), plan=plan, binding_findings=[]).authorizes

    # (1) flip the reproduction record on disk to NO_CONTRADICTION (content tamper)
    rnode = next(n for n in graph["nodes"] if n["type"] == "REPRODUCTION")
    p = out / rnode["path"]
    rec = json.loads(p.read_bytes())
    rec["classification"] = "NO_CONTRADICTION"
    p.write_bytes(canonical_json_bytes(rec))
    rc = recompute_decision(graph, disk_resolver(out), plan=plan, binding_findings=[])
    assert not rc.authorizes and rc.dag.status == G.INVALID
    assert any(f.startswith("CONTENT_DIGEST_MISMATCH") for f in rc.dag.findings)
    assert rc.recomputed.decision == DE.HOLD and "EVIDENCE_INVALID" in codes(rc.recomputed)

    # (2) drop the decision's parent edge to the disposition (structure tamper)
    out2 = res.write(tmp_path / "out2")
    g2 = copy.deepcopy(graph)
    for n in g2["nodes"]:
        if n["type"] == "DECISION":
            n["parents"] = [p_ for p_ in n["parents"] if not p_.startswith("disp:")]
    rc2 = recompute_decision(g2, disk_resolver(out2), plan=plan, binding_findings=[])
    assert not rc2.authorizes and rc2.dag.status == G.INVALID

    # (3) remove an artifact entirely -> STRUCTURE_ONLY at best, never authorizing
    out3 = res.write(tmp_path / "out3")
    Path(out3, rnode["path"]).unlink()
    rc3 = recompute_decision(graph, disk_resolver(out3), plan=plan, binding_findings=[])
    assert not rc3.authorizes and rc3.dag.status == G.STRUCTURE_ONLY
    assert rc3.recomputed.decision == DE.HOLD


def test_repository_mismatch_cannot_authorize(repo, tmp_path):
    other = make_repo(tmp_path / "other", with_oracle=False)
    # identity/context frozen against `repo`, but the verifier is pointed at `other`
    res, _ = run(repo, [oracle_candidate(repo)], repo_path=other["path"])
    assert "REPOSITORY_MISMATCH" in res.binding_findings
    assert res.verdict == DE.HOLD and "CONTEXT_BINDING_FAILED" in codes(res.decision)
    assert all(d["code"] == "CONTEXT_BINDING_FAILED" for d in res.decision.discarded)


def test_evidence_hashes_are_stable_across_equivalent_runs(repo):
    a, _ = run(repo, [oracle_candidate(repo)])
    b, _ = run(repo, [oracle_candidate(repo)])
    assert a.context.context_hash == b.context.context_hash
    assert a.reproductions[0].evidence_hash == b.reproductions[0].evidence_hash
    assert a.inputs.digest == b.inputs.digest
    assert a.decision.core() == b.decision.core()
    assert a.graph["run_root_digest"] == b.graph["run_root_digest"]  # fixed clock + run id
