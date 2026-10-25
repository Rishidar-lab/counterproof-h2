"""Phase 3H — benchmark harness smoke (one specimen each way, real sandbox).

Confirms the harness detects a baseline-evading mutation and does not fire on the
clean control. The full benchmark runs via ``benchmark/run_benchmark.py`` / CI.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from benchmark.run_benchmark import run_specimen  # noqa: E402
from benchmark.specimens import AUTHZ, CLEAN  # noqa: E402

pytestmark = [pytest.mark.sandbox, pytest.mark.e2e]


def test_benchmark_detects_baseline_evading_mutation(sandbox_backend, tmp_path):
    work = Path(tempfile.mkdtemp(prefix="cp_bench_test_"))
    row = run_specimen(AUTHZ, work, tmp_path)
    assert row["baseline_suite_status_at_head"] == "PASS"  # baseline misses it
    assert row["baseline_detected"] is False
    assert row["counterproof_classification"] == "REPRODUCED_BLOCKING"
    assert row["counterproof_detected"] is True  # Counterproof catches it


def test_benchmark_clean_control_is_not_a_false_positive(sandbox_backend, tmp_path):
    work = Path(tempfile.mkdtemp(prefix="cp_bench_test_"))
    row = run_specimen(CLEAN, work, tmp_path)
    assert row["counterproof_detected"] is False  # no REJECT on a clean refactor
