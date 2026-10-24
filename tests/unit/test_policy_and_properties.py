"""Policy loading/hashing (spec §6) and the trusted property registry (spec §13)."""

from __future__ import annotations

import pytest
import yaml

from counterproof.policy.loader import PolicyError, load_policy
from counterproof.properties import load_registry, resolve

# ------------------------------------------------------------------ policy


def test_policy_loads_with_expected_shape(policy):
    assert policy.name == "default"
    assert policy.version == "v1"
    assert policy.default_tier == "MEDIUM"
    assert policy.procurement["LOW"].required is False
    assert policy.procurement["MEDIUM"].required is True
    assert policy.procurement["HIGH"].min_provider_diversity == 2
    assert policy.local_checks["pytest"].required is True
    assert policy.local_checks["pytest"].on_fail == "REJECT"
    assert policy.hashref() == {"name": "default", "version": "v1", "hash": policy.semantic_hash}


def test_policy_semantic_hash_is_formatting_independent(tmp_path, policy):
    """Reserialized with different YAML formatting -> identical semantic hash."""
    reserialized = tmp_path / "p.yaml"
    reserialized.write_text(yaml.safe_dump(policy.raw, default_flow_style=True, sort_keys=False))
    assert load_policy(reserialized).semantic_hash == policy.semantic_hash


def test_policy_semantic_hash_changes_when_semantics_change(tmp_path, policy):
    raw = yaml.safe_load(yaml.safe_dump(policy.raw))
    raw["procurement"]["HIGH"]["min_candidates"] = 99
    p = tmp_path / "p.yaml"
    p.write_text(yaml.safe_dump(raw))
    assert load_policy(p).semantic_hash != policy.semantic_hash


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.pop("rules"),
        lambda r: r.pop("procurement"),
        lambda r: r.pop("gate_paths"),
        lambda r: r.update(default_tier="NUCLEAR"),
        lambda r: r["rules"][0].update(tier="SEVERE"),
        lambda r: r["rules"][0].update(patterns="not-a-list"),
        lambda r: r["local_checks"]["pytest"].update(on_fail="IGNORE"),
        lambda r: r["procurement"].pop("HIGH"),
    ],
)
def test_malformed_policy_is_rejected(tmp_path, policy, mutate):
    raw = yaml.safe_load(yaml.safe_dump(policy.raw))
    mutate(raw)
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(raw))
    with pytest.raises(PolicyError):
        load_policy(p)


# ------------------------------------------------- property registry


@pytest.fixture
def registry(tmp_path):
    (tmp_path / ".counterproof").mkdir()
    (tmp_path / ".counterproof" / "invariants.yaml").write_text(
        """
properties:
  AUTH_NO_ANONYMOUS_WRITE:
    kind: SECURITY_PROPERTY
    description: anonymous may not write
  PAYMENT_TOTAL_CONSERVATION:
    kind: INVARIANT
    description: totals are conserved
  LEGACY_SUITE:
    kind: EXISTING_TEST
    description: an existing test
  SOFT_EXPECTATION:
    kind: BEHAVIORAL_EXPECTATION
    description: merely expected
"""
    )
    return load_registry(tmp_path)


def test_registry_loads_declared_properties(registry):
    assert set(registry) == {
        "AUTH_NO_ANONYMOUS_WRITE",
        "PAYMENT_TOTAL_CONSERVATION",
        "LEGACY_SUITE",
        "SOFT_EXPECTATION",
    }


def test_missing_registry_is_empty(tmp_path):
    assert load_registry(tmp_path) == {}


@pytest.mark.parametrize(
    ("ref", "resolved_kind", "blocking"),
    [
        ("AUTH_NO_ANONYMOUS_WRITE", "SECURITY_PROPERTY_REF", True),
        ("PAYMENT_TOTAL_CONSERVATION", "INVARIANT_REF", True),
        ("LEGACY_SUITE", "EXISTING_TEST_REF", True),
        ("SOFT_EXPECTATION", "BEHAVIORAL_EXPECTATION", False),
    ],
)
def test_registered_refs_resolve_from_the_registry(registry, ref, resolved_kind, blocking):
    r = resolve(registry, ref, "SECURITY_PROPERTY_REF")
    assert r.source == "REGISTRY"
    assert r.resolved_kind == resolved_kind
    assert r.blocking is blocking


def test_unknown_ref_is_downgraded_and_never_blocking(registry):
    r = resolve(registry, "I_JUST_MADE_THIS_UP", "SECURITY_PROPERTY_REF")
    assert r.source == "DOWNGRADED"
    assert r.resolved_kind == "BEHAVIORAL_EXPECTATION"
    assert r.blocking is False


def test_a_candidate_cannot_mint_a_blocking_invariant_by_naming_one(registry):
    """The registry's kind governs; the candidate's claim does not."""
    # claims the strongest kind for a property the repo declared merely behavioral
    r = resolve(registry, "SOFT_EXPECTATION", "SECURITY_PROPERTY_REF")
    assert r.blocking is False
    # and for a ref that does not exist at all
    assert resolve({}, "ANYTHING", "INVARIANT_REF").blocking is False


def test_registry_entries_without_a_kind_are_ignored(tmp_path):
    (tmp_path / ".counterproof").mkdir()
    (tmp_path / ".counterproof" / "invariants.yaml").write_text(
        "properties:\n  BROKEN:\n    description: no kind field\n"
    )
    assert load_registry(tmp_path) == {}


# ------------------------------- registry is pinned to the commit


def test_registry_is_read_from_the_commit_not_the_working_tree(demo_repo):
    """An uncommitted edit must not change what counts as blocking."""
    from pathlib import Path

    from counterproof.properties import load_registry, load_registry_at, resolve

    parsed, raw = load_registry_at(demo_repo["path"], demo_repo["head"])
    assert raw is not None
    assert resolve(parsed, "AUTH_NO_ANONYMOUS_WRITE", "SECURITY_PROPERTY_REF").blocking is True

    registry_file = Path(demo_repo["path"]) / ".counterproof" / "invariants.yaml"
    original = registry_file.read_text()
    try:
        registry_file.write_text(
            "properties:\n  SMUGGLED_IN:\n    kind: SECURITY_PROPERTY\n    description: uncommitted\n"
        )
        # the working-tree reader sees the edit...
        assert "SMUGGLED_IN" in load_registry(demo_repo["path"])
        # ...but the commit-pinned reader the gate uses does not
        pinned, _raw = load_registry_at(demo_repo["path"], demo_repo["head"])
        assert "SMUGGLED_IN" not in pinned
        assert resolve(pinned, "SMUGGLED_IN", "SECURITY_PROPERTY_REF").blocking is False
    finally:
        registry_file.write_text(original)


def test_missing_registry_at_a_commit_returns_no_bytes(tmp_path):
    import subprocess

    from counterproof.properties import load_registry_at

    d = tmp_path / "norepo"
    d.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@t.t"], ["config", "user.name", "t"]):
        subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True)
    (d / "a.py").write_text("x = 1\n")
    subprocess.run(["git", "-C", str(d), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(d), "commit", "-q", "-m", "c"], check=True, capture_output=True
    )
    sha = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )

    parsed, raw = load_registry_at(d, sha)
    assert parsed == {} and raw is None
