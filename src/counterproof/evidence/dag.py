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
from counterproof.schemas.validation import validate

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


# ====================================================================== V2
# Schema-checked evidence DAG (ARCHITECTURE_SPEC §12; F1 Task 8). The v1 graph
# above is retained unchanged for historical artifacts; V2 is a separate schema
# (``cp-evidence-dag-2``) with typed nodes (``evidence/nodes.py``), required
# parent edges, context equality, disposition accounting, orphan and conflict
# detection, content resolution and an explicit STRUCTURE_ONLY status whenever
# bytes were not resolved.

from counterproof.evidence import nodes as N  # noqa: E402
from counterproof.schemas.validation import iter_errors  # noqa: E402

SCHEMA_V2 = "cp-evidence-dag-2"

VERIFIED = "VERIFIED"
STRUCTURE_ONLY = "STRUCTURE_ONLY"
INVALID = "INVALID"

# Required parent groups per node type: every group must be satisfied by at
# least one parent whose type is in that group (spec §12 table).
REQUIRED_PARENTS: dict[str, tuple[frozenset[str], ...]] = {
    N.PATCH: (frozenset({N.RUN_CONTEXT}),),
    N.POLICY: (frozenset({N.RUN_CONTEXT}),),
    N.REGISTRY: (frozenset({N.RUN_CONTEXT}),),
    N.ENVIRONMENT: (frozenset({N.RUN_CONTEXT}),),
    N.BASELINE_RUN: (frozenset({N.RUN_CONTEXT}), frozenset({N.PATCH})),
    N.PROCUREMENT_DECISION: (frozenset({N.RUN_CONTEXT}), frozenset({N.BASELINE_RUN})),
    N.DISCOVERY: (frozenset({N.PROCUREMENT_DECISION}),),
    N.SELECTION: (frozenset({N.DISCOVERY}),),
    N.TELEGRAPH_REQUEST: (frozenset({N.SELECTION}), frozenset({N.RUN_CONTEXT})),
    N.X402_CHALLENGE: (frozenset({N.TELEGRAPH_REQUEST}),),
    N.PAYMENT_AUTHORIZATION: (frozenset({N.X402_CHALLENGE}),),
    N.PAYMENT_RECEIPT: (frozenset({N.PAYMENT_AUTHORIZATION}),),
    N.PURCHASED_RESPONSE: (frozenset({N.TELEGRAPH_REQUEST}),),
    N.NORMALIZED_CLAIM: (frozenset({N.PURCHASED_RESPONSE, N.RUN_CONTEXT}),),
    N.TRUSTED_ORACLE: (frozenset({N.RUN_CONTEXT}),),
    N.EXECUTION: (
        frozenset({N.NORMALIZED_CLAIM, N.DERIVED_TEST, N.REDUCTION_TRIAL}),
        frozenset({N.TRUSTED_ORACLE}),
    ),
    N.REPRODUCTION: (
        frozenset({N.NORMALIZED_CLAIM, N.DERIVED_TEST}),
        frozenset({N.RUN_CONTEXT}),
        frozenset({N.TRUSTED_ORACLE}),
        frozenset({N.EXECUTION}),
    ),
    N.REDUCTION_TRIAL: (frozenset({N.REPRODUCTION}),),
    N.MINIMIZED_WITNESS: (frozenset({N.REPRODUCTION}),),
    N.TRANSFORM: (frozenset({N.REPRODUCTION, N.MINIMIZED_WITNESS}),),
    N.DERIVED_TEST: (frozenset({N.REPRODUCTION, N.MINIMIZED_WITNESS}), frozenset({N.TRANSFORM})),
    N.EXPANSION: (frozenset({N.TRANSFORM}),),
    N.DISPOSITION: (frozenset({N.NORMALIZED_CLAIM}),),
    N.PROCUREMENT_SUMMARY: (frozenset({N.RUN_CONTEXT}),),
    N.DECISION: (frozenset({N.RUN_CONTEXT}),),
}

