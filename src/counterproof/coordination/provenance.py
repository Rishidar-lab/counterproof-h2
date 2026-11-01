"""Read-only provenance model for a sealed Telegraph acquisition.

Two things this module refuses to do:

1. **Collapse identifier namespaces.** Telegraph's API/YAML surface routes by a
   subnet id (``5530`` for this provider) while its receipt claim carries a
   different, registration-shaped id (``4831``). They are modelled as two
   namespaces over the *same* provider, not as a conflict.
2. **Collapse intent layers.** Five layers are retained separately —
   ``requested_intent``, ``quoted_intent``, ``provider_execution_intent``,
   ``telegraph_routing_intent`` and ``receipt_intent`` — with the JSON pointer
   each value came from. ``FACT_CHECK`` is never normalised into
   ``SECURITY_REVIEW`` or vice versa.

A difference between the provider execution layer and Telegraph's routing/receipt
metadata emits one *non-fatal* warning, ``TELEGRAPH_INTENT_METADATA_DIVERGENCE``.
The module never touches payment state or the verification verdict: both are
copied through with their source and an explicit ``modified_by_provenance: false``.

Everything here is read-only. ``build_provenance`` opens files, reads them, and
writes nothing; the sealed bundle stays byte-identical.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import hash_file

SCHEMA = "cp-telegraph-provenance-v1"

DIVERGENCE = "TELEGRAPH_INTENT_METADATA_DIVERGENCE"
SOURCE_MISSING = "PROVENANCE_SOURCE_MISSING"

SEVERITY_WARNING = "WARNING"

RUN_CONTEXT = "run_context.json"
QUOTE = "quote.json"
REQUEST = "provider_request.json"
RESPONSE = "provider_response.json"
RECEIPT = "payment_receipt_claims.json"
OBSERVATION = "payment_observation.json"
FINALITY = "finality_observation.json"
VERDICT = "verdict.json"
SELECTION = "provider_selection.json"
MANIFEST = "manifest.json"


class ProvenanceError(RuntimeError):
    """A required source is absent or unparseable; nothing is inferred in its place."""


@dataclass(frozen=True)
class Source:
    """One raw value, exactly as stored, plus the pointer it was read from."""

    path: str
    pointer: str
    value: str | None

    def as_dict(self) -> dict[str, Any]:
        return {"path": self.path, "pointer": self.pointer, "value": self.value}


@dataclass(frozen=True)
class ProviderIdentity:
    """Two identifier namespaces over one provider. Raw values are never coerced."""

    name: str | None
    routing_id: str | None
    registration_id: str | None
    routing_sources: tuple[Source, ...] = ()
    registration_sources: tuple[Source, ...] = ()
    same_provider_evidence: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "routing_id": self.routing_id,
            "registration_id": self.registration_id,
            "distinct_namespaces": True,
            "identity_conflict": False,
            "namespaces": {
                "routing_id": {
                    "role": (
                        "Telegraph API/YAML routing identifier (provider_id, miner_id, subnet_id); "
                        "the identifier this acquisition routed on"
                    ),
                    "sources": [s.as_dict() for s in self.routing_sources],
                },
                "registration_id": {
                    "role": (
                        "registration identifier as labelled by the operator and observed in the "
                        "Telegraph receipt claim; not independently re-derived from the "
                        "registration contract by this module"
                    ),
                    "sources": [s.as_dict() for s in self.registration_sources],
                },
            },
            "same_provider_evidence": list(self.same_provider_evidence),
        }


@dataclass(frozen=True)
class IntentLayers:
    """Five layers, never merged. A missing layer stays ``None`` with its pointer."""

    requested: Source
    quoted: Source
    provider_execution: Source
    telegraph_routing: Source
    receipt: Source
    provider_request: Source
    provider_result: Source
    mapper: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "requested_intent": self.requested.value,
            "quoted_intent": self.quoted.value,
            "provider_execution_intent": self.provider_execution.value,
            "telegraph_routing_intent": self.telegraph_routing.value,
            "receipt_intent": self.receipt.value,
            "sources": {
                "requested_intent": self.requested.as_dict(),
                "quoted_intent": self.quoted.as_dict(),
                "provider_execution_intent": self.provider_execution.as_dict(),
                "telegraph_routing_intent": self.telegraph_routing.as_dict(),
                "receipt_intent": self.receipt.as_dict(),
                "provider_request_intent": self.provider_request.as_dict(),
                "provider_result_intent": self.provider_result.as_dict(),
            },
            "requested_to_execution": {
                "from": self.requested.value,
                "to": self.provider_execution.value,
                "declared_mapper": self.mapper,
                "note": (
                    "a lexical difference between a Counterproof intent family and a native "
                    "Telegraph argument is the declared mapper, not a divergence"
                ),
            },
        }

    def divergent_layers(self) -> tuple[str, ...]:
        """Telegraph-side layers that disagree with the direct provider execution.

        ``requested_intent`` is intentionally *not* compared here: it is a
        Counterproof intent family that is mapped to a native Telegraph argument
        by the profile's declared mapper (``SECURITY_REVIEW_GENERAL`` →
        ``SECURITY_REVIEW``). A lexical difference there is vocabulary, not
        divergence. Only layers that are present are compared.
        """
        other = self.provider_execution.value
        if other is None:
            return ()
        found: list[str] = []
        for name, source in (
            ("telegraph_routing_intent", self.telegraph_routing),
            ("receipt_intent", self.receipt),
        ):
            if source.value is not None and source.value != other:
                found.append(name)
        return tuple(found)

    def same_provider_intent_layers(self) -> tuple[str, ...]:
        """Layers holding exactly the provider execution value (e.g. request + result)."""
        other = self.provider_execution.value
        if other is None:
            return ()
        return tuple(
            name
            for name, source in (
                ("provider_request_intent", self.provider_request),
                ("provider_result_intent", self.provider_result),
            )
            if source.value == other
        )


@dataclass(frozen=True)
class Warning:
    code: str
    detail: str
    severity: str = SEVERITY_WARNING
    non_fatal: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "non_fatal": self.non_fatal,
            "detail": self.detail,
        }


@dataclass
class Provenance:
    coordination_id: str | None
    job_id: str | None
    evidence_dir: str
    signal_hash: str | None
    provider_identity: ProviderIdentity
    intent_layers: IntentLayers
    payment_status: Source
    verification_verdict: Source
    settlement_verdict: Source
    sealed_artifacts: dict[str, str] = field(default_factory=dict)
    warnings: list[Warning] = field(default_factory=list)
    generated_at: str | None = None

    def as_dict(self) -> dict[str, Any]:
        divergence = self.intent_layers.divergent_layers()
        doc: dict[str, Any] = {
            "schema": SCHEMA,
            "coordination_id": self.coordination_id,
            "job_id": self.job_id,
            "evidence_dir": self.evidence_dir,
            "signal_hash": self.signal_hash,
            "provider_identity": self.provider_identity.as_dict(),
            "intent_provenance": self.intent_layers.as_dict(),
            "intent_divergence": {
                "present": bool(divergence),
                "layers": list(divergence),
                "layer_count": len(divergence),
            },
            "effects": {
                "payment_status": {
                    "value": self.payment_status.value,
                    "source": self.payment_status.as_dict(),
                    "modified_by_provenance": False,
                },
                "verification_verdict": {
                    "value": self.verification_verdict.value,
                    "source": self.verification_verdict.as_dict(),
                    "modified_by_provenance": False,
                },
                "settlement_verdict": {
                    "value": self.settlement_verdict.value,
                    "source": self.settlement_verdict.as_dict(),
                    "modified_by_provenance": False,
                },
            },
            "warnings": [w.as_dict() for w in self.warnings],
            "non_fatal": True,
            "raw_evidence_untouched": True,
            "sealed_artifacts": dict(sorted(self.sealed_artifacts.items())),
        }
        if self.generated_at:
            doc["generated_at"] = self.generated_at
        return doc


# ------------------------------------------------------------------ read helpers


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _get(doc: Any, *keys: str) -> Any:
    cur = doc
    for key in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _as_text(value: Any) -> str | None:
    """Preserve the stored scalar exactly, as text. ``None`` stays ``None``."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _source(root: Path, rel: str, *pointer: str) -> Source:
    """Read one value; absent file or key becomes a ``None`` source (never invented)."""
    pointer_text = "/" + "/".join(pointer)
    p = root / rel
    if not p.is_file():
        return Source(rel, pointer_text, None)
    try:
        doc = _load(p)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return Source(rel, pointer_text, None)
    return Source(rel, pointer_text, _as_text(_get(doc, *pointer)))


