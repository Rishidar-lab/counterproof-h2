"""RunContext (ARCHITECTURE_SPEC §4): the frozen inputs every verification record binds to.

``context_hash`` covers the identity of what is being verified and with what:
repository identity, exact BASE/HEAD commits and trees, raw patch hash, policy
hash, BASE registry hash, environment digest and verifier version. ``run_id``
and ``started_at`` are audit metadata and are excluded, so two equivalent runs
on the same inputs produce the same ``context_hash`` and therefore the same
evidence hashes (F1 Task 4).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from counterproof import __version__
from counterproof.evidence.hashing import hash_json, is_hash
from counterproof.identity.revision import RevisionIdentity
from counterproof.schemas.validation import validate

SCHEMA_ID = "cp-run-context-v2"


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class RunContext:
    run_id: str
    identity: RevisionIdentity
    patch_sha256: str
    policy_sha256: str | None
    registry_sha256: str | None
    environment_digest: str
    started_at: str
    verifier_version: str = __version__

    def __post_init__(self) -> None:
        for name, value in (
            ("patch_sha256", self.patch_sha256),
            ("environment_digest", self.environment_digest),
        ):
            if not is_hash(value):
                raise ValueError(f"{name} must be a sha256: hash, got {value!r}")
        for name, opt in (
            ("policy_sha256", self.policy_sha256),
            ("registry_sha256", self.registry_sha256),
        ):
            if opt is not None and not is_hash(opt):
                raise ValueError(f"{name} must be a sha256: hash or None, got {opt!r}")

    def binding(self) -> dict[str, Any]:
        """The exact fields the context hash is computed over."""
        return {
            "schema_id": SCHEMA_ID,
            **self.identity.canonical(),
            "patch_sha256": self.patch_sha256,
            "policy_sha256": self.policy_sha256,
            "registry_sha256": self.registry_sha256,
            "environment_digest": self.environment_digest,
            "verifier_version": self.verifier_version,
        }

    @property
    def context_hash(self) -> str:
        return hash_json(self.binding())

    @property
    def base_sha(self) -> str:
        return self.identity.base_sha

    @property
    def head_sha(self) -> str:
        return self.identity.head_sha

    def record(self) -> dict[str, Any]:
        ident = self.identity
        rec: dict[str, Any] = {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "run_id": self.run_id,
            "repository_id": ident.repository_id,
            "base_sha": ident.base_sha,
            "head_sha": ident.head_sha,
            "base_tree": ident.base_tree,
            "head_tree": ident.head_tree,
            "root_commits": list(ident.root_commits),
            "base_equals_head": ident.base_equals_head,
            "patch_sha256": self.patch_sha256,
            "policy_sha256": self.policy_sha256,
            "registry_sha256": self.registry_sha256,
            "environment_digest": self.environment_digest,
            "verifier_version": self.verifier_version,
            "worktree": {
                "head_sha": ident.worktree_head_sha,
                "dirty": ident.worktree_dirty,
                "detached": ident.worktree_detached,
            },
            "inputs": {"base_ref": ident.base_ref_input, "head_ref": ident.head_ref_input},
            "started_at": self.started_at,
            "context_hash": self.context_hash,
        }
        validate("run-context", rec, version="2")
        return rec