# Nodes whose content is produced by Counterproof must be TRUSTED; nodes whose
# bytes originate outside or from executing untrusted code must be UNTRUSTED.
REQUIRED_TRUST: dict[str, str] = {
    N.RUN_CONTEXT: N.TRUSTED,
    N.POLICY: N.TRUSTED,
    N.REGISTRY: N.TRUSTED,
    N.TRUSTED_ORACLE: N.TRUSTED,
    N.REPRODUCTION: N.TRUSTED,
    N.MINIMIZED_WITNESS: N.TRUSTED,
    N.EXPANSION: N.TRUSTED,
    N.DISPOSITION: N.TRUSTED,
    N.DECISION: N.TRUSTED,
    N.PATCH: N.UNTRUSTED,
    N.PURCHASED_RESPONSE: N.UNTRUSTED,
    N.NORMALIZED_CLAIM: N.UNTRUSTED,
    N.EXECUTION: N.UNTRUSTED,
    N.DERIVED_TEST: N.UNTRUSTED,
}

EXECUTIONS_PER_REPRODUCTION = 6


class GraphSealed(RuntimeError):
    pass


class EvidenceGraphV2:
    """Append-only typed graph; parents must already exist; immutable once sealed."""

    def __init__(self, run_id: str, context_hash: str) -> None:
        if not is_hash(context_hash):
            raise ValueError("context_hash must be a sha256: hash")
        self.run_id = run_id
        self.context_hash = context_hash
        self._nodes: dict[str, N.EvidenceNodeV2] = {}
        self._sealed: dict[str, Any] | None = None

    def __contains__(self, node_id: str) -> bool:
        return node_id in self._nodes

    def __len__(self) -> int:
        return len(self._nodes)

    def get(self, node_id: str) -> N.EvidenceNodeV2:
        return self._nodes[node_id]

    def nodes(self) -> list[N.EvidenceNodeV2]:
        return [self._nodes[k] for k in sorted(self._nodes)]

    def of_type(self, type_: str) -> list[N.EvidenceNodeV2]:
        return [n for n in self.nodes() if n.type == type_]

    def add(self, node: N.EvidenceNodeV2) -> N.EvidenceNodeV2:
        if self._sealed is not None:
            raise GraphSealed("evidence graph is sealed; no further nodes may be added")
        if node.node_id in self._nodes:
            raise ValueError(f"duplicate node id {node.node_id!r}")
        if node.context_hash != self.context_hash:
            raise ValueError(f"node {node.node_id!r} belongs to a different run context")
        for p in node.parents:
            if p not in self._nodes:
                raise ValueError(f"node {node.node_id!r} references unknown parent {p!r}")
        self._nodes[node.node_id] = node
        return node

    def _canonical_nodes(self) -> list[dict[str, Any]]:
        return [n.record() for n in self.nodes()]

    def run_root_digest(self) -> str:
        return hash_json(
            {
                "schema": SCHEMA_V2,
                "run_id": self.run_id,
                "context_hash": self.context_hash,
                "nodes": [{"node_id": n.node_id, "node_hash": n.node_hash} for n in self.nodes()],
            }
        )

    def unsealed_json(self) -> dict[str, Any]:
        """A snapshot for pre-seal verification (not a sealed artifact)."""
        return {
            "schema": SCHEMA_V2,
            "schema_version": "2",
            "run_id": self.run_id,
            "context_hash": self.context_hash,
            "nodes": self._canonical_nodes(),
            "run_root_digest": self.run_root_digest(),
            "sealed_at": "0001-01-01T00:00:00Z",
        }

    def seal(self, sealed_at: str) -> dict[str, Any]:
        if self._sealed is not None:
            return self._sealed
        doc = self.unsealed_json()
        doc["sealed_at"] = sealed_at
        validate("evidence-dag", doc, version="2")
        self._sealed = doc
        return doc

    @property
    def sealed(self) -> bool:
        return self._sealed is not None


