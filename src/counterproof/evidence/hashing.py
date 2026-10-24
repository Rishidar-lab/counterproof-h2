"""Evidence hashing contract (spec §3).

Two and only two ways to hash:

  * ``hash_json(obj)``  — canonicalize with RFC 8785 (JCS), then SHA-256.
    Use ONLY for structured artifacts that Counterproof itself owns and emits.
    JCS makes the hash invariant to key order and insignificant whitespace, and
    sensitive to any semantic value change.

  * ``hash_bytes(b)`` / ``hash_file(p)`` — SHA-256 of the raw bytes exactly as
    stored. Use for everything untrusted or externally produced: provider/fixture
    responses, stdout, stderr, diffs, candidate payloads. These bytes are NEVER
    normalized before hashing.

Hash notation is fixed as ``sha256:<lowercase hex>``.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Final

import rfc8785

SHA256_PREFIX: Final = "sha256:"
_HEX64: Final = frozenset("0123456789abcdef")


def canonical_json_bytes(obj: Any) -> bytes:
    """Return the RFC 8785 (JCS) canonical UTF-8 serialization of ``obj``.

    Raises ``ValueError`` for input JCS cannot canonicalize (e.g. NaN, Infinity,
    non-JSON types). We fail closed rather than emit a non-canonical artifact.
    """
    try:
        return rfc8785.dumps(obj)
    except Exception as exc:  # rfc8785 raises its own types; normalize to ValueError
        raise ValueError(f"value is not JCS-canonicalizable: {exc}") from exc


def _digest(b: bytes) -> str:
    return SHA256_PREFIX + hashlib.sha256(b).hexdigest()


def hash_bytes(b: bytes) -> str:
    """SHA-256 of raw bytes, exactly as given. No normalization."""
    if not isinstance(b, bytes | bytearray):
        raise TypeError(f"hash_bytes expects bytes, got {type(b).__name__}")
    return _digest(bytes(b))


def hash_json(obj: Any) -> str:
    """SHA-256 of the JCS-canonical form of a JSON-compatible object."""
    return _digest(canonical_json_bytes(obj))


def hash_file(path: str | Path) -> str:
    """SHA-256 of a file's raw bytes, streamed."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return SHA256_PREFIX + h.hexdigest()


def is_hash(value: object) -> bool:
    """True iff ``value`` is a well-formed ``sha256:<64 lowercase hex>`` string."""
    if not isinstance(value, str) or not value.startswith(SHA256_PREFIX):
        return False
    hexpart = value[len(SHA256_PREFIX) :]
    return len(hexpart) == 64 and all(c in _HEX64 for c in hexpart)


def verify_json(obj: Any, expected: str) -> bool:
    """True iff ``hash_json(obj)`` equals ``expected`` (constant-shape compare)."""
    return is_hash(expected) and hash_json(obj) == expected


def verify_bytes(b: bytes, expected: str) -> bool:
    return is_hash(expected) and hash_bytes(b) == expected
