"""Schema enforcement fails closed (spec §5).

For every artifact schema: a known-good instance validates, and deliberately
mutating it — dropping a required field, adding an unexpected one, breaking an
enum or a hash format — must be rejected.
"""

from __future__ import annotations

import pytest

from counterproof.schemas.loader import SCHEMA_NAMES, load_schema
from counterproof.schemas.validation import (
    SchemaValidationError,
    is_valid,
    validate,
)

H = "sha256:" + "0" * 64
SHA_A = "a" * 40
SHA_B = "b" * 40
POLICY_REF = {"name": "default", "version": "v1", "hash": H}

RUN = {
    "index": 0,
    "outcome": "PASS",
    "origin": "NONE",
    "exit_code": 0,
    "duration_s": 0.1,
    "stdout_hash": H,
    "stderr_hash": H,
    "report_hash": None,
    "truncated": False,
    "memory_kb": None,
    "env_digest": H,
}

VALID: dict[str, dict] = {
    "run-manifest": {
        "schema_version": "1",
        "run_id": "cp-x",
        "counterproof_version": "0.1.0",
        "phase": "1",
        "repository": "/r",
        "base_sha": SHA_A,
        "head_sha": SHA_B,
        "patch_hash": H,
        "patch_command": ["git", "diff"],
        "patch_stats": {"files_changed": 1, "insertions": 1, "deletions": 0, "binary_files": 0},
        "changed_paths": [{"status": "M", "path": "a.py"}],
        "working_tree_dirty": False,
        "policy": POLICY_REF,
        "mode": "gate",
        "telegraph_enabled": False,
        "telegraph_adapter": "mock",
        "environment": {
            "python": "3.12.3",
            "platform": "linux",
            "sandbox_backend": "docker",
            "tool_versions": {"git": "2.43.0"},
        },
        "timestamps": {"started": "2026-10-24T00:00:00Z", "finished": "2026-10-24T00:00:01Z"},
    },
    "risk-decision": {
        "schema_version": "1",
        "tier": "HIGH",
        "reasons": ["risk tier = HIGH"],
        "triggers": [{"path": "a.py", "rule_id": "auth", "tier": "HIGH"}],
        "gate_modified": False,
        "gate_trigger_paths": [],
        "procurement": {
            "required": True,
            "reason": "x",
            "min_candidates": 2,
            "min_provider_diversity": 2,
        },
        "policy": POLICY_REF,
    },
    "candidate": {
        "schema_version": "1",
        "candidate_id": "c1",
        "adapter": "mock",
        "source": {
            "purchase_id": "MOCK-1",
            "attempt_id": None,
            "provider_label": "mock-alpha",
            "provider_diverse": True,
            "synthetic": True,
            "receipt": None,
        },
        "extraction": {"method": "fixture", "source_fixture": "f.json"},
        "claimed_property": {"ref": "R", "kind": "SECURITY_PROPERTY_REF"},
        "artifact_type": "PYTEST_FILE",
        "payload": {"filename": "t.py", "media_type": "text/x-python", "size": 10, "bytes_hash": H},
        "expected_behavior": {"on_base": "PASS", "on_head": "FAIL"},
        "target_scope": {"test_nodeids": [], "touches_paths": []},
    },
    "reproduction": {
        "schema_version": "1",
        "candidate_id": "c1",
        "classification": "NON_REPRODUCED",
        "preflight": {"passed": True, "findings": []},
        "validation": {"schema_valid": True, "in_scope": True, "notes": []},
        "base_runs": [RUN],
        "head_runs": [RUN],
        "differential": {
            "base_all_pass": True,
            "head_all_fail": False,
            "consistent": True,
            "reproduced": False,
        },
        "origin": "NONE",
        "property_resolution": {
            "ref": "R",
            "requested_kind": "SECURITY_PROPERTY_REF",
            "resolved_kind": "SECURITY_PROPERTY_REF",
            "blocking": True,
            "source": "REGISTRY",
        },
    },
    "local-check": {
        "schema_version": "1",
        "checks": [
            {
                "tool": "pytest",
                "required": True,
                "applicable": True,
                "status": "PASS",
                "head": {
                    "exit_code": 0,
                    "duration_s": 0.1,
                    "stdout_hash": H,
                    "stderr_hash": H,
                    "truncated": False,
                },
                "base": None,
                "note": "suite passed at head",
            }
        ],
    },
    "verdict": {
        "schema_version": "1",
        "verdict": "MERGE",
        "priority_reason": "x",
        "reasons": [{"code": "C", "detail": "d"}],
        "conditions": [],
        "inputs_digest": H,
        "policy": POLICY_REF,
        "evidence_index_hash": H,
        "statement": "s",
        "phase": "1",
        "bundle_class": "LOCAL_TEST",
    },
    "evidence-index": {
        "schema_version": "1",
        "run_id": "cp-x",
        "entries": [
            {
                "path": "a",
                "type": "t",
                "schema": None,
                "hash": H,
                "trust": "TRUSTED",
                "stage": "identity",
            }
        ],
        "counts": {"trusted": 1, "untrusted": 0, "total": 1},
    },
}


