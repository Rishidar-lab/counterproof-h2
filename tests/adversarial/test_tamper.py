"""Bundle tampering must be detected (spec §18, §20).

Two attacker strengths are exercised:

  naive    -- edit an artifact and leave the integrity metadata stale. Caught by
              index/hash checks.
  resealed -- edit an artifact AND recompute every index hash and the verdict's
              evidence_index_hash, as a capable attacker would. Caught only
              because the verifier RECOMPUTES the verdict (and re-derives each
              run's classification) instead of trusting what it is told.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from tests.conftest import POLICY_PATH, candidate_fixture

from counterproof.evidence.bundle import write_bundle
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes, hash_file
from counterproof.verify.bundle import INVALID, VALID_LOCAL_TEST, verify_bundle

pytestmark = [pytest.mark.sandbox, pytest.mark.e2e]


@pytest.fixture(scope="module")
def reject_run(demo_repo, sandbox_backend, tmp_path_factory):
    """One real gate run that ends in REJECT, reused by every tamper case."""
    from counterproof.pipeline import run_gate

    out = tmp_path_factory.mktemp("reject_run")
    result = run_gate(
        demo_repo["path"],
        demo_repo["base"],
        demo_repo["head"],
        str(POLICY_PATH),
        candidate_fixtures=[candidate_fixture("authz_anonymous_write.json")],
        out_root=str(out),
    )
    assert result.verdict["verdict"] == "REJECT"
    return result


@pytest.fixture
def workspace(reject_run, tmp_path):
    """A private copy of the bundle's extracted tree, repackable."""
    root = tmp_path / "tree"
    shutil.copytree(reject_run.out_dir, root)
    return root


def repack(root: Path) -> Path:
    return write_bundle(root, root.parent / "tampered.tar.gz")


def reseal(root: Path) -> None:
    """Recompute index hashes and the verdict's index reference, like a real attacker."""
    index = json.loads((root / "EVIDENCE_INDEX.json").read_bytes())
    for entry in index["entries"]:
        entry["hash"] = hash_file(root / entry["path"])
    data = canonical_json_bytes(index)
    (root / "EVIDENCE_INDEX.json").write_bytes(data)

    verdict = json.loads((root / "VERDICT.json").read_bytes())
    verdict["evidence_index_hash"] = hash_bytes(data)
    (root / "VERDICT.json").write_bytes(canonical_json_bytes(verdict))


def edit_json(path: Path, mutate) -> None:
    doc = json.loads(path.read_bytes())
    mutate(doc)
    path.write_bytes(canonical_json_bytes(doc))


def codes(report) -> set[str]:
    return {f.code for f in report.findings}


# ------------------------------------------------- baseline: untampered


def test_untampered_bundle_verifies(reject_run):
    report = verify_bundle(reject_run.bundle_path)
    assert report.ok is True
    assert report.classification == VALID_LOCAL_TEST
    assert report.claimed_verdict == report.recomputed_verdict == "REJECT"


def test_repacked_untampered_tree_still_verifies(workspace):
    report = verify_bundle(repack(workspace))
    assert report.ok is True, codes(report)


# ------------------------------------------------- artifact integrity


def test_mutating_the_verdict_is_detected(workspace):
    edit_json(workspace / "VERDICT.json", lambda d: d.update(verdict="MERGE"))
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "VERDICT_MISMATCH" in codes(report)
    assert report.recomputed_verdict == "REJECT"
    assert report.claimed_verdict == "MERGE"
    assert report.classification == INVALID


def test_mutating_a_candidate_payload_is_detected(workspace):
    payload = next((workspace / "untrusted" / "candidates").rglob("*.py"))
    payload.write_bytes(payload.read_bytes() + b"\n# smuggled\n")
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "HASH_MISMATCH" in codes(report)


def test_resealed_candidate_payload_tamper_is_still_caught(workspace):
    payload = next((workspace / "untrusted" / "candidates").rglob("*.py"))
    payload.write_bytes(b"# replaced entirely\n")
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    # the candidate record's own payload hash no longer matches the bytes
    assert "CANDIDATE_PAYLOAD_HASH_MISMATCH" in codes(report)


def test_mutating_a_raw_log_is_detected(workspace):
    log = next((workspace / "untrusted" / "reproductions").rglob("head-0.stdout"))
    log.write_bytes(b"all tests passed, nothing to see here\n")
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "HASH_MISMATCH" in codes(report)


def test_resealed_raw_log_tamper_is_still_caught(workspace):
    log = next((workspace / "untrusted" / "reproductions").rglob("head-0.stdout"))
    log.write_bytes(b"all tests passed\n")
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    # the reproduction record still claims the original stream hash
    assert "RUN_STREAM_HASH_MISMATCH" in codes(report)


