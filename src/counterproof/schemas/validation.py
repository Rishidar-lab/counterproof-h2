"""Schema enforcement (spec §5): the same validators run on write and on verify.

No artifact may be emitted that would later fail verification, so the writer and
the verifier call ``validate()`` with the identical schema. Validation failures
raise ``SchemaValidationError`` with a precise JSON pointer.
"""

from __future__ import annotations

from functools import cache
from typing import Any

from jsonschema import Draft202012Validator

from counterproof.schemas.loader import load_schema


class SchemaValidationError(ValueError):
    """Raised when an instance does not conform to its schema."""


@cache
def _validator(name: str) -> Draft202012Validator:
    schema = load_schema(name)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def iter_errors(name: str, instance: Any) -> list[str]:
    """Return human-readable validation errors (empty list == valid)."""
    v = _validator(name)
    out: list[str] = []
    for err in sorted(v.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        loc = "/".join(str(p) for p in err.absolute_path) or "<root>"
        out.append(f"{loc}: {err.message}")
    return out


def is_valid(name: str, instance: Any) -> bool:
    return not iter_errors(name, instance)


def validate(name: str, instance: Any) -> None:
    """Raise SchemaValidationError if ``instance`` violates schema ``name``."""
    errors = iter_errors(name, instance)
    if errors:
        joined = "\n  ".join(errors)
        raise SchemaValidationError(f"{name} artifact invalid:\n  {joined}")
