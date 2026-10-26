"""Schema enforcement (spec §5): the same validators run on write and on verify.

No artifact may be emitted that would later fail verification, so the writer and
the verifier call ``validate()`` with the identical schema. Validation failures
raise ``SchemaValidationError`` with a precise JSON pointer.

V2 records (ARCHITECTURE_SPEC §4) additionally require strict JSON parsing:
duplicate keys are rejected rather than last-wins, and non-finite numbers are
rejected. Use ``loads_strict`` for any V2 artifact read back from bytes.
"""

from __future__ import annotations

import json
import math
from functools import cache
from typing import Any

from jsonschema import Draft202012Validator

from counterproof.schemas.loader import load_schema

MAX_JSON_DEPTH = 32


class SchemaValidationError(ValueError):
    """Raised when an instance does not conform to its schema."""


class StrictJSONError(ValueError):
    """Raised when bytes are not strict JSON (duplicate keys, non-finite, too deep)."""


@cache
def _validator(name: str, version: str = "1") -> Draft202012Validator:
    schema = load_schema(name, version)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def iter_errors(name: str, instance: Any, version: str = "1") -> list[str]:
    """Return human-readable validation errors (empty list == valid)."""
    v = _validator(name, version)
    out: list[str] = []
    for err in sorted(v.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        loc = "/".join(str(p) for p in err.absolute_path) or "<root>"
        out.append(f"{loc}: {err.message}")
    return out


def is_valid(name: str, instance: Any, version: str = "1") -> bool:
    return not iter_errors(name, instance, version)


def validate(name: str, instance: Any, version: str = "1") -> None:
    """Raise SchemaValidationError if ``instance`` violates schema ``name``."""
    errors = iter_errors(name, instance, version)
    if errors:
        joined = "\n  ".join(errors)
        raise SchemaValidationError(f"v{version} {name} artifact invalid:\n  {joined}")


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise StrictJSONError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def _reject_nonfinite(token: str) -> float:
    raise StrictJSONError(f"non-finite JSON number {token!r}")


def _depth(obj: Any, level: int = 0) -> int:
    if level > MAX_JSON_DEPTH:
        raise StrictJSONError(f"JSON nesting exceeds {MAX_JSON_DEPTH}")
    if isinstance(obj, dict):
        return max([level] + [_depth(v, level + 1) for v in obj.values()])
    if isinstance(obj, list):
        return max([level] + [_depth(v, level + 1) for v in obj])
    if isinstance(obj, float) and not math.isfinite(obj):
        raise StrictJSONError("non-finite float")
    return level


def loads_strict(data: bytes) -> Any:
    """Parse JSON bytes strictly: UTF-8, no duplicate keys, no NaN/Infinity, bounded depth."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise StrictJSONError(f"invalid UTF-8: {exc}") from exc
    try:
        obj = json.loads(
            text, object_pairs_hook=_reject_duplicates, parse_constant=_reject_nonfinite
        )
    except StrictJSONError:
        raise
    except (ValueError, RecursionError) as exc:
        raise StrictJSONError(f"invalid JSON: {exc}") from exc
    _depth(obj)
    return obj