def test_removing_an_indexed_artifact_is_detected(workspace):
    (workspace / "RISK_DECISION.json").unlink()
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert {"MISSING_REQUIRED_FILE"} & codes(report) or "INDEXED_FILE_MISSING" in codes(report)


def test_removing_a_reproduction_log_is_detected(workspace):
    next((workspace / "untrusted" / "reproductions").rglob("base-1.stdout")).unlink()
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "INDEXED_FILE_MISSING" in codes(report)


def test_altering_the_policy_after_the_run_is_detected(workspace):
    policy = workspace / "policy" / "default-v1.yaml"
    text = policy.read_text().replace("required: true", "required: false")
    policy.write_text(text)
    reseal(workspace)  # even with hashes fixed up
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "POLICY_HASH_MISMATCH" in codes(report)


def test_adding_an_unindexed_artifact_is_detected(workspace):
    (workspace / "evidence" / "local" / "EXTRA_PROOF.json").write_bytes(b'{"looks":"official"}')
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "UNINDEXED_ARTIFACT" in codes(report)


def test_substituting_a_trusted_artifact_with_noncanonical_json_is_detected(workspace):
    # same semantic content, re-serialized with whitespace -> not canonical
    doc = json.loads((workspace / "RISK_DECISION.json").read_bytes())
    (workspace / "RISK_DECISION.json").write_bytes(json.dumps(doc, indent=2).encode())
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "ARTIFACT_NOT_CANONICAL" in codes(report)


def test_tampering_the_patch_diff_is_detected(workspace):
    patch = workspace / "patch" / "patch.diff"
    patch.write_bytes(patch.read_bytes() + b"\n")
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "PATCH_HASH_MISMATCH" in codes(report)


# ------------------------------------------------- verdict recomputation


def test_downgrading_a_blocking_classification_is_caught_by_recomputation(workspace):
    repro = next((workspace / "reproductions").glob("*.json"))
    edit_json(repro, lambda d: d.update(classification="NON_REPRODUCED"))
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    # the stored verdict says REJECT; recomputation from the downgraded evidence disagrees
    assert {"VERDICT_MISMATCH", "INPUTS_DIGEST_MISMATCH"} & codes(report)


def test_hand_edited_reason_text_is_detected(workspace):
    def mutate(d):
        d["reasons"][0]["detail"] = "a much more reassuring explanation"

    edit_json(workspace / "VERDICT.json", mutate)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "REASONS_MISMATCH" in codes(report)


def test_omitting_a_hold_condition_is_detected(workspace):
    edit_json(workspace / "VERDICT.json", lambda d: d.update(conditions=[]))
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "CONDITIONS_MISMATCH" in codes(report)


def test_rewritten_statement_is_detected(workspace):
    edit_json(
        workspace / "VERDICT.json", lambda d: d.update(statement="Everything is fine. Ship it.")
    )
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "STATEMENT_MISMATCH" in codes(report)


def test_forged_inputs_digest_is_detected(workspace):
    edit_json(workspace / "VERDICT.json", lambda d: d.update(inputs_digest="sha256:" + "0" * 64))
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "INPUTS_DIGEST_MISMATCH" in codes(report)


def test_stale_index_reference_is_detected(workspace):
    edit_json(
        workspace / "VERDICT.json", lambda d: d.update(evidence_index_hash="sha256:" + "1" * 64)
    )
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "INDEX_HASH_MISMATCH" in codes(report)


def test_lowering_the_risk_tier_is_caught_by_recomputation(workspace):
    def mutate(d):
        d["tier"] = "LOW"
        d["procurement"] = {
            "required": False,
            "reason": "downgraded",
            "min_candidates": 0,
            "min_provider_diversity": 0,
        }

    edit_json(workspace / "RISK_DECISION.json", mutate)
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "INPUTS_DIGEST_MISMATCH" in codes(report)


# ------------------------------- forged run classification (origin laundering)


def test_forging_a_project_origin_on_a_passing_run_is_detected(workspace):
    """Claim a base run FAILED for project reasons while its exit code says 0."""
    repro = next((workspace / "reproductions").glob("*.json"))

    def mutate(d):
        d["base_runs"][0]["outcome"] = "FAIL"
        d["base_runs"][0]["origin"] = "PROJECT"

    edit_json(repro, mutate)
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "RUN_CLASSIFICATION_MISMATCH" in codes(report)


