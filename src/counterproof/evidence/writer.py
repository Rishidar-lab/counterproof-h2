"""Artifact writing with schema enforcement on write (spec §5, §16).

Structured artifacts are written as their RFC 8785 canonical bytes, so a file's
raw-byte hash is identical to its canonical JSON hash. That removes any ambiguity
about "which hash" an index entry refers to. Canonical JSON is single-line;
``counterproof inspect`` pretty-prints it for humans.

Nothing is written that would later fail verification: ``validate`` runs first.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes
from counterproof.schemas.validation import validate


def write_json_artifact(path: str | Path, schema: str | None, obj: Any) -> str:
    """Validate (if a schema is named), write canonical bytes, return the hash."""
    if schema is not None:
        validate(schema, obj)
    data = canonical_json_bytes(obj)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return hash_bytes(data)


def write_raw(path: str | Path, data: bytes) -> str:
    """Write raw bytes exactly as given and return their hash."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return hash_bytes(data)


def write_text(path: str | Path, text: str) -> str:
    return write_raw(path, text.encode("utf-8"))
