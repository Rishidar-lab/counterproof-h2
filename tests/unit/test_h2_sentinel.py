"""H2 sentinel policy: validation state must never look like a qualifying purchase.

Deterministic tests for the classification, the qualifying predicate, and the
live gate — including the exact regression that a pre-event validation record
must not block the qualifying run after the event window opens.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from counterproof.coordination import sentinel as S

BEFORE = S.EVENT_WINDOW_START - timedelta(hours=5)
AFTER = S.EVENT_WINDOW_START + timedelta(minutes=5)
DEFAULT = S.DEFAULT_EPOCH


def write_json(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")


def sentinel_path(tmp_path: Path) -> Path:
    return tmp_path / "state" / "h2_coordination_complete.json"


def v1_pre_event(path: Path) -> dict:
    """The exact shape of the accidental pre-event validation marker."""
    doc = {
        "schema": S.SCHEMA_V1,
        "completed_at": "2026-10-31T17:23:56Z",
        "coordination_id": "coord-fa6e9d358e0dd17f",
        "coordination_result": "AUTONOMOUS_SUCCESS",
        "settlement": "CONFIRMED",
        "verdict": "CONFIRMED",
        "job_id": "job-9724ba4ca39db6b8",
        "purchase_id": "sha256:" + "ed" * 32,
        "intent_hash": "sha256:" + "18" * 32,
        "evidence_dir": "/home/parzival/.cache/opencode-tmp/pytest-of-parzival/pytest-95/x",
    }
    write_json(path, doc)
    return doc


def v2_qualifying(
    path: Path,
    *,
    epoch: str = DEFAULT,
    completed_at: str = "2026-11-01T00:05:00Z",
    settlement: str = "CONFIRMED",
    evidence: bool = True,
    manifest_sha256: str | None = "sha256:" + "ab" * 32,
    **over,
) -> dict:
    ev = path.parent / "evidence" / "coord-test"
    if evidence:
        write_json(
            ev / "manifest.json", {"manifest_sha256": "sha256:" + "ab" * 32, "artifacts": []}
        )
    doc = {
        "schema": S.SCHEMA_V2,
        "run_class": "QUALIFYING",
        "acquisition_epoch": epoch,
        "event_window_start": "2026-11-01T00:00:00Z",
        "event_window_end": "2026-12-01T23:59:59Z",
        "completed_at": completed_at,
        "event_window_validated": True,
        "coordination_id": "coord-test",
        "job_id": "job-test",
        "intent_hash": "sha256:" + "cd" * 32,
        "purchase_id": "sha256:" + "ef" * 32,
        "purchase_count": 1,
        "settlement": settlement,
        "settlement_source": "observed",
        "verdict": "CONFIRMED",
        "coordination_result": "AUTONOMOUS_SUCCESS",
        "evidence_dir": str(ev),
        "git_commit": "0" * 40,
        "manifest_sha256": manifest_sha256,
    }
    doc.update(over)
    write_json(path, doc)
    return doc


# ------------------------------------------------------------- classification


def test_pre_event_v1_is_classified_as_validation_not_qualifying(tmp_path):
    p = sentinel_path(tmp_path)
    doc = v1_pre_event(p)
    verdict = S.load(p)
    assert verdict.state == S.PRE_EVENT_VALIDATION
    assert verdict.present
    ok, failures = S.is_qualifying(doc, expected_epoch=DEFAULT)
    assert ok is False
    assert any("schema" in f for f in failures), failures
    # AUTONOMOUS_SUCCESS alone is not qualification
    assert doc["coordination_result"] == "AUTONOMOUS_SUCCESS"


def test_v2_validation_after_window_is_validation(tmp_path):
    p = sentinel_path(tmp_path)
    write_json(
        p,
        {"schema": S.SCHEMA_V2, "run_class": "VALIDATION", "completed_at": "2026-11-02T10:00:00Z"},
    )
    assert S.load(p).state == S.VALIDATION


def test_unknown_schema_and_bad_json_fail_safe(tmp_path):
    p = sentinel_path(tmp_path)
    write_json(p, {"schema": "cp-something-else-v9"})
    verdict = S.load(p)
    assert verdict.state == S.UNKNOWN
    assert S.is_qualifying(verdict.record, expected_epoch=DEFAULT)[0] is False
    decision = S.gate(p, epoch=DEFAULT, now=AFTER)
    assert not decision.blocked and decision.action == "PROCEED_AFTER_ARCHIVE"
    p.write_text("{not json", encoding="utf-8")
    assert S.load(p).state == S.MALFORMED


# ------------------------------------------------------------------ predicate


def test_v2_qualifying_record_validates(tmp_path):
    p = sentinel_path(tmp_path)
    doc = v2_qualifying(p)
    ok, failures = S.is_qualifying(doc, expected_epoch=DEFAULT)
    assert ok, failures


def test_wrong_epoch_is_not_qualifying(tmp_path):
    p = sentinel_path(tmp_path)
    doc = v2_qualifying(p, epoch="h2-other")
    ok, failures = S.is_qualifying(doc, expected_epoch=DEFAULT)
    assert not ok
    assert any("acquisition_epoch" in f for f in failures), failures


def test_timestamp_before_the_window_is_not_qualifying(tmp_path):
    """Test F: a QUALIFYING-shaped record completed pre-window is NOT qualifying."""
    p = sentinel_path(tmp_path)
    doc = v2_qualifying(p, completed_at="2026-10-30T23:00:00Z")
    ok, failures = S.is_qualifying(doc, expected_epoch=DEFAULT)
    assert not ok
    assert any("completed_at" in f for f in failures), failures


def test_evidence_must_exist_and_manifest_must_agree(tmp_path):
    p = sentinel_path(tmp_path)
    no_ev = v2_qualifying(p, evidence=False)
    ok, failures = S.is_qualifying(no_ev, expected_epoch=DEFAULT)
    assert not ok and any("evidence_dir_exists" in f for f in failures)

    mismatch = v2_qualifying(p, manifest_sha256="sha256:" + "ff" * 32)
    ok, failures = S.is_qualifying(mismatch, expected_epoch=DEFAULT)
    assert not ok and any("manifest_sha256" in f for f in failures)

    missing_hash = v2_qualifying(p, manifest_sha256=None)
    ok, _ = S.is_qualifying(missing_hash, expected_epoch=DEFAULT)
    assert ok, "a sentinel without the digest is still accepted while the manifest exists"


def test_purchase_count_and_identity_required(tmp_path):
    p = sentinel_path(tmp_path)
    doc = v2_qualifying(p, purchase_count=2)
    ok, failures = S.is_qualifying(doc, expected_epoch=DEFAULT)
    assert not ok and any("purchase_count" in f for f in failures)
    doc = v2_qualifying(p, purchase_id="")
    assert not S.is_qualifying(doc, expected_epoch=DEFAULT)[0]
    doc = v2_qualifying(p, event_window_validated=False)
    assert not S.is_qualifying(doc, expected_epoch=DEFAULT)[0]
    doc = v2_qualifying(p, settlement="NOT_OBSERVED")
    assert not S.is_qualifying(doc, expected_epoch=DEFAULT)[0]


# ----------------------------------------------------------------------- gate


def test_a_pre_event_validation_does_not_block_after_the_window(tmp_path):
    """Test A: archive + continue, never blocked, never a spend."""
    p = sentinel_path(tmp_path)
    v1_pre_event(p)
    decision = S.gate(p, epoch=DEFAULT, now=AFTER, archive=True)
    assert decision.action == "PROCEED_AFTER_ARCHIVE"
    assert not decision.blocked and decision.exit_code == S.GATE_PROCEED
    assert decision.archived_to is not None and decision.archived_to.is_file()
    assert decision.archived_to.parent == S.history_dir(p)
    assert not p.exists(), "the path is reserved for a qualifying completion"
    assert S.load(decision.archived_to).state == S.PRE_EVENT_VALIDATION


def test_b_before_the_window_the_block_is_the_window_not_the_sentinel(tmp_path):
    """Test B: pre-event validation present AND pre-window -> the WINDOW blocks."""
    p = sentinel_path(tmp_path)
    v1_pre_event(p)
    decision = S.gate(p, epoch=DEFAULT, now=BEFORE)
    assert decision.blocked
    assert "event window" in decision.reason
    assert "sentinel" not in decision.reason
    assert p.exists(), "a window-block must not archive anything"


def test_c_second_qualifying_execution_aborts(tmp_path):
    """Test C: a valid same-epoch qualifying sentinel blocks, force or not."""
    p = sentinel_path(tmp_path)
    v2_qualifying(p)
    plain = S.gate(p, epoch=DEFAULT, now=AFTER)
    forced = S.gate(p, epoch=DEFAULT, now=AFTER, force=True, explicit_epoch=True)
    for decision in (plain, forced):
        assert decision.blocked and decision.exit_code == S.GATE_BLOCK
        assert "already present" in decision.reason
        assert "no signing" in decision.reason
    assert p.exists(), "a blocking qualifying sentinel must stay in place"


def test_e_malformed_sentinel_fails_safe(tmp_path):
    p = sentinel_path(tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{ truncated", encoding="utf-8")
    decision = S.gate(p, epoch=DEFAULT, now=AFTER)
    assert decision.blocked
    assert decision.state == S.MALFORMED
    assert "malformed" in decision.reason
    assert p.exists()


def test_f_qualifying_shaped_but_pre_window_record_proceeds_after_window(tmp_path):
    p = sentinel_path(tmp_path)
    v2_qualifying(p, completed_at="2026-10-30T23:00:00Z")
    decision = S.gate(p, epoch=DEFAULT, now=AFTER, archive=True)
    assert not decision.blocked
    assert decision.action == "PROCEED_AFTER_ARCHIVE"
    assert "machine-verifiable" in decision.reason


def test_g_valid_qualifying_cannot_be_bypassed_by_ordinary_retry(tmp_path):
    p = sentinel_path(tmp_path)
    v2_qualifying(p)
    for kwargs in (
        {},
        {"force": True},
        {"force": True, "explicit_epoch": True},
        {"explicit_epoch": True},
    ):
        decision = S.gate(p, epoch=DEFAULT, now=AFTER, **kwargs)
        assert decision.blocked, kwargs


def test_force_only_unlocks_a_different_explicit_epoch(tmp_path):
    p = sentinel_path(tmp_path)
    v2_qualifying(p, epoch="h2-qualifying-1")

    blocked = S.gate(p, epoch="h2-qualifying-2", now=AFTER)
    assert blocked.blocked and "DIFFERENT epoch" in blocked.reason

    forced_but_implicit = S.gate(p, epoch="h2-qualifying-2", now=AFTER, force=True)
    assert forced_but_implicit.blocked and "not explicit" in forced_but_implicit.reason

    allowed = S.gate(
        p, epoch="h2-qualifying-2", now=AFTER, force=True, explicit_epoch=True, archive=True
    )
    assert allowed.action == "PROCEED_AFTER_ARCHIVE"
    assert allowed.archived_to is not None
    assert not p.exists()


def test_absent_sentinel_proceeds(tmp_path):
    decision = S.gate(sentinel_path(tmp_path), epoch=DEFAULT, now=AFTER)
    assert decision.action == "PROCEED" and not decision.blocked


# --------------------------------------------------------------------- status


def test_h_status_before_the_window_is_unambiguous(tmp_path):
    """Test H (status): the old validation is never described as a qualifying purchase."""
    p = sentinel_path(tmp_path)
    v1_pre_event(p)
    history = S.history_dir(p)
    write_json(
        history / "pre_event_validation-20261031T172356Z.json", v1_pre_event(history / "x.json")
    )
    lines = S.status_lines(p, now=BEFORE, scheduled_run="Sun 2026-11-01 05:37:00 IST")
    text = "\n".join(lines)
    assert "event window: PRE_EVENT" in text
    assert "pre-event validation: PRESENT" in text
    assert "qualifying sentinel: ABSENT" in text
    assert "qualifying slot: AVAILABLE AFTER EVENT OPEN" in text
    assert "scheduled run: Sun 2026-11-01 05:37:00 IST" in text


def test_h_status_after_a_qualifying_success_shows_consumed(tmp_path):
    p = sentinel_path(tmp_path)
    v2_qualifying(p)
    text = "\n".join(S.status_lines(p, epoch=DEFAULT, now=AFTER, scheduled_run="-"))
    assert "event window: OPEN" in text
    assert "qualifying sentinel: PRESENT (epoch h2-qualifying-1" in text
    assert "settlement CONFIRMED" in text
    assert "qualifying slot: CONSUMED" in text
    assert "BLOCKED" in text


# --------------------------------------------------------------------- archive


def test_archive_never_deletes_and_suffixes_collisions(tmp_path):
    p = sentinel_path(tmp_path)
    v1_pre_event(p)
    first = S.archive_record(S.load(p))
    assert first is not None and first.is_file()
    v1_pre_event(p)
    second = S.archive_record(S.load(p))
    assert second is not None and second.is_file()
    assert first != second
    assert first.read_bytes() == second.read_bytes(), "the record is preserved verbatim"
