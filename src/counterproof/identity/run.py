"""Run identity and RUN_MANIFEST construction (spec §4)."""

from __future__ import annotations

import platform
import secrets
import subprocess
from datetime import UTC, datetime
from typing import Any

from counterproof import PHASE, __version__
from counterproof.identity.patch import PatchIdentity
from counterproof.policy.loader import PolicyModel
from counterproof.schemas.validation import validate


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id() -> str:
    return f"cp-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(4)}"


def _tool_version(argv: list[str]) -> str | None:
    try:
        p = subprocess.run(argv, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    return p.stdout.decode("utf-8", "replace").strip().splitlines()[0] if p.stdout else None


def tool_versions() -> dict[str, str]:
    out: dict[str, str] = {}
    for key, argv in (
        ("git", ["git", "--version"]),
        ("docker", ["docker", "--version"]),
        ("bwrap", ["bwrap", "--version"]),
        ("tar", ["tar", "--version"]),
    ):
        v = _tool_version(argv)
        if v:
            out[key] = v
    return out


def environment_block(sandbox_backend: str) -> dict[str, Any]:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "sandbox_backend": sandbox_backend,
        "tool_versions": tool_versions(),
    }


def build_manifest(
    *,
    run_id: str,
    repository: str,
    patch: PatchIdentity,
    policy: PolicyModel,
    sandbox_backend: str,
    telegraph_enabled: bool,
    telegraph_adapter: str,
    started: str,
    finished: str | None,
    mode: str = "gate",
) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "schema_version": "1",
        "run_id": run_id,
        "counterproof_version": __version__,
        "phase": PHASE,
        "repository": repository,
        **patch.manifest_fragment(),
        "policy": policy.hashref(),
        "mode": mode,
        "telegraph_enabled": telegraph_enabled,
        "telegraph_adapter": telegraph_adapter,
        "environment": environment_block(sandbox_backend),
        "timestamps": {"started": started, "finished": finished},
    }
    validate("run-manifest", manifest)
    return manifest