def topological_order(graph: dict[str, Any]) -> list[str]:
    """Deterministic parents-first order (Kahn; ties broken by node id)."""
    nodes = graph.get("nodes", [])
    by_id = {str(n["node_id"]): n for n in nodes if isinstance(n, dict) and "node_id" in n}
    indeg = {nid: 0 for nid in by_id}
    children: dict[str, list[str]] = {nid: [] for nid in by_id}
    for nid, n in by_id.items():
        for p in n.get("parents", []):
            if p in by_id:
                indeg[nid] += 1
                children[p].append(nid)
    ready = sorted(nid for nid, d in indeg.items() if d == 0)
    out: list[str] = []
    while ready:
        cur = ready.pop(0)
        out.append(cur)
        for c in sorted(children[cur]):
            indeg[c] -= 1
            if indeg[c] == 0:
                ready.append(c)
        ready.sort()
    return out


@dataclass(frozen=True)
class DagVerification:
    status: str
    findings: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == VERIFIED


def _ancestors(by_id: dict[str, dict[str, Any]], start: str) -> set[str]:
    seen: set[str] = set()
    stack = [start]
    while stack:
        cur = stack.pop()
        for p in by_id.get(cur, {}).get("parents", []):
            if p in by_id and p not in seen:
                seen.add(p)
                stack.append(p)
    return seen