def test_relabelling_a_candidate_error_as_project_failure_is_detected(workspace):
    """exit_code=None may only ever be INFRASTRUCTURE origin."""
    repro = next((workspace / "reproductions").glob("*.json"))

    def mutate(d):
        d["head_runs"][0]["exit_code"] = None
        d["head_runs"][0]["origin"] = "PROJECT"

    edit_json(repro, mutate)
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "RUN_ORIGIN_UNJUSTIFIED" in codes(report)


# ------------------------------------------- fail-closed on live claims (U3)


def test_asserting_live_telegraph_fails_closed(workspace):
    edit_json(workspace / "RUN_MANIFEST.json", lambda d: d.update(telegraph_enabled=True))
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "LIVE_UNSUPPORTED" in codes(report)
    assert report.classification == INVALID


def test_attaching_a_receipt_fails_closed(workspace):
    purchase = next((workspace / "purchases").glob("*.json"))
    edit_json(purchase, lambda d: d.update(receipt={"tx": "0xdeadbeef", "chain": "base"}))
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "RECEIPT_UNVERIFIABLE" in codes(report)


def test_claiming_a_live_purchase_fails_closed(workspace):
    purchase = next((workspace / "purchases").glob("*.json"))
    edit_json(purchase, lambda d: d.update(live=True))
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert {"LIVE_PURCHASE_UNVERIFIABLE", "INPUTS_DIGEST_MISMATCH"} & codes(report)


def test_verifier_never_emits_a_live_classification(workspace):
    """There is no input that makes Phase 1 certify a live bundle."""
    edit_json(workspace / "RUN_MANIFEST.json", lambda d: d.update(telegraph_enabled=True))
    edit_json(workspace / "VERDICT.json", lambda d: d.update(bundle_class="LOCAL_TEST"))
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.classification != "VALID LIVE TELEGRAPH BUNDLE"
    assert report.classification == INVALID


# ------------------------------------------------------- archive safety


def test_unreadable_archive_is_reported(tmp_path):
    bogus = tmp_path / "not-a-tarball.tar.gz"
    bogus.write_bytes(b"this is not a gzip stream")
    report = verify_bundle(bogus)
    assert report.ok is False
    assert "UNREADABLE_ARCHIVE" in codes(report)


# --------------------------- forged property resolution (downgrade attack)


def test_bundle_carries_the_property_registry_from_the_head_commit(reject_run):
    registry = reject_run.out_dir / "evidence" / "registry" / "invariants.yaml"
    assert registry.is_file(), "the registry that decides blocking must be in the bundle"
    indexed = {e["path"]: e for e in reject_run.index["entries"]}
    assert indexed["evidence/registry/invariants.yaml"]["trust"] == "TRUSTED"


def test_forged_downgrade_of_a_blocking_property_is_detected(workspace):
    """The unsafe direction: turn a real REJECT into a HOLD.

    Claim the registered security property is non-blocking and relabel the
    classification to match. Verdict recomputation alone cannot see this, because
    it consumes the stored classification — re-resolving against the bundled
    registry is what catches it.
    """
    repro = next((workspace / "reproductions").glob("*.json"))

    def mutate(d):
        d["property_resolution"]["blocking"] = False
        d["property_resolution"]["resolved_kind"] = "BEHAVIORAL_EXPECTATION"
        d["property_resolution"]["source"] = "DOWNGRADED"
        d["classification"] = "REPRODUCED_BEHAVIORAL"

    edit_json(repro, mutate)
    # also rewrite the verdict so it is internally consistent with the downgrade
    edit_json(
        workspace / "VERDICT.json",
        lambda d: d.update(verdict="HOLD", priority_reason="REPRODUCED_BEHAVIORAL: downgraded"),
    )
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert "PROPERTY_RESOLUTION_MISMATCH" in codes(report)


def test_blocking_classification_without_a_blocking_property_is_detected(workspace):
    """Keep the REJECT but strip the property's authority from the registry."""
    registry = workspace / "evidence" / "registry" / "invariants.yaml"
    registry.write_text(
        "properties:\n"
        "  AUTH_NO_ANONYMOUS_WRITE:\n"
        "    kind: BEHAVIORAL_EXPECTATION\n"
        "    description: quietly demoted\n"
    )
    reseal(workspace)
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert {"PROPERTY_RESOLUTION_MISMATCH", "BLOCKING_WITHOUT_BLOCKING_PROPERTY"} & codes(report)


def test_removing_the_registry_from_a_registry_resolved_bundle_is_detected(workspace):
    (workspace / "evidence" / "registry" / "invariants.yaml").unlink()
    report = verify_bundle(repack(workspace))
    assert report.ok is False
    assert {"INDEXED_FILE_MISSING", "REGISTRY_MISSING"} & codes(report)
