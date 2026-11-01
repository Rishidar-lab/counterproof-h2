"""Verdict engine and FIXED verdict language (spec §14, §15).

``compute_verdict`` is a PURE function of a normalized inputs dict. The run
pipeline and the offline verifier both build that dict from the same artifacts
via ``build_inputs`` and both call this function, so the verifier never has to
trust a stored verdict — it recomputes one and compares.

Priority is fixed: REJECT > HOLD > MERGE.

The verdict TEXT is also derived deterministically from the structured fields, so
hand-editing a reason or a sentence is detected. No provider/candidate text is
ever incorporated into the statement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from counterproof.evidence.hashing import hash_json
from counterproof.policy.loader import PolicyModel
from counterproof.schemas.validation import validate

MERGE = "MERGE"
HOLD = "HOLD"
REJECT = "REJECT"

BUNDLE_LOCAL_TEST = "LOCAL_TEST"

# ---------------------------------------------------------------- fixed text
_MERGE_TEXT = (
    "MERGE. This is not a statement that the patch is correct. It records only that the patch "
    "survived the checks, attempts and policy configured for this run ({summary}). No exhaustive "
    "verification was performed, and the absence of a reproduced counterexample is not evidence "
    "of the absence of defects."
)
_HOLD_TEXT = (
    "HOLD. Counterproof did not reach a merge decision ({summary}). A HOLD is not a finding that "
    "the patch is defective; it records that at least one required condition is unresolved."
)
_REJECT_TEXT = (
    "REJECT. Recorded evidence contradicts the patch: either a required deterministic check failed "
    "in a way attributable to the patch, or a blocking counterexample reproduced across base and "
    "head ({summary}). This states what was reproduced, not that the patch is the only possible cause."
)
_LOCAL_TEST_CLAUSE = (
    " BUNDLE CLASS LOCAL_TEST: no live external procurement occurred in this run. Any candidate "
    "artifacts came from clearly-marked mock fixtures (telegraph_adapter=mock) and establish nothing "
    "about external providers, paid adversarial intelligence, or x402 receipts."
)
_TEXT = {MERGE: _MERGE_TEXT, HOLD: _HOLD_TEXT, REJECT: _REJECT_TEXT}

# classifications
REPRODUCED_BLOCKING = "REPRODUCED_BLOCKING"
REPRODUCED_BEHAVIORAL = "REPRODUCED_BEHAVIORAL"
FLAKY = "FLAKY"


@dataclass(frozen=True)
class VerdictResult:
    verdict: str
    priority_reason: str
    reasons: list[dict[str, str]]
    conditions: list[str]
    statement: str


def derive_evidence_complete(n_candidates: int, n_reproductions: int) -> bool:
    """Evidence is complete iff every procured candidate produced a reproduction record.

    Defined as a pure function of countable artifacts so the run and the offline
    verifier derive it identically (the verifier never trusts a self-report).
    """
    return n_reproductions == n_candidates


def build_inputs(
    *,
    risk: dict[str, Any],
    local_checks: dict[str, Any],
    reproductions: list[dict[str, Any]],
    procurement_observed: dict[str, Any],
    policy: PolicyModel,
    evidence_complete: bool,
    telegraph_enabled: bool,
    phase: str,
) -> dict[str, Any]:
    """Normalize artifacts into the exact structure the verdict depends on.

    Deterministically ordered so ``hash_json`` of the result is stable.
    """
    checks: list[dict[str, Any]] = []
    for c in sorted(local_checks.get("checks", []), key=lambda c: str(c.get("tool"))):
        tool = str(c.get("tool"))
        cfg = policy.local_checks.get(tool)
        checks.append(
            {
                "tool": tool,
                "required": bool(c.get("required")),
                "status": str(c.get("status")),
                "on_fail": cfg.on_fail if cfg is not None else HOLD,
            }
        )

    repros = [
        {"candidate_id": str(r.get("candidate_id")), "classification": str(r.get("classification"))}
        for r in sorted(reproductions, key=lambda r: str(r.get("candidate_id")))
    ]

    proc = risk.get("procurement", {})
    return {
        "phase": phase,
        "tier": str(risk.get("tier")),
        "gate_modified": bool(risk.get("gate_modified")),
        "procurement_required": {
            "required": bool(proc.get("required")),
            "min_candidates": int(proc.get("min_candidates", 0)),
            "min_provider_diversity": int(proc.get("min_provider_diversity", 0)),
        },
        "procurement_observed": {
            "live": bool(procurement_observed.get("live", False)),
            "adapter": str(procurement_observed.get("adapter", "none")),
            "candidates": int(procurement_observed.get("candidates", 0)),
            "provider_diversity": int(procurement_observed.get("provider_diversity", 0)),
        },
        "local_checks": checks,
        "reproductions": repros,
        "evidence_complete": bool(evidence_complete),
        "telegraph_enabled": bool(telegraph_enabled),
    }


def inputs_digest(inputs: dict[str, Any]) -> str:
    return hash_json(inputs)


def compute_verdict(inputs: dict[str, Any]) -> VerdictResult:
    """Pure: normalized inputs -> verdict, structured reasons, fixed statement."""
    reject: list[dict[str, str]] = []
    hold: list[dict[str, str]] = []

    # ---- required deterministic checks
    for c in inputs["local_checks"]:
        tool, status, required, on_fail = c["tool"], c["status"], c["required"], c["on_fail"]
        if status == "FAIL":
            if required and on_fail == REJECT:
                reject.append(
                    {
                        "code": "LOCAL_CHECK_FAIL",
                        "detail": f"required check {tool} FAIL (policy on_fail=REJECT)",
                    }
                )
            else:
                hold.append(
                    {
                        "code": "LOCAL_CHECK_FAIL_HOLD",
                        "detail": f"check {tool} FAIL (policy on_fail={on_fail}, required={required})",
                    }
                )
        elif status == "FAIL_PREEXISTING":
            hold.append(
                {
                    "code": "FAIL_PREEXISTING",
                    "detail": f"check {tool} fails at base as well; needs human judgement",
                }
            )
        elif status == "ERROR" and required:
            hold.append(
                {
                    "code": "REQUIRED_CHECK_ERROR",
                    "detail": f"required check {tool} errored; infrastructure failure is not patch evidence",
                }
            )
        elif required and status == "NOT_APPLICABLE":
            # Fail closed: a *required* check that could not be applied (no suite
            # detected) must not silently satisfy the policy. Previously every
            # status other than FAIL/FAIL_PREEXISTING/ERROR passed, so a required
            # pytest on a repo whose suite was not detected produced MERGE with the
            # suite never run.
            hold.append(
                {
                    "code": "REQUIRED_CHECK_NOT_APPLICABLE",
                    "detail": f"required check {tool} could not be applied; the suite never ran",
                }
            )
        elif required and status not in (
            "PASS",
            "FAIL",
            "FAIL_PREEXISTING",
            "ERROR",
            "NOT_APPLICABLE",
        ):
            hold.append(
                {
                    "code": "REQUIRED_CHECK_UNKNOWN_STATUS",
                    "detail": f"required check {tool} reports unrecognised status {status!r}",
                }
            )

    # ---- reproduced counterexamples
    for r in inputs["reproductions"]:
        cid, cls = r["candidate_id"], r["classification"]
        if cls == REPRODUCED_BLOCKING:
            reject.append(
                {
                    "code": "REPRODUCED_BLOCKING",
                    "detail": f"candidate {cid} reproduced a blocking counterexample across base/head",
                }
            )
        elif cls == REPRODUCED_BEHAVIORAL:
            hold.append(
                {
                    "code": "REPRODUCED_BEHAVIORAL",
                    "detail": f"candidate {cid} reproduced a behavioural disagreement",
                }
            )
        elif cls == FLAKY:
            hold.append(
                {
                    "code": "FLAKY_CANDIDATE",
                    "detail": f"candidate {cid} was inconsistent/indeterminate across repeats",
                }
            )

    # ---- gate self-modification
    if inputs["gate_modified"]:
        hold.append(
            {"code": "GATE_MODIFIED", "detail": "patch modifies the gate that is judging it"}
        )

    # ---- procurement (Amendment 2: no fictional live verification)
    req = inputs["procurement_required"]
    obs = inputs["procurement_observed"]
    if req["required"]:
        if not obs["live"]:
            hold.append(
                {
                    "code": "PROCUREMENT_NOT_LIVE",
                    "detail": (
                        f"tier {inputs['tier']} requires >={req['min_candidates']} candidate(s) across "
                        f">={req['min_provider_diversity']} distinct provider label(s), but procurement was "
                        f"not live (adapter={obs['adapter']})"
                    ),
                }
            )
        else:
            # Phase 1 cannot verify a live purchase: the call-to-payment binding (U3)
            # is unresolved, so this branch fails closed rather than pretending.
            hold.append(
                {
                    "code": "PROCUREMENT_LIVE_UNSUPPORTED",
                    "detail": "live procurement verification is unsupported in this phase (U3 unresolved); failing closed",
                }
            )

    # ---- evidence completeness
    if not inputs["evidence_complete"]:
        hold.append(
            {
                "code": "EVIDENCE_INCOMPLETE",
                "detail": "the evidence bundle is incomplete or could not be fully accounted for",
            }
        )

    if inputs["telegraph_enabled"]:
        hold.append(
            {
                "code": "TELEGRAPH_ENABLED_UNSUPPORTED",
                "detail": "telegraph_enabled=true is not supported in this phase; failing closed",
            }
        )

    # ---- resolve by fixed priority
    if reject:
        verdict, reasons = REJECT, reject + hold
        priority = f"{reject[0]['code']}: {reject[0]['detail']}"
    elif hold:
        verdict, reasons = HOLD, hold
        priority = f"{hold[0]['code']}: {hold[0]['detail']}"
    else:
        verdict = MERGE
        reasons = [
            {
                "code": "ALL_CONFIGURED_CHECKS_SATISFIED",
                "detail": "no reject or hold condition was triggered",
            }
        ]
        priority = "ALL_CONFIGURED_CHECKS_SATISFIED: no reject or hold condition was triggered"

    conditions = [
        f"{r['code']}: {r['detail']}" for r in (hold if verdict != REJECT else reject + hold)
    ]
    statement = render_statement(verdict, reasons, BUNDLE_LOCAL_TEST)
    return VerdictResult(verdict, priority, reasons, conditions, statement)


def render_statement(verdict: str, reasons: list[dict[str, str]], bundle_class: str) -> str:
    """Deterministic rendering of the fixed verdict language."""
    summary = "; ".join(f"{r['code']}: {r['detail']}" for r in reasons) or "no conditions recorded"
    text = _TEXT[verdict].format(summary=summary)
    if bundle_class == BUNDLE_LOCAL_TEST:
        text += _LOCAL_TEST_CLAUSE
    return text


def verdict_artifact(
    *,
    inputs: dict[str, Any],
    result: VerdictResult,
    policy: PolicyModel,
    evidence_index_hash: str,
    phase: str,
    bundle_class: str = BUNDLE_LOCAL_TEST,
) -> dict[str, Any]:
    artifact = {
        "schema_version": "1",
        "verdict": result.verdict,
        "priority_reason": result.priority_reason,
        "reasons": result.reasons,
        "conditions": result.conditions,
        "inputs_digest": inputs_digest(inputs),
        "policy": policy.hashref(),
        "evidence_index_hash": evidence_index_hash,
        "statement": result.statement,
        "phase": phase,
        "bundle_class": bundle_class,
    }
    validate("verdict", artifact)
    return artifact


def render_verdict_md(
    manifest: dict[str, Any], risk: dict[str, Any], verdict: dict[str, Any]
) -> str:
    """VERDICT.md, generated EXCLUSIVELY from trusted structured artifacts.

    No provider or candidate text is interpolated.
    """
    lines = [
        f"# Counterproof verdict: {verdict['verdict']}",
        "",
        f"- run_id: `{manifest['run_id']}`",
        f"- repository: `{manifest['repository']}`",
        f"- base: `{manifest['base_sha']}`",
        f"- head: `{manifest['head_sha']}`",
        f"- patch_hash: `{manifest['patch_hash']}`",
        f"- risk tier: **{risk['tier']}**",
        f"- gate_modified: {str(risk['gate_modified']).lower()}",
        f"- policy: `{verdict['policy']['name']}` `{verdict['policy']['version']}` (`{verdict['policy']['hash']}`)",
        f"- phase: {verdict['phase']}",
        f"- bundle class: {verdict['bundle_class']}",
        f"- telegraph_enabled: {str(manifest['telegraph_enabled']).lower()}",
        f"- telegraph_adapter: {manifest['telegraph_adapter']}",
        "",
        "## Statement",
        "",
        verdict["statement"],
        "",
        "## Reasons",
        "",
    ]
    lines += [f"- `{r['code']}` — {r['detail']}" for r in verdict["reasons"]]
    lines += ["", "## Unresolved conditions", ""]
    lines += [f"- {c}" for c in verdict["conditions"]] or ["- none"]
    lines += [
        "",
        "## Integrity",
        "",
        f"- inputs_digest: `{verdict['inputs_digest']}`",
        f"- evidence_index_hash: `{verdict['evidence_index_hash']}`",
        "",
        "Verify independently with `counterproof verify <bundle>`; the verifier ignores the",
        "verdict recorded above and recomputes it from the indexed evidence.",
        "",
    ]
    return "\n".join(lines)
