"""Schema-checked evidence nodes — V2 (ARCHITECTURE_SPEC §12; F1 Task 7).

Each node carries a stable identifier, a type from the frozen vocabulary, its
trust class, the run context it belongs to, a bounded relative artifact path,
the artifact's size and content hash, a UTC capture time, sorted unique parent
ids and a small canonical payload summary. ``node_hash`` is the RFC 8785 hash of
all of those fields, so an equivalent node hashes identically and any payload,
content or parent mutation changes it.

Node types: the required-edge table in spec §12 names the stage nodes
(RUN_CONTEXT, PATCH, BASELINE_RUN, PROCUREMENT_DECISION, DISCOVERY, SELECTION,
TELEGRAPH_REQUEST, X402_CHALLENGE, PAYMENT_AUTHORIZATION, PAYMENT_RECEIPT,
PURCHASED_RESPONSE, NORMALIZED_CLAIM, REPRODUCTION, MINIMIZED_WITNESS,
DERIVED_TEST, DECISION). The artifact leaves those edges reference are named
here as POLICY, REGISTRY, ENVIRONMENT, TRUSTED_ORACLE, EXECUTION,
REDUCTION_TRIAL, TRANSFORM, PROCUREMENT_SUMMARY, plus the explicit DISPOSITION
node the spec requires once per candidate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from counterproof.evidence.hashing import hash_bytes, hash_json, is_hash
from counterproof.schemas.validation import iter_errors, validate

SCHEMA_ID = "cp-evidence-node-v2"

RUN_CONTEXT = "RUN_CONTEXT"
PATCH = "PATCH"
POLICY = "POLICY"
REGISTRY = "REGISTRY"
ENVIRONMENT = "ENVIRONMENT"
BASELINE_RUN = "BASELINE_RUN"
PROCUREMENT_DECISION = "PROCUREMENT_DECISION"
DISCOVERY = "DISCOVERY"
SELECTION = "SELECTION"
TELEGRAPH_REQUEST = "TELEGRAPH_REQUEST"
X402_CHALLENGE = "X402_CHALLENGE"
PAYMENT_AUTHORIZATION = "PAYMENT_AUTHORIZATION"
PAYMENT_RECEIPT = "PAYMENT_RECEIPT"
PURCHASED_RESPONSE = "PURCHASED_RESPONSE"
NORMALIZED_CLAIM = "NORMALIZED_CLAIM"
TRUSTED_ORACLE = "TRUSTED_ORACLE"
EXECUTION = "EXECUTION"
REPRODUCTION = "REPRODUCTION"
REDUCTION_TRIAL = "REDUCTION_TRIAL"
MINIMIZED_WITNESS = "MINIMIZED_WITNESS"
TRANSFORM = "TRANSFORM"
DERIVED_TEST = "DERIVED_TEST"
EXPANSION = "EXPANSION"
DISPOSITION = "DISPOSITION"
PROCUREMENT_SUMMARY = "PROCUREMENT_SUMMARY"
DECISION = "DECISION"

NODE_TYPES_V2 = frozenset(
    {
        EXPANSION,
        RUN_CONTEXT,
        PATCH,
        POLICY,
        REGISTRY,
        ENVIRONMENT,
        BASELINE_RUN,
        PROCUREMENT_DECISION,
        DISCOVERY,
        SELECTION,
        TELEGRAPH_REQUEST,
        X402_CHALLENGE,
        PAYMENT_AUTHORIZATION,
        PAYMENT_RECEIPT,
        PURCHASED_RESPONSE,
        NORMALIZED_CLAIM,
        TRUSTED_ORACLE,
        EXECUTION,
        REPRODUCTION,
        REDUCTION_TRIAL,
        MINIMIZED_WITNESS,
        TRANSFORM,
        DERIVED_TEST,
        DISPOSITION,
        PROCUREMENT_SUMMARY,
        DECISION,
    }
)

TRUSTED = "TRUSTED"
UNTRUSTED = "UNTRUSTED"

_NODE_ID = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,159}$")
_RELPATH_CHARS = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
_RFC3339 = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class NodeError(ValueError):
    """A node is malformed and cannot enter the evidence DAG."""


def safe_relpath(path: str) -> str:
    """Validate a bounded relative artifact path (no abs, no ``..``, no ``//``, no backslash)."""
    if not isinstance(path, str) or not (1 <= len(path) <= 512):
        raise NodeError(f"artifact path must be a bounded string, got {path!r}")
    if path.startswith("/") or "\\" in path or "//" in path or not _RELPATH_CHARS.match(path):
        raise NodeError(f"unsafe artifact path {path!r}")
    if any(part in ("..", ".") for part in PurePosixPath(path).parts):
        raise NodeError(f"unsafe artifact path {path!r}")
    return path


@dataclass(frozen=True)
class EvidenceNodeV2:
    node_id: str
    type: str
    trust: str
    context_hash: str
    path: str | None
    size: int
    content_sha256: str
    captured_at: str
    parents: tuple[str, ...]
    payload: dict[str, Any]

    def __post_init__(self) -> None:
        if not _NODE_ID.match(self.node_id):
            raise NodeError(f"invalid node id {self.node_id!r}")
        if self.type not in NODE_TYPES_V2:
            raise NodeError(f"unknown node type {self.type!r}")
        if self.trust not in (TRUSTED, UNTRUSTED):
            raise NodeError(f"invalid trust class {self.trust!r}")
        if not is_hash(self.context_hash):
            raise NodeError("context_hash must be a sha256: hash")
        if not is_hash(self.content_sha256):
            raise NodeError("content_sha256 must be a sha256: hash")
        if self.path is not None:
            safe_relpath(self.path)
        if not isinstance(self.size, int) or isinstance(self.size, bool) or self.size < 0:
            raise NodeError("size must be a non-negative integer")
        if not _RFC3339.match(self.captured_at):
            raise NodeError(f"captured_at must be UTC RFC 3339 seconds, got {self.captured_at!r}")
        if list(self.parents) != sorted(set(self.parents)):
            raise NodeError("parents must be sorted and unique")
        for p in self.parents:
            if not _NODE_ID.match(p):
                raise NodeError(f"invalid parent id {p!r}")
        if self.node_id in self.parents:
            raise NodeError("a node cannot be its own parent")
        if not isinstance(self.payload, dict):
            raise NodeError("payload must be a JSON object")

    def hash_view(self) -> dict[str, Any]:
        return {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "node_id": self.node_id,
            "type": self.type,
            "trust": self.trust,
            "context_hash": self.context_hash,
            "path": self.path,
            "size": self.size,
            "content_sha256": self.content_sha256,
            "captured_at": self.captured_at,
            "parents": list(self.parents),
            "payload": self.payload,
        }

    @property
    def node_hash(self) -> str:
        return hash_json(self.hash_view())

    def record(self) -> dict[str, Any]:
        rec = self.hash_view()
        rec["node_hash"] = self.node_hash
        validate("evidence-node", rec, version="2")
        return rec


def make_node(
    node_id: str,
    *,
    type: str,
    trust: str,
    context_hash: str,
    captured_at: str,
    content: bytes | None = None,
    content_sha256: str | None = None,
    size: int | None = None,
    path: str | None = None,
    parents: list[str] | tuple[str, ...] = (),
    payload: dict[str, Any] | None = None,
) -> EvidenceNodeV2:
    """Build a node from artifact bytes (preferred) or an explicit hash+size."""
    if content is not None:
        if content_sha256 is not None and content_sha256 != hash_bytes(content):
            raise NodeError("content_sha256 does not match content")
        digest, n = hash_bytes(content), len(content)
    else:
        if content_sha256 is None or size is None:
            raise NodeError("either content or (content_sha256 and size) is required")
        digest, n = content_sha256, size
    return EvidenceNodeV2(
        node_id=node_id,
        type=type,
        trust=trust,
        context_hash=context_hash,
        path=path,
        size=n,
        content_sha256=digest,
        captured_at=captured_at,
        parents=tuple(sorted(set(parents))),
        payload=dict(payload or {}),
    )


def node_from_record(rec: dict[str, Any]) -> EvidenceNodeV2:
    """Rebuild a node from its JSON record, rejecting malformed or hash-mismatched input."""
    errors = iter_errors("evidence-node", rec, version="2")
    if errors:
        raise NodeError("malformed node: " + "; ".join(errors))
    node = EvidenceNodeV2(
        node_id=str(rec["node_id"]),
        type=str(rec["type"]),
        trust=str(rec["trust"]),
        context_hash=str(rec["context_hash"]),
        path=rec["path"],
        size=int(rec["size"]),
        content_sha256=str(rec["content_sha256"]),
        captured_at=str(rec["captured_at"]),
        parents=tuple(rec["parents"]),
        payload=dict(rec["payload"]),
    )
    if node.node_hash != rec.get("node_hash"):
        raise NodeError(f"node_hash mismatch for {node.node_id}")
    return node
