"""Canonical patch identity (spec §4)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from counterproof.identity.patch import (
    PATCH_DIFF_FLAGS,
    GitError,
    compute_patch_identity,
    patch_command,
    resolve_commit,
    working_tree_dirty,
)


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "r"
    d.mkdir()
    _git(d, "init", "-q")
    _git(d, "config", "user.email", "t@t.t")
    _git(d, "config", "user.name", "t")
    (d / "m.py").write_text("def f():\n    return 1\n")
    _git(d, "add", "-A")
    _git(d, "commit", "-q", "-m", "base")
    base = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    (d / "m.py").write_text("def f():\n    return 2\n")
    (d / "blob.bin").write_bytes(b"\x00\x01\x02binary\xff")
    _git(d, "add", "-A")
    _git(d, "commit", "-q", "-m", "head")
    head = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    return {"path": str(d), "base": base, "head": head}


def test_patch_command_uses_the_exact_canonical_flags():
    cmd = patch_command("a" * 40, "b" * 40)
    assert cmd[:2] == ["git", "diff"]
    assert tuple(cmd[2:-2]) == PATCH_DIFF_FLAGS
    assert PATCH_DIFF_FLAGS == (
        "--binary",
        "--full-index",
        "--no-color",
        "--no-ext-diff",
        "--no-renames",
    )


def test_same_base_head_gives_same_patch_hash(repo):
    a = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    b = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    assert a.patch_hash == b.patch_hash
    assert a.patch_bytes == b.patch_bytes


def test_short_sha_resolves_to_the_same_identity(repo):
    full = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    short = compute_patch_identity(repo["path"], repo["base"][:8], repo["head"][:8])
    assert short.patch_hash == full.patch_hash
    assert short.base_sha == repo["base"]


def test_changed_patch_changes_hash(repo):
    before = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    (Path(repo["path"]) / "m.py").write_text("def f():\n    return 3\n")
    _git(repo["path"], "add", "-A")
    _git(repo["path"], "commit", "-q", "-m", "head2")
    head2 = (
        subprocess.run(["git", "-C", repo["path"], "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    after = compute_patch_identity(repo["path"], repo["base"], head2)
    assert after.patch_hash != before.patch_hash


def test_binary_diff_is_captured(repo):
    patch = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    assert patch.patch_stats["binary_files"] == 1
    assert b"GIT binary patch" in patch.patch_bytes


def test_dirty_working_tree_does_not_alter_commit_based_identity(repo):
    clean = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    assert clean.working_tree_dirty is False

    path = Path(repo["path"])
    (path / "m.py").write_text("def f():\n    return 999  # uncommitted\n")
    (path / "untracked.txt").write_text("untracked")

    assert working_tree_dirty(repo["path"]) is True
    dirty = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    assert dirty.patch_hash == clean.patch_hash
    assert dirty.working_tree_dirty is True


def test_no_renames_reports_delete_plus_add(tmp_path):
    d = tmp_path / "rn"
    d.mkdir()
    _git(d, "init", "-q")
    _git(d, "config", "user.email", "t@t.t")
    _git(d, "config", "user.name", "t")
    (d / "old_name.py").write_text("x = 1\n" * 20)
    _git(d, "add", "-A")
    _git(d, "commit", "-q", "-m", "base")
    base = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )
    _git(d, "mv", "old_name.py", "new_name.py")
    _git(d, "commit", "-q", "-m", "rename")
    head = (
        subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True)
        .stdout.decode()
        .strip()
    )

    patch = compute_patch_identity(str(d), base, head)
    statuses = {s for s, _p in patch.changed_paths}
    paths = {p for _s, p in patch.changed_paths}
    # --no-renames => never a single R record; a delete and an add instead.
    assert "R" not in statuses
    assert paths == {"old_name.py", "new_name.py"}
    assert b"rename from" not in patch.patch_bytes


def test_unresolvable_revision_raises(repo):
    with pytest.raises(GitError):
        resolve_commit(repo["path"], "not-a-real-ref")


def test_changed_paths_and_stats(repo):
    patch = compute_patch_identity(repo["path"], repo["base"], repo["head"])
    assert patch.patch_stats["files_changed"] == 2
    assert dict(((p, s) for s, p in patch.changed_paths))["blob.bin"] == "A"
    assert dict(((p, s) for s, p in patch.changed_paths))["m.py"] == "M"
