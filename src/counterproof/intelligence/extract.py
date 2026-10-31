"""Untrusted provider response -> constrained CounterproofAction.

This is the isolation joint demanded by Season II Phase 10/11. Purchased
intelligence is *data*: it may not invoke a shell, name a binary, choose a working
directory or select a policy. It is parsed into a bounded structure and only then
handed to an allowlisted verifier.

The single supported action today is ``RUN_PYTEST_FILE``: the provider proposes
prose containing one fenced pytest block, Counterproof materialises exactly those
bytes into a clean BASE/HEAD snapshot and runs them with a fixed argv. Everything
else degrades to NO_TEST and cannot reject a patch.

Extraction is deliberately dumb and reproducible: no model, no fuzzy matching, no
network. First qualifying fenced block wins.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes

ACTION_RUN_PYTEST = "RUN_PYTEST_FILE"
ACTION_NO_TEST = "NO_TEST"

MAX_STRINGS = 256
MAX_STRING_BYTES = 256 * 1024
MAX_DEPTH = 8
MAX_BLOCKS = 16

_FENCE = re.compile(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", re.DOTALL)
_TESTFN = re.compile(r"^\s*def test", re.MULTILINE)
_REF = re.compile(r"\b([A-Z][A-Z0-9_]{3,63})\b")

EXTRACTOR_VERSION = "cp-extract-v1"


@dataclass(frozen=True)
class ProposedAction:
    kind: str
    extractor_version: str
    response_sha256: str
    pytest_bytes: bytes | None = None
    candidate_block_sha256: tuple[str, ...] = ()
    claimed_ref: str | None = None
    provider_verdict: str | None = None
    provider_confidence: float | None = None
    response_shape: str = "unknown"
    notes: list[str] = field(default_factory=list)

    @property
    def has_action(self) -> bool:
        return self.kind == ACTION_RUN_PYTEST and self.pytest_bytes is not None

    def as_evidence(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "extractor_version": self.extractor_version,
            "response_sha256": self.response_sha256,
            "pytest_sha256": hash_bytes(self.pytest_bytes) if self.pytest_bytes else None,
            "pytest_size": len(self.pytest_bytes) if self.pytest_bytes else None,
            "candidate_block_sha256": list(self.candidate_block_sha256),
            "claimed_ref": self.claimed_ref,
            "provider_verdict": self.provider_verdict,
            "provider_confidence": self.provider_confidence,
            "response_shape": self.response_shape,
            "notes": list(self.notes),
            "provider_text_is_not_truth": True,
        }


def _walk_strings(node: Any, depth: int = 0, out: list[str] | None = None) -> list[str]:
    if out is None:
        out = []
    if len(out) >= MAX_STRINGS or depth > MAX_DEPTH:
        return out
    if isinstance(node, str):
        out.append(node[:MAX_STRING_BYTES])
    elif isinstance(node, dict):
        for v in node.values():
            _walk_strings(v, depth + 1, out)
    elif isinstance(node, list):
        for v in node:
            _walk_strings(v, depth + 1, out)
    return out


def _shallow_get(doc: dict[str, Any], names: tuple[str, ...]) -> Any:
    """Look for a key at depth <= 2. Absent stays absent (None)."""
    for n in names:
        if n in doc:
            return doc[n]
    for v in doc.values():
        if isinstance(v, dict):
            for n in names:
                if n in v:
                    return v[n]
    return None


def _response_shape(doc: dict[str, Any]) -> str:
    keys = set(doc.keys())
    if {"answer", "verdict", "confidence"} <= keys:
        return "verity_intent"
    if {"intent", "answer"} <= keys:
        return "intent_answer"
    if keys & {"output", "choices", "result"}:
        return "chat_like"
    if "result" in keys and "miner_id" in keys:
        return "engine_envelope"
    return "unknown"


def _as_float(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int | float):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            return None
    return None


def extract_action(response_body: bytes, registry_refs: tuple[str, ...] = ()) -> ProposedAction:
    """Parse a provider response into a constrained action. Never raises."""
    rh = hash_bytes(response_body)
    notes: list[str] = []

    try:
        doc = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return ProposedAction(
            ACTION_NO_TEST,
            EXTRACTOR_VERSION,
            rh,
            notes=[f"response is not UTF-8 JSON: {exc}"],
        )

    if isinstance(doc, dict) and "result" in doc and "miner_id" in doc:
        # engine envelope: the miner's own payload lives in `result`
        notes.append("unwrapped engine envelope `result`")
        inner = doc.get("result")
        if isinstance(inner, dict):
            doc = inner
        else:
            doc = {"result": inner}

    must_be_dict = isinstance(doc, dict)
    if not must_be_dict:
        notes.append("top-level payload is not an object")

    strings = _walk_strings(doc)
    if not strings:
        return ProposedAction(ACTION_NO_TEST, EXTRACTOR_VERSION, rh, notes=notes + ["no text"])

    blocks: list[str] = []
    for s in strings:
        for m in _FENCE.finditer(s):
            body = m.group(1)
            if _TESTFN.search(body):
                blocks.append(body if body.endswith("\n") else body + "\n")
            if len(blocks) >= MAX_BLOCKS:
                break
        if len(blocks) >= MAX_BLOCKS:
            break

    shape = _response_shape(doc) if isinstance(doc, dict) else "unknown"
    verdict = None
    confidence = None
    if isinstance(doc, dict):
        v = _shallow_get(doc, ("verdict",))
        verdict = str(v) if isinstance(v, str | int | float) and not isinstance(v, bool) else None
        confidence = _as_float(_shallow_get(doc, ("confidence",)))

    if not blocks:
        joined = "\n".join(strings)
        if _TESTFN.search(joined) and "import" in joined and len(joined) < MAX_STRING_BYTES:
            notes.append("no fenced block; used whole text as the candidate")
            blocks = [joined if joined.endswith("\n") else joined + "\n"]
        else:
            return ProposedAction(
                ACTION_NO_TEST,
                EXTRACTOR_VERSION,
                rh,
                provider_verdict=verdict,
                provider_confidence=confidence,
                response_shape=shape,
                notes=notes + ["no fenced python block containing a test function"],
            )

    text = blocks[0]
    # The property reference is looked for across the WHOLE response (the provider
    # may name it in prose next to the block) and must be a registered ref.
    claimed = None
    for m in _REF.finditer("\n".join(strings)):
        if registry_refs and m.group(1) in registry_refs:
            claimed = m.group(1)
            break

    return ProposedAction(
        ACTION_RUN_PYTEST,
        EXTRACTOR_VERSION,
        rh,
        pytest_bytes=text.encode("utf-8"),
        candidate_block_sha256=tuple(hash_bytes(b.encode()) for b in blocks),
        claimed_ref=claimed,
        provider_verdict=verdict,
        provider_confidence=confidence,
        response_shape=shape,
        notes=notes + [f"{len(blocks)} candidate block(s); first one selected"],
    )
