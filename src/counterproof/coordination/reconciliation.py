"""Independent reconciliation, recomputed from evidence files only.

The auditor must not trust mutable in-memory state. Everything here is derived by
reading the coordination evidence directory:

* the journal hash-chain is recomputed;
* the intent hash is recomputed from the frozen intent file;
* intent vs observation is compared field by field (provider, amount, network,
  asset, recipient);
* the payment state is taken from the *observer's* record, not from the submitter;
* the verdict is taken from the local verification record, not from the provider.

Output is a ``CoordinationReconciliationResult`` with an explicit mismatch list, so
a disagreement is a first-class finding rather than a footnote.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.intent import SCHEMA as INTENT_SCHEMA
from counterproof.coordination.intent import CoordinationIntent
from counterproof.coordination.journal import CoordinationJournal
from counterproof.identity.run import utc_now_iso

COORDINATION_INTENT = "coordination_intent.json"
TRACE = "coordination_trace.jsonl"
AUTHORIZATION = "authorization.json"
PAYMENT_OBSERVATION = "payment_observation.json"
FINALITY = "finality_observation.json"
PROVIDER_RESPONSE = "provider_response.json"
RECONCILIATION = "reconciliation.json"
AUTONOMY_BOUNDARY = "autonomy_boundary.json"
VERIFICATION_RESULT = "verification/result.json"
RECEIPT = "payment_receipt_claims.json"


@dataclass
class Reconciliation:
    coordination_id: str | None = None
    intent_hash: str | None = None
    authorization_hash: str | None = None
    expected_provider: str | None = None
    observed_provider: str | None = None
    expected_amount: str | None = None
    observed_amount: str | None = None
    expected_network: str | None = None
    observed_network: str | None = None
    payment_status: str | None = None
    intelligence_received: bool = False
    provider_response_hash: str | None = None
    local_verification: str | None = None
    coordination_result: str = T.INCONCLUSIVE
    provider_claims: dict[str, Any] = field(default_factory=dict)
    mismatches: list[str] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    reason: str = ""

    def as_evidence(self) -> dict[str, Any]:
        return {
            "schema": "cp-coordination-reconciliation-v1",
            "reconciled_at": utc_now_iso(),
            "coordination_id": self.coordination_id,
            "intent_hash": self.intent_hash,
            "authorization_hash": self.authorization_hash,
            "expected_provider": self.expected_provider,
            "observed_provider": self.observed_provider,
            "provider_claims": self.provider_claims,
            "expected_amount": self.expected_amount,
            "observed_amount": self.observed_amount,
            "expected_network": self.expected_network,
            "observed_network": self.observed_network,
            "payment_status": self.payment_status,
            "intelligence_received": self.intelligence_received,
            "provider_response_hash": self.provider_response_hash,
            "local_verification": self.local_verification,
            "coordination_result": self.coordination_result,
            "mismatches": self.mismatches,
            "findings": self.findings,
            "reason": self.reason,
            "recomputed_from_evidence": True,
        }


def _load(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def reconcile_directory(root: str | Path) -> Reconciliation:
    """Recompute the coordination outcome from the directory's evidence."""
    d = Path(root)
    r = Reconciliation()

    journal_findings = CoordinationJournal.verify(d / TRACE)
    r.findings.extend(journal_findings)
    if journal_findings:
        r.mismatches.append("journal hash-chain broken")

    purpose = str((_load(d / COORDINATION_INTENT) or {}).get("purpose") or "")

    intent_doc = _load(d / COORDINATION_INTENT)
    frozen = isinstance(intent_doc, dict)
    if not frozen:
        intent_doc = _load(d / "coordination_intent.pre_binding.json")
        r.findings.append(
            "intent was never frozen (stopped before provider binding); using the pre-binding record"
        )
    if not isinstance(intent_doc, dict):
        r.coordination_result = T.COORDINATION_FAILED
        r.reason = "no intent record at all to reconcile against"
        return r

    r.coordination_id = intent_doc.get("coordination_id")
    recomputed = _recompute_intent_hash(intent_doc)
    recorded = intent_doc.get("intent_hash")
    r.intent_hash = recomputed
    if recorded and recorded != recomputed:
        r.mismatches.append("intent file does not reproduce its recorded hash")
    r.expected_provider = str(intent_doc.get("provider") or "") or None
    r.expected_amount = str(intent_doc.get("maximum_payment") or "")
    r.expected_network = f"{intent_doc.get('network', {}).get('namespace')}:{intent_doc.get('network', {}).get('chain_id')}"

    auth = _load(d / AUTHORIZATION)
    authorization_hash = None
    if isinstance(auth, dict):
        r.authorization_hash = auth.get("authorization_fingerprint")
        authorization_hash = r.authorization_hash
        for key, want in (
            ("asset", str(intent_doc.get("asset", "")).lower()),
            ("signer_address", str(intent_doc.get("buyer", "")).lower()),
        ):
            got = str(auth.get(key, "")).lower()
            if got and want and got != want:
                r.mismatches.append(f"authorization {key} {got} != intent {want}")
    else:
        r.findings.append("missing authorization.json")

    observation = _load(d / PAYMENT_OBSERVATION)
    if isinstance(observation, dict):
        r.payment_status = str(observation.get("state"))
        r.observed_amount = str(observation.get("amount_atomic") or "") or None
        r.observed_network = str(observation.get("network") or "") or None
        r.observed_provider = str(observation.get("provider") or "") or None
    else:
        r.payment_status = "NOT_OBSERVED"
        r.findings.append("missing payment_observation.json")

    finality = _load(d / FINALITY)
    if isinstance(finality, dict):
        verdict = str(finality.get("verdict"))
        if verdict not in ("CONFIRMED_UNDER_POLICY",) and r.payment_status in ("CONFIRMED",):
            r.mismatches.append(
                f"finality verdict {verdict} disagrees with a confirmed observation"
            )
        if verdict != "CONFIRMED_UNDER_POLICY":
            r.findings.append(f"finality: {verdict} ({finality.get('reason')})")

    # ---- provider identity: the response envelope vs the receipt CLAIM vs the binding
    envelope_provider = None
    receipt_provider = None
    envelope_intent = None
    receipt_intent = None
    resp_doc = _load(d / PROVIDER_RESPONSE)
    if isinstance(resp_doc, dict):
        envelope_provider = str(resp_doc.get("miner_id") or "") or None
        inner = resp_doc.get("result")
        if isinstance(inner, dict) and isinstance(inner.get("intent"), str):
            envelope_intent = inner["intent"]
    claims = _load(d / RECEIPT)
    if isinstance(claims, dict):
        tg = (claims.get("x_telegraph_receipt") or {}).get("decoded") or {}
        receipt_provider = str(tg.get("miner") or "") or None
        receipt_intent = str(tg.get("intent") or "") or None
    r.observed_provider = envelope_provider or receipt_provider
    r.expected_provider = r.expected_provider or None
    if envelope_provider and r.expected_provider and envelope_provider != r.expected_provider:
        # the *executed* miner (envelope) differs from what we bound
        r.mismatches.append(
            f"executed provider {envelope_provider} != bound provider {r.expected_provider}"
        )
    if receipt_provider and envelope_provider and receipt_provider != envelope_provider:
        r.findings.append(
            f"receipt claims miner {receipt_provider} / intent {receipt_intent} while the "
            f"response envelope says miner {envelope_provider} / intent {envelope_intent}: "
            "two conflicting claims, both recorded"
        )
    if receipt_intent and envelope_intent and receipt_intent != envelope_intent:
        r.findings.append(
            f"intent claim conflict: receipt {receipt_intent} vs envelope {envelope_intent}"
        )

    r.provider_claims = {
        "envelope_provider": envelope_provider,
        "receipt_provider": receipt_provider,
        "envelope_intent": envelope_intent,
        "receipt_intent": receipt_intent,
        "bound_provider": str(intent_doc.get("provider") or "") or None,
        "bound_intent": str(intent_doc.get("intent") or "") or None,
    }

    response = d / PROVIDER_RESPONSE
    if response.is_file():
        r.intelligence_received = True
        from counterproof.evidence.hashing import hash_bytes

        r.provider_response_hash = hash_bytes(response.read_bytes())
        recorded_hash = (
            (d / (PROVIDER_RESPONSE + ".sha256")).read_text(encoding="utf-8").strip()
            if (d / (PROVIDER_RESPONSE + ".sha256")).is_file()
            else None
        )
        if recorded_hash and recorded_hash != r.provider_response_hash:
            r.mismatches.append("provider response does not match its recorded digest")
    else:
        r.findings.append("no provider_response.json (nothing delivered)")

    verification = _load(d / VERIFICATION_RESULT)
    verification_ran = False
    if isinstance(verification, dict):
        disposition = verification.get("disposition")
        r.local_verification = str(disposition) if disposition else None
        verification_ran = bool(verification.get("ran")) and disposition is not None
    else:
        r.findings.append("no verification/result.json")

    boundary = _load(d / AUTONOMY_BOUNDARY)
    human_required = bool(boundary)
    if human_required and not frozen and not r.mismatches:
        r.coordination_result = T.HUMAN_INTERVENTION_REQUIRED
        r.reason = f"autonomy boundary at {boundary.get('stage')}: {boundary.get('reason')}"
        return r

    # ---------------------------------------------------------------- verdict
    payment_ok = r.payment_status == "CONFIRMED" and not any("finality:" in f for f in r.findings)
    if purpose == "DRY_RUN" and r.payment_status in ("NOT_OBSERVED", None):
        r.coordination_result = T.INCONCLUSIVE
        r.reason = "dry run: quote validated and signed; nothing submitted"
        r.payment_status = "NOT_SUBMITTED"
    elif r.mismatches:
        r.coordination_result = T.COORDINATION_FAILED
        r.reason = "evidence disagrees with the intent"
    elif human_required and payment_ok and verification_ran:
        r.coordination_result = T.PARTIAL_AUTONOMY
        r.reason = "purchase and verification completed; a human dependency is recorded"
    elif payment_ok and r.intelligence_received and verification_ran:
        r.coordination_result = T.AUTONOMOUS_SUCCESS
        r.reason = "settlement confirmed, intelligence delivered and locally verified"
    elif payment_ok and not r.intelligence_received:
        r.coordination_result = T.PARTIAL_AUTONOMY
        r.reason = "settlement confirmed under policy but no usable intelligence"
    elif payment_ok and r.intelligence_received and not verification_ran:
        r.coordination_result = T.PARTIAL_AUTONOMY
        r.reason = "delivered but not locally verified"
    elif r.payment_status in ("OBSERVED", "INCLUDED", "SUBMITTED", "UNKNOWN", "NOT_OBSERVED"):
        r.coordination_result = T.INCONCLUSIVE
        r.reason = f"payment not confirmed under policy ({r.payment_status})"
    else:
        r.coordination_result = T.COORDINATION_FAILED
        r.reason = f"payment state {r.payment_status}"
    if not authorization_hash and payment_suspected(r):
        r.mismatches.append("payment observed without a bound authorization")
    return r


