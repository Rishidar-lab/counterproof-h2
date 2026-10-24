"""Candidate validation (spec §8): schema conformance + Phase-1 semantics."""

from __future__ import annotations

from dataclasses import dataclass

from counterproof.candidates.model import Candidate
from counterproof.schemas.validation import iter_errors


@dataclass(frozen=True)
class ValidationResult:
    schema_valid: bool
    in_scope: bool
    notes: list[str]


def validate_candidate(candidate: Candidate) -> ValidationResult:
    notes: list[str] = []
    errors = iter_errors("candidate", candidate.to_artifact())
    schema_valid = not errors
    if errors:
        notes.extend(f"schema: {e}" for e in errors)

    in_scope = True
    if candidate.adapter != "mock":
        in_scope = False
        notes.append(f"adapter {candidate.adapter!r} is not supported in Phase 1 (mock only)")
    if candidate.artifact_type != "PYTEST_FILE":
        in_scope = False
        notes.append(f"artifact_type {candidate.artifact_type!r} unsupported (PYTEST_FILE only)")
    if not candidate.payload_bytes.strip():
        in_scope = False
        notes.append("empty payload")

    return ValidationResult(schema_valid=schema_valid, in_scope=in_scope, notes=notes)
