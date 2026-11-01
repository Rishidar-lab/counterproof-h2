"""Provenance layer: two identifier namespaces, five intent layers, one warning.

The fixtures point at the sealed H2 qualifying bundle
(``evidence/coordination/coord-cf847643ea71044b``). The tests never write into
it: a provenance pass must leave every sealed byte exactly where it was.

Language under test:

* a routing id and a registration id may describe **one** provider;
* intent layers stay separate, and ``FACT_CHECK`` is never normalised;
* the divergence is a non-fatal **warning**, not a mismatch, not fraud, not a
  protocol vulnerability;
* neither settlement nor the verification verdict changes because of it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.coordination import provenance as P
from counterproof.coordination import sentinel as S
from counterproof.evidence.jobbundle import verify_job_bundle

REPO_ROOT = Path(__file__).resolve().parents[2]
BUNDLE = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b"
OVERLAY = REPO_ROOT / "evidence" / "coordination" / "coord-cf847643ea71044b-provenance"
SIGNAL = OVERLAY / "signal_lookup.raw.json"
SENTINEL = REPO_ROOT / "state" / "h2_coordination_complete.json"

pytestmark = pytest.mark.skipif(
    not (BUNDLE / "manifest.json").is_file(), reason="qualifying bundle not present"
)


def build() -> P.Provenance:
    return P.build_provenance(BUNDLE, signal_path=SIGNAL)


def doc() -> dict:
    return build().as_dict()


def load(rel: str) -> dict:
    return json.loads((BUNDLE / rel).read_text(encoding="utf-8"))


# --------------------------------------------------------------- identity model


def test_routing_and_registration_ids_represent_one_provider():
    d = doc()
    identity = d["provider_identity"]
    assert identity["routing_id"] == "5530"
    assert identity["registration_id"] == "4831"
    assert identity["name"] == "Telegraph Verity Intelligence"
    # two namespaces, explicitly NOT a conflict
    assert identity["distinct_namespaces"] is True
    assert identity["identity_conflict"] is False
    assert len(identity["same_provider_evidence"]) >= 4


def test_raw_provider_identifiers_are_preserved_verbatim():
    d = doc()
    identity = d["provider_identity"]
    # exact strings, not coerced to int
    assert identity["routing_id"] == "5530"
    assert identity["registration_id"] == "4831"
    assert isinstance(identity["routing_id"], str)
    assert isinstance(identity["registration_id"], str)

    # every namespace keeps the raw pointer it came from
    routing_sources = identity["namespaces"]["routing_id"]["sources"]
    registration_sources = identity["namespaces"]["registration_id"]["sources"]
    assert {s["path"] for s in routing_sources} == {
        "quote.json",
        "provider_response.json",
        "provider_selection.json",
    }
    assert {(s["path"], s["pointer"]) for s in registration_sources} == {
        ("payment_receipt_claims.json", "/x_telegraph_receipt/decoded/miner")
    }
    # and the values at those pointers are still the same upstream values
    assert load("quote.json")["provider"]["id"] == identity["routing_id"]
    assert (
        load("payment_receipt_claims.json")["x_telegraph_receipt"]["decoded"]["miner"]
        == identity["registration_id"]
    )


# ----------------------------------------------------------------- intent layers


def test_conflicting_intent_layers_remain_separately_represented():
    layers = doc()["intent_provenance"]
    assert layers["requested_intent"] == "SECURITY_REVIEW_GENERAL"
    assert layers["quoted_intent"] == "SECURITY_REVIEW_GENERAL"
    assert layers["provider_execution_intent"] == "SECURITY_REVIEW"
    assert layers["telegraph_routing_intent"] == "FACT_CHECK"
    assert layers["receipt_intent"] == "FACT_CHECK"
    # five layers, five fields, no collapse
    assert (
        len(
            {
                layers["requested_intent"],
                layers["quoted_intent"],
                layers["provider_execution_intent"],
                layers["telegraph_routing_intent"],
                layers["receipt_intent"],
            }
        )
        == 3
    )
    # the family -> native mapping is recorded rather than silently applied
    assert layers["requested_to_execution"]["declared_mapper"] == "verity_intent_v1"


def test_fact_check_is_not_normalised_into_security_review():
    layers = doc()["intent_provenance"]
    assert layers["telegraph_routing_intent"] == "FACT_CHECK"
    assert layers["telegraph_routing_intent"] != layers["provider_execution_intent"]
    assert layers["receipt_intent"] == "FACT_CHECK"
    # the direct provider request and result DO agree with each other
    assert layers["sources"]["provider_request_intent"]["value"] == "SECURITY_REVIEW"
    assert layers["sources"]["provider_result_intent"]["value"] == "SECURITY_REVIEW"


def test_each_layer_keeps_its_own_source_pointer():
    sources = doc()["intent_provenance"]["sources"]
    assert sources["requested_intent"]["path"] == "run_context.json"
    assert sources["quoted_intent"]["path"] == "quote.json"
    assert sources["provider_execution_intent"]["pointer"] == "/payload/intent"
    assert sources["telegraph_routing_intent"]["pointer"] == "/result/routing/intent"
    assert sources["receipt_intent"]["pointer"] == "/x_telegraph_receipt/decoded/intent"


# -------------------------------------------------------------------- warning


def test_divergence_creates_a_non_fatal_warning():
    d = doc()
    codes = [w["code"] for w in d["warnings"]]
    assert codes == [P.DIVERGENCE]
    warning = d["warnings"][0]
    assert warning["severity"] == P.SEVERITY_WARNING
    assert warning["non_fatal"] is True
    assert "SECURITY_REVIEW" in warning["detail"]
    assert "FACT_CHECK" in warning["detail"]
    assert d["intent_divergence"]["present"] is True
    assert set(d["intent_divergence"]["layers"]) == {
        "telegraph_routing_intent",
        "receipt_intent",
    }


def test_warning_does_not_claim_fraud_or_protocol_failure():
    warning = doc()["warnings"][0]
    assert "retained unchanged" in warning["detail"]
    assert "fraud" not in warning["detail"].lower()
    assert "vulnerability" not in warning["detail"].lower()


def test_missing_signal_is_a_source_warning_not_a_divergence():
    d = P.build_provenance(BUNDLE).as_dict()
    codes = [w["code"] for w in d["warnings"]]
    assert P.SOURCE_MISSING in codes
    assert d["intent_provenance"]["telegraph_routing_intent"] is None
    # the receipt layer alone still carries FACT_CHECK, so the divergence stands
    assert P.DIVERGENCE in codes
    assert d["intent_divergence"]["layers"] == ["receipt_intent"]


# --------------------------------------------------------------------- effects


def test_divergence_does_not_modify_settlement_status():
    d = doc()
    sealed = load("payment_observation.json")
    assert d["effects"]["payment_status"]["value"] == "CONFIRMED"
    assert d["effects"]["payment_status"]["value"] == sealed["state"]
    assert d["effects"]["payment_status"]["modified_by_provenance"] is False
    assert d["effects"]["settlement_verdict"]["value"] == "CONFIRMED_UNDER_POLICY"
    # the sealed reconciliation still has zero mismatches
    reconciliation = load("reconciliation.json")
    assert reconciliation["mismatches"] == []
    assert reconciliation["payment_status"] == "CONFIRMED"
    assert reconciliation["coordination_result"] == "PARTIAL_AUTONOMY"


def test_divergence_does_not_modify_the_verification_verdict():
    d = doc()
    assert d["effects"]["verification_verdict"]["value"] == "INCONCLUSIVE"
    assert d["effects"]["verification_verdict"]["modified_by_provenance"] is False
    # and the independent verifier still recomputes the same verdict
    report = verify_job_bundle(BUNDLE)
    assert report.ok is True
    assert report.stored_verdict == report.recomputed_verdict == "INCONCLUSIVE"
    assert report.checked == 28


def test_signal_hash_binds_all_three_views_of_the_same_call():
    d = doc()
    sealed_hash = load("provider_response.json")["signal_hash"]
    signal_doc = json.loads(SIGNAL.read_text(encoding="utf-8"))
    assert d["signal_hash"] == sealed_hash == signal_doc["signal_hash"]
    assert signal_doc["result"]["routing"]["intent"] == "FACT_CHECK"


# ---------------------------------------------------------------- immutability


def test_raw_evidence_remains_immutable():
    before = P.sealed_fingerprint(BUNDLE)
    build()
    build()
    after = P.sealed_fingerprint(BUNDLE)
    assert before == after
    assert P.check_sealed(BUNDLE) == []
    assert before["artifact_count"] == 28

    # every sealed hash also still matches the bundle's own hashes.sha256 lines
    lines = (BUNDLE / "hashes.sha256").read_text(encoding="utf-8").splitlines()
    recorded = dict(reversed(line.split("  ", 1)) for line in lines)
    for rel, digest in before["artifacts"].items():
        assert recorded[rel] == digest


def _normalize_paths(d: dict) -> dict:
    """Strip the checkout prefix so a rebuild compares equal from any cwd."""

    def strip(value: str) -> str:
        return value.removeprefix(str(REPO_ROOT) + "/")

    d["evidence_dir"] = strip(d["evidence_dir"])
    for source in d["intent_provenance"]["sources"].values():
        source["path"] = strip(source["path"])
    for namespace in d["provider_identity"]["namespaces"].values():
        for source in namespace["sources"]:
            source["path"] = strip(source["path"])
    return d


def test_overlay_provenance_is_a_deterministic_derivation():
    fresh = _normalize_paths(build().as_dict())
    fresh["generated_at"] = "pinned"
    fresh["sealed_bundle"] = {"checked": True, "findings": []}
    stored = json.loads((OVERLAY / "provenance.json").read_text(encoding="utf-8"))
    stored["generated_at"] = "pinned"
    assert stored == fresh


# ------------------------------------------------------------ no second payment


def test_no_second_qualifying_payment_can_occur(tmp_path):
    verdict = S.load(SENTINEL)
    assert verdict.state == S.QUALIFYING
    assert verdict.epoch == "h2-qualifying-1"

    ok, failures = S.is_qualifying(verdict.record, expected_epoch="h2-qualifying-1")
    assert ok is True, failures
    assert verdict.record["purchase_count"] == 1
    assert verdict.record["settlement"] == "CONFIRMED"

    decision = S.gate(
        SENTINEL,
        epoch="h2-qualifying-1",
        now=S.EVENT_WINDOW_START.replace(hour=0, minute=30),
    )
    assert decision.action == "BLOCK"
    assert decision.blocked is True
    assert "no signing, no spending" in decision.reason