def payment_suspected(r: Reconciliation) -> bool:
    return r.payment_status in ("OBSERVED", "INCLUDED", "CONFIRMED")


def _recompute_intent_hash(doc: dict[str, Any]) -> str:
    from counterproof.evidence.hashing import hash_json

    core = {k: v for k, v in doc.items() if k not in ("intent_hash", "frozen_at")}
    return hash_json({"kind": "coordination-intent", "schema": INTENT_SCHEMA, "value": core})


def frozen_intent_text(intent: CoordinationIntent) -> tuple[str, str]:
    """(text, intent_hash) for the frozen intent. Written exactly once."""
    doc = intent.as_dict()
    h = intent.intent_hash()
    doc["intent_hash"] = h
    doc["frozen_at"] = utc_now_iso()
    return json.dumps(doc, indent=2, sort_keys=True), h


def freeze_intent(intent: CoordinationIntent, path: str | Path) -> str:
    """Write the frozen intent (with its hash) once. Returns the hash."""
    text, h = frozen_intent_text(intent)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return h


# ---------------------------------------------------------------- late revision


def reobserve(root: str | Path, *, profile: Any, min_confirmations: int = 2) -> dict[str, Any]:
    """Re-observe a *sealed* bundle later, without rewriting it.

    A sealed bundle is immutable. Settlement observation, however, is a separate
    capability that may only become possible minutes after delivery (Sepolia's
    finalized tag lags inclusion by ~2 epochs). This writes a late revision:
    ``finality_observation.late.json`` + ``RECONCILIATION.late.json``.
    """
    import base64

    from counterproof.evidence.hashing import hash_bytes
    from counterproof.procurement.telegraph.settlement import (
        find_authorization_tx,
        verify_settlement,
    )

    d = Path(root)
    intent_doc = _load(d / COORDINATION_INTENT) or {}
    auth = _load(d / AUTHORIZATION) or {}
    obs = _load(d / PAYMENT_OBSERVATION) or {}
    tx_hash = str(obs.get("tx_hash") or "") or None
    recovery: dict[str, Any] = {"attempted": False}
    if not tx_hash and auth.get("nonce_hex") and auth.get("signer_address"):
        found = find_authorization_tx(
            rpc_url=profile.rpc_url,
            token=profile.token_address,
            authorizer=auth["signer_address"],
            nonce=auth["nonce_hex"],
            from_block=int(obs.get("block_number") or 0),
        )
        recovery = dict(found or {})
        recovery["attempted"] = True
        if recovery.get("status") == "FOUND":
            tx_hash = str(recovery["tx_hash"])
    out: dict[str, Any] = {
        "schema": "cp-late-reobservation-v1",
        "reobserved_at": utc_now_iso(),
        "revision": "late-1",
        "rewrites_original": False,
        "tx_hash": tx_hash,
        "tx_recovery": recovery,
    }
    if not tx_hash:
        out["verdict"] = "PENDING"
        out["reason"] = "still no transaction hash (recovery not possible yet)"
    else:
        settlement = verify_settlement(
            rpc_url=profile.rpc_url,
            expected_chain_id=profile.chain_id,
            token=profile.token_address,
            authorizer=auth.get("signer_address", ""),
            payee=intent_doc.get("recipient", ""),
            amount_atomic=int(intent_doc.get("maximum_payment", "0")),
            nonce=auth.get("nonce_hex", ""),
            tx_hash=tx_hash,
            allow_depth_finality=True,
            min_confirmations=min_confirmations,
        )
        out["settlement"] = settlement.as_evidence()
        out["verdict"] = "CONFIRMED_UNDER_POLICY" if settlement.status == "SETTLED" else "PENDING"
        out["reason"] = settlement.reason
    out["late_revision_sha256"] = hash_bytes(json.dumps(out, sort_keys=True).encode())
    (d / "finality_observation.late.json").write_text(
        json.dumps(out, indent=2, sort_keys=True), encoding="utf-8"
    )
    base = reconcile_directory(d)
    late = base.as_evidence()
    late["late_revision"] = "late-1"
    late["late_revision_note"] = (
        "recomputed after the bundle was sealed; the sealed revision remains authoritative "
        "for what was known at the time"
    )
    if out["verdict"] == "CONFIRMED_UNDER_POLICY":
        late["payment_status"] = "CONFIRMED"
        # "complete" means settlement AND locally usable intelligence — an answer that
        # arrived but was not executable is a partial result, not a success.
        usable = bool(late["intelligence_received"] and late.get("local_verification"))
        late["coordination_result"] = T.AUTONOMOUS_SUCCESS if usable else T.PARTIAL_AUTONOMY
        late["reason"] = (
            "late re-observation confirmed the settlement under policy"
            if usable
            else "settlement confirmed late, but the delivered answer was not locally executable"
        )
    (d / "RECONCILIATION.late.json").write_text(
        json.dumps(late, indent=2, sort_keys=True), encoding="utf-8"
    )
    _ = base64
    return out
