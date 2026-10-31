"""Coordination evidence layout + chronological report.

Uses the repository's existing :class:`JobBundleWriter`, so a coordination bundle
is sealed and re-verified by exactly the same code path as a job bundle
(``counterproof verify-job <dir>``): manifest, per-artifact SHA-256, and a verdict
that must *recompute* from the evidence.

``verdict.json`` keeps the Counterproof verdict vocabulary (about the purchased
intelligence) so the existing verifier works unchanged; the coordination-specific
outcome lives in ``reconciliation.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from counterproof.coordination.journal import CoordinationJournal
from counterproof.evidence.jobbundle import JobBundleWriter
from counterproof.identity.run import utc_now_iso

COORDINATION_ROOT = "evidence/coordination"


def coordination_dir(root: str | Path, coordination_id: str) -> Path:
    base = Path(root) / coordination_id
    if not base.exists():
        return base
    n = 2
    while (base.with_name(f"{base.name}-{n}")).exists():
        n += 1
    return base.with_name(f"{base.name}-{n}")


class CoordinationEvidence:
    """Writer bound to one coordination directory."""

    def __init__(
        self, root: str | Path, coordination_id: str, *, git_commit: str = "unknown"
    ) -> None:
        self.dir = coordination_dir(root, coordination_id)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.writer = JobBundleWriter(root=self.dir, job_id=coordination_id, git_commit=git_commit)
        self.journal_path = self.dir / "coordination_trace.jsonl"

    # ------------------------------------------------------------------ paths
    def path(self, name: str) -> Path:
        return self.dir / name

    # ------------------------------------------------------------------ writes
    # Every artifact is written THROUGH to disk immediately as well as registered
    # with the writer. Reason: the reconciler recomputes from *files*, so an
    # artifact that only existed in memory until flush made reconciliation blind.
    def _put(self, name: str, data: bytes, *, role: str, trust: str) -> str:
        target = self.dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return self.writer.add(name, data, role=role, trust=trust)

    def write_json(self, name: str, obj: Any, *, role: str, trust: str = "TRUSTED") -> str:
        data = json.dumps(obj, indent=2, sort_keys=True).encode("utf-8")
        return self._put(name, data, role=role, trust=trust)

    def write_bytes(self, name: str, data: bytes, *, role: str, trust: str = "UNTRUSTED") -> str:
        return self._put(name, data, role=role, trust=trust)

    def write_text(self, name: str, text: str, *, role: str, trust: str = "TRUSTED") -> str:
        return self._put(name, text.encode("utf-8"), role=role, trust=trust)

    # ---------------------------------------------------------------- finalize
    def finalize(
        self, *, verdict_doc: dict[str, Any], reconciliation: dict[str, Any]
    ) -> dict[str, Any]:
        # The journal is registered as an artifact so the manifest covers it, and the
        # chain is verified *before* sealing (a broken chain must be visible).
        journal_findings: list[str] = []
        if self.journal_path.is_file():
            journal_findings = CoordinationJournal.verify(self.journal_path)
            self.writer.add(
                "coordination_trace.jsonl",
                self.journal_path.read_bytes(),
                role="journal",
            )
        reconciliation = dict(reconciliation)
        reconciliation["journal_chain_findings"] = journal_findings
        self.write_json("verdict.json", verdict_doc, role="verdict")
        self.write_json("reconciliation.json", reconciliation, role="reconciliation")
        self.write_text(
            "REPORT.md", render_report(self.dir, verdict_doc, reconciliation), role="report"
        )
        return self.writer.flush()


# --------------------------------------------------------------------- report

_SECTIONS = (
    "1. Intent formation",
    "2. Resource provisioning",
    "3. Counterparty discovery",
    "4. Economic negotiation",
    "5. Authorization",
    "6. Payment execution",
    "7. Blockchain observation",
    "8. Confirmation / finality",
    "9. Intelligence delivery",
    "10. Independent verification",
    "11. Reconciliation",
    "12. Recovery attempts",
    "13. Human intervention",
    "14. Result",
    "15. NexEscrow implications",
)

_STATE_TO_SECTION = {
    "JOB_CREATED": 0,
    "RESOURCE_REQUIREMENTS_CALCULATED": 1,
    "WALLET_DISCOVERED": 1,
    "BALANCE_CHECKED": 1,
    "FUNDING_SUFFICIENT": 1,
    "FUNDING_REQUIRED": 1,
    "FUNDING_ROUTE_DISCOVERED": 1,
    "FUNDING_REQUESTED": 1,
    "FUNDING_OBSERVED": 1,
    "FUNDING_CONFIRMED": 1,
    "PROVIDER_DISCOVERY": 2,
    "QUOTE_OBTAINED": 3,
    "AUTHORIZATION_CREATED": 4,
    "PAYMENT_SUBMITTED": 5,
    "PAYMENT_OBSERVED": 6,
    "SETTLEMENT_CONFIRMED": 7,
    "INTELLIGENCE_RECEIVED": 8,
    "LOCAL_VERIFICATION": 9,
    "RECONCILIATION": 10,
    "EVIDENCE_FINALIZED": 13,
}


def render_report(
    directory: str | Path, verdict_doc: dict[str, Any], reconciliation: dict[str, Any]
) -> str:
    d = Path(directory)
    events = CoordinationJournal.read(d / "coordination_trace.jsonl")
    lines: list[str] = []
    add = lines.append

    add("# Coordination experiment report")
    add("")
    add("**Goal:** can autonomous software agents coordinate this transaction lifecycle")
    add("without human intervention — and exactly where does that autonomy break?")
    add("")
    add(f"- coordination_id: `{verdict_doc.get('coordination_id')}`")
    add(f"- generated: {utc_now_iso()}")
    add(f"- journal events: {len(events)}")
    add(
        f"- journal chain findings: {CoordinationJournal.verify(d / 'coordination_trace.jsonl') or 'none'}"
    )
    add("")
    add("This report is generated from the journal. It is chronological and makes no claim")
    add("beyond what the recorded events show. Testnet only.")
    add("")

    buckets: dict[int, list[dict[str, Any]]] = {i: [] for i in range(len(_SECTIONS))}
    for ev in events:
        state = ev.get("state_after")
        idx = _STATE_TO_SECTION.get(str(state), 11)
        buckets[idx].append(ev)
        if ev.get("event", "").endswith("_EXHAUSTED") or ev.get("event", "").startswith("RECOVERY"):
            buckets[11].append(ev)

    for idx, title in enumerate(_SECTIONS):
        add(f"## {title}")
        add("")
        rows = buckets.get(idx, [])
        if not rows:
            add("_no events_")
            add("")
            continue
        for ev in rows:
            who = ev.get("actor", "?")
            detail = ev.get("detail") or ""
            klass = f" [{ev.get('failure_class')}]" if ev.get("failure_class") else ""
            human = ""
            if ev.get("human_intervention") not in (None, "NONE"):
                human = f" **HUMAN:{ev['human_intervention']}**"
            add(f"- `{ev.get('timestamp_utc')}` **{who}** {ev.get('event')}{klass}{human}")
            if detail:
                add(f"  - {detail}")
        add("")

    add("## Result")
    add("")
    add(f"- coordination_result: **{reconciliation.get('coordination_result')}**")
    add(f"- reason: {reconciliation.get('reason')}")
    add(f"- mismatches: {reconciliation.get('mismatches') or 'none'}")
    add(f"- payment status (observed): {reconciliation.get('payment_status')}")
    add(f"- verdict about purchased intelligence: **{verdict_doc.get('verdict')}**")
    add("")
    add("## NexEscrow implications")
    add("")
    add("See `docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md`; the journal above is the")
    add("primary evidence for every claim made there.")
    return "\n".join(lines) + "\n"


def summary_line(reconciliation: dict[str, Any], metrics: dict[str, Any]) -> str:
    counts = metrics.get("counts", {})
    return (
        f"result={reconciliation.get('coordination_result')} "
        f"transitions={counts.get('transitions')} "
        f"autonomous={counts.get('autonomous_transitions')} "
        f"human_required={counts.get('human_required_transitions')} "
        f"payments={counts.get('actual_payments')} "
        f"ratio={metrics.get('transition_autonomy_ratio')}"
    )


def write_json_file(path: str | Path, obj: Any) -> str:
    from counterproof.evidence.hashing import hash_bytes

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, indent=2, sort_keys=True).encode()
    p.write_bytes(data)
    return hash_bytes(data)
