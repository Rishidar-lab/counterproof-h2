"""F1 Task 8 — V2 evidence DAG: construction, sealing, verification, tamper cases."""

from __future__ import annotations

import copy

import pytest

from counterproof.evidence import dag as G
from counterproof.evidence import nodes as N
from counterproof.evidence.hashing import hash_bytes
from counterproof.evidence.store import ArtifactStore

CTX = "sha256:" + "1" * 64
T = "2026-10-26T00:00:00Z"


class Builder:
    """A minimal but spec-complete graph: ctx -> claim -> oracle/executions -> repro -> disposition -> decision."""

    def __init__(self) -> None:
        self.store = ArtifactStore()
        self.g = G.EvidenceGraphV2("run-1", CTX)

    def add(self, nid, type_, trust, content, parents=(), payload=None, path=None):
        path = path or f"v2/{nid.replace(':', '/')}.bin"
        self.store.put(path, content)
        return self.g.add(
            N.make_node(
                nid,
                type=type_,
                trust=trust,
                context_hash=CTX,
                captured_at=T,
                content=content,
                path=path,
                parents=list(parents),
                payload=payload or {},
            )
        )

    def build(self, *, classification="REPRODUCED_CONTRADICTION", with_decision=True):
        self.add("ctx", N.RUN_CONTEXT, N.TRUSTED, b"ctx")
        self.add("patch", N.PATCH, N.UNTRUSTED, b"diff", ["ctx"])
        self.add("claim:a", N.NORMALIZED_CLAIM, N.UNTRUSTED, b"claim a", ["ctx"])
        self.add("oracle:o", N.TRUSTED_ORACLE, N.TRUSTED, b"oracle", ["ctx"])
        execs = []
        for side in ("base", "head"):
            for i in range(3):
                nid = f"exec:{side}-{i}"
                self.add(
                    nid, N.EXECUTION, N.UNTRUSTED, f"{side}{i}".encode(), ["claim:a", "oracle:o"]
                )
                execs.append(nid)
        self.add(
            "repro:a",
            N.REPRODUCTION,
            N.TRUSTED,
            b"repro a",
            ["claim:a", "ctx", "oracle:o", *execs],
            {"classification": classification, "witness_key": "w1"},
        )
        self.add("disp:a", N.DISPOSITION, N.TRUSTED, b"disp a", ["claim:a", "repro:a"])
        if with_decision:
            self.add("decision", N.DECISION, N.TRUSTED, b"REJECT", ["ctx", "patch", "disp:a"])
        return self


def sealed(builder: Builder) -> dict:
    return builder.g.seal(T)


def test_valid_graph_verifies_with_content_and_is_structure_only_without():
    b = Builder().build()
    doc = sealed(b)
    full = G.verify_graph_v2(doc, b.store.resolver)
    assert full.status == G.VERIFIED and full.findings == []
    structural = G.verify_graph_v2(doc)
    assert structural.status == G.STRUCTURE_ONLY
    assert structural.findings == [] and len(structural.unresolved) == len(doc["nodes"])


def test_sealed_graph_is_immutable_and_schema_valid():
    b = Builder().build()
    doc = sealed(b)
    assert doc["schema"] == "cp-evidence-dag-2"
    with pytest.raises(G.GraphSealed):
        b.add("late", N.PATCH, N.UNTRUSTED, b"x", ["ctx"])
    assert b.g.seal("2026-10-27T00:00:00Z") is doc  # idempotent; first seal stands


def test_parents_must_exist_at_add_time_and_context_must_match():
    b = Builder()
    b.add("ctx", N.RUN_CONTEXT, N.TRUSTED, b"ctx")
    with pytest.raises(ValueError):
        b.add("x", N.PATCH, N.UNTRUSTED, b"x", ["ghost"])
    other = N.make_node(
        "y",
        type=N.PATCH,
        trust=N.UNTRUSTED,
        context_hash="sha256:" + "2" * 64,
        captured_at=T,
        content=b"y",
        path="v2/y",
        parents=["ctx"],
    )
    with pytest.raises(ValueError):
        b.g.add(other)
    with pytest.raises(ValueError):
        b.add("ctx", N.RUN_CONTEXT, N.TRUSTED, b"ctx")  # duplicate


def test_missing_parent_is_caught():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    for n in doc["nodes"]:
        if n["node_id"] == "disp:a":
            n["parents"] = ["claim:a", "ghost"]
    r = G.verify_graph_v2(doc, b.store.resolver)
    assert r.status == G.INVALID
    assert any(f.startswith("MISSING_PARENT") for f in r.findings)
    assert any(f.startswith("MALFORMED_NODE") or f == "RUN_ROOT_MISMATCH" for f in r.findings)


