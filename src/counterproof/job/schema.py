"""Canonical Counterproof job record (Season II Phase 3).

One deterministic, auditable object describes *what was asked, what was bought,
what was executed and what was concluded*. It contains digests and safe fields
only — never a private key, never a usable signature.

``job_id`` is deterministic over the identity of the request (repository, exact
BASE/HEAD, claim, intent preference, profile, acquisition epoch) so that rerunning
the same job can be recognised instead of silently re-purchased.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.identity.run import utc_now_iso

SCHEMA = "cp-job-v1"

INPUT_CLAIM = "CLAIM"  # free-text software claim / bug report / security hypothesis
INPUT_PATCH = "PATCH"  # BASE..HEAD change under review
INPUT_FAILING_INPUT = "FAILING_INPUT"  # a concrete input claimed to break HEAD


@dataclass
class JobTarget:
    repo: str
    base_sha: str
    head_sha: str
    patch_hash: str | None = None
    registry_ref: str | None = None
    registry_sha256: str | None = None
    artifact_hashes: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "repo": self.repo,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "patch_hash": self.patch_hash,
            "registry_ref": self.registry_ref,
            "registry_sha256": self.registry_sha256,
            "artifact_hashes": dict(self.artifact_hashes),
        }


@dataclass
class JobConstraints:
    intent_preference: tuple[str, ...]
    profile_name: str
    profile_hash: str
    provider_pin: str | None = None
    per_call_cap_atomic: int = 0
    wallet_epoch_cap_atomic: int = 0
    max_purchases: int = 1
    sandbox: str = "auto"
    live: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "intent_preference": list(self.intent_preference),
            "profile_name": self.profile_name,
            "profile_hash": self.profile_hash,
            "provider_pin": self.provider_pin,
            "per_call_cap_atomic": self.per_call_cap_atomic,
            "wallet_epoch_cap_atomic": self.wallet_epoch_cap_atomic,
            "max_purchases": self.max_purchases,
            "sandbox": self.sandbox,
            "live": self.live,
        }


@dataclass
class Job:
    job_id: str
    created_at: str
    input_type: str
    claim: str
    normalized_claim: dict[str, Any]
    target: JobTarget
    constraints: JobConstraints
    acquisition_epoch: str
    telegraph: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "job_id": self.job_id,
            "created_at": self.created_at,
            "input_type": self.input_type,
            "claim": self.claim,
            "normalized_claim": self.normalized_claim,
            "target": self.target.as_dict(),
            "constraints": self.constraints.as_dict(),
            "acquisition_epoch": self.acquisition_epoch,
            "telegraph": self.telegraph,
            "verification": self.verification,
            "evidence": self.evidence,
        }

    def claim_hash(self) -> str:
        return hash_bytes(self.claim.encode())


def deterministic_job_id(
    *,
    repository_id: str,
    base_sha: str,
    head_sha: str,
    claim: str,
    input_type: str,
    intent_preference: tuple[str, ...],
    profile_hash: str,
    acquisition_epoch: str,
) -> str:
    h = hash_json(
        {
            "kind": "counterproof-job",
            "schema": SCHEMA,
            "value": {
                "repository_id": repository_id,
                "base_sha": base_sha,
                "head_sha": head_sha,
                "claim_sha256": hash_bytes(claim.encode()),
                "input_type": input_type,
                "intent_preference": list(intent_preference),
                "profile_hash": profile_hash,
                "acquisition_epoch": acquisition_epoch,
            },
        }
    )
    return "job-" + h.split(":", 1)[1][:16]


def new_job(
    *,
    repository_id: str,
    target: JobTarget,
    input_type: str,
    claim: str,
    normalized_claim: dict[str, Any],
    constraints: JobConstraints,
    acquisition_epoch: str,
) -> Job:
    job_id = deterministic_job_id(
        repository_id=repository_id,
        base_sha=target.base_sha,
        head_sha=target.head_sha,
        claim=claim,
        input_type=input_type,
        intent_preference=constraints.intent_preference,
        profile_hash=constraints.profile_hash,
        acquisition_epoch=acquisition_epoch,
    )
    return Job(
        job_id=job_id,
        created_at=utc_now_iso(),
        input_type=input_type,
        claim=claim,
        normalized_claim=normalized_claim,
        target=target,
        constraints=constraints,
        acquisition_epoch=acquisition_epoch,
    )


def normalize_claim(raw: str) -> dict[str, Any]:
    """Bounded, lossless-enough normalization. No model, no interpretation."""
    text = " ".join(raw.split())
    return {
        "text": text,
        "char_count": len(text),
        "sha256": hash_bytes(raw.encode()),
        "question": "Does this change introduce the behaviour a provider will propose "
        "as a counterexample, reproduced locally?",
    }
