"""Candidate extraction/validation and mock procurement (spec §8).

Also pins Amendment 1: the vocabulary is provider DIVERSITY, never independence.
"""

from __future__ import annotations

import json

import pytest
from tests.conftest import FIXTURES, candidate_fixture

from counterproof.candidates.extract import FixtureError, extract_from_fixture
from counterproof.candidates.validate import validate_candidate
from counterproof.evidence.hashing import hash_bytes
from counterproof.procurement.base import NoProcurement
from counterproof.procurement.mock import MockFixtureProcurement
from counterproof.schemas.validation import validate

BLOCKING_FIXTURE = candidate_fixture("authz_anonymous_write.json")


def test_extracted_candidate_is_schema_valid():
    cand = extract_from_fixture(BLOCKING_FIXTURE)
    validate("candidate", cand.to_artifact())


def test_payload_bytes_are_hashed_exactly_as_stored():
    cand = extract_from_fixture(BLOCKING_FIXTURE)
    raw = (FIXTURES / "candidates" / "authz_anonymous_write_test.py").read_bytes()
    assert cand.payload_bytes == raw
    assert cand.payload_meta["bytes_hash"] == hash_bytes(raw)
    assert cand.payload_meta["size"] == len(raw)


def test_adapter_is_forced_to_mock_and_source_is_synthetic_and_receiptless():
    cand = extract_from_fixture(BLOCKING_FIXTURE)
    assert cand.adapter == "mock"
    assert cand.source["synthetic"] is True
    assert cand.source["receipt"] is None
    assert cand.extraction["method"] == "fixture"


def test_a_fixture_cannot_declare_a_live_adapter_or_a_receipt(tmp_path):
    """Even if a fixture tries, extraction forces mock/synthetic/receipt=None."""
    desc = json.loads(open(BLOCKING_FIXTURE).read())
    desc["adapter"] = "telegraph-live"
    desc["source"]["receipt"] = {"tx": "0xdeadbeef"}
    desc["source"]["synthetic"] = False
    desc["payload_file"] = "p.py"
    (tmp_path / "p.py").write_bytes(b"def test_x():\n    assert True\n")
    f = tmp_path / "c.json"
    f.write_text(json.dumps(desc))

    cand = extract_from_fixture(f)
    assert cand.adapter == "mock"
    assert cand.source["receipt"] is None
    assert cand.source["synthetic"] is True
    validate("candidate", cand.to_artifact())


def test_provider_diversity_is_recorded_without_any_independence_claim():
    cand = extract_from_fixture(BLOCKING_FIXTURE)
    assert "provider_diverse" in cand.source
    assert cand.provider_label == "mock-provider-alpha"
    # the record must not carry an independence claim in any form
    blob = json.dumps(cand.to_artifact()).lower()
    for forbidden in ("independent", "independence"):
        assert forbidden not in blob


@pytest.mark.parametrize(
    "missing",
    ["candidate_id", "claimed_property", "payload_file", "expected_behavior", "target_scope"],
)
def test_incomplete_fixture_is_rejected(tmp_path, missing):
    desc = json.loads(open(BLOCKING_FIXTURE).read())
    desc.pop(missing)
    f = tmp_path / "c.json"
    f.write_text(json.dumps(desc))
    with pytest.raises(FixtureError, match=missing):
        extract_from_fixture(f)


def test_missing_payload_file_is_rejected(tmp_path):
    desc = json.loads(open(BLOCKING_FIXTURE).read())
    desc["payload_file"] = "does_not_exist.py"
    f = tmp_path / "c.json"
    f.write_text(json.dumps(desc))
    with pytest.raises(FixtureError, match="payload file not found"):
        extract_from_fixture(f)


def test_validate_accepts_a_good_candidate():
    result = validate_candidate(extract_from_fixture(BLOCKING_FIXTURE))
    assert result.schema_valid is True
    assert result.in_scope is True
    assert result.notes == []


def test_validate_rejects_an_empty_payload(tmp_path):
    desc = json.loads(open(BLOCKING_FIXTURE).read())
    desc["payload_file"] = "empty.py"
    (tmp_path / "empty.py").write_bytes(b"   \n")
    f = tmp_path / "c.json"
    f.write_text(json.dumps(desc))
    result = validate_candidate(extract_from_fixture(f))
    assert result.in_scope is False
    assert any("empty payload" in n for n in result.notes)


# ------------------------------------------------------------ procurement


def test_no_procurement_is_never_live():
    outcome = NoProcurement().procure()
    assert outcome.live is False
    assert outcome.adapter == "none"
    assert outcome.observed() == {
        "live": False,
        "adapter": "none",
        "candidates": 0,
        "provider_diversity": 0,
    }


def test_mock_procurement_is_never_live_and_marks_everything():
    outcome = MockFixtureProcurement(
        [
            BLOCKING_FIXTURE,
            candidate_fixture("behavioral_unknown_property.json"),
        ]
    ).procure()
    assert outcome.live is False
    assert outcome.adapter == "mock"
    assert len(outcome.candidates) == 2
    for _cid, record in outcome.provenance:
        assert record["adapter"] == "mock"
        assert record["live"] is False
        assert record["synthetic"] is True
        assert record["receipt"] is None
        assert "NOT A PURCHASE" in record["warning"]
        assert "MOCK" in record["purchase_id"]


def test_provider_diversity_counts_distinct_labels():
    outcome = MockFixtureProcurement(
        [
            BLOCKING_FIXTURE,  # alpha
            candidate_fixture("nonreproduced_passes_both.json"),  # alpha (same label)
            candidate_fixture("behavioral_unknown_property.json"),  # beta
        ]
    ).procure()
    assert len(outcome.candidates) == 3
    assert outcome.provider_diversity == 2
    assert outcome.observed()["provider_diversity"] == 2
