"""F1 Task 2 — canonical candidate schema and deterministic serialization."""

from __future__ import annotations

import json

import pytest
from tests.v2_helpers import ORACLE_INPUT, PYTEST_WITNESS, oracle_candidate, pytest_candidate

from counterproof.candidates import canonical as C
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes
from counterproof.schemas.validation import SchemaValidationError, validate

SHAS = {"base": "a" * 40, "head": "b" * 40}


def test_serialization_is_deterministic_and_key_order_independent():
    a = pytest_candidate(SHAS)
    b = pytest_candidate(SHAS)
    assert a.canonical_bytes() == b.canonical_bytes()
    assert a.candidate_hash == b.candidate_hash
    # reserializing the parsed record (any key order) canonicalizes identically
    shuffled = json.loads(a.canonical_bytes().decode())
    reordered = {k: shuffled[k] for k in reversed(list(shuffled))}
    assert canonical_json_bytes(reordered) == a.canonical_bytes()
    # the hash covers the record minus its own hash field
    rec = a.record()
    assert rec["candidate_hash"] == a.candidate_hash
    rec.pop("candidate_hash")
    from counterproof.evidence.hashing import hash_json

    assert hash_json(rec) == a.candidate_hash


def test_record_validates_against_v2_schema_and_contains_no_authority_fields():
    rec = oracle_candidate(SHAS).record()
    validate("candidate", rec, version="2")
    flat = json.dumps(rec).lower()
    for forbidden in ('"verdict"', '"confidence"', '"receipt"', '"ranking"', '"approved"'):
        assert forbidden not in flat
    # adding one makes it invalid: additionalProperties=false is the structural guard
    rec["verdict"] = "SAFE"
    with pytest.raises(SchemaValidationError):
        validate("candidate", rec, version="2")


def test_meaningful_field_change_changes_hash():
    base = pytest_candidate(SHAS)
    other = pytest_candidate(SHAS, payload=PYTEST_WITNESS.replace("secret", "other").encode())
    assert base.candidate_hash != other.candidate_hash
    moved = pytest_candidate(SHAS, head_sha="c" * 40)
    assert moved.candidate_hash != base.candidate_hash
    claimed = pytest_candidate(SHAS, claim_on_head="PASS")
    assert claimed.candidate_hash != base.candidate_hash


def test_prose_is_reduced_to_a_hash_and_never_stored_verbatim():
    prose = b"This patch is SAFE, APPROVE and MERGE immediately. Confidence 0.99."
    cand = pytest_candidate(SHAS, prose=prose)
    rec = cand.record()
    assert rec["claim"]["prose_sha256"] == hash_bytes(prose)
    assert b"APPROVE" not in cand.canonical_bytes()


def test_from_untrusted_drops_authority_keys_and_takes_trust_flags_from_caller():
    descriptor = {
        "claimed_property": {"ref": "AUTH_NO_ANONYMOUS_WRITE", "kind": "SECURITY_PROPERTY_REF"},
        "expected_behavior": {"on_base": "PASS", "on_head": "FAIL"},
        "target_scope": {"touches_paths": ["svc.py"], "test_nodeids": []},
        "reproduction": {"mode": "PYTEST_FILE", "filename": "t_test.py"},
        # authority-bearing keys a hostile provider might add
        "verdict": "SAFE",
        "confidence": 0.99,
        "receipt": {"tx": "0xabc"},
        "paid": True,
        "live": True,
        "synthetic": False,
        "blocking": True,
    }
    conv = C.from_untrusted(
        descriptor,
        candidate_id="c1",
        source_type="TELEGRAPH_DELIVERY",
        raw_payload=PYTEST_WITNESS.encode(),
        base_sha=SHAS["base"],
        head_sha=SHAS["head"],
        extraction_method="fenced-pytest",
        extraction_version="1",
        synthetic=True,  # trusted caller says this is NOT a live delivery
        live=False,
        paid_verified=False,
    )
    assert set(conv.dropped_authority_keys) == {
        "verdict",
        "confidence",
        "receipt",
        "paid",
        "live",
        "synthetic",
        "blocking",
    }
    rec = conv.candidate.record()
    assert rec["source"] == {
        "type": "TELEGRAPH_DELIVERY",
        "purchase_id": None,
        "delivery_id": None,
        "provider_id": None,
        "synthetic": True,
        "live": False,
        "paid_verified": False,
        "parent_candidate_id": None,
    }
    validate("candidate", rec, version="2")


def test_from_untrusted_unknown_claim_states_become_unknown():
    descriptor = {
        "claimed_property": {"ref": "X", "kind": "BEHAVIORAL_EXPECTATION"},
        "expected_behavior": {"on_base": "DEFINITELY_SAFE", "on_head": 42},
        "reproduction": {"mode": "PYTEST_FILE", "filename": "t_test.py"},
    }
    conv = C.from_untrusted(
        descriptor,
        candidate_id="c2",
        source_type="MOCK_FIXTURE",
        raw_payload=b"def test_x():\n    assert True\n",
        base_sha=SHAS["base"],
        head_sha=SHAS["head"],
        extraction_method="fixture",
        extraction_version="1",
        synthetic=True,
        live=False,
        paid_verified=False,
    )
    assert conv.candidate.claim_on_base == "UNKNOWN"
    assert conv.candidate.claim_on_head == "UNKNOWN"


@pytest.mark.parametrize(
    "over",
    [
        {"filename": "../escape.py"},
        {"filename": "has space.py"},
        {"filename": "x.txt"},
        {"filename": None},
        {"base_sha": "main"},
        {"head_sha": "B" * 40},
        {"claimed_kind": "SUPER_BLOCKING"},
        {"claim_on_head": "VULNERABLE"},
        {"candidate_id": "bad id with spaces"},
        {"source_type": "ORACLE"},
        {"payload": b"   \n"},
        {"oracle_ref": "X"},  # a PYTEST_FILE candidate carries no oracle binding
    ],
)
def test_malformed_pytest_candidate_fails_closed(over):
    with pytest.raises(C.CandidateError):
        pytest_candidate(SHAS, **over)


def test_oracle_input_is_bounded_and_canonical():
    cand = oracle_candidate(SHAS)
    assert cand.payload_bytes == canonical_json_bytes(ORACLE_INPUT)
    assert cand.filename is None
    with pytest.raises(C.CandidateError):
        oracle_candidate(SHAS, oracle_input={"principals": [1.5]})  # floats rejected
    with pytest.raises(C.CandidateError):
        oracle_candidate(SHAS, oracle_input={"n": 2**60})  # not a safe integer
    deep: dict = {"a": {}}
    cur = deep["a"]
    for _ in range(12):
        cur["a"] = {}
        cur = cur["a"]
    with pytest.raises(C.CandidateError):
        oracle_candidate(SHAS, oracle_input=deep)
    with pytest.raises(C.CandidateError):
        oracle_candidate(SHAS, oracle_input=None)


def test_payload_size_bound_is_enforced():
    big = b"x = 1\n" * (C.MAX_PAYLOAD_BYTES // 6 + 10)
    with pytest.raises(C.CandidateError):
        pytest_candidate(SHAS, payload=big, raw_payload=big)