def sealed_fingerprint(evidence_dir: str | Path) -> dict[str, Any]:
    """Hash every manifest-listed artifact plus the manifest's own self-hash.

    Purely read-only; the caller can compare two fingerprints to prove that a
    provenance pass changed nothing.
    """
    root = Path(evidence_dir)
    manifest_path = root / MANIFEST
    if not manifest_path.is_file():
        raise ProvenanceError(f"no {MANIFEST} in {root}")
    manifest = _load(manifest_path)
    artifacts = {
        str(entry["path"]): str(entry["sha256"])
        for entry in manifest.get("artifacts", [])
        if isinstance(entry, dict) and "path" in entry and "sha256" in entry
    }
    return {
        "manifest_self_sha256": manifest.get("manifest_sha256"),
        "artifact_count": len(artifacts),
        "artifacts": dict(sorted(artifacts.items())),
    }


def check_sealed(evidence_dir: str | Path) -> list[str]:
    """Recompute the manifest artifacts and report any drift. Empty list == intact."""
    root = Path(evidence_dir)
    findings: list[str] = []
    fingerprint = sealed_fingerprint(root)
    for rel, recorded in fingerprint["artifacts"].items():
        p = root / rel
        if not p.is_file():
            findings.append(f"missing artifact {rel}")
        elif hash_file(p).removeprefix("sha256:") != recorded:
            findings.append(f"hash mismatch {rel}")
    return findings


