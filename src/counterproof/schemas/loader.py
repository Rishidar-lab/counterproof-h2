"""Locate and load the canonical JSON Schemas (spec §5).

Schemas live in the repo-root ``schemas/`` directory (the spec's layout). The
directory is resolved relative to this package, overridable with
``COUNTERPROOF_SCHEMA_DIR`` for installed/relocated use. We fail loudly if a
schema cannot be found rather than silently skipping validation.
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


@cache
def load_schema(name: str) -> dict[str, Any]:
    if name not in SCHEMA_NAMES:
        raise KeyError(f"unknown schema {name!r}; known: {', '.join(SCHEMA_NAMES)}")
    path = schema_dir() / f"{name}.schema.json"
    with open(path, encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    return data
