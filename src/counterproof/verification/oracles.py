"""Trusted property oracles pinned at BASE (ARCHITECTURE_SPEC §10; F1 Tasks 3, 9).

Property binding is necessary in addition to reproduction. A candidate may name
a real security invariant and then test something else; naming is not proof.
This module resolves a candidate's claimed property against the repository's
trusted registry **as committed at BASE** (not HEAD — HEAD cannot install a new
authoritative oracle for its own judgement) and, where the registry pins an
executable oracle, loads the oracle's exact bytes from the BASE commit.

Three binding sources:

* ``REGISTRY_BASE`` — the registry at BASE defines the property. If the entry
  also pins an ``oracle`` file (``ORACLE_INPUT`` mode), the oracle bytes are
  read from BASE and will be the SAME bytes executed on both sides; the
  candidate contributes only structured input. Blocking follows the registry
  kind.
* ``DOWNGRADED`` — the claimed ref is unknown to the BASE registry; it can
  never block.
* ``DIAGNOSTIC`` — a ``PYTEST_FILE`` candidate. Per spec §10 an arbitrary
  purchased pytest differential is behavioural evidence (HOLD) until a trusted
  oracle confirms it, so a diagnostic binding is never blocking even if the
  named property is registered as blocking.

The registry format is the existing ``.counterproof/invariants.yaml``; an entry
may add::

    oracle:
      path: .counterproof/oracles/<name>.py       # relative, inside the repo
      input_schema: { ...JSON Schema for the candidate input... }
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.properties import _KIND_TO_REF, REGISTRY_RELPATH

SOURCE_REGISTRY_BASE = "REGISTRY_BASE"
SOURCE_DOWNGRADED = "DOWNGRADED"
SOURCE_DIAGNOSTIC = "DIAGNOSTIC"

MODE_PYTEST_FILE = "PYTEST_FILE"
MODE_ORACLE_INPUT = "ORACLE_INPUT"

MAX_ORACLE_BYTES = 256 * 1024
ORACLE_FILENAME = "cp_oracle_test.py"
ORACLE_INPUT_FILENAME = "cp_oracle_input.json"

_RELPATH = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]{0,511}$")


class OracleError(ValueError):
    """The oracle binding cannot be established (fails closed)."""


@dataclass(frozen=True)
class OracleEntry:
    ref: str
    kind: str
    description: str
    oracle_path: str | None
    input_schema: dict[str, Any] | None


def _safe_relpath(p: Any) -> str:
    if not isinstance(p, str) or not _RELPATH.match(p):
        raise OracleError(f"oracle path must be a bounded relative path, got {p!r}")
    parts = PurePosixPath(p).parts
    if p.startswith("/") or ".." in parts or "\\" in p or "//" in p:
        raise OracleError(f"unsafe oracle path {p!r}")
    if not p.endswith(".py"):
        raise OracleError(f"oracle must be a .py file, got {p!r}")
    return p


def parse_registry(raw: bytes) -> dict[str, OracleEntry]:
    """Parse the trusted registry bytes (the form captured in evidence)."""
    try:
        data = yaml.safe_load(raw.decode("utf-8")) or {}
    except Exception as exc:
        raise OracleError(f"registry is not valid YAML: {exc}") from exc
    props = data.get("properties", {}) if isinstance(data, dict) else {}
    if not isinstance(props, dict):
        raise OracleError("registry 'properties' must be a mapping")
    out: dict[str, OracleEntry] = {}
    for ref, spec in props.items():
        if not isinstance(spec, dict) or "kind" not in spec:
            continue
        oracle = spec.get("oracle")
        path: str | None = None
        schema: dict[str, Any] | None = None
        if oracle is not None:
            if not isinstance(oracle, dict):
                raise OracleError(f"property {ref!r}: oracle must be a mapping")
            path = _safe_relpath(oracle.get("path"))
            schema = oracle.get("input_schema")
            if schema is not None:
                if not isinstance(schema, dict):
                    raise OracleError(f"property {ref!r}: input_schema must be an object")
                try:
                    Draft202012Validator.check_schema(schema)
                except Exception as exc:
                    raise OracleError(f"property {ref!r}: invalid input_schema: {exc}") from exc
        out[str(ref)] = OracleEntry(
            ref=str(ref),
            kind=str(spec["kind"]),
            description=str(spec.get("description", "")),
            oracle_path=path,
            input_schema=schema,
        )
    return out


def _git_show(repo: str | Path, sha: str, relpath: str) -> bytes | None:
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{sha}:{relpath}"], capture_output=True, check=False
    )
    if proc.returncode != 0:
        return None
    return proc.stdout


@dataclass(frozen=True)
class BaseRegistry:
    """The trusted registry as committed at BASE, with its exact bytes."""

    pinned_sha: str
    raw: bytes | None
    entries: dict[str, OracleEntry]

    @property
    def registry_sha256(self) -> str | None:
        return hash_bytes(self.raw) if self.raw is not None else None


def load_base_registry(repo: str | Path, base_sha: str) -> BaseRegistry:
    raw = _git_show(repo, base_sha, REGISTRY_RELPATH)
    entries = parse_registry(raw) if raw is not None else {}
    return BaseRegistry(pinned_sha=base_sha, raw=raw, entries=entries)


@dataclass(frozen=True)
class OracleBinding:
    """How a candidate's claimed property is bound to trusted semantics."""

    ref: str
    requested_kind: str
    resolved_kind: str
    blocking: bool
    source: str  # REGISTRY_BASE | DOWNGRADED | DIAGNOSTIC
    mode: str  # PYTEST_FILE | ORACLE_INPUT
    pinned_sha: str | None
    registry_sha256: str | None
    oracle_bytes: bytes | None
    input_schema: dict[str, Any] | None

    @property
    def oracle_sha256(self) -> str | None:
        return hash_bytes(self.oracle_bytes) if self.oracle_bytes is not None else None

    def record(self) -> dict[str, Any]:
        return {
            "ref": self.ref,
            "kind": self.resolved_kind,
            "blocking": self.blocking,
            "source": self.source,
            "mode": self.mode,
            "oracle_sha256": self.oracle_sha256,
            "registry_sha256": self.registry_sha256,
            "pinned_sha": self.pinned_sha,
        }

    @property
    def binding_hash(self) -> str:
        return hash_json(self.record())

    def validate_input(self, oracle_input: dict[str, Any]) -> list[str]:
        """Validate a candidate's structured input against the oracle's declared schema."""
        if self.input_schema is None:
            return []
        v = Draft202012Validator(self.input_schema)
        return [
            "/".join(str(p) for p in e.absolute_path) + ": " + e.message
            for e in sorted(v.iter_errors(oracle_input), key=lambda e: list(e.absolute_path))
        ]


