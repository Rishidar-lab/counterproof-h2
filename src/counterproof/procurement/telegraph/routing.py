"""Telegraph routing modes (Phase 3F): DIRECT vs ENGINE.

DIRECT  — an explicit miner id and exact dispatcher route (reproducible provider
          selection; the Phase-2 behaviour).
ENGINE  — express a falsification intent/query to the Telegraph Engine
          (``/engine/v1/ask``, "LLM-routed inference"); Telegraph chooses the
          provider. Counterproof records only routing/result metadata the
          protocol actually returns — it fabricates none.

Both modes produce (resource_url, request_bytes) for the SAME downstream
challenge/spend/sign path, so the reproduction engine is unchanged.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

DIRECT = "DIRECT"
ENGINE = "ENGINE"

ENGINE_PATH = "/engine/v1/ask"


@dataclass(frozen=True)
class RoutedRequest:
    mode: str
    resource_url: str
    request_bytes: bytes
    descriptor: dict[str, Any]  # what we will record about how this was routed


def direct_request(
    node_url: str, miner_id: str, endpoint_path: str, prompt: str, *, max_tokens: int = 256
) -> RoutedRequest:
    base = node_url.rstrip("/")
    url = f"{base}/miner-dispatcher/v1/{miner_id}{endpoint_path}"
    body = json.dumps(
        {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "stream": False,
        }
    ).encode("utf-8")
    return RoutedRequest(
        mode=DIRECT,
        resource_url=url,
        request_bytes=body,
        descriptor={"mode": DIRECT, "miner_id": miner_id, "endpoint": endpoint_path},
    )


def engine_request(
    node_url: str, query: str, intent: str, *, max_tokens: int = 256
) -> RoutedRequest:
    base = node_url.rstrip("/")
    url = f"{base}{ENGINE_PATH}"
    body = json.dumps({"query": query, "intent": intent, "max_tokens": max_tokens}).encode("utf-8")
    return RoutedRequest(
        mode=ENGINE,
        resource_url=url,
        request_bytes=body,
        # No provider is chosen by us in ENGINE mode; the selected provider (if any)
        # is only knowable from the PAID response, which this phase never fetches.
        descriptor={
            "mode": ENGINE,
            "intent": intent,
            "selected_provider": None,
            "note": "provider chosen by Telegraph; observable only in a paid response",
        },
    )


def record_engine_result_metadata(response_json: dict[str, Any]) -> dict[str, Any]:
    """Extract ONLY routing/result metadata Telegraph actually returns. No fabrication.

    Field names are read defensively; absent fields are recorded as null, never
    invented. (Confirmed observable only on a paid response; unused in dry runs.)
    """
    keys = ("provider", "miner_id", "selected_miner", "route", "model", "signal_hash", "receipt")
    return {k: response_json.get(k) for k in keys}
