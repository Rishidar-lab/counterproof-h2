"""Robustness fixes from the security review: a corrupt journal line, and a
read-only checkout.

Both were small operational holes with the same failure mode: an honest reviewer
hits an exception instead of an answer.

* `CoordinationJournal.verify` used a bare `json.loads`, so one half-written line
  raised out of `verify()` and `reconcile_directory` instead of reporting a broken
  chain.
* `Ledger.__init__` forced `journal_mode=WAL` and ran `CREATE TABLE IF NOT EXISTS`,
  so on a read-only mount even `counterproof ledger` died with a traceback.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from counterproof.coordination.journal import CoordinationJournal
from counterproof.procurement.telegraph.ledger import Ledger


def test_a_corrupt_journal_line_is_reported_not_raised(tmp_path: Path) -> None:
    p = tmp_path / "journal.jsonl"
    p.write_text(
        json.dumps({"sequence": 1, "prev_hash": None, "event_hash": "nope"})
        + "\n"
        + "{ this is not json\n"
        + "\n",
        encoding="utf-8",
    )
    findings = CoordinationJournal.verify(p)  # must not raise
    assert findings
    assert any("sequence gap" in f for f in findings)


def test_an_empty_or_missing_journal_verifies_clean(tmp_path: Path) -> None:
    assert CoordinationJournal.verify(tmp_path / "absent.jsonl") == []


def test_ledger_reports_whether_it_opened_read_only(tmp_path: Path) -> None:
    path = tmp_path / "p.sqlite3"
    led = Ledger(path)
    try:
        assert led.read_only is False
        assert led.verify_event_chain() == []
    finally:
        led.close()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores the directory mode bits")
def test_ledger_falls_back_to_read_only_on_a_read_only_checkout(tmp_path: Path) -> None:
    d = tmp_path / "ro"
    d.mkdir()
    path = d / "p.sqlite3"
    led = Ledger(path)
    led.close()
    for side in (d / "p.sqlite3-wal", d / "p.sqlite3-shm"):
        if side.exists():
            side.unlink()

    os.chmod(d, 0o555)
    try:
        ro = Ledger(path, create=False)
        try:
            assert ro.read_only is True
            # the read paths still work, which is the point
            assert ro.verify_event_chain() == []
            assert "wallet_epoch" in ro.budget_summary()
            assert ro.purchases() == []
        finally:
            ro.close()
    finally:
        os.chmod(d, 0o755)
