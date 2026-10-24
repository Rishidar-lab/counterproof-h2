"""EVIDENCE_INDEX construction (spec §16).

The index enumerates every evidence artifact with its path, type/schema, hash,
trust classification and provenance stage. The index itself is hashed and the
verdict references that hash, which is why VERDICT.json/VERDICT.md are
deliberately NOT indexed — indexing a document that embeds the index hash would
be circular. The verdict is secured instead by recomputation.

TRUSTED   = produced deterministically by Counterproof itself.
UNTRUSTED = externally originated bytes, or the output of executing untrusted
            code: candidate payloads, provider/fixture records, the patch under
            evaluation, and all captured stdout/stderr/reports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from counterproof.schemas.validation import validate

TRUSTED = "TRUSTED"
UNTRUSTED = "UNTRUSTED"

STAGES = ("identity", "policy", "risk", "local_check", "procurement", "reproduction", "logs")


@dataclass(frozen=True)
class IndexEntry:
    path: str
    type: str
    schema: str | None
    hash: str
    trust: str
    stage: str

    def to_json(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "type": self.type,
            "schema": self.schema,
            "hash": self.hash,
            "trust": self.trust,
            "stage": self.stage,
        }


class EvidenceIndexBuilder:
    def __init__(self) -> None:
        self._entries: list[IndexEntry] = []

    def add(
        self,
        path: str,
        *,
        type: str,
        schema: str | None,
        hash: str,
        trust: str,
        stage: str,
    ) -> None:
        if trust not in (TRUSTED, UNTRUSTED):
            raise ValueError(f"bad trust {trust!r}")
        if stage not in STAGES:
            raise ValueError(f"bad stage {stage!r}")
        self._entries.append(IndexEntry(path, type, schema, hash, trust, stage))

    def build(self, run_id: str) -> dict[str, Any]:
        entries = sorted(self._entries, key=lambda e: e.path)
        trusted = sum(1 for e in entries if e.trust == TRUSTED)
        untrusted = sum(1 for e in entries if e.trust == UNTRUSTED)
        index = {
            "schema_version": "1",
            "run_id": run_id,
            "entries": [e.to_json() for e in entries],
            "counts": {"trusted": trusted, "untrusted": untrusted, "total": len(entries)},
        }
        validate("evidence-index", index)
        return index
