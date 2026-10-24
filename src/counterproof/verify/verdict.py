"""Independent verdict recomputation (spec §18).

The verifier IGNORES the bundle's claimed verdict. It rebuilds the normalized
verdict inputs from the bundle's own artifacts, recomputes the verdict with the
same pure function the run used, and compares every derived field. Any
divergence — including a hand-edited reason string or statement — is a failure.
"""

from __future__ import annotations

from typing import Any

from counterproof.policy.loader import PolicyModel
from counterproof.policy.verdict import (
    VerdictResult,
    build_inputs,
    compute_verdict,
    derive_evidence_complete,
    inputs_digest,
)


def derive_procurement_observed(
    manifest: dict[str, Any],
    candidates: list[dict[str, Any]],
    purchase_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Derive the observed-procurement block from bundle artifacts alone."""
    live = any(bool(r.get("live")) for r in purchase_records)
    labels = {
        str(c.get("source", {}).get("provider_label"))
        for c in candidates
        if c.get("source", {}).get("provider_label")
    }
    return {
        "live": live,
        "adapter": str(manifest.get("telegraph_adapter", "none")),
        "candidates": len(candidates),
        "provider_diversity": len(labels),
    }


def recompute(
    *,
    manifest: dict[str, Any],
    risk: dict[str, Any],
    local_checks: dict[str, Any],
    reproductions: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    purchase_records: list[dict[str, Any]],
    policy: PolicyModel,
) -> tuple[dict[str, Any], VerdictResult]:
    observed = derive_procurement_observed(manifest, candidates, purchase_records)
    inputs = build_inputs(
        risk=risk,
        local_checks=local_checks,
        reproductions=reproductions,
        procurement_observed=observed,
        policy=policy,
        evidence_complete=derive_evidence_complete(len(candidates), len(reproductions)),
        telegraph_enabled=bool(manifest.get("telegraph_enabled")),
        phase=str(manifest.get("phase")),
    )
    return inputs, compute_verdict(inputs)


def compare_verdict(
    stored: dict[str, Any],
    inputs: dict[str, Any],
    result: VerdictResult,
) -> list[tuple[str, str]]:
    """Field-by-field comparison. Returns (code, detail) for each divergence."""
    errors: list[tuple[str, str]] = []

    expected_digest = inputs_digest(inputs)
    if stored.get("inputs_digest") != expected_digest:
        errors.append(
            (
                "INPUTS_DIGEST_MISMATCH",
                f"verdict claims inputs_digest={stored.get('inputs_digest')} but the bundle's "
                f"artifacts hash to {expected_digest}",
            )
        )
    if stored.get("verdict") != result.verdict:
        errors.append(
            (
                "VERDICT_MISMATCH",
                f"bundle claims {stored.get('verdict')!r}; recomputation from evidence yields {result.verdict!r}",
            )
        )
    if stored.get("priority_reason") != result.priority_reason:
        errors.append(("PRIORITY_REASON_MISMATCH", "priority_reason does not match recomputation"))
    if stored.get("reasons") != result.reasons:
        errors.append(("REASONS_MISMATCH", "reasons do not match recomputation (edited or stale)"))
    if stored.get("conditions") != result.conditions:
        errors.append(
            (
                "CONDITIONS_MISMATCH",
                "conditions do not match recomputation (a HOLD condition may have been omitted)",
            )
        )
    if stored.get("statement") != result.statement:
        errors.append(
            (
                "STATEMENT_MISMATCH",
                "verdict statement is not the deterministic rendering of its fields",
            )
        )
    return errors
