"""Purchased-prose reproduction boundary (Phase 2).

    purchased prose -> candidate counterclaim -> local reproduction -> disposition

The miner's words never set a verdict directly. A purchased counterclaim is only
admissible as blocking if Counterproof reproduces a differential locally, using
the SAME sandbox mechanics and classifier as the Phase-1 engine. The disposition
is one of REJECT / HOLD only — a purchased claim can never produce MERGE.

Outcome rules (from the Phase-2 brief):
  - reproduced blocking contradiction  -> REJECT
  - reproduced behavioural disagreement -> HOLD
  - flaky / indeterminate               -> HOLD
  - unsupported prose (no test)         -> HOLD  (conservative default; configurable)
  - malformed / irrelevant candidate    -> REJECT
  - valid test that does NOT reproduce  -> REJECT  (a paid, non-reproducible claim
                                                    does not clear the patch)

This module reuses the Phase-1 sandbox primitives; it does NOT touch the core
candidate schema or the deterministic verdict engine.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.procurement.telegraph.mapping import ExtractedCounterclaim
from counterproof.properties import resolve as resolve_property
from counterproof.reproduction import classifier as cls
from counterproof.reproduction.classifier import ReproClassification
from counterproof.sandbox.classify_origin import RunOutcome, classify_run
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxBackend
from counterproof.sandbox.workspace import git_snapshot, make_harness_dir, parse_harness

REJECT = "REJECT"
HOLD = "HOLD"

PURCHASED_TEST_NAME = "cp_purchased_test.py"
REPEATS = 3


@dataclass(frozen=True)
class PurchasedDisposition:
    disposition: str  # REJECT | HOLD  (never MERGE, by construction)
    reason: str
    classification: str | None  # the underlying reproduction classification, if run


def purchased_disposition(
    extracted: ExtractedCounterclaim,
    repro: ReproClassification | None,
    *,
    unsupported_prose: str = HOLD,
) -> PurchasedDisposition:
    """Pure mapping from (extraction, reproduction) to a REJECT/HOLD disposition."""
    if not extracted.has_test:
        return PurchasedDisposition(unsupported_prose, f"unsupported prose: {extracted.note}", None)
    if repro is None:
        return PurchasedDisposition(REJECT, "extracted a test but it was never reproduced", None)

    c = repro.classification
    if c == cls.REPRODUCED_BLOCKING:
        return PurchasedDisposition(
            REJECT, "reproduced blocking counterexample across base/head", c
        )
    if c == cls.REPRODUCED_BEHAVIORAL:
        return PurchasedDisposition(HOLD, "reproduced behavioural disagreement", c)
    if c == cls.FLAKY:
        return PurchasedDisposition(HOLD, "purchased test was flaky/indeterminate", c)
    if c == cls.INVALID_CANDIDATE:
        return PurchasedDisposition(
            REJECT, "purchased test malformed/irrelevant (invalid candidate)", c
        )
    if c == cls.NON_REPRODUCED:
        return PurchasedDisposition(REJECT, "paid claim did not reproduce a differential", c)
    return PurchasedDisposition(REJECT, f"unrecognized classification {c!r}", c)


def reproduce_locally(
    *,
    backend: SandboxBackend,
    limits: SandboxLimits,
    repo: str,
    base_sha: str,
    head_sha: str,
    pytest_bytes: bytes,
    claimed_ref: str,
    claimed_kind: str,
    registry: dict[str, dict[str, Any]],
) -> tuple[ReproClassification, list[tuple[str, bytes]]]:
    """Run an extracted pytest against base/head in the sandbox and classify.

    Mirrors ``ReproductionEngine._run_side`` deliberately (same shared primitives,
    same ``classify_run`` + ``classifier.classify``) so semantics match the core
    engine, without constructing a schema-bound Candidate.
    """
    pre = preflight_scan(pytest_bytes, PURCHASED_TEST_NAME)
    prop = resolve_property(registry, claimed_ref, claimed_kind)
    if not pre.passed:
        empty = {
            "base_all_pass": False,
            "head_all_fail": False,
            "consistent": False,
            "reproduced": False,
        }
        return ReproClassification(cls.INVALID_CANDIDATE, empty, "NONE"), []

    harness = make_harness_dir()
    logs: list[tuple[str, bytes]] = []
    try:

        def run_side(sha: str, side: str) -> list[RunOutcome]:
            outcomes: list[RunOutcome] = []
            for i in range(REPEATS):
                snap = tempfile.mkdtemp(prefix=f"cp_psnap_{side}_")
                try:
                    git_snapshot(repo, sha, snap)
                    (Path(snap) / PURCHASED_TEST_NAME).write_bytes(pytest_bytes)
                    raw = backend.run(
                        harness,
                        "_entry.py",
                        ["pytest", "/src", "/work", PURCHASED_TEST_NAME],
                        limits,
                        src_dir=snap,
                    )
                finally:
                    shutil.rmtree(snap, ignore_errors=True)
                outcomes.append(classify_run(raw))
                parsed = parse_harness(raw.stdout)
                logs.append(
                    (f"purchased/{side}-{i}.stdout", parsed["pstdout"] if parsed else raw.stdout)
                )
            return outcomes

        base = run_side(base_sha, "base")
        head = run_side(head_sha, "head")
    finally:
        shutil.rmtree(harness, ignore_errors=True)

    return cls.classify(True, True, base, head, prop), logs
