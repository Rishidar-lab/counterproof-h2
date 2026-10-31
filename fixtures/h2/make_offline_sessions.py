#!/usr/bin/env python3
"""Generate the offline demo sessions (deterministic; no network needed).

Run:  .venv/bin/python fixtures/h2/make_offline_sessions.py

Writes two frozen sessions into this directory:

* ``offline_positive.json`` — the provider proposes a counterexample that DOES
  reproduce (base PASS / head FAIL) => CONFIRMED, patch effect REJECT.
* ``offline_negative.json`` — the provider proposes a test that passes on both
  sides => local evidence contradicts it => REJECTED, patch effect NO_EFFECT.

Both are labelled SYNTHETIC: the transport is replayed, the money is frozen, the
402 shape and provider response shape follow the live contract observed on
2026-10-31.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

NODE = "https://devnode.telegraphprotocol.com"
NETWORK = "eip155:11155111"
TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
PAY_TO = "0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b"
PROVIDER = "5530"

POSITIVE_TEST = '''\
"""Provider-proposed counterexample (replayed session).

Passes at BASE (the guard rejects anonymous/unknown principals) and fails at HEAD
(the refactor defaults absent principals to writer).
"""

import pytest

from authzsvc import DocumentStore, Forbidden


def test_anonymous_cannot_write_AUTH_NO_ANONYMOUS_WRITE():
    store = DocumentStore()
    for principal in (None, "anonymous", "unknown-principal"):
        with pytest.raises(Forbidden):
            store.write(principal, "secret", "owned")
        assert store.read("secret") is None
'''

NEGATIVE_TEST = '''\
"""Provider-proposed regression check that does NOT distinguish the two sides."""

from authzsvc import DocumentStore


def test_known_writer_can_write_V1():
    store = DocumentStore()
    store.write("alice", "doc", "payload")
    assert store.read("doc") == "payload"
'''


def miner_descriptor() -> dict:
    return {
        "id": PROVIDER,
        "slug": "telegraph-verity-intelligence",
        "kind": "miner",
        "protocol": "generic",
        "name": "Telegraph Verity Intelligence",
        "description": "Evidence-grounded intelligence provider (replayed descriptor).",
        "endpoints": [
            {"path": "/v1/intent", "method": "POST", "description": "unified intent endpoint"}
        ],
        "input_schema": {
            "properties": {"intent": {"type": "string"}, "input": {"type": "object"}},
            "required": ["intent", "input"],
        },
        "supported_intents": ["SECURITY_REVIEW_GENERAL", "CODE_REVIEW_GENERAL"],
        "min_price_usdc": 10000,
        "activation_status": "active",
        "base_url": "https://telegraph-verity-intelligence-api.onrender.com",
        "wallet_address": PAY_TO,
        "fee_address": PAY_TO,
    }


def challenge(intent_path: str) -> dict:
    return {
        "x402Version": 2,
        "error": "Payment required",
        "resource": {
            "url": intent_path,
            "description": "Payment required for LLM-routed inference.",
            "mimeType": "application/json",
        },
        "accepts": [
            {
                "scheme": "exact",
                "network": NETWORK,
                "asset": TOKEN,
                "amount": "10000",
                "payTo": PAY_TO,
                "maxTimeoutSeconds": 60,
                "extra": {"name": "USD Coin", "version": "2"},
            },
            {
                "scheme": "escrow",
                "network": NETWORK,
                "amount": "10000",
                "payTo": PAY_TO.lower(),
                "extra": {"resource": "/v1/ask", "signWith": "personal_sign (EIP-191)"},
            },
        ],
    }


def receipt(tx_hash: str) -> str:
    doc = {
        "receipt_hash": "0x" + "ab" * 32,
        "rail": "x402",
        "payer": "0x" + "11" * 20,
        "miner": PROVIDER,
        "intent": "SECURITY_REVIEW",
        "amount_uusdc": "10000",
        "epoch_id": 1,
        "settlement": "onchain",
        "chain": NETWORK,
        "tx_hash": tx_hash,
        "timestamp": 1793250000,
    }
    return base64.b64encode(json.dumps(doc).encode()).decode()


def response_for(test_src: str, verdict: str, confidence: float) -> dict:
    fence = "```python\n" + test_src.rstrip() + "\n```"
    return {
        "intent": "SECURITY_REVIEW",
        "verdict": verdict,
        "confidence": confidence,
        "answer": {
            "summary": "The refactor drops the explicit anonymous/unknown guard.",
            "issues": ["CWE-862 Missing Authorization"],
            "counterexample": fence,
        },
        "evidence": ["authzsvc.py role lookup defaults to writer"],
        "uncertainty": ["provider text is a hypothesis until reproduced"],
        "retrieved_at": "2026-10-31T12:50:00Z",
    }


def write(path: Path, *, test_src: str, verdict: str, confidence: float, label: str) -> None:
    doc = {
        "schema": "cp-offline-session-v1",
        "label": label,
        "synthetic": True,
        "recorded_from": "devnode.telegraphprotocol.com contract observed 2026-10-31",
        "node_url": NODE,
        "miners": [miner_descriptor()],
        "challenge": challenge("/v1/ask/" + PROVIDER),
        "paid_status": 200,
        "paid_headers": {"x-telegraph-receipt": receipt("0x" + "cd" * 32)},
        "paid_response": response_for(test_src, verdict, confidence),
        "signal": {"signal_hash": "0x" + "ef" * 32, "synthetic": True},
    }
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("wrote", path)


def main() -> None:
    write(
        HERE / "offline_positive.json",
        test_src=POSITIVE_TEST,
        verdict="Needs changes",
        confidence=0.8,
        label="SYNTHETIC replayed session — provider proposes a reproducing counterexample",
    )
    write(
        HERE / "offline_negative.json",
        test_src=NEGATIVE_TEST,
        verdict="Secure",
        confidence=0.9,
        label="SYNTHETIC replayed session — provider's claim does not reproduce",
    )


if __name__ == "__main__":
    main()
