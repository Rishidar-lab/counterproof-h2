"""Adversarial tests for `verify-job`, after the security review's F2/F3/F4.

The verifier is the thing a judge is asked to trust *instead of* the UI, so its
blind spots are the product's blind spots. These tests craft hostile bundles from
a real sealed one and assert that each attack is caught, and — equally important —
that the honest bundles still pass and that unlisted-but-additive files do not
produce a false alarm.

Attacks covered: artifact edit; `hashes.sha256`-only edit; digest lie in the
listing; extra unlisted file; false `artifact_count`; a manifest path that escapes
the bundle root; a claimed execution with no sealed runs; a claimed disposition
with `ran: false`.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from counterproof.evidence.jobbundle import derive_verdict, verify_job_bundle

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_POSITIVE = next((REPO_ROOT / "evidence" / "demo" / "positive").glob("*-job-*"))
DEMO_NEGATIVE = next((REPO_ROOT / "evidence" / "demo" / "negative").glob("*-job-*"))


def _copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def _reseal(d: Path) -> None:
    """Recompute the manifest self-hash and the listing, as a careful forger would."""
    mp = d / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    manifest.pop("manifest_sha256", None)
    self_hash = hashlib.sha256(json.dumps(manifest, indent=2, sort_keys=True).encode()).hexdigest()
    manifest["manifest_sha256"] = self_hash
    mp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    lines = [f"{e['sha256']}  {e['path']}" for e in manifest["artifacts"]]
    lines.append(f"{self_hash}  manifest.json")
    (d / "hashes.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _patch_manifest(d: Path, **changes: object) -> None:
    mp = d / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    manifest.update(changes)
    mp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


# ------------------------------------------------------------------- baselines


def test_the_real_demo_bundles_still_verify(tmp_path: Path) -> None:
    for src in (DEMO_POSITIVE, DEMO_NEGATIVE):
        rep = verify_job_bundle(_copy(src, tmp_path / src.name))
        assert rep.ok, rep.findings
        assert rep.findings == []


def test_untouched_bundle_has_no_findings_and_no_unlisted(tmp_path: Path) -> None:
    rep = verify_job_bundle(_copy(DEMO_POSITIVE, tmp_path / "b"))
    assert rep.checked > 0
    assert rep.unlisted == []


# -------------------------------------------------------------------- tampering


def test_an_edited_artifact_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    (d / "verdict.json").write_text('{"verdict": "CONFIRMED"}\n', encoding="utf-8")
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("hash mismatch" in f for f in rep.findings)


def test_a_digest_lie_in_the_listing_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    text = (d / "hashes.sha256").read_text(encoding="utf-8")
    first, rest = text.split("\n", 1)
    (d / "hashes.sha256").write_text("0" * 64 + rest, encoding="utf-8")
    assert first  # sanity
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("disagrees with the manifest" in f for f in rep.findings)


def test_a_listing_that_omits_an_artifact_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    lines = (d / "hashes.sha256").read_text(encoding="utf-8").splitlines()
    (d / "hashes.sha256").write_text("\n".join(lines[:-2]) + "\n", encoding="utf-8")
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("does not list" in f for f in rep.findings)


def test_a_false_artifact_count_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    _patch_manifest(d, artifact_count=999)
    _reseal(d)
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("artifact_count" in f for f in rep.findings)


def test_an_unlisted_file_is_reported_but_not_fatal(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    (d / "EXTRA.txt").write_text("hi\n", encoding="utf-8")
    rep = verify_job_bundle(d)
    assert rep.ok
    assert rep.unlisted == ["EXTRA.txt"]


def test_a_manifest_path_escaping_the_bundle_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    manifest["artifacts"].append(
        {"path": "../../../etc/hostname", "sha256": "deadbeef", "role": "x", "trust": "TRUSTED"}
    )
    (d / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    _reseal(d)
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("escapes the bundle root" in f for f in rep.findings)


def test_a_missing_listing_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    (d / "hashes.sha256").unlink()
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("no hashes.sha256" in f for f in rep.findings)


# ------------------------------------------------------- F2: claimed execution


def test_a_claimed_execution_with_no_sealed_runs_is_caught(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    shutil.rmtree(d / "verification" / "purchased")
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("seals no base-*.stdout" in f for f in rep.findings)
    assert any("seals no head-*.stdout" in f for f in rep.findings)


def test_a_disposition_without_execution_recomputes_to_inconclusive(tmp_path: Path) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    (d / "verification" / "result.json").write_text(
        json.dumps({"ran": False, "disposition": "UNREPRODUCED_CLAIM", "reason": "claimed"}),
        encoding="utf-8",
    )
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert rep.recomputed_verdict == "INCONCLUSIVE"
    assert any("while ran is false" in f for f in rep.findings)


def test_a_differential_that_contradicts_the_disposition_is_caught() -> None:
    assert derive_verdict("UNREPRODUCED_CLAIM", verification_ran=True)[0] == "REJECTED"
    assert derive_verdict("UNREPRODUCED_CLAIM", verification_ran=False)[0] == "INCONCLUSIVE"
    assert derive_verdict("REPRODUCED_CONTRADICTION", verification_ran=False)[0] == "INCONCLUSIVE"
    # a non-executable answer legitimately has a disposition without a run
    assert derive_verdict("MALFORMED_CLAIM", verification_ran=False)[0] == "INCONCLUSIVE"
    assert derive_verdict("REPRODUCTION_ERROR", verification_ran=False)[0] == "ERROR"


@pytest.mark.parametrize("rel", ["verification/result.json", "verdict.json"])
def test_result_and_verdict_are_actually_read(tmp_path: Path, rel: str) -> None:
    d = _copy(DEMO_POSITIVE, tmp_path / "b")
    (d / rel).write_text("{not json", encoding="utf-8")
    rep = verify_job_bundle(d)
    assert not rep.ok
