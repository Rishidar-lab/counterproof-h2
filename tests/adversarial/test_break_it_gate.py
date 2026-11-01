"""Break-it: the gate must fail closed on a *damaged copy* of the live bundle.

Telegraph explicitly expects a judge to exercise a failure case. `verify_job_bundle`
already has adversarial coverage of every attack it knows; these tests pick the
attack up one level and assert the **product** behaves safely end to end — the
gate goes to HOLD/`G0`, the page still renders, and the canonical sealed bundle is
never mutated.

Every case works on ``shutil.copytree`` of the real sealed qualifying bundle, so
the attack is realistic (a hostile or damaged mirror), not synthetic.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from counterproof.evidence.jobbundle import verify_job_bundle
from counterproof.reviewer.model import build_model
from counterproof.reviewer.render import HOLD, action_gate, render_site

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b"
PROFILE = REPO_ROOT / "config" / "telegraph" / "sepolia.yaml"
COORD_ROOT = REPO_ROOT / "evidence" / "coordination"


def _copy(tmp_path: Path, name: str = "bundle") -> Path:
    dst = tmp_path / name
    shutil.copytree(LIVE, dst)
    return dst


def _gate_of(bundle: Path) -> dict:
    model = build_model(bundle, profile_path=PROFILE, coordination_root=COORD_ROOT)
    return action_gate(model)


def _reseal(d: Path) -> None:
    """Rewrite the manifest self-hash and listing, as a careful forger would."""
    mp = d / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    manifest.pop("manifest_sha256", None)
    self_hash = hashlib.sha256(json.dumps(manifest, indent=2, sort_keys=True).encode()).hexdigest()
    manifest["manifest_sha256"] = self_hash
    mp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    lines = [f"{e['sha256']}  {e['path']}" for e in manifest["artifacts"]]
    lines.append(f"{self_hash}  manifest.json")
    (d / "hashes.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _assert_fails_closed(bundle: Path, needle: str) -> None:
    rep = verify_job_bundle(bundle)
    assert not rep.ok, "the attack must be detected"
    assert any(needle in f for f in rep.findings), rep.findings
    gate = _gate_of(bundle)
    assert gate["gate"] == HOLD
    assert gate["rule"] == "G0"
    assert gate["fail_closed"] is True


# --------------------------------------------------------------------- attacks


def test_the_untouched_copy_verifies_and_holds_for_the_real_reason(tmp_path: Path) -> None:
    gate = _gate_of(_copy(tmp_path))
    assert gate["gate"] == HOLD
    assert gate["rule"] == "G3"  # the live answer carried no runnable action


def test_artifact_hash_mismatch_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    (d / "verdict.json").write_text('{"verdict": "CONFIRMED"}\n', encoding="utf-8")
    _assert_fails_closed(d, "hash mismatch")


def test_incomplete_bundle_missing_artifact_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    (d / "payment_observation.json").unlink()
    _assert_fails_closed(d, "missing artifact")


def test_malformed_manifest_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    (d / "manifest.json").write_text("{not json", encoding="utf-8")
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert _gate_of(d)["rule"] == "G0"


def test_absent_manifest_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    (d / "manifest.json").unlink()
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert _gate_of(d)["rule"] == "G0"


def test_edited_manifest_without_resealing_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    mp = d / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    manifest["artifact_count"] = 999
    mp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    _assert_fails_closed(d, "manifest self-hash mismatch")


def test_verdict_that_disagrees_with_its_own_evidence_fails_closed(tmp_path: Path) -> None:
    """The provider-style attack: assert success in verdict.json, keep the evidence."""
    d = _copy(tmp_path)
    (d / "verdict.json").write_text(
        json.dumps(
            {"verdict": "CONFIRMED", "patch_effect": "REJECT", "reason": "trust me"},
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    _reseal(d)
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert any("verdict mismatch" in f for f in rep.findings), rep.findings
    assert _gate_of(d)["rule"] == "G0"


def test_truncated_artifact_fails_closed(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    p = d / "verification" / "result.json"
    p.write_bytes(p.read_bytes()[:10])
    rep = verify_job_bundle(d)
    assert not rep.ok  # hash mismatch or JSON error, both are findings
    assert _gate_of(d)["rule"] == "G0"


# ------------------------------------------------------- non-destructive proof


def test_attacks_never_touch_the_canonical_bundle(tmp_path: Path) -> None:
    def fingerprint() -> dict[str, str]:
        return {
            p.relative_to(LIVE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(LIVE.rglob("*"))
            if p.is_file()
        }

    before = fingerprint()
    d = _copy(tmp_path)
    (d / "verdict.json").write_text("{}", encoding="utf-8")
    (d / "manifest.json").unlink()
    _gate_of(d)
    render_site(
        build_model(d, profile_path=PROFILE, coordination_root=COORD_ROOT),
        tmp_path / "site",
    )
    assert fingerprint() == before


def test_a_damaged_bundle_still_renders_with_the_hold_word(tmp_path: Path) -> None:
    d = _copy(tmp_path)
    (d / "verdict.json").write_text("{}", encoding="utf-8")
    model = build_model(d, profile_path=PROFILE, coordination_root=COORD_ROOT)
    summary = render_site(model, tmp_path / "site")
    assert summary["gate"] == HOLD
    assert summary["rule"] == "G0"
    page = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert "G0" in page
    assert "MISSING" in page or "hash mismatch" in page


@pytest.mark.parametrize("rel", ["hashes.sha256", "verification/result.json"])
def test_deleting_required_files_is_a_finding_not_a_crash(tmp_path: Path, rel: str) -> None:
    d = _copy(tmp_path)
    (d / rel).unlink()
    rep = verify_job_bundle(d)
    assert not rep.ok
    assert rep.findings