def _reseal(doc: dict) -> dict:
    """Recompute every node hash and the run root like a capable attacker."""
    doc = copy.deepcopy(doc)
    g = G.EvidenceGraphV2(doc["run_id"], doc["context_hash"])
    rebuilt = []
    for nid in G.topological_order(doc):
        n = next(x for x in doc["nodes"] if x["node_id"] == nid)
        node = N.make_node(
            n["node_id"],
            type=n["type"],
            trust=n["trust"],
            context_hash=n["context_hash"],
            captured_at=n["captured_at"],
            content_sha256=n["content_sha256"],
            size=n["size"],
            path=n["path"],
            parents=n["parents"],
            payload=n["payload"],
        )
        g.add(node)
        rebuilt.append(node.record())
    doc["nodes"] = rebuilt
    doc["run_root_digest"] = g.run_root_digest()
    return doc


def test_cycle_is_caught_even_when_resealed():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    for n in doc["nodes"]:
        if n["node_id"] == "ctx":
            n["parents"] = ["decision"]
    # cannot be resealed through the graph builder (parents must exist first), so
    # patch the node hashes manually and check the verifier still catches it
    from counterproof.evidence.hashing import hash_json

    for n in doc["nodes"]:
        view = {k: v for k, v in n.items() if k != "node_hash"}
        n["node_hash"] = hash_json(view)
    r = G.verify_graph_v2(doc, b.store.resolver)
    assert r.status == G.INVALID
    assert "CYCLE_DETECTED" in r.findings


def test_mutated_node_without_reseal_is_caught_by_node_hash_and_root():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    for n in doc["nodes"]:
        if n["node_id"] == "repro:a":
            n["payload"]["classification"] = "NO_CONTRADICTION"
    r = G.verify_graph_v2(doc, b.store.resolver)
    assert r.status == G.INVALID
    assert any(f.startswith("MALFORMED_NODE: repro:a") for f in r.findings)


def test_resealed_content_tamper_is_caught_by_content_resolution():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    for n in doc["nodes"]:
        if n["node_id"] == "repro:a":
            n["content_sha256"] = hash_bytes(b"forged repro")
            n["size"] = len(b"forged repro")
    forged = _reseal(doc)
    # structure is now self-consistent...
    assert G.verify_graph_v2(forged).status == G.STRUCTURE_ONLY
    # ...but the real bytes do not match the forged digest
    r = G.verify_graph_v2(forged, b.store.resolver)
    assert r.status == G.INVALID
    assert "CONTENT_DIGEST_MISMATCH: repro:a" in r.findings


def test_invalid_hash_format_is_caught():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    doc["nodes"][0]["content_sha256"] = "deadbeef"
    r = G.verify_graph_v2(doc, b.store.resolver)
    assert r.status == G.INVALID
    assert any(f.startswith("MALFORMED_NODE") for f in r.findings)
    doc2 = copy.deepcopy(sealed(b))
    doc2["run_root_digest"] = "sha256:" + "0" * 64
    r2 = G.verify_graph_v2(doc2, b.store.resolver)
    assert "RUN_ROOT_MISMATCH" in r2.findings


def test_orphan_evidence_is_caught():
    b = Builder().build(with_decision=False)
    b.add("claim:b", N.NORMALIZED_CLAIM, N.UNTRUSTED, b"claim b", ["ctx"])
    b.add("disp:b", N.DISPOSITION, N.TRUSTED, b"disp b", ["claim:b"])
    # the decision omits candidate b's disposition entirely
    b.add("decision", N.DECISION, N.TRUSTED, b"MERGE", ["ctx", "patch", "disp:a"])
    r = G.verify_graph_v2(sealed(b), b.store.resolver)
    assert r.status == G.INVALID
    assert "ORPHAN_EVIDENCE: disp:b" in r.findings
    assert "DECISION_MISSING_PARENT: disp:b (DISPOSITION)" in r.findings


def test_missing_or_duplicate_disposition_is_caught():
    b = Builder().build(with_decision=False)
    b.add("claim:c", N.NORMALIZED_CLAIM, N.UNTRUSTED, b"claim c", ["ctx"])  # no disposition
    b.add("disp:a2", N.DISPOSITION, N.TRUSTED, b"disp a again", ["claim:a"])
    b.add("decision", N.DECISION, N.TRUSTED, b"HOLD", ["ctx", "patch", "disp:a", "disp:a2"])
    r = G.verify_graph_v2(sealed(b), b.store.resolver)
    assert "MISSING_DISPOSITION: claim:c" in r.findings
    assert any(f.startswith("DUPLICATE_DISPOSITION: claim:a") for f in r.findings)


