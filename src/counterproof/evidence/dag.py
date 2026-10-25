"""Evidence DAG (Phase 3I): an explicit provenance graph over a run.

Each node carries a content digest, a type, a timestamp, parent ids, and safe
metadata. A deterministic run-root digest is computed over the canonicalized node
set. ``verify_graph`` detects structural tampering (missing parent, cycle,
reordering/corruption, unknown type), run-root mismatch, and — when a content
resolver is supplied — per-node content-digest mismatch (altered response /
reproduction / receipt metadata).

HONEST LIMITATION: this is OUR provenance structure. It does not, and does not
claim to, prove that a Telegraph payment receipt authenticates the returned body
bytes — the response body is bound solely by Counterproof's own local capture
digest. A fully re-sealed tamper of both an artifact and its node digest is
caught not here but by the decision recomputation in the bundle verifier.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes, hash_json, is_hash

# node types
PATCH = "PATCH"
BASELINE_RUN = "BASELINE_RUN"
PROCUREMENT_DECISION = "PROCUREMENT_DECISION"
TELEGRAPH_REQUEST = "TELEGRAPH_REQUEST"
X402_CHALLENGE = "X402_CHALLENGE"
PAYMENT_AUTHORIZATION = "PAYMENT_AUTHORIZATION"
PAYMENT_RECEIPT = "PAYMENT_RECEIPT"
PURCHASED_RESPONSE = "PURCHASED_RESPONSE"
NORMALIZED_CLAIM = "NORMALIZED_CLAIM"
REPRODUCTION = "REPRODUCTION"
MINIMIZED_WITNESS = "MINIMIZED_WITNESS"
DERIVED_TEST = "DERIVED_TEST"
DECISION = "DECISION"

NODE_TYPES = frozenset(
    {
        PATCH,
        BASELINE_RUN,
        PROCUREMENT_DECISION,
        TELEGRAPH_REQUEST,
        X402_CHALLENGE,
        PAYMENT_AUTHORIZATION,
        PAYMENT_RECEIPT,
        PURCHASED_RESPONSE,
        NORMALIZED_CLAIM,
        REPRODUCTION,
        MINIMIZED_WITNESS,
        DERIVED_TEST,
        DECISION,
    }
)


@dataclass(frozen=True)
class EvidenceNode:
    node_id: str
    type: str
    content_sha256: str
    timestamp: str
    parents: list[str] = field(default_factory=list)
    safe_metadata: dict[str, Any] = field(default_factory=dict)

    def canonical(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "type": self.type,
            "content_sha256": self.content_sha256,
            "timestamp": self.timestamp,
            "parents": sorted(self.parents),
            "safe_metadata": self.safe_metadata,
        }


class EvidenceGraph:
    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self._nodes: dict[str, EvidenceNode] = {}

    def add(
        self,
        node_id: str,
        *,
        type: str,
        content: bytes | None = None,
        content_sha256: str | None = None,
        timestamp: str,
        parents: list[str] | None = None,
        safe_metadata: dict[str, Any] | None = None,
    ) -> EvidenceNode:
        if type not in NODE_TYPES:
            raise ValueError(f"unknown evidence node type {type!r}")
        if node_id in self._nodes:
            raise ValueError(f"duplicate node id {node_id!r}")
        digest = content_sha256 if content_sha256 is not None else hash_bytes(content or b"")
        node = EvidenceNode(
            node_id, type, digest, timestamp, list(parents or []), dict(safe_metadata or {})
        )
        self._nodes[node_id] = node
        return node

    def _canonical_nodes(self) -> list[dict[str, Any]]:
        return [self._nodes[nid].canonical() for nid in sorted(self._nodes)]

    def run_root_digest(self) -> str:
        return hash_json({"run_id": self.run_id, "nodes": self._canonical_nodes()})

    def to_json(self) -> dict[str, Any]:
        return {
            "schema": "cp-evidence-dag-1",
            "run_id": self.run_id,
            "nodes": self._canonical_nodes(),
            "run_root_digest": self.run_root_digest(),
        }


def verify_graph(
    graph: dict[str, Any],
    resolver: Callable[[str], bytes | None] | None = None,
) -> list[str]:
    """Return a list of tamper findings (empty == intact)."""
    findings: list[str] = []
    if graph.get("schema") != "cp-evidence-dag-1":
        findings.append("UNKNOWN_SCHEMA")
    nodes = graph.get("nodes")
    if not isinstance(nodes, list):
        return findings + ["CORRUPT_GRAPH: nodes is not a list"]

    ids: set[str] = set()
    by_id: dict[str, dict[str, Any]] = {}
    for n in nodes:
        if not isinstance(n, dict) or "node_id" not in n:
            findings.append("CORRUPT_NODE")
            continue
        nid = str(n["node_id"])
        if nid in ids:
            findings.append(f"DUPLICATE_NODE: {nid}")
        ids.add(nid)
        by_id[nid] = n
        if n.get("type") not in NODE_TYPES:
            findings.append(f"UNKNOWN_TYPE: {nid} -> {n.get('type')}")
        if not is_hash(n.get("content_sha256", "")):
            findings.append(f"BAD_DIGEST_FORMAT: {nid}")

    # parents exist
    for nid, n in by_id.items():
        for p in n.get("parents", []):
            if p not in ids:
                findings.append(f"MISSING_PARENT: {nid} -> {p}")

    # acyclic (DFS)
    WHITE, GREY, BLACK = 0, 1, 2
    color = dict.fromkeys(ids, WHITE)

    def visit(u: str) -> bool:
        color[u] = GREY
        for v in by_id.get(u, {}).get("parents", []):
            if v not in color:
                continue
            if color[v] == GREY:
                return True
            if color[v] == WHITE and visit(v):
                return True
        color[u] = BLACK
        return False

    if any(color[u] == WHITE and visit(u) for u in list(ids)):
        findings.append("CYCLE_DETECTED")

    # run-root recomputation
    rebuilt = EvidenceGraph(str(graph.get("run_id", "")))
    try:
        for nid in sorted(ids):
            n = by_id[nid]
            rebuilt.add(
                nid,
                type=n["type"],
                content_sha256=n["content_sha256"],
                timestamp=str(n.get("timestamp", "")),
                parents=list(n.get("parents", [])),
                safe_metadata=dict(n.get("safe_metadata", {})),
            )
        if rebuilt.run_root_digest() != graph.get("run_root_digest"):
            findings.append("RUN_ROOT_MISMATCH")
    except Exception as exc:  # malformed node fields
        findings.append(f"RUN_ROOT_UNCOMPUTABLE: {exc}")

    # content integrity (if the real bytes are resolvable)
    if resolver is not None:
        for nid, n in by_id.items():
            data = resolver(nid)
            if data is not None and hash_bytes(data) != n.get("content_sha256"):
                findings.append(f"CONTENT_DIGEST_MISMATCH: {nid}")

    # a DECISION that claims a contradiction must descend from an admissible
    # REPRODUCED_CONTRADICTION reproduction node
    for nid, n in by_id.items():
        if n.get("type") == DECISION and n.get("safe_metadata", {}).get("claims_contradiction"):
            ok = any(
                by_id.get(p, {}).get("type") == REPRODUCTION
                and by_id[p].get("safe_metadata", {}).get("admissible_contradiction")
                for p in n.get("parents", [])
            )
            if not ok:
                findings.append(f"DECISION_WITHOUT_ADMISSIBLE_CONTRADICTION: {nid}")

    return findings
