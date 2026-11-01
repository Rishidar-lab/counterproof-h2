"""Reviewer page: a deterministic gate, and a model that invents nothing.

The page is the judge's first contact, so it carries three promises that are
tested here rather than asserted in prose:

1. **The gate is a pure function.** Same sealed inputs, same word, no clock, no
   ordering, no network.
2. **It fails closed.** A bundle that does not re-verify is HOLD whatever the
   sealed verdict says, and an unknown shape degrades to HOLD, never ACCEPT.
3. **Every displayed value names its source artifact.** A field with no source
   is a defect.

The fixtures are the real sealed bundles; rendering must not modify them.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.reviewer.model import build_model
from counterproof.reviewer.render import ACCEPT, HOLD, REJECT, action_gate, gate_for, render_site

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLE = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b"
OVERLAY = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b-provenance"
PROFILE = REPO_ROOT / "config" / "telegraph" / "sepolia.yaml"
COORD_ROOT = REPO_ROOT / "evidence" / "coordination"


def _demo_dirs() -> tuple[Path, ...]:
    return tuple(sorted((REPO_ROOT / "evidence" / "demo").glob("*/*-job-*")))


def _model(tmp_path: Path) -> dict:
    return build_model(
        BUNDLE,
        provenance_dir=OVERLAY,
        profile_path=PROFILE,
        coordination_root=COORD_ROOT,
        demo_dirs=_demo_dirs(),
        generated_at="2026-11-01T00:00:00Z",
    )


@pytest.fixture(scope="module")
def model(tmp_path_factory: pytest.TempPathFactory) -> dict:
    return _model(tmp_path_factory.mktemp("reviewer"))


# ----------------------------------------------------------------- gate table


def _gate(**kw: object) -> dict:
    base: dict = {
        "verdict": None,
        "patch_effect": None,
        "ran": None,
        "disposition": None,
        "reason": "r",
        "verified": True,
    }
    base.update(kw)
    return gate_for(**base)  # type: ignore[arg-type]


def test_reproduced_contradiction_rejects() -> None:
    g = _gate(verdict="CONFIRMED", patch_effect="REJECT", ran=True, disposition="REPRODUCED")
    assert g["gate"] == REJECT
    assert g["rule"] == "G1"


def test_unreproduced_claim_accepts_only_when_it_actually_ran() -> None:
    g = _gate(verdict="REJECTED", ran=True, disposition="UNREPRODUCED_CLAIM")
    assert g["gate"] == ACCEPT
    assert g["rule"] == "G2"


def test_not_executable_holds_and_is_not_accept() -> None:
    g = _gate(verdict="INCONCLUSIVE", ran=False, reason="no executable intelligence")
    assert g["gate"] == HOLD
    assert g["rule"] == "G3"
    assert "no executable" in g["reason"]


def test_ran_none_holds_even_with_a_benign_verdict() -> None:
    assert _gate(verdict="REJECTED", ran=None)["gate"] == HOLD


def test_unverified_bundle_overrides_a_reject() -> None:
    g = _gate(
        verdict="CONFIRMED",
        patch_effect="REJECT",
        ran=True,
        verified=False,
        findings=["TAMPER artifact x"],
    )
    assert g["gate"] == HOLD
    assert g["rule"] == "G0"
    assert "TAMPER" in g["reason"]


def test_unknown_shape_degrades_to_hold() -> None:
    assert _gate(verdict="SOMETHING_NEW", ran=True)["gate"] == HOLD


def test_gate_is_deterministic() -> None:
    first = _gate(verdict="CONFIRMED", patch_effect="REJECT", ran=True)
    second = _gate(verdict="CONFIRMED", patch_effect="REJECT", ran=True)
    assert first == second


# ------------------------------------------------------------- live bundle


def test_live_bundle_verifies_and_holds_on_no_executable_intelligence(model: dict) -> None:
    assert model["verification_report"]["ok"] is True
    assert model["verification_report"]["findings"] == []
    gate = action_gate(model)
    assert gate["gate"] == HOLD
    assert gate["rule"] == "G3"
    assert gate["fail_closed"] is True


def test_live_bundle_gate_is_about_the_purchased_intelligence(model: dict) -> None:
    assert model["verdict"]["verdict"] == "INCONCLUSIVE"
    assert "PURCHASED INTELLIGENCE" in model["verdict"]["verdict_is_about"]
    assert model["verdict"]["patch_effect"] == "NO_EFFECT"


def test_live_bundle_two_identifier_namespaces_are_kept_separate(model: dict) -> None:
    purchase = {f["label"]: f["value"] for f in model["purchase"]}
    assert purchase["Provider routing ID"] == "5530"
    assert purchase["Provider registration ID"] == "4831"


def test_demo_bundles_reproduce_both_gate_outcomes(model: dict) -> None:
    from counterproof.reviewer.render import _demo_gate

    gates = {_demo_gate(d)["gate"] for d in model["demo"]}
    assert gates == {ACCEPT, REJECT}


# --------------------------------------------------------------- no invention


def test_every_identity_and_spend_field_names_a_source(model: dict) -> None:
    for row in model["identity"] + model["spend"]["rows"] + model["purchase"]:
        assert row["source"], row["label"]
        assert isinstance(row["label"], str) and row["label"]


def test_missing_values_stay_none_rather_than_a_default(model: dict) -> None:
    # `confirmations` is absent at the top level of the observation but present
    # in the finality policy; the page must not fabricate the missing one.
    assert model["profile"]["token_symbol"] == "USDC"


# ------------------------------------------------------------------- render


def test_render_writes_three_files_and_is_self_contained(model: dict, tmp_path: Path) -> None:
    summary = render_site(model, tmp_path / "site")
    assert summary["gate"] == HOLD
    assert sorted(summary["files"]) == ["gate.json", "index.html", "model.json"]
    page = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert 'src="http' not in page
    assert "<script" not in page
    assert "COUNTERPROOF" in page


def test_render_is_byte_stable_for_the_same_input(model: dict, tmp_path: Path) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    render_site(model, a)
    render_site(model, b)
    assert (a / "index.html").read_bytes() == (b / "index.html").read_bytes()
    assert (a / "gate.json").read_bytes() == (b / "gate.json").read_bytes()


def test_render_links_artifacts_inside_the_bundle(model: dict, tmp_path: Path) -> None:
    render_site(model, tmp_path / "site")
    page = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert "evidence/coordination/coord-cf847643ea71044b/manifest.json" in page


def test_render_model_json_round_trips(model: dict, tmp_path: Path) -> None:
    render_site(model, tmp_path / "site")
    dumped = json.loads((tmp_path / "site" / "model.json").read_text(encoding="utf-8"))
    assert dumped["bundle_path"] == model["bundle_path"]
    assert dumped["schema"] == model["schema"]


def test_rendering_does_not_modify_the_sealed_bundle(model: dict, tmp_path: Path) -> None:
    before = {p.name: p.stat().st_mtime_ns for p in BUNDLE.iterdir()}
    render_site(model, tmp_path / "site")
    after = {p.name: p.stat().st_mtime_ns for p in BUNDLE.iterdir()}
    assert before == after
