"""Phase 3I — evidence DAG + verify_graph tamper detection (pure)."""

from __future__ import annotations

import copy

from counterproof.evidence.dag import (
    DECISION,
    PATCH,
    REPRODUCTION,
    EvidenceGraph,
    verify_graph,
)


def build_graph() -> dict:
    g = EvidenceGraph("run-xyz")
    g.add("patch", type=PATCH, content=b"diff bytes", timestamp="2026-10-25T00:00:00Z")
    g.add(
        "repro",
        type=REPRODUCTION,
        content=b"repro record",
        timestamp="2026-10-25T00:00:01Z",
        parents=["patch"],
        safe_metadata={"admissible_contradiction": True},
    )
    g.add(
        "decision",
        type=DECISION,
        content=b"REJECT",
        timestamp="2026-10-25T00:00:02Z",
        parents=["repro"],
        safe_metadata={"claims_contradiction": True, "verdict": "REJECT"},
    )
    return g.to_json()


def test_intact_graph_verifies():
    assert verify_graph(build_graph()) == []


def test_altered_node_content_digest_without_reseal_is_caught():
    g = build_graph()
    g["nodes"][0]["content_sha256"] = "sha256:" + "0" * 64  # tamper, no root re-seal
    assert "RUN_ROOT_MISMATCH" in verify_graph(g)


def test_resealed_content_tamper_caught_by_resolver():
    g = build_graph()
    # attacker edits the patch node's bound digest AND re-seals the run root
    for n in g["nodes"]:
        if n["node_id"] == "patch":
            n["content_sha256"] = "sha256:" + "0" * 64
    g["run_root_digest"] = _reseal(g)  # fully re-sealed; structure now self-consistent
    assert "RUN_ROOT_MISMATCH" not in verify_graph(g)  # the reseal defeats the root check
    # ...but the resolver returns the TRUE bytes -> content digest mismatch is caught
    findings = verify_graph(g, resolver=lambda nid: b"diff bytes" if nid == "patch" else None)
    assert any(f.startswith("CONTENT_DIGEST_MISMATCH") for f in findings)


def test_missing_parent_is_caught():
    g = build_graph()
    g["nodes"][1]["parents"] = ["ghost"]
    assert any(f.startswith("MISSING_PARENT") for f in verify_graph(g))


def test_changed_decision_without_admissible_contradiction_is_caught():
    g = build_graph()
    # flip the reproduction to non-admissible but keep the decision claiming a contradiction
    for n in g["nodes"]:
        if n["node_id"] == "repro":
            n["safe_metadata"]["admissible_contradiction"] = False
    g["run_root_digest"] = _reseal(g)
    findings = verify_graph(g)
    assert any(f.startswith("DECISION_WITHOUT_ADMISSIBLE_CONTRADICTION") for f in findings)


def test_cycle_is_caught():
    g = build_graph()
    for n in g["nodes"]:
        if n["node_id"] == "patch":
            n["parents"] = ["decision"]  # patch <- decision <- repro <- patch
    g["run_root_digest"] = _reseal(g)
    assert "CYCLE_DETECTED" in verify_graph(g)


def test_unknown_type_and_bad_digest_are_caught():
    g = build_graph()
    g["nodes"][0]["type"] = "NOT_A_TYPE"
    g["nodes"][1]["content_sha256"] = "deadbeef"
    findings = verify_graph(g)
    assert any(f.startswith("UNKNOWN_TYPE") for f in findings)
    assert any(f.startswith("BAD_DIGEST_FORMAT") for f in findings)


def test_run_root_is_deterministic_and_order_independent():
    g1 = build_graph()
    g2 = copy.deepcopy(g1)
    g2["nodes"].reverse()  # reordering must not change the canonical root
    # recompute both roots via verify (no mismatch finding on reorder)
    assert "RUN_ROOT_MISMATCH" not in verify_graph(g2)


def _reseal(graph: dict) -> str:
    g = EvidenceGraph(graph["run_id"])
    for n in graph["nodes"]:
        g.add(
            n["node_id"],
            type=n["type"],
            content_sha256=n["content_sha256"],
            timestamp=n["timestamp"],
            parents=n["parents"],
            safe_metadata=n["safe_metadata"],
        )
    return g.run_root_digest()
