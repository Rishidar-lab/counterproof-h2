"""Risk classification and glob matching (spec §6)."""

from __future__ import annotations

import pytest

from counterproof.risk.engine import classify
from counterproof.risk.rules import glob_match, tier_for_path
from counterproof.schemas.validation import validate


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [
        ("**/*.md", "README.md", True),
        ("**/*.md", "docs/a/b.md", True),
        ("**/*.md", "readme.md.py", False),
        ("docs/**", "docs/guide.md", True),
        ("docs/**", "docs/a/b/c.md", True),
        ("docs/**", "src/docs.py", False),
        ("docs/**", "docs", False),
        ("**/auth/**", "auth/x.py", True),
        ("**/auth/**", "a/b/auth/x.py", True),
        ("**/auth/**", "myauth/x.py", False),
        ("**/auth/**", "authx/y.py", False),
        ("**/*auth*.py", "app/auth.py", True),
        ("**/*auth*.py", "app/oauth_helper.py", True),
        ("**/*auth*.py", "app/service.py", False),
        ("**/pyproject.toml", "pyproject.toml", True),
        ("**/pyproject.toml", "sub/pyproject.toml", True),
        ("LICENSE*", "LICENSE", True),
        ("LICENSE*", "LICENSE.txt", True),
        ("LICENSE*", "src/LICENSE", False),
        (".counterproof/**", ".counterproof/invariants.yaml", True),
        ("a/**/b", "a/b", True),
        ("a/**/b", "a/x/y/b", True),
        ("?.py", "a.py", True),
        ("?.py", "ab.py", False),
        ("**/k8s/**", "deploy/k8s/svc.yaml", True),
    ],
)
def test_glob_match(pattern, path, expected):
    assert glob_match(pattern, path) is expected


@pytest.mark.parametrize(
    ("path", "tier"),
    [
        ("README.md", "LOW"),
        ("docs/guide.md", "LOW"),
        ("CHANGELOG.md", "LOW"),
        ("app/service.py", "MEDIUM"),  # unmatched -> default
        ("tests/test_thing.py", "MEDIUM"),
        ("app/auth.py", "HIGH"),
        ("app/authz/policy.py", "HIGH"),
        ("pyproject.toml", "HIGH"),  # dependency manifest
        ("requirements-dev.txt", "HIGH"),
        ("package-lock.json", "HIGH"),
        ("db/migrations/0001_init.py", "HIGH"),
        ("infra/main.tf", "HIGH"),
        ("Dockerfile", "HIGH"),
        (".github/workflows/ci.yml", "HIGH"),
        ("secrets/prod.key", "HIGH"),
        ("billing/charge.py", "HIGH"),
    ],
)
def test_tier_for_path(policy, path, tier):
    assert tier_for_path(policy, path)[0] == tier


def test_docs_only_change_is_low_and_needs_no_procurement(policy):
    d = classify(policy, ["README.md", "docs/a.md"])
    assert d["tier"] == "LOW"
    assert d["procurement"]["required"] is False
    assert d["gate_modified"] is False
    validate("risk-decision", d)


def test_auth_change_is_high_and_requires_procurement(policy):
    d = classify(policy, ["app/auth.py"])
    assert d["tier"] == "HIGH"
    assert d["procurement"]["required"] is True
    assert d["procurement"]["min_candidates"] >= 2
    assert d["procurement"]["min_provider_diversity"] >= 2
    assert "auth" in {t["rule_id"] for t in d["triggers"]}


def test_dependency_manifest_change_is_high(policy):
    assert classify(policy, ["pyproject.toml"])["tier"] == "HIGH"


def test_highest_tier_dominates_a_mixed_patch(policy):
    d = classify(policy, ["README.md", "app/service.py", "app/auth.py"])
    assert d["tier"] == "HIGH"
    # triggers only name the drivers at the final tier
    assert all(t["tier"] == "HIGH" for t in d["triggers"])


def test_ordinary_code_is_medium_and_still_requires_procurement(policy):
    d = classify(policy, ["app/service.py"])
    assert d["tier"] == "MEDIUM"
    assert d["procurement"]["required"] is True
    assert d["procurement"]["min_candidates"] == 1


@pytest.mark.parametrize(
    "path",
    [
        ".counterproof/invariants.yaml",
        "policies/default-v1.yaml",
        "src/counterproof/policy/verdict.py",
        "src/counterproof/verify/bundle.py",
        "src/counterproof/sandbox/runner.py",
    ],
)
def test_gate_modifying_paths_are_detected(policy, path):
    d = classify(policy, [path])
    assert d["gate_modified"] is True
    assert path in d["gate_trigger_paths"]


def test_non_gate_path_does_not_trip_gate_modified(policy):
    assert classify(policy, ["app/auth.py"])["gate_modified"] is False


def test_empty_changeset_is_low(policy):
    d = classify(policy, [])
    assert d["tier"] == "LOW"
    validate("risk-decision", d)


def test_decision_records_the_policy_hash(policy):
    d = classify(policy, ["app/auth.py"])
    assert d["policy"]["hash"] == policy.semantic_hash
