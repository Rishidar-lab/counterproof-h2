"""Procurement interface (spec §8).

Phase 1 ships NO live procurement module. The only adapter is the mock fixture
adapter. ``ProcurementOutcome.live`` is the single authority on whether a real
purchase happened, and in this phase it is always False — which the verdict
engine turns into HOLD for any tier that requires procurement.

``provider_diversity`` counts DISTINCT PROVIDER LABELS. That is observable
diversity only. It is NOT a claim of organizational, model, training-data, or
failure independence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from counterproof.candidates.model import Candidate


@dataclass
class ProcurementOutcome:
    live: bool
    adapter: str  # "none" | "mock"
    candidates: list[Candidate] = field(default_factory=list)
    provenance: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    @property
    def provider_diversity(self) -> int:
        """Number of distinct provider labels observed (diversity, not independence)."""
        return len({c.provider_label for c in self.candidates if c.provider_label})

    def observed(self) -> dict[str, Any]:
        """The normalized block the verdict engine consumes."""
        return {
            "live": self.live,
            "adapter": self.adapter,
            "candidates": len(self.candidates),
            "provider_diversity": self.provider_diversity,
        }


class ProcurementAdapter(Protocol):
    name: str

    def procure(self) -> ProcurementOutcome: ...


class NoProcurement:
    """Used when no candidates are supplied at all."""

    name = "none"

    def procure(self) -> ProcurementOutcome:
        return ProcurementOutcome(live=False, adapter="none")
