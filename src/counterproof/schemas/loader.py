"""Locate and load the canonical JSON Schemas (spec §5; V2 dispatch per ARCHITECTURE_SPEC §4).

Schemas live in the repo-root ``schemas/`` directory (the spec's layout). The
directory is resolved relative to this package, overridable with
``COUNTERPROOF_SCHEMA_DIR`` for installed/relocated use. We fail loudly if a
schema cannot be found rather than silently skipping validation.

Two schema families are dispatched EXPLICITLY by version string:

  * ``"1"`` — the existing v1 artifacts in ``schemas/`` (unchanged meaning).
  * ``"2"`` — the Season II records in ``schemas/v2/`` (ARCHITECTURE_SPEC §4).

There is no version guessing from artifact contents: the caller names the
version, and an unknown version or name fails closed with ``KeyError``.
"""

from __future__ import annotations

import json
import os
from functools import cache
from pathlib import Path
from typing import Any, Final

SCHEMA_NAMES: Final = (
    "run-manifest",
    "risk-decision",
    "candidate",
    "reproduction",
    "local-check",
    "verdict",
    "evidence-index",
)

# V2 records (kebab-case, ``.schema.json`` suffix, under ``schemas/v2/``).
SCHEMA_NAMES_V2: Final = (
    "run-context",
    "candidate",
    "reproduction-record",
    "reduction-record",
    "expansion-record",
    "evidence-node",
    "evidence-dag",
    "decision-core",
    "disposition",
)

SCHEMA_VERSIONS: Final = ("1", "2")


def schema_dir() -> Path:
    override = os.environ.get("COUNTERPROOF_SCHEMA_DIR")
    if override:
        d = Path(override)
        if not d.is_dir():
            raise FileNotFoundError(f"COUNTERPROOF_SCHEMA_DIR is not a directory: {d}")
        return d
    # src/counterproof/schemas/loader.py -> parents[3] == repo root
    candidate = Path(__file__).resolve().parents[3] / "schemas"
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError(
        f"could not locate schemas directory (looked at {candidate}); set COUNTERPROOF_SCHEMA_DIR"
    )


def _names_for(version: str) -> tuple[str, ...]:
    if version == "1":
        return SCHEMA_NAMES
    if version == "2":
        return SCHEMA_NAMES_V2
    raise KeyError(f"unknown schema version {version!r}; known: {', '.join(SCHEMA_VERSIONS)}")


@cache
def load_schema(name: str, version: str = "1") -> dict[str, Any]:
    known = _names_for(version)
    if name not in known:
        raise KeyError(f"unknown v{version} schema {name!r}; known: {', '.join(known)}")
    base = schema_dir() if version == "1" else schema_dir() / "v2"
    path = base / f"{name}.schema.json"
    with open(path, encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data
