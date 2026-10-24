"""End-to-end gate runs and independent verification (spec §17-§21).

The headline demo: the repository's own suite passes at head, yet a candidate
counterexample reproduces a blocking regression, and the gate REJECTS.
"""

from __future__ import annotations

import json
import tarfile

import pytest
from tests.conftest import POLICY_PATH, candidate_fixture

from counterproof.cli import main
from counterproof.evidence.hashing import hash_bytes
from counterproof.pipeline import run_gate
from counterproof.verify.bundle import VALID_LOCAL_TEST, verify_bundle

pytestmark = [pytest.mark.sandbox, pytest.mark.e2e]

BLOCKING = candidate_fixture("authz_anonymous_write.json")
BEHAVIORAL = candidate_fixture("behavioral_unknown_property.json")
NONREPRO = candidate_fixture("nonreproduced_passes_both.json")


def gate(demo_repo, out, base_key, head_key, fixtures=()):
    return run_gate(
        demo_repo["path"],
        demo_repo[base_key],
        demo_repo[head_key],
        str(POLICY_PATH),
        candidate_fixtures=list(fixtures),
        out_root=str(out),
    )


@pytest.fixture(scope="module")
def reject(demo_repo, sandbox_backend, tmp_path_factory):
    return gate(demo_repo, tmp_path_factory.mktemp("reject"), "base", "head", [BLOCKING])


@pytest.fixture(scope="module")
def hold(demo_repo, sandbox_backend, tmp_path_factory):
    return gate(demo_repo, tmp_path_factory.mktemp("hold"), "base", "head", [BEHAVIORAL, NONREPRO])


@pytest.fixture(scope="module")
def hold_no_candidates(demo_repo, sandbox_backend, tmp_path_factory):
    return gate(demo_repo, tmp_path_factory.mktemp("holdnc"), "base", "head")


@pytest.fixture(scope="module")
def merge(demo_repo, sandbox_backend, tmp_path_factory):
    return gate(demo_repo, tmp_path_factory.mktemp("merge"), "head", "docs")


# --------------------------------------------------- the headline demo


def test_local_checks_alone_find_no_regression(reject):
    """The premise: the repository's own suite is green at head."""
    by_tool = {c["tool"]: c for c in reject.local_checks["checks"]}
    assert by_tool["pytest"]["status"] == "PASS"


def test_counterproof_rejects_on_a_reproduced_blocking_counterexample(reject):
    assert reject.risk["tier"] == "HIGH"
    assert [r["classification"] for r in reject.reproductions] == ["REPRODUCED_BLOCKING"]
    assert reject.verdict["verdict"] == "REJECT"
    assert reject.verdict["priority_reason"].startswith("REPRODUCED_BLOCKING")


def test_reject_statement_does_not_overclaim(reject):
    statement = reject.verdict["statement"]
    assert "not that the patch is the only possible cause" in statement
    assert "BUNDLE CLASS LOCAL_TEST" in statement


# ------------------------------------------------------- HOLD semantics


def test_behavioral_disagreement_holds_rather_than_rejects(hold):
    classifications = {r["classification"] for r in hold.reproductions}
    assert classifications == {"REPRODUCED_BEHAVIORAL", "NON_REPRODUCED"}
    assert hold.verdict["verdict"] == "HOLD"
    codes = {r["code"] for r in hold.verdict["reasons"]}
    assert "REPRODUCED_BEHAVIORAL" in codes
    assert "PROCUREMENT_NOT_LIVE" in codes


def test_high_tier_with_no_procurement_holds(hold_no_candidates):
    assert hold_no_candidates.risk["tier"] == "HIGH"
    assert hold_no_candidates.reproductions == []
    assert hold_no_candidates.verdict["verdict"] == "HOLD"
    codes = {r["code"] for r in hold_no_candidates.verdict["reasons"]}
    assert codes == {"PROCUREMENT_NOT_LIVE"}


# ------------------------------------------------------ MERGE semantics


def test_docs_only_change_is_low_and_merges(merge):
    assert merge.risk["tier"] == "LOW"
    assert merge.risk["procurement"]["required"] is False
    assert merge.verdict["verdict"] == "MERGE"


def test_merge_verdict_carries_the_fixed_disclaimer(merge):
    assert "This is not a statement that the patch is correct." in merge.verdict["statement"]
    md = (merge.out_dir / "VERDICT.md").read_text()
    assert "This is not a statement that the patch is correct." in md
    assert "# Counterproof verdict: MERGE" in md


def test_merge_run_has_no_procurement_artifacts(merge):
    assert merge.manifest["telegraph_adapter"] == "none"
    assert not (merge.out_dir / "purchases").exists()


# -------------------------------------------------- manifest / identity


@pytest.mark.parametrize("scenario", ["reject", "hold", "merge"])
def test_telegraph_is_never_enabled(request, scenario):
    result = request.getfixturevalue(scenario)
    assert result.manifest["telegraph_enabled"] is False
    assert result.manifest["telegraph_adapter"] in ("none", "mock")
    assert result.verdict["bundle_class"] == "LOCAL_TEST"
    assert result.verdict["phase"] == "1"


def test_patch_identity_is_reproducible_across_runs(reject, demo_repo, tmp_path_factory):
    again = gate(demo_repo, tmp_path_factory.mktemp("again"), "base", "head", [BLOCKING])
    assert again.manifest["patch_hash"] == reject.manifest["patch_hash"]
    assert again.verdict["verdict"] == reject.verdict["verdict"]


