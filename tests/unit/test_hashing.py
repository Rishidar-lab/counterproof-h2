"""Evidence hashing contract (spec §3)."""

from __future__ import annotations

import json

import pytest

from counterproof.evidence.hashing import (
    SHA256_PREFIX,
    canonical_json_bytes,
    hash_bytes,
    hash_file,
    hash_json,
    is_hash,
    verify_bytes,
    verify_json,
)

NESTED = {"b": 1, "a": [1, 2, {"z": 9, "y": 8}], "c": {"k": "v"}}


def test_hash_notation_is_sha256_lowercase_hex():
    h = hash_json({"a": 1})
    assert h.startswith(SHA256_PREFIX)
    hexpart = h[len(SHA256_PREFIX) :]
    assert len(hexpart) == 64
    assert hexpart == hexpart.lower()
    assert is_hash(h)


def test_object_key_order_does_not_change_canonical_json_hash():
    reordered = {"c": {"k": "v"}, "a": [1, 2, {"y": 8, "z": 9}], "b": 1}
    assert hash_json(NESTED) == hash_json(reordered)


def test_whitespace_representation_does_not_change_canonical_json_hash():
    compact = json.loads(json.dumps(NESTED, separators=(",", ":")))
    pretty = json.loads(json.dumps(NESTED, indent=4))
    assert hash_json(compact) == hash_json(pretty) == hash_json(NESTED)


def test_changing_a_semantic_value_changes_the_hash():
    mutated = json.loads(json.dumps(NESTED))
    mutated["a"][2]["y"] = 7
    assert hash_json(mutated) != hash_json(NESTED)


def test_changing_one_byte_of_raw_evidence_changes_the_hash():
    assert hash_bytes(b"counterproof") != hash_bytes(b"counterprooe")
    assert hash_bytes(b"a" * 100) != hash_bytes(b"a" * 99 + b"b")


def test_raw_bytes_are_not_normalized():
    # Trailing whitespace / newline differences MUST change a raw hash, even
    # though they would not change a canonical-JSON hash.
    assert hash_bytes(b'{"a":1}') != hash_bytes(b'{"a":1}\n')


def test_canonical_json_is_rfc8785_shape():
    assert canonical_json_bytes({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_canonicalizable_values_fail_closed(bad):
    with pytest.raises(ValueError):
        hash_json({"x": bad})


def test_hash_bytes_rejects_non_bytes():
    with pytest.raises(TypeError):
        hash_bytes("a string")  # type: ignore[arg-type]


def test_hash_file_matches_hash_bytes(tmp_path):
    p = tmp_path / "blob.bin"
    data = bytes(range(256)) * 10
    p.write_bytes(data)
    assert hash_file(p) == hash_bytes(data)


def test_is_hash_rejects_malformed():
    assert not is_hash("sha256:zz")
    assert not is_hash("sha256:" + "A" * 64)  # uppercase
    assert not is_hash("md5:" + "a" * 64)
    assert not is_hash(None)


def test_verify_helpers():
    assert verify_json({"a": 1}, hash_json({"a": 1}))
    assert not verify_json({"a": 2}, hash_json({"a": 1}))
    assert verify_bytes(b"x", hash_bytes(b"x"))
    assert not verify_bytes(b"x", "sha256:" + "0" * 64)
