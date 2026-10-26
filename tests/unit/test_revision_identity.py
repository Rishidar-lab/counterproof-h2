"""F1 Task 1 — exact revision identity and binding (ARCHITECTURE_SPEC §4, §10)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from tests.v2_helpers import git, make_repo

from counterproof.identity import revision as R


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path / "r")


def test_symbolic_refs_resolve_to_immutable_shas_and_trees(repo):
    ident = R.identify(repo["path"], "main~2", "main~1", repository_id="demo")
    assert ident.base_sha == repo["base"] and ident.head_sha == repo["head"]
    assert len(ident.base_tree) == 40 and len(ident.head_tree) == 40
    assert ident.base_tree != ident.head_tree
    assert ident.base_ref_input == "main~2" and ident.head_ref_input == "main~1"
    assert ident.root_commits == (repo["base"],)
    assert ident.base_equals_head is False
    rec = ident.record()
    assert rec["identity_hash"] == ident.identity_hash
    # the identity hash covers ONLY immutable identity, not the symbolic inputs
    again = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    assert again.identity_hash == ident.identity_hash


def test_identical_base_and_head_is_identified_and_flagged(repo):
    ident = R.identify(repo["path"], repo["head"], repo["head"], repository_id="demo")
    assert ident.base_equals_head is True
    assert ident.base_tree == ident.head_tree
    assert R.check_binding(repo["path"], ident) == []


@pytest.mark.parametrize("bad", ["does-not-exist", "deadbeef" * 5, "", " main", "--output=x"])
def test_missing_or_invalid_revision_fails_closed(repo, bad):
    with pytest.raises(R.RevisionError):
        R.identify(repo["path"], bad, repo["head"], repository_id="demo")


def test_non_commit_object_is_rejected(repo):
    tree = git(repo["path"], "rev-parse", f"{repo['head']}^{{tree}}")
    with pytest.raises(R.RevisionError):
        R.resolve_commit(repo["path"], tree)
    blob = git(repo["path"], "rev-parse", f"{repo['head']}:README.md")
    with pytest.raises(R.RevisionError):
        R.resolve_commit(repo["path"], blob)


def test_repository_id_must_be_bounded_ascii(repo):
    with pytest.raises(R.RevisionError):
        R.identify(repo["path"], repo["base"], repo["head"], repository_id="/home/x/checkout")
    with pytest.raises(R.RevisionError):
        R.identify(repo["path"], repo["base"], repo["head"], repository_id="")


def test_dirty_worktree_is_recorded_but_never_changes_identity(repo):
    clean = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    assert clean.worktree_dirty is False
    Path(repo["path"], "svc.py").write_text("# uncommitted edit\n")
    Path(repo["path"], "junk.txt").write_text("untracked\n")
    dirty = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    assert dirty.worktree_dirty is True
    assert dirty.identity_hash == clean.identity_hash
    assert dirty.canonical() == clean.canonical()
    findings = R.check_binding(repo["path"], clean)
    assert findings == [R.WORKTREE_DIRTY]
    assert R.binding_blocks(findings) is False


def test_branch_movement_after_identification_is_detected_not_followed(repo):
    git(repo["path"], "branch", "release-base", repo["base"])
    ident = R.identify(repo["path"], "release-base", "main", repository_id="demo")
    assert ident.base_sha == repo["base"] and ident.head_sha == repo["docs"]
    # the branch moves after verification began
    Path(repo["path"], "new.txt").write_text("x\n")
    git(repo["path"], "add", "-A")
    subprocess.run(
        [
            "git",
            "-C",
            repo["path"],
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t.t",
            "commit",
            "-qm",
            "m",
        ],
        check=True,
    )
    findings = R.check_binding(repo["path"], ident)
    assert R.HEAD_REF_MOVED in findings
    assert R.BASE_REF_MOVED not in findings
    # evidence stays bound to the SHA that was actually tested
    assert ident.head_sha == repo["docs"]
    assert R.binding_blocks(findings) is False  # informational: the SHA still exists


def test_repository_mismatch_is_detected(repo, tmp_path):
    ident = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    # a different project: its root commit differs, so no shared history
    other = make_repo(tmp_path / "other", with_oracle=False)
    assert other["base"] != repo["base"]
    findings = R.check_binding(other["path"], ident)
    assert R.REPOSITORY_MISMATCH in findings
    assert R.binding_blocks(findings) is True


def test_repository_id_mismatch_is_detected(repo):
    ident = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    findings = R.check_binding(repo["path"], ident, repository_id="other-project")
    assert R.REPOSITORY_ID_MISMATCH in findings
    assert R.binding_blocks(findings) is True


def test_worktree_mismatch_is_detected_for_a_second_worktree(repo, tmp_path):
    ident = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    wt = tmp_path / "wt2"
    git(repo["path"], "worktree", "add", "-q", str(wt), repo["head"])
    findings = R.check_binding(str(wt), ident)
    assert R.WORKTREE_MISMATCH in findings
    assert R.REPOSITORY_MISMATCH not in findings  # same history, different checkout
    assert R.binding_blocks(findings) is True


def test_missing_object_after_identification_is_detected(repo, tmp_path):
    ident = R.identify(repo["path"], repo["base"], repo["head"], repository_id="demo")
    # a shallow-ish clone that lacks the base commit object
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{repo['path']}", str(clone)],
        check=True,
        capture_output=True,
    )
    findings = R.check_binding(str(clone), ident)
    assert R.BASE_OBJECT_MISSING in findings
    assert R.binding_blocks(findings) is True
