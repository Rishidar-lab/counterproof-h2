"""Dashboard status data model (Phase 3K).

A single clean JSON object that a later UI can render. Its defining feature: it
VISIBLY SEPARATES purchased intelligence from locally verified evidence — that
separation is the product. This module only assembles already-computed pieces; it
performs no verification itself.
"""

from __future__ import annotations

from typing import Any


def build_status(
    *,
    patch: dict[str, Any],
    baseline: dict[str, Any],
    verification_need: dict[str, Any],
    procurement: dict[str, Any],
    telegraph: dict[str, Any],
    spend: dict[str, Any],
    purchased_claims: list[dict[str, Any]],
    reproduction_results: list[dict[str, Any]],
    minimized_witnesses: list[dict[str, Any]],
    derived_tests: dict[str, Any],
    evidence_root: str,
    final_decision: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema": "cp-dashboard-1",
        "boundary": "Intelligence is purchased. Truth is reproduced.",
        # --- everything below the miner is UNTRUSTED until reproduced ---
        "purchased_intelligence": {
            "telegraph": telegraph,
            "spend": spend,
            "purchased_claims": purchased_claims,
        },
        # --- everything below is established by Counterproof locally ---
        "locally_verified_evidence": {
            "patch": patch,
            "baseline": baseline,
            "reproduction_results": reproduction_results,
            "minimized_witnesses": minimized_witnesses,
            "derived_tests": derived_tests,
            "evidence_root": evidence_root,
        },
        "verification_need": verification_need,
        "procurement": procurement,
        "final_decision": final_decision,
    }
