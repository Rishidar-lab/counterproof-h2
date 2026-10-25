"""Telegraph miner-901 request/response mapping (Phase 2) — ISOLATION LAYER.

This is the ONLY module that knows miner-901's chat request shape and prose
response shape. Counterproof's generic Candidate/claim model does not import it,
and must never depend on miner-901 formatting. Everything here converts to/from
plain bytes and a neutral ``ExtractedCounterclaim``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# miner 901 "/chat": required field is `messages` (OpenAI-shaped).
MINER_901_PATH = "/miner-dispatcher/v1/901/chat"

_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)


def build_chat_request(prompt: str, *, max_tokens: int = 256) -> dict[str, Any]:
    """Smallest valid miner-901 request. Kept here so the core never sees it."""
    return {
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "stream": False,
    }


@dataclass(frozen=True)
class ExtractedCounterclaim:
    has_test: bool
    pytest_bytes: bytes | None
    raw_output: str
    reason: str
    note: str


def _response_text(response_json: dict[str, Any]) -> str:
    """Pull the assistant's text out of the miner-901 response, defensively."""
    out = response_json.get("output")
    if isinstance(out, str) and out.strip():
        return out
    # OpenAI-style fallback
    choices = response_json.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return str(msg["content"])
        if isinstance(choices[0], dict) and isinstance(choices[0].get("text"), str):
            return str(choices[0]["text"])
    return ""


def extract_counterclaim(response_json: dict[str, Any]) -> ExtractedCounterclaim:
    """Prose -> a candidate counterclaim. No test found => has_test=False (unsupported)."""
    text = _response_text(response_json)
    reason = response_json.get("reason") if isinstance(response_json.get("reason"), str) else ""

    if not text.strip():
        return ExtractedCounterclaim(False, None, text, reason or "", "empty miner output")

    best: str | None = None
    for block in _FENCE.findall(text):
        if "def test" in block:
            best = block
            break
    if best is None:
        return ExtractedCounterclaim(
            False, None, text, reason or "", "no fenced pytest with a test function found"
        )

    code = best.strip() + "\n"
    return ExtractedCounterclaim(
        True, code.encode("utf-8"), text, reason or "", "extracted a fenced pytest block"
    )
