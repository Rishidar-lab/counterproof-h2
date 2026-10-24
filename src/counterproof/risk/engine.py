"""Risk classification engine (spec §6): changed paths -> RiskDecision artifact."""

from __future__ import annotations

from counterproof.policy.loader import TIER_ORDER, PolicyModel
from counterproof.risk.rules import gate_hits, tier_for_path
from counterproof.schemas.validation import validate


def classify(policy: PolicyModel, changed_paths: list[str]) -> dict[str, object]:
    """Return a schema-valid risk-decision artifact for the given changed paths."""
    per_path: list[tuple[str, str, list[str]]] = []
    for path in changed_paths:
        tier, rule_ids = tier_for_path(policy, path)
        per_path.append((path, tier, rule_ids))

    if per_path:
        run_tier = max((t for _, t, _ in per_path), key=lambda t: TIER_ORDER[t])
    else:
        # No changes at all -> treat as lowest risk; verdict layer still gates.
        run_tier = "LOW"

    triggers: list[dict[str, str]] = []
    for path, tier, rule_ids in per_path:
        if tier != run_tier:
            continue
        if rule_ids:
            for rid in rule_ids:
                if _rule_tier(policy, rid) == run_tier:
                    triggers.append({"path": path, "rule_id": rid, "tier": tier})
        else:
            triggers.append({"path": path, "rule_id": "<default>", "tier": tier})

    gate_paths_hit = gate_hits(policy, changed_paths)
    gate_modified = bool(gate_paths_hit)

    proc = policy.procurement_for(run_tier)
    reasons = _reasons(run_tier, triggers, gate_modified, gate_paths_hit, proc.required)

    decision: dict[str, object] = {
        "schema_version": "1",
        "tier": run_tier,
        "reasons": reasons,
        "triggers": triggers,
        "gate_modified": gate_modified,
        "gate_trigger_paths": gate_paths_hit,
        "procurement": {
            "required": proc.required,
            "reason": (
                f"tier {run_tier} requires >= {proc.min_candidates} candidate(s) "
                f"across >= {proc.min_provider_diversity} distinct provider label(s)"
                if proc.required
                else f"tier {run_tier} does not require procurement"
            ),
            "min_candidates": proc.min_candidates,
            "min_provider_diversity": proc.min_provider_diversity,
        },
        "policy": policy.hashref(),
    }
    validate("risk-decision", decision)
    return decision


def _rule_tier(policy: PolicyModel, rule_id: str) -> str:
    for r in policy.rules:
        if r.rule_id == rule_id:
            return r.tier
    return policy.default_tier


def _reasons(
    run_tier: str,
    triggers: list[dict[str, str]],
    gate_modified: bool,
    gate_paths_hit: list[str],
    procurement_required: bool,
) -> list[str]:
    reasons: list[str] = [f"risk tier = {run_tier}"]
    drivers = sorted({t["rule_id"] for t in triggers})
    if drivers:
        reasons.append("tier driven by rule(s): " + ", ".join(drivers))
    if gate_modified:
        reasons.append("gate-modifying paths changed: " + ", ".join(gate_paths_hit))
    if procurement_required:
        reasons.append("procurement required at this tier")
    return reasons
