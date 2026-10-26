"""Canonical candidate representation — CandidateV2 (ARCHITECTURE_SPEC §4, §10; F1 Task 2).

A candidate is UNTRUSTED input. This module turns whatever a source (mock
fixture, Telegraph delivery, local derivation, operator) produced into a
bounded, typed, deterministic record that contains only what is needed to
reproduce a claim:

* identity (``candidate_id``), source provenance, extraction method/version;
* the raw payload hash (bytes kept separately, never normalized);
* the UNTRUSTED claimed property and claimed BASE/HEAD behaviour, kept as
  metadata only — prose is reduced to a hash;
* a structured reproduction specification: either ``PYTEST_FILE`` (diagnostic
  pytest bytes) or ``ORACLE_INPUT`` (bounded structured input to a trusted
  oracle pinned from BASE);
* the exact BASE/HEAD SHAs the claim is about and an optional purchase slot id.

What is structurally ABSENT: any verdict, confidence, ranking, approval,
receipt or payment field. The V2 schema has ``additionalProperties: false``,
and ``from_untrusted`` drops such keys and records only that they were seen.
Nothing in this record can therefore carry authority into the verdict engine.

Serialization is RFC 8785 canonical JSON; ``candidate_hash`` is computed over
the record with its own hash field omitted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes, hash_json, is_hash
from counterproof.schemas.validation import validate

SCHEMA_ID = "cp-candidate-v2"
MAX_PAYLOAD_BYTES = 256 * 1024
MAX_INPUT_BYTES = 64 * 1024
MAX_INPUT_DEPTH = 8

MODE_PYTEST_FILE = "PYTEST_FILE"
MODE_ORACLE_INPUT = "ORACLE_INPUT"
MODES = frozenset({MODE_PYTEST_FILE, MODE_ORACLE_INPUT})

SOURCE_TYPES = frozenset({"MOCK_FIXTURE", "TELEGRAPH_DELIVERY", "LOCAL_DERIVED", "OPERATOR"})
CLAIM_STATES = frozenset({"PASS", "FAIL", "ERROR", "UNKNOWN"})
PROPERTY_KINDS = frozenset(
    {"INVARIANT_REF", "EXISTING_TEST_REF", "SECURITY_PROPERTY_REF", "BEHAVIORAL_EXPECTATION"}
)

# Keys that, if present in untrusted input, carry authority and are always dropped.
AUTHORITY_KEYS = frozenset(
    {
        "verdict",
        "decision",
        "confidence",
        "ranking",
        "rank",
        "score",
        "approve",
        "approved",
        "safe",
        "merge",
        "pass",
        "verified",
        "receipt",
        "paid",
        "paid_verified",
        "settled",
        "live",
        "synthetic",
        "blocking",
        "classification",
        "disposition",
    }
)

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_FILENAME = re.compile(r"^[A-Za-z0-9_]{1,64}\.py$")
_SHA1 = re.compile(r"^[0-9a-f]{40}$")


class CandidateError(ValueError):
    """The candidate cannot be represented canonically (fails closed)."""


def _require_id(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _ID.match(value):
        raise CandidateError(f"{what} must be bounded ASCII id, got {value!r}")
    return value


def _opt_opaque(value: Any, what: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not (1 <= len(value) <= 256):
        raise CandidateError(f"{what} must be a bounded string or null, got {value!r}")
    return value


def _require_sha(value: Any, what: str) -> str:
    if not isinstance(value, str) or not _SHA1.match(value):
        raise CandidateError(f"{what} must be a 40-hex commit SHA, got {value!r}")
    return value


def _check_input(obj: Any, depth: int = 0) -> None:
    """Bounded structured input: JSON object, limited depth/size, finite scalars."""
    if depth > MAX_INPUT_DEPTH:
        raise CandidateError("oracle input nesting too deep")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise CandidateError("oracle input keys must be strings")
            _check_input(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            _check_input(v, depth + 1)
    elif isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return
    elif isinstance(obj, int):
        if abs(obj) > 2**53:
            raise CandidateError("oracle input integers must be safe integers")
    elif isinstance(obj, float):
        raise CandidateError("oracle input must not contain floats")
    else:
        raise CandidateError(f"oracle input has unsupported type {type(obj).__name__}")


@dataclass(frozen=True)
class CanonicalCandidate:
    candidate_id: str
    source_type: str
    purchase_id: str | None
    delivery_id: str | None
    provider_id: str | None
    synthetic: bool
    live: bool
    paid_verified: bool
    parent_candidate_id: str | None
    extraction_method: str
    extraction_version: str
    raw_payload_bytes: bytes
    claimed_ref: str
    claimed_kind: str
    claim_on_base: str
    claim_on_head: str
    prose_sha256: str | None
    mode: str
    filename: str | None
    payload_bytes: bytes
    oracle_ref: str | None
    oracle_input: dict[str, Any] | None
    touches_paths: tuple[str, ...]
    test_nodeids: tuple[str, ...]
    base_sha: str
    head_sha: str
    slot_id: str | None

    # ------------------------------------------------------------- derived
    @property
    def raw_payload_sha256(self) -> str:
        return hash_bytes(self.raw_payload_bytes)

    @property
    def payload_sha256(self) -> str:
        return hash_bytes(self.payload_bytes)

    @property
    def input_sha256(self) -> str | None:
        return hash_json(self.oracle_input) if self.oracle_input is not None else None

    def _record_without_hash(self) -> dict[str, Any]:
        return {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "candidate_id": self.candidate_id,
            "source": {
                "type": self.source_type,
                "purchase_id": self.purchase_id,
                "delivery_id": self.delivery_id,
                "provider_id": self.provider_id,
                "synthetic": self.synthetic,
                "live": self.live,
                "paid_verified": self.paid_verified,
                "parent_candidate_id": self.parent_candidate_id,
            },
            "extraction": {"method": self.extraction_method, "version": self.extraction_version},
            "raw_payload_sha256": self.raw_payload_sha256,
            "claimed_property": {"ref": self.claimed_ref, "kind": self.claimed_kind},
            "claim": {
                "on_base": self.claim_on_base,
                "on_head": self.claim_on_head,
                "prose_sha256": self.prose_sha256,
            },
            "reproduction": {
                "mode": self.mode,
                "filename": self.filename,
                "payload_sha256": self.payload_sha256,
                "payload_size": len(self.payload_bytes),
                "oracle_ref": self.oracle_ref,
                "input": self.oracle_input,
            },
            "scope": {
                "touches_paths": list(self.touches_paths),
                "test_nodeids": list(self.test_nodeids),
            },
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "slot_id": self.slot_id,
        }

    @property
    def candidate_hash(self) -> str:
        return hash_json(self._record_without_hash())

    def record(self) -> dict[str, Any]:
        rec = self._record_without_hash()
        rec["candidate_hash"] = self.candidate_hash
        return rec

    def canonical_bytes(self) -> bytes:
        return canonical_json_bytes(self.record())

    def validate(self) -> None:
        validate("candidate", self.record(), version="2")


def build_candidate(
    *,
    candidate_id: str,
    source_type: str,
    raw_payload: bytes,
    extraction_method: str,
    extraction_version: str,
    claimed_ref: str,
    claimed_kind: str,
    base_sha: str,
    head_sha: str,
    mode: str,
    payload: bytes | None = None,
    filename: str | None = None,
    oracle_ref: str | None = None,
    oracle_input: dict[str, Any] | None = None,
    claim_on_base: str = "UNKNOWN",
    claim_on_head: str = "UNKNOWN",
    prose: bytes | None = None,
    touches_paths: list[str] | tuple[str, ...] = (),
    test_nodeids: list[str] | tuple[str, ...] = (),
    purchase_id: str | None = None,
    delivery_id: str | None = None,
    provider_id: str | None = None,
    parent_candidate_id: str | None = None,
    slot_id: str | None = None,
    synthetic: bool = True,
    live: bool = False,
    paid_verified: bool = False,
) -> CanonicalCandidate:
    """Construct and validate a canonical candidate from TRUSTED-CODE arguments.

    ``synthetic``/``live``/``paid_verified`` must come from the local
    coordinator (spec §4): they are never read from provider JSON. See
    ``from_untrusted`` for the boundary that enforces that.
    """
    _require_id(candidate_id, "candidate_id")
    if source_type not in SOURCE_TYPES:
        raise CandidateError(f"unknown source type {source_type!r}")
    if mode not in MODES:
        raise CandidateError(f"unknown reproduction mode {mode!r}")
    if claimed_kind not in PROPERTY_KINDS:
        raise CandidateError(f"unknown claimed property kind {claimed_kind!r}")
    if not isinstance(claimed_ref, str) or not (1 <= len(claimed_ref) <= 128):
        raise CandidateError("claimed_ref must be a bounded string")
    if claim_on_base not in CLAIM_STATES or claim_on_head not in CLAIM_STATES:
        raise CandidateError("claimed behaviour must be PASS/FAIL/ERROR/UNKNOWN")
    if not isinstance(raw_payload, bytes | bytearray):
        raise CandidateError("raw_payload must be bytes")
    if len(raw_payload) > MAX_PAYLOAD_BYTES:
        raise CandidateError(f"raw payload exceeds {MAX_PAYLOAD_BYTES} bytes")
    _require_sha(base_sha, "base_sha")
    _require_sha(head_sha, "head_sha")
    if not isinstance(extraction_method, str) or not re.match(
        r"^[a-z][a-z0-9_-]{0,63}$", extraction_method
    ):
        raise CandidateError(f"invalid extraction method {extraction_method!r}")
    if not isinstance(extraction_version, str) or not (1 <= len(extraction_version) <= 32):
        raise CandidateError("invalid extraction version")

    if mode == MODE_PYTEST_FILE:
        if payload is None:
            payload = bytes(raw_payload)
        if filename is None or not _FILENAME.match(filename):
            raise CandidateError(f"PYTEST_FILE requires a safe .py filename, got {filename!r}")
        if oracle_ref is not None or oracle_input is not None:
            raise CandidateError("PYTEST_FILE candidates carry no oracle binding")
        if not bytes(payload).strip():
            raise CandidateError("empty pytest payload")
    else:  # ORACLE_INPUT
        if oracle_ref is None or not (1 <= len(oracle_ref) <= 128):
            raise CandidateError("ORACLE_INPUT requires an oracle_ref")
        if not isinstance(oracle_input, dict):
            raise CandidateError("ORACLE_INPUT requires a JSON object input")
        _check_input(oracle_input)
        payload = canonical_json_bytes(oracle_input)
        if len(payload) > MAX_INPUT_BYTES:
            raise CandidateError(f"oracle input exceeds {MAX_INPUT_BYTES} bytes")
        filename = None
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise CandidateError(f"payload exceeds {MAX_PAYLOAD_BYTES} bytes")

    for p in list(touches_paths) + list(test_nodeids):
        if not isinstance(p, str) or len(p) > 512:
            raise CandidateError("scope entries must be bounded strings")
    if len(touches_paths) > 256 or len(test_nodeids) > 256:
        raise CandidateError("scope lists too long")

    prose_hash = hash_bytes(prose) if prose is not None else None
    if prose_hash is not None and not is_hash(prose_hash):  # pragma: no cover - defensive
        raise CandidateError("prose hash malformed")

    cand = CanonicalCandidate(
        candidate_id=candidate_id,
        source_type=source_type,
        purchase_id=_opt_opaque(purchase_id, "purchase_id"),
        delivery_id=_opt_opaque(delivery_id, "delivery_id"),
        provider_id=_opt_opaque(provider_id, "provider_id"),
        synthetic=bool(synthetic),
        live=bool(live),
        paid_verified=bool(paid_verified),
        parent_candidate_id=(
            _require_id(parent_candidate_id, "parent_candidate_id")
            if parent_candidate_id is not None
            else None
        ),
        extraction_method=extraction_method,
        extraction_version=extraction_version,
        raw_payload_bytes=bytes(raw_payload),
        claimed_ref=claimed_ref,
        claimed_kind=claimed_kind,
        claim_on_base=claim_on_base,
        claim_on_head=claim_on_head,
        prose_sha256=prose_hash,
        mode=mode,
        filename=filename,
        payload_bytes=bytes(payload),
        oracle_ref=oracle_ref,
        oracle_input=oracle_input,
        touches_paths=tuple(touches_paths),
        test_nodeids=tuple(test_nodeids),
        base_sha=base_sha,
        head_sha=head_sha,
        slot_id=_require_id(slot_id, "slot_id") if slot_id is not None else None,
    )
    cand.validate()
    return cand


@dataclass(frozen=True)
class UntrustedConversion:
    candidate: CanonicalCandidate
    dropped_authority_keys: tuple[str, ...]


def from_untrusted(
    descriptor: dict[str, Any],
    *,
    candidate_id: str,
    source_type: str,
    raw_payload: bytes,
    base_sha: str,
    head_sha: str,
    extraction_method: str,
    extraction_version: str,
    synthetic: bool,
    live: bool,
    paid_verified: bool,
    purchase_id: str | None = None,
    delivery_id: str | None = None,
    provider_id: str | None = None,
    slot_id: str | None = None,
) -> UntrustedConversion:
    """Convert an UNTRUSTED descriptor (provider/fixture JSON) into a canonical candidate.

    Only a fixed allowlist of descriptor fields is read. Authority-bearing keys
    (verdict, confidence, receipt, paid, live, synthetic, ...) are dropped and
    reported; they can never reach the record. The trust flags are supplied by
    the trusted caller, not read from the descriptor.
    """
    if not isinstance(descriptor, dict):
        raise CandidateError("descriptor must be a JSON object")
    dropped = tuple(sorted(k for k in descriptor if str(k).lower() in AUTHORITY_KEYS))

    cp = descriptor.get("claimed_property")
    if not isinstance(cp, dict):
        raise CandidateError("descriptor lacks claimed_property object")
    eb = descriptor.get("expected_behavior") or {}
    if not isinstance(eb, dict):
        raise CandidateError("expected_behavior must be an object")
    scope = descriptor.get("target_scope") or {}
    if not isinstance(scope, dict):
        raise CandidateError("target_scope must be an object")
    repro = descriptor.get("reproduction") or {}
    if not isinstance(repro, dict):
        raise CandidateError("reproduction must be an object")

    mode = str(repro.get("mode", MODE_PYTEST_FILE))
    prose = descriptor.get("prose")
    prose_bytes = prose.encode("utf-8") if isinstance(prose, str) else None

    def _state(v: Any) -> str:
        return v if isinstance(v, str) and v in CLAIM_STATES else "UNKNOWN"

    cand = build_candidate(
        candidate_id=candidate_id,
        source_type=source_type,
        raw_payload=raw_payload,
        extraction_method=extraction_method,
        extraction_version=extraction_version,
        claimed_ref=str(cp.get("ref", "")),
        claimed_kind=str(cp.get("kind", "")),
        base_sha=base_sha,
        head_sha=head_sha,
        mode=mode,
        payload=raw_payload if mode == MODE_PYTEST_FILE else None,
        filename=(str(repro["filename"]) if repro.get("filename") is not None else None),
        oracle_ref=(str(repro["oracle_ref"]) if repro.get("oracle_ref") is not None else None),
        oracle_input=(repro.get("input") if isinstance(repro.get("input"), dict) else None),
        claim_on_base=_state(eb.get("on_base")),
        claim_on_head=_state(eb.get("on_head")),
        prose=prose_bytes,
        touches_paths=[str(p) for p in (scope.get("touches_paths") or [])],
        test_nodeids=[str(p) for p in (scope.get("test_nodeids") or [])],
        purchase_id=purchase_id,
        delivery_id=delivery_id,
        provider_id=provider_id,
        slot_id=slot_id,
        synthetic=synthetic,
        live=live,
        paid_verified=paid_verified,
    )
    return UntrustedConversion(candidate=cand, dropped_authority_keys=dropped)
