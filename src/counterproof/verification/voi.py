"""Value-of-information / verification-need scoring (Phase 3E).

Counterproof must NOT buy intelligence for every patch. This produces a
transparent, fully-explainable ``verification_need_score`` in [0,1] from explicit
measurable signals, plus a procurement decision. There is NO hidden LLM scoring:
every factor and its weight is emitted in JSON, and the score is their clamped
weighted sum. It is explicitly not claimed to be mathematically optimal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.risk.rules import matches_any

NO_PURCHASE_NEEDED = "NO_PURCHASE_NEEDED"
PURCHASE_COUNTEREVIDENCE = "PURCHASE_COUNTEREVIDENCE"

# Explicit, inspectable weights. Each factor contributes at most its weight.
WEIGHTS: dict[str, float] = {
    "high_risk_tier": 0.30,  # risk engine already flagged HIGH
    "security_sensitive": 0.20,  # auth/crypto/payment/secrets paths touched
    "parser_or_serializer": 0.12,
    "retry_or_timeout": 0.10,
    "change_size": 0.10,  # scaled by magnitude
    "baseline_failure": 0.10,  # the repo's own suite failed/ambiguous at head
    "coverage_gap": 0.05,  # changed runtime files without a corresponding test change
    "dependency_or_migration": 0.03,
}

# Path globs for the categorical signals (reuse the glob matcher).
_SECURITY = (
    "**/auth/**",
    "**/*auth*.py",
    "**/crypto/**",
    "**/*secret*.py",
    "**/payment*/**",
    "**/*payment*.py",
    "**/wallet*/**",
    "**/keys/**",
)
_PARSER = (
    "**/*parse*.py",
    "**/*serializ*.py",
    "**/*deserializ*.py",
    "**/*schema*.py",
    "**/*json*.py",
    "**/*xml*.py",
    "**/*proto*.py",
)
_RETRY = ("**/*retry*.py", "**/*timeout*.py", "**/*backoff*.py", "**/*idempoten*.py")
_DEPS = (
    "**/requirements*.txt",
    "**/pyproject.toml",
    "**/package*.json",
    "**/Cargo.*",
    "**/go.mod",
    "**/migrations/**",
    "**/alembic/**",
)


@dataclass(frozen=True)
class VerificationNeed:
    score: float
    decision: str
    factors: list[dict[str, Any]] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "verification_need_score": round(self.score, 4),
            "procurement_decision": self.decision,
            "factors": self.factors,
            "note": "transparent weighted sum of explicit signals; not claimed optimal; no LLM scoring",
        }


def _any_path(paths: list[str], globs: tuple[str, ...]) -> list[str]:
    return [p for p in paths if matches_any(globs, p)]


def assess(
    *,
    tier: str,
    changed_paths: list[str],
    insertions: int,
    deletions: int,
    baseline_failed: bool,
    threshold: float = 0.25,
) -> VerificationNeed:
    factors: list[dict[str, Any]] = []
    score = 0.0

    def add(name: str, active: bool, *, value: float | None = None, detail: str = "") -> None:
        nonlocal score
        w = WEIGHTS[name]
        contribution = value if value is not None else (w if active else 0.0)
        contribution = max(0.0, min(w, contribution))
        score += contribution
        factors.append(
            {
                "factor": name,
                "weight": w,
                "active": active,
                "contribution": round(contribution, 4),
                "detail": detail,
            }
        )

    add("high_risk_tier", tier == "HIGH", detail=f"risk tier={tier}")
    sec = _any_path(changed_paths, _SECURITY)
    add("security_sensitive", bool(sec), detail=f"security paths: {sec[:5]}")
    par = _any_path(changed_paths, _PARSER)
    add("parser_or_serializer", bool(par), detail=f"parser/serializer paths: {par[:5]}")
    ret = _any_path(changed_paths, _RETRY)
    add("retry_or_timeout", bool(ret), detail=f"retry/timeout paths: {ret[:5]}")

    churn = insertions + deletions
    size_contrib = WEIGHTS["change_size"] * min(1.0, churn / 400.0)
    add("change_size", churn > 0, value=size_contrib, detail=f"churn={churn} lines")

    add(
        "baseline_failure",
        baseline_failed,
        detail="repo suite failed/ambiguous at head" if baseline_failed else "",
    )

    runtime = [p for p in changed_paths if p.endswith(".py") and "test" not in p.rsplit("/", 1)[-1]]
    test_changed = any("test" in p.rsplit("/", 1)[-1] for p in changed_paths)
    add(
        "coverage_gap",
        bool(runtime) and not test_changed,
        detail=f"{len(runtime)} runtime file(s) changed, tests changed={test_changed}",
    )

    dep = _any_path(changed_paths, _DEPS)
    add("dependency_or_migration", bool(dep), detail=f"dependency/migration paths: {dep[:5]}")

    score = round(min(1.0, score), 4)
    decision = PURCHASE_COUNTEREVIDENCE if score >= threshold else NO_PURCHASE_NEEDED
    return VerificationNeed(score=score, decision=decision, factors=factors)
