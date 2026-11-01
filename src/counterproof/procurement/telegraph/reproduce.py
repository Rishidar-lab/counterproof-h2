"""Purchased-prose reproduction boundary (Phase 2.5 decision semantics).

    purchased prose -> candidate counterclaim -> local reproduction -> disposition

The paid miner is UNTRUSTED evidence. Two rules are absolute:

    absence of a reproduced contradiction  !=  evidence the patch is bad
    bad miner output                       !=  REJECT of the candidate patch

So a purchased claim can move the candidate patch toward REJECT in exactly ONE
situation: the miner supplied a concrete counterexample that Counterproof
translated into a local executable case which deterministically fails against the
patch (head) and passes against the baseline (base), for a repository-registered
blocking property. Everything else is inadmissible (discarded, no effect) or, when
OUR sandbox/infrastructure failed, indeterminate (HOLD — never evidence against
the patch).

The existing baseline/local deterministic verifier remains authoritative; this
boundary never overrides it and never touches the core candidate schema.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.procurement.telegraph.mapping import ExtractedCounterclaim
from counterproof.properties import resolve as resolve_property
from counterproof.reproduction import classifier as cls
from counterproof.reproduction.classifier import ReproClassification
from counterproof.sandbox.classify_origin import (
    CANDIDATE,
    INFRASTRUCTURE,
    RunOutcome,
    classify_run,
)
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxBackend
from counterproof.sandbox.workspace import git_snapshot, make_harness_dir, parse_harness

# ---- purchased-claim outcome classes (admissibility of the MINER's claim)
REPRODUCED_CONTRADICTION = "REPRODUCED_CONTRADICTION"
UNREPRODUCED_CLAIM = "UNREPRODUCED_CLAIM"
MALFORMED_CLAIM = "MALFORMED_CLAIM"
IRRELEVANT_CLAIM = "IRRELEVANT_CLAIM"
REPRODUCTION_ERROR = "REPRODUCTION_ERROR"

# ---- how a purchased claim may move the PATCH verdict (if at all)
EFFECT_REJECT = "CONTRIBUTES_REJECT"  # ONLY a reproduced blocking contradiction
EFFECT_HOLD = "CONTRIBUTES_HOLD"  # reproduced behavioural, or our own infra error
EFFECT_NONE = "INADMISSIBLE_NO_EFFECT"  # discarded: never moves the patch verdict

PURCHASED_TEST_NAME = "cp_purchased_test.py"
REPEATS = 3


@dataclass(frozen=True)
class PurchasedDisposition:
    outcome_class: str
    candidate_effect: str  # EFFECT_REJECT | EFFECT_HOLD | EFFECT_NONE
    admissible: bool  # True only for a REPRODUCED_CONTRADICTION
    reason: str
    classification: str | None  # the underlying reproduction classification, if run

    @property
    def can_reject_patch(self) -> bool:
        return self.candidate_effect == EFFECT_REJECT


def purchased_disposition(
    extracted: ExtractedCounterclaim,
    repro: ReproClassification | None,
) -> PurchasedDisposition:
    """Map (extraction, reproduction) to a disposition.

    GUARANTEE: EFFECT_REJECT is reachable ONLY from a reproduced BLOCKING
    contradiction. No malformed / irrelevant / unreproduced / flaky / infra result
    can ever yield EFFECT_REJECT.
    """
    if not extracted.has_test:
        return PurchasedDisposition(
            MALFORMED_CLAIM,
            EFFECT_NONE,
            False,
            f"no usable test in miner output: {extracted.note}",
            None,
        )
    if repro is None:
        return PurchasedDisposition(
            REPRODUCTION_ERROR,
            EFFECT_HOLD,
            False,
            "a test was extracted but reproduction did not run (infrastructure)",
            None,
        )

    c = repro.classification
    origin = repro.origin
    diff = repro.differential

    if c == cls.REPRODUCED_BLOCKING:
        return PurchasedDisposition(
            REPRODUCED_CONTRADICTION,
            EFFECT_REJECT,
            True,
            "reproduced a blocking contradiction: passes base, fails head, registered property",
            c,
        )
    if c == cls.REPRODUCED_BEHAVIORAL:
        return PurchasedDisposition(
            REPRODUCED_CONTRADICTION,
            EFFECT_HOLD,
            True,
            "reproduced a behavioural disagreement (non-blocking property): needs human judgement",
            c,
        )
    if c == cls.FLAKY:
        if origin == INFRASTRUCTURE:
            return PurchasedDisposition(
                REPRODUCTION_ERROR,
                EFFECT_HOLD,
                False,
                "sandbox/infrastructure was flaky/indeterminate: not evidence about the patch",
                c,
            )
        return PurchasedDisposition(
            UNREPRODUCED_CLAIM,
            EFFECT_NONE,
            False,
            "miner's test was non-deterministic across repeats: discarded",
            c,
        )
    if c == cls.INVALID_CANDIDATE:
        return PurchasedDisposition(
            MALFORMED_CLAIM,
            EFFECT_NONE,
            False,
            "miner's test was malformed/forbidden/uncollectable: discarded",
            c,
        )
    if c == cls.NON_REPRODUCED:
        if origin == CANDIDATE:
            return PurchasedDisposition(
                MALFORMED_CLAIM,
                EFFECT_NONE,
                False,
                "miner's test errored at head for its own reasons: discarded",
                c,
            )
        if diff.get("base_all_pass"):
            return PurchasedDisposition(
                UNREPRODUCED_CLAIM,
                EFFECT_NONE,
                False,
                "no differential: the claimed defect did not manifest between base and head",
                c,
            )
        return PurchasedDisposition(
            IRRELEVANT_CLAIM,
            EFFECT_NONE,
            False,
            "test fails at base as well: unrelated to the candidate diff",
            c,
        )
    return PurchasedDisposition(
        REPRODUCTION_ERROR,
        EFFECT_HOLD,
        False,
        f"unrecognized classification {c!r}",
        c,
    )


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
                from counterproof.sandbox.tmp import sandbox_mkdtemp

                snap = sandbox_mkdtemp(f"cp_psnap_{side}_")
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