def test_conflicting_evidence_is_caught():
    b = Builder().build(with_decision=False)
    execs = [f"exec:{s}-{i}" for s in ("base", "head") for i in range(3)]
    b.add(
        "repro:a2",
        N.REPRODUCTION,
        N.TRUSTED,
        b"repro a again",
        ["claim:a", "ctx", "oracle:o", *execs],
        {"classification": "NO_CONTRADICTION", "witness_key": "w1"},
    )
    b.add("decision", N.DECISION, N.TRUSTED, b"HOLD", ["ctx", "patch", "disp:a", "repro:a2"])
    r = G.verify_graph_v2(sealed(b), b.store.resolver)
    assert r.status == G.INVALID
    assert any(f.startswith("CONFLICTING_EVIDENCE") for f in r.findings)


def test_required_parent_edges_and_execution_completeness_are_enforced():
    b = Builder()
    b.add("ctx", N.RUN_CONTEXT, N.TRUSTED, b"ctx")
    b.add("claim:a", N.NORMALIZED_CLAIM, N.UNTRUSTED, b"c", ["ctx"])
    b.add("oracle:o", N.TRUSTED_ORACLE, N.TRUSTED, b"o", ["ctx"])
    b.add("exec:base-0", N.EXECUTION, N.UNTRUSTED, b"e", ["claim:a", "oracle:o"])
    b.add(
        "repro:a", N.REPRODUCTION, N.TRUSTED, b"r", ["claim:a", "exec:base-0"]
    )  # no ctx/oracle, 1 exec
    b.add("disp:a", N.DISPOSITION, N.TRUSTED, b"d", ["claim:a"])
    b.add("decision", N.DECISION, N.TRUSTED, b"x", ["ctx", "disp:a", "repro:a"])
    r = G.verify_graph_v2(sealed(b), b.store.resolver)
    assert r.status == G.INVALID
    assert any(f.startswith("REQUIRED_PARENT_MISSING: repro:a") for f in r.findings)
    assert any(
        f.startswith("REPRODUCTION_EXECUTIONS_INCOMPLETE: repro:a has 1") for f in r.findings
    )


def test_trust_class_is_enforced():
    b = Builder()
    b.add("ctx", N.RUN_CONTEXT, N.TRUSTED, b"ctx")
    b.add(
        "claim:a", N.NORMALIZED_CLAIM, N.TRUSTED, b"c", ["ctx"]
    )  # provider content marked trusted
    b.add("disp:a", N.DISPOSITION, N.TRUSTED, b"d", ["claim:a"])
    b.add("decision", N.DECISION, N.UNTRUSTED, b"x", ["ctx", "disp:a"])
    r = G.verify_graph_v2(sealed(b), b.store.resolver)
    assert "TRUST_CLASS_INVALID: claim:a is TRUSTED, must be UNTRUSTED" in r.findings
    assert "TRUST_CLASS_INVALID: decision is UNTRUSTED, must be TRUSTED" in r.findings


def test_traversal_is_deterministic_and_parents_first():
    b = Builder().build()
    doc = sealed(b)
    order = G.topological_order(doc)
    pos = {nid: i for i, nid in enumerate(order)}
    for n in doc["nodes"]:
        for p in n["parents"]:
            assert pos[p] < pos[n["node_id"]]
    shuffled = copy.deepcopy(doc)
    shuffled["nodes"].reverse()
    assert G.topological_order(shuffled) == order
    assert G.verify_graph_v2(shuffled, b.store.resolver).status == G.VERIFIED


def test_unknown_schema_fails_closed():
    b = Builder().build()
    doc = copy.deepcopy(sealed(b))
    doc["schema"] = "cp-evidence-dag-1"
    r = G.verify_graph_v2(doc, b.store.resolver)
    assert r.status == G.INVALID and r.findings[0].startswith("GRAPH_SCHEMA_INVALID")


def test_artifact_store_is_write_once():
    from counterproof.evidence.store import ArtifactConflict

    s = ArtifactStore()
    assert s.put("a/b.json", b"x") == hash_bytes(b"x")
    assert s.put("a/b.json", b"x") == hash_bytes(b"x")  # identical rewrite is a no-op
    with pytest.raises(ArtifactConflict):
        s.put("a/b.json", b"y")
    with pytest.raises(N.NodeError):
        s.put("../escape", b"z")
    assert s.resolver({"path": "a/b.json"}) == b"x"
    assert s.resolver({"path": "missing"}) is None
    assert s.resolver({}) is None