def test_manifest_records_the_sandbox_backend(reject):
    assert reject.manifest["environment"]["sandbox_backend"] in ("docker", "bubblewrap")
    assert reject.manifest["environment"]["tool_versions"].get("git")


# ----------------------------------------------------------- the bundle


def test_bundle_makes_the_absence_of_live_procurement_obvious(reject):
    notice = (reject.out_dir / "purchases" / "README.NOT-LIVE.txt").read_text()
    assert "THIS DIRECTORY CONTAINS NO PURCHASES" in notice
    assert "no USDC was" in notice
    purchase = json.loads(next((reject.out_dir / "purchases").glob("*.json")).read_text())
    assert purchase["live"] is False
    assert purchase["receipt"] is None
    assert "NOT A PURCHASE" in purchase["warning"]


def test_bundle_contains_the_expected_tree(reject):
    with tarfile.open(reject.bundle_path) as tar:
        names = set(tar.getnames())
    for required in (
        "RUN_MANIFEST.json",
        "RISK_DECISION.json",
        "VERDICT.json",
        "VERDICT.md",
        "EVIDENCE_INDEX.json",
        "evidence/local/LOCAL_CHECKS.json",
        "patch/patch.diff",
        "logs/run.log",
    ):
        assert required in names, f"bundle missing {required}"
    assert any(n.startswith("candidates/") for n in names)
    assert any(n.startswith("reproductions/") for n in names)
    assert any(n.startswith("untrusted/") for n in names)
    assert any(n.startswith("policy/") for n in names)


def test_verdict_files_are_deliberately_not_indexed(reject):
    indexed = {e["path"] for e in reject.index["entries"]}
    assert "VERDICT.json" not in indexed
    assert "VERDICT.md" not in indexed
    assert "EVIDENCE_INDEX.json" not in indexed
    assert "RUN_MANIFEST.json" in indexed


def test_index_hash_is_referenced_by_the_verdict(reject):
    raw = (reject.out_dir / "EVIDENCE_INDEX.json").read_bytes()
    assert reject.verdict["evidence_index_hash"] == hash_bytes(raw)


def test_every_indexed_artifact_is_trust_classified(reject):
    for entry in reject.index["entries"]:
        assert entry["trust"] in ("TRUSTED", "UNTRUSTED")
    untrusted = {e["path"] for e in reject.index["entries"] if e["trust"] == "UNTRUSTED"}
    assert "patch/patch.diff" in untrusted
    assert any(p.startswith("untrusted/") for p in untrusted)
    assert any(p.startswith("candidates/") for p in untrusted)


# ------------------------------------------------- offline verification


@pytest.mark.parametrize("scenario", ["reject", "hold", "hold_no_candidates", "merge"])
def test_every_bundle_verifies_as_a_local_test_bundle(request, scenario):
    result = request.getfixturevalue(scenario)
    report = verify_bundle(result.bundle_path)
    assert report.ok is True, [f.code for f in report.findings]
    assert report.classification == VALID_LOCAL_TEST
    assert report.recomputed_verdict == result.verdict["verdict"]


def test_verifier_can_also_recompute_the_patch_from_the_repo(reject, demo_repo):
    report = verify_bundle(reject.bundle_path, repo=demo_repo["path"])
    assert report.ok is True, [f.code for f in report.findings]


# ------------------------------------------------------------------ CLI


def test_cli_run_exit_codes(demo_repo, tmp_path, sandbox_backend, capsys):
    out = tmp_path / "cli"
    code = main(
        [
            "run",
            "--repo",
            demo_repo["path"],
            "--base",
            demo_repo["base"],
            "--head",
            demo_repo["head"],
            "--policy",
            str(POLICY_PATH),
            "--candidate-fixture",
            BLOCKING,
            "--out",
            str(out),
            "--json",
        ]
    )
    assert code == 20, "REJECT must exit 20"
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "REJECT"
    assert payload["classifications"] == ["REPRODUCED_BLOCKING"]

    assert main(["verify", payload["bundle"]]) == 0
    assert main(["inspect", payload["bundle"]]) == 0


def test_cli_merge_exits_zero(demo_repo, tmp_path, sandbox_backend, capsys):
    code = main(
        [
            "run",
            "--repo",
            demo_repo["path"],
            "--base",
            demo_repo["head"],
            "--head",
            demo_repo["docs"],
            "--policy",
            str(POLICY_PATH),
            "--out",
            str(tmp_path / "cli2"),
            "--json",
        ]
    )
    capsys.readouterr()
    assert code == 0


def test_cli_exposes_no_misleading_mock_telegraph_option(capsys):
    """Fixtures are named as test machinery; there is no production-looking flag."""
    with pytest.raises(SystemExit):
        main(["run", "--help"])
    # argparse re-wraps help text, so compare on normalized whitespace
    run_help = " ".join(capsys.readouterr().out.split())
    assert "--mock-telegraph" not in run_help
    assert "--candidate-fixture" in run_help
    assert "TEST MACHINERY ONLY" in run_help
    assert "never evidence of live procurement" in run_help


def test_cli_verify_rejects_a_bad_bundle(tmp_path, capsys):
    bad = tmp_path / "bad.tar.gz"
    bad.write_bytes(b"not a tarball")
    assert main(["verify", str(bad)]) == 1
    capsys.readouterr()
