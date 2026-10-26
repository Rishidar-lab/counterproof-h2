"""F1 Task 7 — schema-checked evidence nodes."""

from __future__ import annotations

import pytest

from counterproof.evidence import nodes as N
from counterproof.schemas.validation import SchemaValidationError, validate

CTX = "sha256:" + "c" * 64
T = "2026-10-26T00:00:00Z"


def node(**over):
    kw = dict(
        node_id="repro:abc",
        type=N.REPRODUCTION,
        trust=N.TRUSTED,
        context_hash=CTX,
        captured_at=T,
        content=b"record bytes",
        path="v2/reproductions/abc.json",
        parents=["ctx", "claim:1"],
        payload={"classification": "REPRODUCED_CONTRADICTION"},
    )
    kw.update(over)
    return N.make_node(**kw)


def test_equivalent_nodes_hash_identically_regardless_of_parent_order_or_payload_key_order():
    a = node()
    b = node(parents=["claim:1", "ctx"], payload={"classification": "REPRODUCED_CONTRADICTION"})
    assert a.node_hash == b.node_hash
    assert a.record() == b.record()
    validate("evidence-node", a.record(), version="2")


def test_payload_content_parent_and_time_mutations_change_the_hash():
    base = node().node_hash
    assert node(payload={"classification": "NO_CONTRADICTION"}).node_hash != base
    assert node(content=b"other bytes").node_hash != base
    assert node(parents=["ctx"]).node_hash != base
    assert node(parents=["ctx", "claim:1", "oracle:x"]).node_hash != base
    assert node(captured_at="2026-10-26T00:00:01Z").node_hash != base
    assert node(type=N.DERIVED_TEST, trust=N.UNTRUSTED).node_hash != base
    assert node(path="v2/reproductions/zzz.json").node_hash != base


@pytest.mark.parametrize(
    "over",
    [
        {"node_id": "Upper:Case"},
        {"node_id": ""},
        {"type": "VERDICT"},
        {"trust": "MAYBE"},
        {"context_hash": "sha256:short"},
        {"path": "/abs/path.json"},
        {"path": "../escape.json"},
        {"path": "a//b.json"},
        {"path": "a\\b.json"},
        {"path": "./x.json"},
        {"captured_at": "2026-10-26 00:00:00"},
        {"parents": ["repro:abc"]},  # self-parent
        {"parents": ["b", "a"]},  # unsorted
        {"parents": ["a", "a"]},  # duplicate
    ],
)
def test_malformed_nodes_fail_validation(over):
    with pytest.raises(N.NodeError):
        if "parents" in over:
            # bypass make_node's normalization to hit the dataclass validator directly
            N.EvidenceNodeV2(
                node_id="repro:abc",
                type=N.REPRODUCTION,
                trust=N.TRUSTED,
                context_hash=CTX,
                path="v2/x.json",
                size=1,
                content_sha256="sha256:" + "0" * 64,
                captured_at=T,
                parents=tuple(over["parents"]),
                payload={},
            )
        else:
            node(**over)


def test_content_hash_must_match_supplied_content():
    with pytest.raises(N.NodeError):
        node(content=b"x", content_sha256="sha256:" + "0" * 64)
    with pytest.raises(N.NodeError):
        N.make_node("n", type=N.PATCH, trust=N.UNTRUSTED, context_hash=CTX, captured_at=T)


def test_record_roundtrip_detects_tampering():
    rec = node().record()
    assert N.node_from_record(rec).node_hash == rec["node_hash"]
    tampered = dict(rec)
    tampered["payload"] = {"classification": "NO_CONTRADICTION"}
    with pytest.raises(N.NodeError):
        N.node_from_record(tampered)  # node_hash no longer matches
    bad = dict(rec)
    bad["extra"] = 1
    with pytest.raises(N.NodeError):
        N.node_from_record(bad)
    with pytest.raises(SchemaValidationError):
        validate("evidence-node", bad, version="2")


def test_vocabulary_matches_schema_enum():
    from counterproof.schemas.loader import load_schema

    enum = set(load_schema("evidence-node", "2")["properties"]["type"]["enum"])
    assert enum == N.NODE_TYPES_V2
    for required in (
        "RUN_CONTEXT",
        "NORMALIZED_CLAIM",
        "REPRODUCTION",
        "MINIMIZED_WITNESS",
        "DERIVED_TEST",
        "DECISION",
        "DISPOSITION",
    ):
        assert required in enum
