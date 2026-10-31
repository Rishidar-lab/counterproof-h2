"""Job state machine, protocol profile pinning, quote validation, extraction.

These three boundaries are where a purchase can go quietly wrong: a job that
skips a stage, a profile that silently adopts a drifted payee, or provider text
that gets promoted to truth without being executed.
"""

from __future__ import annotations

import base64
import json

import pytest

from counterproof.intelligence.extract import ACTION_NO_TEST, ACTION_RUN_PYTEST, extract_action
from counterproof.job import state as J
from counterproof.procurement.telegraph.challenge import parse_payment_required
from counterproof.procurement.telegraph.config import ProfileError, load_profile
from counterproof.procurement.telegraph.service import ValidationError, validate_quote

PROFILE = "config/telegraph/sepolia.yaml"


# ------------------------------------------------------------------ job state


def machine():
    return J.JobMachine(job_id="job-1")


def test_forward_skip_is_illegal():
    m = machine()
    with pytest.raises(J.IllegalJobTransition):
        m.move(J.PAYMENT_SUBMITTED, "skipping discovery and payment binding")


def test_provider_answer_cannot_become_truth_without_verification_evidence():
    m = machine()
    for to in (
        J.NORMALIZED,
        J.INTENT_SELECTED,
        J.DISCOVERY_STARTED,
        J.PROVIDER_SELECTED,
        J.PAYMENT_REQUIRED,
        J.PAYMENT_AUTHORIZED,
        J.PAYMENT_SUBMITTED,
        J.INTELLIGENCE_RECEIVED,
        J.LOCAL_VERIFICATION_STARTED,
    ):
        m.move(to, "walk")
    with pytest.raises(J.JobStateError):
        m.move(J.VERIFIED_TRUE, "provider said so, no verification= evidence")
    m.move(J.VERIFIED_TRUE, "verified", verification={"classification": "REPRODUCED_BLOCKING"})
    assert m.verdict == J.CONFIRMED


def test_dry_run_may_end_inconclusive_from_payment_required():
    m = machine()
    for to in (
        J.NORMALIZED,
        J.INTENT_SELECTED,
        J.DISCOVERY_STARTED,
        J.PROVIDER_SELECTED,
        J.PAYMENT_REQUIRED,
    ):
        m.move(to, "walk")
    m.move(J.INCONCLUSIVE, "dry run, no purchase")
    m.move(J.EVIDENCE_FINALIZED, "sealed")
    assert m.verdict == J.INCONCLUSIVE_VERDICT
    with pytest.raises(J.IllegalJobTransition):
        m.move(J.VERIFIED_TRUE, "too late")


def test_verdict_mapping_is_total():
    for state, expected in (
        (J.VERIFIED_TRUE, J.CONFIRMED),
        (J.VERIFIED_FALSE, J.REJECTED),
        (J.INCONCLUSIVE, J.INCONCLUSIVE_VERDICT),
        (J.FAILED, J.ERROR),
    ):
        assert J.VERDICT_BY_STATE[state] == expected


# ------------------------------------------------------------------- profile


def test_live_profile_pins_are_internally_consistent():
    p = load_profile(PROFILE)
    assert p.network == f"eip155:{p.chain_id}"
    assert p.token_address.lower() != p.pay_to.lower()
    assert p.profile_hash().startswith("sha256:")
    assert p.profile_hash() == load_profile(PROFILE).profile_hash()
    red = p.redacted()
    assert red["token_address"] == p.token_address.lower()
    assert "signer_env" in red


def test_profile_with_disagreeing_caip_id_is_rejected(tmp_path):
    doc = {
        "name": "x",
        "chain_id": 84532,
        "network": "eip155:11155111",
        "node_url": "https://n.example",
        "token_address": "0x" + "aa" * 20,
        "pay_to": "0x" + "bb" * 20,
        "token_decimals": 6,
        "domain_name": "USD Coin",
        "domain_version": "2",
        "intent_preference": ["SECURITY_REVIEW_GENERAL"],
    }
    import yaml

    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump(doc))
    with pytest.raises(ProfileError):
        load_profile(f)


# --------------------------------------------------------------------- quote


def make_challenge(**overrides):
    doc = {
        "x402Version": 2,
        "error": "Payment required",
        "resource": {"url": "/v1/ask/5530"},
        "accepts": [
            {
                "scheme": "exact",
                "network": "eip155:11155111",
                "asset": "0xcc194e1a843B658526D0D5C431f670028582Ae17",
                "amount": "10000",
                "payTo": "0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b",
                "maxTimeoutSeconds": 60,
                "extra": {"name": "USD Coin", "version": "2"},
            },
            {
                "scheme": "escrow",
                "network": "eip155:11155111",
                "amount": "10000",
                "payTo": "0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b",
                "extra": {},
            },
        ],
    }
    doc.update(overrides)
    return doc


