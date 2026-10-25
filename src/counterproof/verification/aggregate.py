"""Multi-claim evidence aggregation (Phase 3G) — reproduced facts, not votes.

N independent falsification claims are purchased; EACH is reproduced locally and
independently; only locally-established facts are aggregated. There is no "model
voting". The final decision engine consumes reproduced differentials.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from counterproof.verification.differential import (
    REPRODUCED_CONTRADICTION,
    REPRODUCTION_ERROR,
    SUPPORTIVE_PATCH_EVIDENCE,
)


@dataclass(frozen=True)
class ClaimResult:
    claim_id: str
    provider_label: str
    outcome: str  # a differential outcome class
    admissible: bool  # stable admissible contradiction?
    cost_base_units: int = 0
    witness_sha256: str | None = None  # for de-duplicating identical contradictions


@dataclass(frozen=True)
class AggregateResult:
    claims_purchased: int
    claims_reproduced: int  # executed to a decisive differential (not an error)
    claims_discarded: int  # reproduction error / inadmissible non-evidence
    unique_contradictions: int  # distinct admissible REPRODUCED_CONTRADICTION
    supportive_reproductions: int
    total_cost_base_units: int
    counterexample_yield: float | None
    cost_per_verified_contradiction_base_units: float | None
    admissible_claim_ids: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, object]:
        return {
            "claims_purchased": self.claims_purchased,
            "claims_reproduced": self.claims_reproduced,
            "claims_discarded": self.claims_discarded,
            "unique_contradictions": self.unique_contradictions,
            "supportive_reproductions": self.supportive_reproductions,
            "total_cost_base_units": self.total_cost_base_units,
            "counterexample_yield": self.counterexample_yield,
            "cost_per_verified_contradiction_base_units": self.cost_per_verified_contradiction_base_units,
            "admissible_claim_ids": list(self.admissible_claim_ids),
        }


def aggregate_claims(claims: list[ClaimResult]) -> AggregateResult:
    purchased = len(claims)
    reproduced = sum(1 for c in claims if c.outcome != REPRODUCTION_ERROR)
    supportive = sum(1 for c in claims if c.outcome == SUPPORTIVE_PATCH_EVIDENCE)

    admissible = [c for c in claims if c.admissible and c.outcome == REPRODUCED_CONTRADICTION]
    # de-duplicate identical contradictions by witness digest where available
    seen: set[str] = set()
    unique_ids: list[str] = []
    for c in admissible:
        key = c.witness_sha256 or f"claim:{c.claim_id}"
        if key not in seen:
            seen.add(key)
            unique_ids.append(c.claim_id)
    unique = len(unique_ids)

    # A claim yields usable evidence iff it is an admissible contradiction or a
    # supportive reproduction; everything else (no-contradiction, non-specific
    # failure, flaky, malformed, reproduction error) is discarded.
    admissible_claims = sum(
        1 for c in claims if c.admissible and c.outcome == REPRODUCED_CONTRADICTION
    )
    discarded = purchased - admissible_claims - supportive
    total_cost = sum(c.cost_base_units for c in claims)

    ce_yield = (unique / purchased) if purchased else None
    cost_per = (total_cost / unique) if unique else None  # None == undefined, reported honestly

    return AggregateResult(
        claims_purchased=purchased,
        claims_reproduced=reproduced,
        claims_discarded=discarded,
        unique_contradictions=unique,
        supportive_reproductions=supportive,
        total_cost_base_units=total_cost,
        counterexample_yield=(round(ce_yield, 4) if ce_yield is not None else None),
        cost_per_verified_contradiction_base_units=(
            round(cost_per, 2) if cost_per is not None else None
        ),
        admissible_claim_ids=unique_ids,
    )