# --------------------------------------------------------------------- builder


def build_provenance(
    evidence_dir: str | Path, *, signal_path: str | Path | None = None
) -> Provenance:
    """Build the provenance document from raw files. Writes nothing.

    ``signal_path`` points at a raw ``/engine/v1/signal/<hash>`` body. The
    qualifying bundle predates signal capture, so the lookup is supplied from the
    sibling provenance overlay rather than written into the sealed directory.
    """
    root = Path(evidence_dir)
    if not root.is_dir():
        raise ProvenanceError(f"no evidence directory at {root}")

    run_context = root / RUN_CONTEXT
    response_doc = root / RESPONSE
    if not run_context.is_file() or not response_doc.is_file():
        raise ProvenanceError(
            f"{root} does not look like an acquisition bundle (needs {RUN_CONTEXT} and {RESPONSE})"
        )

    run = _load(run_context)
    response = _load(response_doc)
    selection = _load(root / SELECTION) if (root / SELECTION).is_file() else {}
    receipt_doc = _load(root / RECEIPT) if (root / RECEIPT).is_file() else {}

    requested = _source(root, RUN_CONTEXT, "intent")
    quoted = _source(root, QUOTE, "intent")

    provider_request = _source(root, REQUEST, "payload", "intent")
    provider_result = _source(root, RESPONSE, "result", "intent")
    # The direct provider request is the execution layer; the result must echo it.
    provider_execution = (
        provider_request
        if provider_request.value is not None
        else Source(REQUEST, "/payload/intent", None)
    )

    routing_sources: list[Source] = [
        _source(root, QUOTE, "provider", "id"),
        _source(root, RESPONSE, "miner_id"),
        _source(root, SELECTION, "provider", "provider_id"),
    ]
    registration_sources: list[Source] = [
        _source(root, RECEIPT, "x_telegraph_receipt", "decoded", "miner"),
    ]

    signal_doc: Any = {}
    signal_rel = ""
    if signal_path is not None:
        sp = Path(signal_path)
        signal_rel = str(sp)
        if sp.is_file():
            try:
                signal_doc = _load(sp)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                signal_doc = {}

    routing_intent = _signal_source(signal_doc, signal_rel, "result", "routing", "intent")
    receipt_intent = _source(root, RECEIPT, "x_telegraph_receipt", "decoded", "intent")

    intents = IntentLayers(
        requested=requested,
        quoted=quoted,
        provider_execution=provider_execution,
        telegraph_routing=routing_intent,
        receipt=receipt_intent,
        provider_request=provider_request,
        provider_result=provider_result,
        mapper=_as_text(_get(selection, "mapper")),
    )

    name = _as_text(_get(response, "miner_name")) or _as_text(_get(selection, "provider", "name"))
    routing_id = _first(intents_source.value for intents_source in routing_sources)
    registration_id = _first(src.value for src in registration_sources)

    identity = ProviderIdentity(
        name=name,
        routing_id=routing_id,
        registration_id=registration_id,
        routing_sources=tuple(routing_sources),
        registration_sources=tuple(registration_sources),
        same_provider_evidence=_same_provider_evidence(
            response=response,
            receipt=receipt_doc,
            signal_doc=signal_doc,
            routing_id=routing_id,
            registration_id=registration_id,
            quoted_amount=_as_text(_get(_load(root / QUOTE), "amount_atomic"))
            if (root / QUOTE).is_file()
            else None,
        ),
    )

    warnings: list[Warning] = []
    if routing_intent.value is None:
        warnings.append(
            Warning(
                SOURCE_MISSING,
                "no raw Telegraph signal lookup was supplied; the routing layer is unpopulated",
            )
        )
    divergence = intents.divergent_layers()
    if divergence:
        warnings.append(
            Warning(
                DIVERGENCE,
                (
                    "the direct provider request/result identifies the task as "
                    f"{provider_execution.value!r}, while Telegraph's stored routing/receipt "
                    f"metadata identifies {routing_intent.value!r} (routing) / "
                    f"{receipt_intent.value!r} (receipt); divergent layers: "
                    f"{', '.join(divergence)}. Both values are retained unchanged."
                ),
            )
        )

    return Provenance(
        coordination_id=_as_text(_get(run, "coordination_id")),
        job_id=_as_text(_get(run, "job_id")),
        evidence_dir=str(root),
        signal_hash=_as_text(_get(response, "signal_hash")),
        provider_identity=identity,
        intent_layers=intents,
        payment_status=_source(root, OBSERVATION, "state"),
        verification_verdict=_source(root, VERDICT, "verdict"),
        settlement_verdict=_source(root, FINALITY, "verdict"),
        sealed_artifacts=sealed_fingerprint(root)["artifacts"],
        warnings=warnings,
    )


