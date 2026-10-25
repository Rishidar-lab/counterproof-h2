"""Phase 2B — purchased-prose reproduction boundary (pure parts; no money, no sandbox)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.procurement.telegraph.mapping import extract_counterclaim
from counterproof.procurement.telegraph.reproduce import (
    HOLD,
    REJECT,
    PurchasedDisposition,
    purchased_disposition,
)
from counterproof.reproduction.classifier import ReproClassification

FIX = Path(__file__).resolve().parents[1].parent / "fixtures" / "telegraph"


def _diff(**kw):
    base = {
        "base_all_pass": False,
        "head_all_fail": False,
        "consistent": False,
        "reproduced": False,
    }
    base.update(kw)
    return base


def repro(classification):
    return ReproClassification(classification, _diff(), "NONE")


# ---------------------------------------------------- extraction


def test_extracts_fenced_pytest_from_synthetic_prose():
    resp = json.loads((FIX / "paid_response.SYNTHETIC.json").read_bytes())
    ex = extract_counterclaim(resp)
    assert ex.has_test is True
    assert ex.pytest_bytes is not None
    assert b"def test_anonymous_cannot_write" in ex.pytest_bytes
    assert b"```" not in ex.pytest_bytes  # fence stripped


def test_prose_without_a_test_is_unsupported():
    resp = json.loads((FIX / "paid_response.NOTEST.SYNTHETIC.json").read_bytes())
    ex = extract_counterclaim(resp)
    assert ex.has_test is False
    assert ex.pytest_bytes is None


def test_empty_output_is_unsupported():
    ex = extract_counterclaim({"output": "", "choices": []})
    assert ex.has_test is False


def test_openai_style_choices_fallback():
    resp = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "fix:\n```python\ndef test_x():\n    assert True\n```",
                }
            }
        ]
    }
    ex = extract_counterclaim(resp)
    assert ex.has_test is True
    assert b"def test_x" in ex.pytest_bytes


# ---------------------------------------------------- disposition rules


def test_disposition_never_returns_merge():
    cases = [
        extract_counterclaim({"output": "no test here"}),
        extract_counterclaim(json.loads((FIX / "paid_response.SYNTHETIC.json").read_bytes())),
    ]
    repros = [
        None,
        repro("REPRODUCED_BLOCKING"),
        repro("REPRODUCED_BEHAVIORAL"),
        repro("FLAKY"),
        repro("INVALID_CANDIDATE"),
        repro("NON_REPRODUCED"),
    ]
    for ex in cases:
        for rc in repros:
            d = purchased_disposition(ex, rc)
            assert d.disposition in (REJECT, HOLD)
            assert d.disposition != "MERGE"


@pytest.mark.parametrize(
    ("classification", "expected"),
    [
        ("REPRODUCED_BLOCKING", REJECT),
        ("REPRODUCED_BEHAVIORAL", HOLD),
        ("FLAKY", HOLD),
        ("INVALID_CANDIDATE", REJECT),
        ("NON_REPRODUCED", REJECT),
    ],
)
def test_extracted_test_disposition_by_classification(classification, expected):
    ex = extract_counterclaim(json.loads((FIX / "paid_response.SYNTHETIC.json").read_bytes()))
    d = purchased_disposition(ex, repro(classification))
    assert d.disposition == expected
    assert d.classification == classification


def test_unsupported_prose_defaults_to_hold_and_is_configurable():
    ex = extract_counterclaim({"output": "I'm not sure, please review."})
    assert purchased_disposition(ex, None).disposition == HOLD
    assert purchased_disposition(ex, None, unsupported_prose=REJECT).disposition == REJECT


def test_extracted_test_never_reproduced_is_reject():
    ex = extract_counterclaim(json.loads((FIX / "paid_response.SYNTHETIC.json").read_bytes()))
    d = purchased_disposition(ex, None)  # has_test but no reproduction ran
    assert d.disposition == REJECT


def test_disposition_is_a_frozen_record():
    import dataclasses

    d = PurchasedDisposition(HOLD, "x", None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        d.disposition = REJECT  # type: ignore[misc]
