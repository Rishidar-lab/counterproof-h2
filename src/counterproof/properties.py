"""Trusted repository property registry (spec §13).

Blocking properties are defined ONLY by the repository, in
``.counterproof/invariants.yaml``. A candidate cannot make itself blocking by
naming a property: an unknown ref is downgraded to BEHAVIORAL_EXPECTATION. The
registry is trusted project config; a patch touching ``.counterproof/`` trips
``gate_modified`` and therefore HOLD.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

# registry kind -> (claimed-ref form, is-blocking)
_KIND_TO_REF = {
    "INVARIANT": ("INVARIANT_REF", True),
    "SECURITY_PROPERTY": ("SECURITY_PROPERTY_REF", True),
    "EXISTING_TEST": ("EXISTING_TEST_REF", True),
    "BEHAVIORAL_EXPECTATION": ("BEHAVIORAL_EXPECTATION", False),
}
REGISTRY_RELPATH = ".counterproof/invariants.yaml"


@dataclass(frozen=True)
class PropertyResolution:
    ref: str
    requested_kind: str
    resolved_kind: str
    blocking: bool
    source: str  # REGISTRY | DOWNGRADED | NONE


def load_registry_from_bytes(raw: bytes) -> dict[str, dict[str, Any]]:
    """Parse a registry from raw bytes (the form captured in an evidence bundle)."""
    data = yaml.safe_load(raw.decode("utf-8")) or {}
    props = data.get("properties", {}) if isinstance(data, dict) else {}
    out: dict[str, dict[str, Any]] = {}
    for ref, spec in props.items():
        if isinstance(spec, dict) and "kind" in spec:
            out[str(ref)] = {
                "kind": str(spec["kind"]),
                "description": str(spec.get("description", "")),
            }
    return out


def load_registry_at(repo: str | Path, sha: str) -> tuple[dict[str, dict[str, Any]], bytes | None]:
    """Load the registry **from a commit**, returning (parsed, raw bytes).

    Reading from the commit rather than the working tree matters: the registry
    decides whether a reproduced differential is blocking, so an uncommitted edit
    must not be able to weaken (or strengthen) that decision. The raw bytes are
    returned so the run can place them in the evidence bundle, where the offline
    verifier re-resolves every property against them.
    """
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{sha}:{REGISTRY_RELPATH}"], capture_output=True
    )
    if proc.returncode != 0:
        return {}, None
    return load_registry_from_bytes(proc.stdout), proc.stdout


def load_registry(repo: str | Path) -> dict[str, dict[str, Any]]:
    """Load the registry from the WORKING TREE.

    Convenience for tooling/tests only. The gate uses ``load_registry_at`` so the
    registry is pinned to the commit under evaluation.
    """
    path = Path(repo) / REGISTRY_RELPATH
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    props = data.get("properties", {})
    out: dict[str, dict[str, Any]] = {}
    for ref, spec in props.items():
        if isinstance(spec, dict) and "kind" in spec:
            out[str(ref)] = {
                "kind": str(spec["kind"]),
                "description": str(spec.get("description", "")),
            }
    return out


def resolve(
    registry: dict[str, dict[str, Any]], claimed_ref: str, claimed_kind: str
) -> PropertyResolution:
    """Resolve a candidate's claimed property against the trusted registry."""
    entry = registry.get(claimed_ref)
    if entry is None:
        # Unknown ref: downgrade to behavioral expectation (never blocking).
        return PropertyResolution(
            ref=claimed_ref,
            requested_kind=claimed_kind,
            resolved_kind="BEHAVIORAL_EXPECTATION",
            blocking=False,
            source="DOWNGRADED",
        )
    resolved_kind, blocking = _KIND_TO_REF.get(entry["kind"], ("BEHAVIORAL_EXPECTATION", False))
    return PropertyResolution(
        ref=claimed_ref,
        requested_kind=claimed_kind,
        resolved_kind=resolved_kind,
        blocking=blocking,
        source="REGISTRY",
    )
