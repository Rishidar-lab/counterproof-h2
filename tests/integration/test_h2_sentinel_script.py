"""The runner script's gate: deterministic, no network, no spend.

Runs the real `scripts/h2_autonomous_coordination.sh` with a pinned clock and a
temporary sentinel path. Any case that blocks exits before `coordinate` starts,
so these tests never touch Sepolia.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "h2_autonomous_coordination.sh"

PRE = "2026-10-31T20:00:00Z"
POST = "2026-11-01T00:05:00Z"


def run_script(*args: str, env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(SCRIPT), *args],
        cwd=REPO_ROOT,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=120,
    )


def write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def v1(path: Path) -> dict:
    doc = {
        "schema": "cp-h2-coordination-complete-v1",
        "completed_at": "2026-10-31T17:23:56Z",
        "coordination_result": "AUTONOMOUS_SUCCESS",
        "settlement": "CONFIRMED",
        "verdict": "CONFIRMED",
        "coordination_id": "coord-x",
        "evidence_dir": "/tmp/pytest",
    }
    write(path, doc)
    return doc


def v2(path: Path, *, epoch: str = "h2-qualifying-1") -> dict:
    ev = path.parent / "evidence"
    write(ev / "manifest.json", {"manifest_sha256": "sha256:" + "ab" * 32})
    doc = {
        "schema": "cp-h2-coordination-complete-v2",
        "run_class": "QUALIFYING",
        "acquisition_epoch": epoch,
        "completed_at": "2026-11-01T00:05:00Z",
        "event_window_validated": True,
        "settlement": "CONFIRMED",
        "coordination_id": "coord-x",
        "purchase_id": "sha256:" + "ef" * 32,
        "purchase_count": 1,
        "evidence_dir": str(ev),
        "manifest_sha256": "sha256:" + "ab" * 32,
    }
    write(path, doc)
    return doc


def test_status_shows_pre_event_validation_but_qualifying_absent(tmp_path):
    sentinel = tmp_path / "state" / "h2_coordination_complete.json"
    v1(sentinel)
    write(
        tmp_path / "state" / "history" / "pre_event_validation-20261031T172356Z.json", v1(sentinel)
    )
    out = run_script(
        "--status", env={"COUNTERPROOF_SENTINEL": str(sentinel), "COUNTERPROOF_NOW": PRE}
    )
    assert out.returncode == 0, out.stderr
    text = out.stdout
    assert "event window: PRE_EVENT" in text
    assert "pre-event validation: PRESENT" in text
    assert "qualifying sentinel: ABSENT" in text
    assert "qualifying slot: AVAILABLE AFTER EVENT OPEN" in text
    assert "scheduled run:" in text


def test_live_before_the_window_reports_the_window_block(tmp_path):
    sentinel = tmp_path / "state" / "h2_coordination_complete.json"
    v1(sentinel)
    out = run_script(
        "--live", env={"COUNTERPROOF_SENTINEL": str(sentinel), "COUNTERPROOF_NOW": PRE}
    )
    assert out.returncode == 0, out.stderr
    assert "event window is PRE_EVENT" in out.stdout
    assert "BLOCKED" in out.stdout
    assert sentinel.is_file(), "a window-block must not archive the validation record"


def test_live_after_the_window_proceeds_past_a_validation_record(tmp_path):
    """The exact production bug: the old validation marker must not abort the run."""
    sentinel = tmp_path / "state" / "h2_coordination_complete.json"
    v1(sentinel)
    env = {"COUNTERPROOF_SENTINEL": str(sentinel), "COUNTERPROOF_NOW": POST}
    # First: the gate itself must not block. (No network needed to inspect lines.)
    gate = subprocess.run(
        [
            str(REPO_ROOT / ".venv" / "bin" / "python"),
            "-m",
            "counterproof.coordination.sentinel",
            "gate",
            "--sentinel",
            str(sentinel),
            "--epoch",
            "h2-qualifying-1",
            "--archive",
        ],
        cwd=REPO_ROOT,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert gate.returncode == 0, gate.stderr
    assert "PROCEED" in gate.stdout
    assert "archived" in gate.stdout
    assert not sentinel.exists()
    assert list((tmp_path / "state" / "history").glob("pre_event_validation-*.json"))


def test_live_after_the_window_blocks_on_a_same_epoch_qualifying_sentinel(tmp_path):
    sentinel = tmp_path / "state" / "h2_coordination_complete.json"
    v2(sentinel)
    out = run_script(
        "--live", env={"COUNTERPROOF_SENTINEL": str(sentinel), "COUNTERPROOF_NOW": POST}
    )
    assert out.returncode == 0, out.stderr
    assert "already present" in out.stdout
    assert "BLOCKED" in out.stdout
    assert sentinel.is_file()
