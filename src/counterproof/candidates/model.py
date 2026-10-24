"""Candidate model (spec §8).

A Candidate is Counterproof's normalized record of what a (mock, in Phase 1)
provider returned. The ``source`` block records observable PROVIDER DIVERSITY
(a distinct provider label) and carries no independence claim. The raw payload
bytes are kept separately and hashed exactly as received.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    adapter: str
    source: dict[str, Any]
    extraction: dict[str, Any]
    claimed_property: dict[str, str]
    artifact_type: str
    payload_meta: dict[str, Any]
    expected_behavior: dict[str, str]
    target_scope: dict[str, Any]
    payload_bytes: bytes

    def to_artifact(self) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "candidate_id": self.candidate_id,
            "adapter": self.adapter,
            "source": self.source,
            "extraction": self.extraction,
            "claimed_property": self.claimed_property,
            "artifact_type": self.artifact_type,
            "payload": self.payload_meta,
            "expected_behavior": self.expected_behavior,
            "target_scope": self.target_scope,
        }

    @property
    def provider_label(self) -> str:
        return str(self.source.get("provider_label", ""))