def test_every_declared_schema_loads_and_has_a_known_good_instance():
    assert set(VALID) == set(SCHEMA_NAMES)
    for name in SCHEMA_NAMES:
        assert load_schema(name)["$schema"].startswith("https://json-schema.org/draft/2020-12")
        validate(name, VALID[name])


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_dropping_any_required_field_fails_closed(name):
    schema = load_schema(name)
    for field in schema["required"]:
        mutated = {k: v for k, v in VALID[name].items() if k != field}
        assert not is_valid(name, mutated), f"{name}: dropping {field!r} was accepted"


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_unexpected_extra_field_is_rejected(name):
    mutated = dict(VALID[name])
    mutated["smuggled_field"] = "surprise"
    assert not is_valid(name, mutated)


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_wrong_schema_version_is_rejected(name):
    mutated = dict(VALID[name])
    mutated["schema_version"] = "2"
    assert not is_valid(name, mutated)


@pytest.mark.parametrize(
    ("name", "field", "bad"),
    [
        ("run-manifest", "base_sha", "not-a-sha"),
        ("run-manifest", "patch_hash", "md5:abc"),
        ("run-manifest", "telegraph_adapter", "telegraph-live"),
        ("run-manifest", "mode", "advisory"),
        ("risk-decision", "tier", "CRITICAL"),
        ("candidate", "adapter", "telegraph"),
        ("candidate", "artifact_type", "SHELL_SCRIPT"),
        ("reproduction", "classification", "REPRODUCED_MAYBE"),
        ("reproduction", "origin", "SOMEWHERE"),
        ("verdict", "verdict", "PROBABLY"),
        ("verdict", "bundle_class", "LIVE"),
        ("evidence-index", "counts", {"trusted": 1}),
    ],
)
def test_enum_and_format_violations_are_rejected(name, field, bad):
    mutated = dict(VALID[name])
    mutated[field] = bad
    assert not is_valid(name, mutated)


def test_candidate_cannot_declare_a_receipt_or_non_synthetic_source():
    # Phase 1: a candidate must be synthetic and receipt-free.
    for key, bad in (("receipt", {"tx": "0xdead"}), ("synthetic", False)):
        mutated = dict(VALID["candidate"])
        mutated["source"] = dict(mutated["source"])
        mutated["source"][key] = bad
        assert not is_valid("candidate", mutated)


def test_nested_run_result_requires_all_fields():
    for field in list(RUN):
        bad_run = {k: v for k, v in RUN.items() if k != field}
        mutated = dict(VALID["reproduction"])
        mutated["base_runs"] = [bad_run]
        assert not is_valid("reproduction", mutated), f"run missing {field!r} accepted"


def test_validate_raises_with_a_pointer():
    with pytest.raises(SchemaValidationError) as exc:
        validate("verdict", {"schema_version": "1"})
    assert "verdict" in str(exc.value)


def test_unknown_schema_name_raises():
    with pytest.raises(KeyError):
        load_schema("not-a-schema")