def verify_graph_v2(
    graph: dict[str, Any],
    resolver: Callable[[dict[str, Any]], bytes | None] | None = None,
    *,
    require_decision: bool = True,
) -> DagVerification:
    """Validate a V2 evidence graph. ``resolver(node_record)`` returns the bytes a
    node's ``path`` refers to, or None. Without a resolver (or with any
    unresolved required node) the result is at best STRUCTURE_ONLY."""
    findings: list[str] = []
    unresolved: list[str] = []

    schema_errors = iter_errors("evidence-dag", graph, version="2")
    if schema_errors:
        return DagVerification(INVALID, [f"GRAPH_SCHEMA_INVALID: {e}" for e in schema_errors])

    ctx = str(graph["context_hash"])
    raw_nodes = graph["nodes"]
    by_id: dict[str, dict[str, Any]] = {}
    typed: dict[str, N.EvidenceNodeV2] = {}
    for raw in raw_nodes:
        nid = str(raw.get("node_id", "?"))
        if nid in by_id:
            findings.append(f"DUPLICATE_NODE: {nid}")
            continue
        by_id[nid] = raw
        try:
            node = N.node_from_record(raw)
        except N.NodeError as exc:
            findings.append(f"MALFORMED_NODE: {nid}: {exc}")
            continue
        typed[nid] = node
        if node.context_hash != ctx:
            findings.append(f"CONTEXT_MISMATCH: {nid}")
        want = REQUIRED_TRUST.get(node.type)
        if want is not None and node.trust != want:
            findings.append(f"TRUST_CLASS_INVALID: {nid} is {node.trust}, must be {want}")

    # parents exist (checked over raw records so a tampered node still reports its edge)
    for nid, raw in sorted(by_id.items()):
        for p in raw.get("parents", []) if isinstance(raw.get("parents"), list) else []:
            if p not in by_id:
                findings.append(f"MISSING_PARENT: {nid} -> {p}")

    # cycles
    WHITE, GREY, BLACK = 0, 1, 2
    color = dict.fromkeys(by_id, WHITE)

    def visit(u: str) -> bool:
        color[u] = GREY
        for v in by_id[u].get("parents", []):
            if v not in color:
                continue
            if color[v] == GREY or (color[v] == WHITE and visit(v)):
                return True
        color[u] = BLACK
        return False

    if any(color[u] == WHITE and visit(u) for u in sorted(by_id)):
        findings.append("CYCLE_DETECTED")

    # required parent groups + reproduction completeness
    for nid, node in typed.items():
        ptypes = [typed[p].type for p in node.parents if p in typed]
        for group in REQUIRED_PARENTS.get(node.type, ()):
            if not any(t in group for t in ptypes):
                findings.append(
                    f"REQUIRED_PARENT_MISSING: {nid} ({node.type}) needs one of "
                    + "|".join(sorted(group))
                )
        if node.type == N.REPRODUCTION:
            n_exec = sum(1 for t in ptypes if t == N.EXECUTION)
            if n_exec != EXECUTIONS_PER_REPRODUCTION:
                findings.append(
                    f"REPRODUCTION_EXECUTIONS_INCOMPLETE: {nid} has {n_exec}, "
                    f"requires {EXECUTIONS_PER_REPRODUCTION}"
                )

    # exactly one disposition per normalized claim
    claims = {nid for nid, n in typed.items() if n.type == N.NORMALIZED_CLAIM}
    disp_for: dict[str, list[str]] = {c: [] for c in claims}
    for nid, node in typed.items():
        if node.type == N.DISPOSITION:
            for p in node.parents:
                if p in disp_for:
                    disp_for[p].append(nid)
    for claim, ds in sorted(disp_for.items()):
        if not ds:
            findings.append(f"MISSING_DISPOSITION: {claim}")
        elif len(ds) > 1:
            findings.append(f"DUPLICATE_DISPOSITION: {claim} -> {','.join(sorted(ds))}")

    # decision accounting and orphans
    decisions = sorted(nid for nid, n in typed.items() if n.type == N.DECISION)
    if len(decisions) > 1:
        findings.append("MULTIPLE_DECISIONS: " + ",".join(decisions))
    if not decisions and require_decision:
        findings.append("NO_DECISION")
    if len(decisions) == 1:
        d = decisions[0]
        anc = _ancestors(by_id, d)
        for nid in sorted(typed):
            if nid != d and nid not in anc:
                findings.append(f"ORPHAN_EVIDENCE: {nid}")
        dparents = set(typed[d].parents)
        for nid, node in sorted(typed.items()):
            if node.type in (N.DISPOSITION, N.PROCUREMENT_SUMMARY) and nid not in dparents:
                findings.append(f"DECISION_MISSING_PARENT: {nid} ({node.type})")

    # conflicting evidence: same witness identity, different classification
    witness: dict[str, set[str]] = {}
    for node in typed.values():
        if node.type == N.REPRODUCTION:
            key = str(node.payload.get("witness_key", ""))
            cls = str(node.payload.get("classification", ""))
            if key:
                witness.setdefault(key, set()).add(cls)
    for key, classes in sorted(witness.items()):
        if len(classes) > 1:
            findings.append(f"CONFLICTING_EVIDENCE: {key[:32]} -> {','.join(sorted(classes))}")

    # run root
    try:
        rebuilt = EvidenceGraphV2(str(graph["run_id"]), ctx)
        for nid in topological_order(graph):
            if nid in typed:
                rebuilt.add(typed[nid])
        if rebuilt.run_root_digest() != graph.get("run_root_digest"):
            findings.append("RUN_ROOT_MISMATCH")
    except Exception as exc:
        findings.append(f"RUN_ROOT_UNCOMPUTABLE: {type(exc).__name__}")

    # content resolution
    if resolver is None:
        unresolved = sorted(typed)
    else:
        for nid, node in sorted(typed.items()):
            data = resolver(by_id[nid])
            if data is None:
                unresolved.append(nid)
                continue
            if hash_bytes(data) != node.content_sha256:
                findings.append(f"CONTENT_DIGEST_MISMATCH: {nid}")
            elif len(data) != node.size:
                findings.append(f"CONTENT_SIZE_MISMATCH: {nid}")

    if findings:
        return DagVerification(INVALID, findings, unresolved)
    if unresolved:
        return DagVerification(STRUCTURE_ONLY, findings, unresolved)
    return DagVerification(VERIFIED, findings, unresolved)