def _signal_source(doc: Any, rel: str, *pointer: str) -> Source:
    pointer_text = "/" + "/".join(pointer)
    if not rel:
        return Source("telegraph/signal.json", pointer_text, None)
    return Source(rel, pointer_text, _as_text(_get(doc, *pointer)))


def _first(values: Any) -> str | None:
    for value in values:
        if value is not None:
            return str(value)
    return None


def _same_provider_evidence(
    *,
    response: Any,
    receipt: dict[str, Any],
    signal_doc: Any,
    routing_id: str | None,
    registration_id: str | None,
    quoted_amount: str | None = None,
) -> tuple[str, ...]:
    """Shared bindings that let two namespaces describe one provider.

    The conclusion is stated as an observation over shared settlement fields, not
    as an assertion that the namespaces are defined to be equivalent.
    """
    if not routing_id or not registration_id:
        return ()
    claims = receipt.get("x_telegraph_receipt", {}).get("decoded", {})
    if not isinstance(claims, dict):
        return ()
    evidence: list[str] = []
    signal = signal_doc.get("signal", {}) if isinstance(signal_doc, dict) else {}
    routing = _get(signal_doc, "result", "routing") or {}

    tx = _get(response, "tx_hash") or _get(signal, "tx_hash")
    if tx and claims.get("tx_hash") == tx:
        evidence.append("receipt and stored signal name the same settlement tx_hash")
    if claims.get("payer") == _get(response, "payer") or claims.get("payer") == _get(
        signal, "wallet_address"
    ):
        evidence.append("receipt and stored signal name the same payer")
    if claims.get("amount_uusdc") and quoted_amount and claims.get("amount_uusdc") == quoted_amount:
        evidence.append("receipt amount equals the quoted per-call amount")
    if routing_id and routing and routing.get("subnet_id") == routing_id:
        evidence.append("signal routing names the same routing_id as the envelope")
    if routing and registration_id and claims.get("intent") == routing.get("intent"):
        evidence.append("receipt and signal routing carry the same intent value")
    if claims.get("intent") and _get(signal_doc, "signal", "intent_id") == claims.get("intent"):
        evidence.append("receipt and stored signal carry the same intent_id")
    return tuple(evidence)
