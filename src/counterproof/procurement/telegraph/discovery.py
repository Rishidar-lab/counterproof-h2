"""Telegraph miner discovery (Phase 2).

Fetches ``/api/miners``, pins the exact bytes + sha256 as evidence, and selects a
miner by EXPLICIT id. It never silently substitutes a different miner: an absent
or inactive id is an error, not a fallback.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from counterproof.evidence.hashing import hash_bytes
from counterproof.procurement.telegraph.http import HttpClient

DISCOVERY_PATH = "/api/miners"


class DiscoveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class DiscoverySnapshot:
    node_url: str
    url: str
    http_status: int
    raw: bytes
    snapshot_hash: str
    count: int

    def miners(self) -> list[dict[str, Any]]:
        data: list[dict[str, Any]] = json.loads(self.raw)
        return data


def discover(node_url: str, http: HttpClient, *, timeout: float = 30.0) -> DiscoverySnapshot:
    url = node_url.rstrip("/") + DISCOVERY_PATH
    resp = http.request("GET", url, timeout=timeout)
    if resp.status != 200:
        raise DiscoveryError(f"discovery {url} returned HTTP {resp.status}")
    try:
        arr = json.loads(resp.body)
    except json.JSONDecodeError as exc:
        raise DiscoveryError(f"discovery body is not JSON: {exc}") from exc
    if not isinstance(arr, list):
        raise DiscoveryError("discovery body is not a JSON array of miners")
    return DiscoverySnapshot(
        node_url=node_url,
        url=url,
        http_status=resp.status,
        raw=resp.body,
        snapshot_hash=hash_bytes(resp.body),
        count=len(arr),
    )


def select_miner(snapshot: DiscoverySnapshot, miner_id: str) -> dict[str, Any]:
    matches = [m for m in snapshot.miners() if str(m.get("id")) == str(miner_id)]
    if not matches:
        raise DiscoveryError(f"miner {miner_id!r} not present in discovery (no substitution)")
    if len(matches) > 1:
        raise DiscoveryError(f"miner {miner_id!r} is ambiguous ({len(matches)} records)")
    miner = matches[0]
    if miner.get("activation_status") != "active":
        raise DiscoveryError(
            f"miner {miner_id!r} is not active: {miner.get('activation_status')!r}"
        )
    return miner