def challenge_of(doc):
    return parse_payment_required(base64.b64encode(json.dumps(doc).encode()).decode())


def quote_ok(*, url="https://devnode.telegraphprotocol.com/engine/v1/ask/5530"):
    return validate_quote(
        load_profile(PROFILE),
        challenge_of(make_challenge()),
        intended_url=url,
        observed_monotonic=0.0,
    )


def test_valid_quote_selects_the_supported_accept_ignoring_escrow_sibling():
    q = quote_ok()
    assert q.amount_atomic == 10000
    assert q.accept.scheme == "exact"


def test_wrong_payee_is_a_stop_not_an_adoption():
    doc = make_challenge()
    doc["accepts"][0]["payTo"] = "0x" + "77" * 20
    with pytest.raises(ValidationError) as e:
        validate_quote(
            load_profile(PROFILE), challenge_of(doc), intended_url="u", observed_monotonic=0.0
        )
    assert "payee mismatch" in str(e.value)


def test_wrong_token_network_domain_and_amount_all_refuse():
    for mut in (
        lambda d: d["accepts"][0].update(asset="0x" + "99" * 20),
        lambda d: d["accepts"][0].update(network="eip155:84532"),
        lambda d: d["accepts"][0].update(extra={"name": "USDC", "version": "2"}),
        lambda d: d["accepts"][0].update(amount="20000"),
        lambda d: d["accepts"][0].update(maxTimeoutSeconds=0),
    ):
        doc = make_challenge()
        mut(doc)
        with pytest.raises(ValidationError):
            validate_quote(
                load_profile(PROFILE), challenge_of(doc), intended_url="u", observed_monotonic=0.0
            )


def test_resource_may_be_the_engine_inner_path_only():
    p = load_profile(PROFILE)
    q = validate_quote(
        p,
        challenge_of(make_challenge()),
        intended_url=p.engine_ask_url("5530"),
        observed_monotonic=0.0,
    )
    assert q.amount_atomic == 10000
    doc = make_challenge()
    doc["resource"] = {"url": "/v1/ask/9999"}
    with pytest.raises(ValidationError):
        validate_quote(
            p, challenge_of(doc), intended_url=p.engine_ask_url("5530"), observed_monotonic=0.0
        )


# ----------------------------------------------------------------- extraction

_FENCE = "```python\nimport pytest\n\ndef test_x():\n    assert True\n```"


def test_verity_shaped_response_extracts_the_block():
    body = json.dumps(
        {
            "intent": "SECURITY_REVIEW",
            "verdict": "Needs changes",
            "confidence": 0.7,
            "answer": {"counterexample": _FENCE, "note": "see AUTH_NO_ANONYMOUS_WRITE"},
        }
    ).encode()
    action = extract_action(body, registry_refs=("AUTH_NO_ANONYMOUS_WRITE",))
    assert action.kind == ACTION_RUN_PYTEST
    assert b"def test_x" in (action.pytest_bytes or b"")
    assert action.claimed_ref == "AUTH_NO_ANONYMOUS_WRITE"
    assert action.provider_verdict == "Needs changes"
    assert action.provider_confidence == 0.7
    assert action.response_shape == "verity_intent"


def test_engine_envelope_is_unwrapped():
    inner = {"output": "here you go\n" + _FENCE}
    body = json.dumps({"miner_id": "5530", "result": inner, "result_shape": "raw"}).encode()
    a = extract_action(body)
    assert a.kind == ACTION_RUN_PYTEST


def test_no_test_and_malformed_are_not_actions():
    assert extract_action(b"not json").kind == ACTION_NO_TEST
    assert extract_action(json.dumps({"answer": "prose only"}).encode()).kind == ACTION_NO_TEST
    # a fence without a test function is not executable evidence
    body = json.dumps({"answer": "```python\nx = 1\n```"}).encode()
    assert extract_action(body).kind == ACTION_NO_TEST


def test_first_qualifying_block_wins_deterministically():
    two = json.dumps(
        {"answer": {"a": _FENCE, "b": "```python\ndef test_y():\n    assert 1\n```"}}
    ).encode()
    a = extract_action(two)
    assert b"test_x" in (a.pytest_bytes or b"")
    assert len(a.candidate_block_sha256) == 2
