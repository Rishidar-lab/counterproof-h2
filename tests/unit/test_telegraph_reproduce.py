"""Phase 2.5 — purchased-claim disposition semantics (pure; no money, no sandbox).

Central guarantee under test: EFFECT_REJECT is reachable ONLY from a reproduced
blocking contradiction. Nothing a bad miner can produce yields EFFECT_REJECT.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from counterproof.procurement.telegraph.mapping import extract_counterclaim
from counterproof.procurement.telegraph.reproduce import (
    EFFECT_HOLD,
    EFFECT_NONE,
    EFFECT_REJECT,
    IRRELEVANT_CLAIM,
    MALFORMED_CLAIM,
    REPRODUCED_CONTRADICTION,
    REPRODUCTION_ERROR,
    UNREPRODUCED_CLAIM,
    PurchasedDisposition,
    purchased_disposition,
)
from counterproof.reproduction.classifier import ReproClassification

FIX = Path(__file__).resolve().parents[1].parent / "fixtures" / "telegraph"
GOOD = extract_counterclaim(json.loads((FIX / "paid_response.SYNTHETIC.json").read_bytes()))
NOTEST = extract_counterclaim(
    json.loads((FIX / "paid_response.NOTEST.SYNTHETIC.json").read_bytes())
)


def diff(**kw):
    d = {"base_all_pass": False, "head_all_fail": False, "consistent": False, "reproduced": False}
    d.update(kw)
    return d


def repro(classification, origin="PROJECT", **dkw):
    return ReproClassification(classification, diff(**dkw), origin)


# ---------------------------------------------------- the central guarantee


def test_only_reproduced_blocking_contradiction_can_reject():
    d = purchased_disposition(
        GOOD,
        repro(
            "REPRODUCED_BLOCKING",
            reproduced=True,
            base_all_pass=True,
            head_all_fail=True,
            consistent=True,
        ),
    )
    assert d.outcome_class == REPRODUCED_CONTRADICTION
    assert d.candidate_effect == EFFECT_REJECT
    assert d.admissible is True
    assert d.can_reject_patch is True


@pytest.mark.parametrize(
    ("extracted", "rc"),
    [
        (NOTEST, None),  # nonsense / no test
        (GOOD, None),  # extracted but never ran (infra)
        (GOOD, repro("REPRODUCED_BEHAVIORAL")),  # reproduced but non-blocking
        (GOOD, repro("FLAKY", origin="PROJECT")),  # flaky (miner nondeterminism)
        (GOOD, repro("FLAKY", origin="INFRASTRUCTURE")),  # flaky (our infra)
        (GOOD, repro("INVALID_CANDIDATE")),  # malformed/forbidden
        (GOOD, repro("NON_REPRODUCED", base_all_pass=True)),  # passes both sides
        (GOOD, repro("NON_REPRODUCED", base_all_pass=False)),  # fails both sides
        (GOOD, repro("NON_REPRODUCED", origin="CANDIDATE")),  # candidate-only error
    ],
)
def test_no_other_outcome_can_ever_reject(extracted, rc):
    d = purchased_disposition(extracted, rc)
    assert d.candidate_effect != EFFECT_REJECT
    assert d.can_reject_patch is False


# ---------------------------------------------------- exact mapping


def test_no_test_is_malformed_no_effect():
    d = purchased_disposition(NOTEST, None)
    assert d.outcome_class == MALFORMED_CLAIM and d.candidate_effect == EFFECT_NONE


def test_extracted_but_not_run_is_reproduction_error_hold():
    d = purchased_disposition(GOOD, None)
    assert d.outcome_class == REPRODUCTION_ERROR and d.candidate_effect == EFFECT_HOLD


def test_reproduced_behavioral_is_contradiction_but_hold_only():
    d = purchased_disposition(GOOD, repro("REPRODUCED_BEHAVIORAL"))
    assert d.outcome_class == REPRODUCED_CONTRADICTION
    assert d.candidate_effect == EFFECT_HOLD
    assert d.admissible is True


def test_flaky_miner_test_is_unreproduced_discarded():
    d = purchased_disposition(GOOD, repro("FLAKY", origin="PROJECT"))
    assert d.outcome_class == UNREPRODUCED_CLAIM and d.candidate_effect == EFFECT_NONE


def test_flaky_infrastructure_is_reproduction_error_hold():
    d = purchased_disposition(GOOD, repro("FLAKY", origin="INFRASTRUCTURE"))
    assert d.outcome_class == REPRODUCTION_ERROR and d.candidate_effect == EFFECT_HOLD


def test_invalid_candidate_is_malformed_discarded():
    d = purchased_disposition(GOOD, repro("INVALID_CANDIDATE"))
    assert d.outcome_class == MALFORMED_CLAIM and d.candidate_effect == EFFECT_NONE


def test_passes_both_sides_is_unreproduced_discarded():
    d = purchased_disposition(GOOD, repro("NON_REPRODUCED", base_all_pass=True))
    assert d.outcome_class == UNREPRODUCED_CLAIM and d.candidate_effect == EFFECT_NONE


def test_fails_both_sides_is_irrelevant_discarded():
    d = purchased_disposition(GOOD, repro("NON_REPRODUCED", base_all_pass=False))
    assert d.outcome_class == IRRELEVANT_CLAIM and d.candidate_effect == EFFECT_NONE


def test_candidate_only_error_is_malformed_discarded():
    d = purchased_disposition(GOOD, repro("NON_REPRODUCED", origin="CANDIDATE"))
    assert d.outcome_class == MALFORMED_CLAIM and d.candidate_effect == EFFECT_NONE


# ---------------------------------------------------- extraction


def test_extracts_fenced_pytest():
    assert GOOD.has_test and b"def test_anonymous_cannot_write" in GOOD.pytest_bytes
    assert b"```" not in GOOD.pytest_bytes


def test_prose_without_test_is_unsupported():
    assert NOTEST.has_test is False and NOTEST.pytest_bytes is None


def test_disposition_is_frozen():
    d = PurchasedDisposition(MALFORMED_CLAIM, EFFECT_NONE, False, "x", None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        d.candidate_effect = EFFECT_REJECT  # type: ignore[misc]
