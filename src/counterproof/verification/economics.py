"""Provider economics (Phase 3J) — EMPIRICAL YIELD with sample counts, never a
one-observation "trust score".

Per provider / routing path we track raw counters and derive rates, but every
rate is reported beside its sample count, and any ranking over statistically
meaningless samples is explicitly flagged ``low_sample``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MIN_MEANINGFUL_SAMPLE = 20  # below this, a rate is marked low_sample; never silently ranked


@dataclass
class ProviderStats:
    provider: str  # provider label or routing path (e.g. "DIRECT:901", "ENGINE")
    calls: int = 0
    usdc_base_units_spent: int = 0
    claims_returned: int = 0
    usable_claims: int = 0  # well-formed, in-scope
    reproducible_claims: int = 0  # executed to a decisive differential
    unique_reproduced_contradictions: int = 0
    malformed_responses: int = 0
    irrelevant_responses: int = 0
    latencies_ms: list[float] = field(default_factory=list)

    def _rate(self, num: int, den: int) -> float | None:
        return round(num / den, 4) if den else None

    def empirical_yield(self) -> float | None:
        """reproduced-useful claims / paid claims (None if no paid claims)."""
        return self._rate(self.unique_reproduced_contradictions, self.claims_returned)

    def to_json(self) -> dict[str, object]:
        median_ms = None
        if self.latencies_ms:
            s = sorted(self.latencies_ms)
            median_ms = round(s[len(s) // 2], 1)
        return {
            "provider": self.provider,
            "calls": self.calls,
            "usdc_base_units_spent": self.usdc_base_units_spent,
            "claims_returned": self.claims_returned,
            "usable_claims": self.usable_claims,
            "reproducible_claims": self.reproducible_claims,
            "unique_reproduced_contradictions": self.unique_reproduced_contradictions,
            "malformed_responses": self.malformed_responses,
            "irrelevant_responses": self.irrelevant_responses,
            "median_latency_ms": median_ms,
            "empirical_yield": self.empirical_yield(),
            "sample_count": self.claims_returned,
            "low_sample": self.claims_returned < MIN_MEANINGFUL_SAMPLE,
        }


class EconomicsLedger:
    def __init__(self) -> None:
        self._by_provider: dict[str, ProviderStats] = {}

    def stats(self, provider: str) -> ProviderStats:
        return self._by_provider.setdefault(provider, ProviderStats(provider=provider))

    def report(self) -> dict[str, object]:
        providers = [self._by_provider[p].to_json() for p in sorted(self._by_provider)]
        # ranking is offered ONLY over providers with a meaningful sample
        rankable = [
            p for p in providers if not p["low_sample"] and p["empirical_yield"] is not None
        ]
        ranking = sorted(rankable, key=lambda p: float(p["empirical_yield"]), reverse=True)  # type: ignore[arg-type]
        return {
            "providers": providers,
            "ranking_note": (
                "ranking omitted: no provider has a statistically meaningful sample "
                f"(>= {MIN_MEANINGFUL_SAMPLE})"
                if not ranking
                else f"ranked over {len(ranking)} provider(s) with sample >= {MIN_MEANINGFUL_SAMPLE}"
            ),
            "ranking": [p["provider"] for p in ranking],
            "min_meaningful_sample": MIN_MEANINGFUL_SAMPLE,
        }
