"""V2 schema dispatch and strict JSON (ARCHITECTURE_SPEC §4)."""

from __future__ import annotations

import pytest

from counterproof.schemas.loader import SCHEMA_NAMES, SCHEMA_NAMES_V2, load_schema
from counterproof.schemas.validation import StrictJSONError, loads_strict


def test_v1_names_are_unchanged_and_v2_is_explicitly_dispatched():
    assert SCHEMA_NAMES == (
        "run-manifest",
        "risk-decision",
        "candidate",
        "reproduction",
        "local-check",
        "verdict",
        "evidence-index",
    )
    for name in SCHEMA_NAMES_V2:
        s = load_schema(name, "2")
        assert s["additionalProperties"] is False
        assert s["properties"]["schema_version"] == {"const": "2"}
    # same name, different version -> different schema; no guessing
    assert load_schema("candidate", "1") is not load_schema("candidate", "2")
    assert load_schema("candidate", "1")["properties"]["schema_version"] == {"const": "1"}


def test_unknown_version_or_name_fails_closed():
    with pytest.raises(KeyError):
        load_schema("candidate", "3")
    with pytest.raises(KeyError):
        load_schema("run-context", "1")
    with pytest.raises(KeyError):
        load_schema("nonexistent", "2")


def test_strict_json_rejects_duplicates_nonfinite_and_depth():
    assert loads_strict(b'{"a": 1, "b": [true, null]}') == {"a": 1, "b": [True, None]}
    with pytest.raises(StrictJSONError):
        loads_strict(b'{"a": 1, "a": 2}')
    with pytest.raises(StrictJSONError):
        loads_strict(b'{"a": NaN}')
    with pytest.raises(StrictJSONError):
        loads_strict(b'{"a": Infinity}')
    with pytest.raises(StrictJSONError):
        loads_strict(b"[" * 40 + b"]" * 40)
    with pytest.raises(StrictJSONError):
        loads_strict(b"\xff\xfe")
    with pytest.raises(StrictJSONError):
        loads_strict(b"{not json")