def bind(
    repo: str | Path,
    registry: BaseRegistry,
    *,
    claimed_ref: str,
    claimed_kind: str,
    mode: str,
    oracle_ref: str | None,
) -> OracleBinding:
    """Bind a candidate's claim to trusted BASE semantics. Never raises for an
    unknown property (downgrades); raises OracleError only for a corrupt
    registry/oracle that would otherwise be silently misread."""
    if mode == MODE_PYTEST_FILE:
        entry = registry.entries.get(claimed_ref)
        resolved_kind = (
            _KIND_TO_REF.get(entry.kind, ("BEHAVIORAL_EXPECTATION", False))[0]
            if entry is not None
            else "BEHAVIORAL_EXPECTATION"
        )
        return OracleBinding(
            ref=claimed_ref,
            requested_kind=claimed_kind,
            resolved_kind=resolved_kind,
            blocking=False,  # diagnostic: a pytest differential is behavioural until an oracle confirms
            source=SOURCE_DIAGNOSTIC,
            mode=MODE_PYTEST_FILE,
            pinned_sha=registry.pinned_sha,
            registry_sha256=registry.registry_sha256,
            oracle_bytes=None,
            input_schema=None,
        )

    if mode != MODE_ORACLE_INPUT:
        raise OracleError(f"unknown reproduction mode {mode!r}")
    ref = oracle_ref if oracle_ref is not None else claimed_ref
    entry = registry.entries.get(ref)
    if entry is None or entry.oracle_path is None:
        # The candidate asked for an oracle the BASE registry does not pin.
        return OracleBinding(
            ref=ref,
            requested_kind=claimed_kind,
            resolved_kind="BEHAVIORAL_EXPECTATION",
            blocking=False,
            source=SOURCE_DOWNGRADED,
            mode=MODE_ORACLE_INPUT,
            pinned_sha=registry.pinned_sha,
            registry_sha256=registry.registry_sha256,
            oracle_bytes=None,
            input_schema=None,
        )
    oracle_bytes = _git_show(repo, registry.pinned_sha, entry.oracle_path)
    if oracle_bytes is None:
        raise OracleError(
            f"registry at {registry.pinned_sha} pins oracle {entry.oracle_path!r} "
            "but that file is absent from the BASE commit"
        )
    if len(oracle_bytes) > MAX_ORACLE_BYTES:
        raise OracleError("oracle file exceeds the size bound")
    resolved_kind, blocking = _KIND_TO_REF.get(entry.kind, ("BEHAVIORAL_EXPECTATION", False))
    return OracleBinding(
        ref=ref,
        requested_kind=claimed_kind,
        resolved_kind=resolved_kind,
        blocking=blocking,
        source=SOURCE_REGISTRY_BASE,
        mode=MODE_ORACLE_INPUT,
        pinned_sha=registry.pinned_sha,
        registry_sha256=registry.registry_sha256,
        oracle_bytes=oracle_bytes,
        input_schema=entry.input_schema,
    )
