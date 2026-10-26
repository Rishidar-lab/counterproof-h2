"""Exact repository-state identity (ARCHITECTURE_SPEC §4, §10; F1 Task 1).

The verifier must positively identify the BASE and HEAD states it tests, and the
evidence must stay bound to those states even if a branch moves, the worktree
is edited, or the caller later points at a different checkout.

Rules implemented here:

* A symbolic input (branch, tag, ``HEAD``, short SHA) is resolved ONCE to an
  immutable 40-hex commit SHA plus its tree SHA. Only those immutable values
  enter evidence. The original symbolic inputs are retained as metadata.
* Repository identity is captured two ways: the operator-supplied
  ``repository_id`` (a registered stable alias, per spec §8 — never a checkout
  path), and the observable, immutable set of root commits reachable from
  BASE/HEAD (``root_commits``). Two checkouts of the same project share root
  commits; an unrelated repository does not.
* Worktree state (its HEAD, dirtiness, detachment) is recorded for transparency
  and never enters the identity hash: snapshots are taken from commits, so a
  dirty tree cannot be read into a run (spec §10).
* ``check_binding`` re-examines a repository against a previously computed
  identity and reports every discrepancy as a finding code. It never "repairs"
  an identity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import hash_json
from counterproof.identity.patch import GitError, _git_text

_SHA1 = re.compile(r"^[0-9a-f]{40}$")
_REPO_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")

# binding finding codes
BASE_OBJECT_MISSING = "BASE_OBJECT_MISSING"
HEAD_OBJECT_MISSING = "HEAD_OBJECT_MISSING"
BASE_TREE_MISMATCH = "BASE_TREE_MISMATCH"
HEAD_TREE_MISMATCH = "HEAD_TREE_MISMATCH"
REPOSITORY_MISMATCH = "REPOSITORY_MISMATCH"
REPOSITORY_ID_MISMATCH = "REPOSITORY_ID_MISMATCH"
WORKTREE_MISMATCH = "WORKTREE_MISMATCH"
BASE_REF_MOVED = "BASE_REF_MOVED"
HEAD_REF_MOVED = "HEAD_REF_MOVED"
WORKTREE_DIRTY = "WORKTREE_DIRTY"


class RevisionError(ValueError):
    """A revision could not be positively identified."""


def _is_sha(value: str) -> bool:
    return bool(_SHA1.match(value))


def resolve_commit(repo: str | Path, rev: str) -> str:
    """Resolve ``rev`` to a full commit SHA; raise RevisionError otherwise.

    ``^{commit}`` peels annotated tags and rejects non-commit objects (trees,
    blobs). ``--end-of-options`` prevents a revision string from being parsed as
    a git option.
    """
    if not rev or rev.strip() != rev or rev.startswith("-"):
        raise RevisionError(f"invalid revision input {rev!r}")
    try:
        out = _git_text(
            repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}^{{commit}}"
        ).strip()
    except GitError as exc:
        raise RevisionError(f"cannot resolve {rev!r} to a commit: {exc}") from exc
    if not _is_sha(out):
        raise RevisionError(f"could not resolve {rev!r} to a commit SHA (got {out!r})")
    return out


def tree_of(repo: str | Path, commit_sha: str) -> str:
    if not _is_sha(commit_sha):
        raise RevisionError(f"not a commit SHA: {commit_sha!r}")
    try:
        out = _git_text(repo, "rev-parse", "--verify", "--quiet", f"{commit_sha}^{{tree}}").strip()
    except GitError as exc:
        raise RevisionError(f"cannot read tree of {commit_sha}: {exc}") from exc
    if not _is_sha(out):
        raise RevisionError(f"tree of {commit_sha} is not a SHA (got {out!r})")
    return out


def object_exists(repo: str | Path, commit_sha: str) -> bool:
    if not _is_sha(commit_sha):
        return False
    try:
        _git_text(repo, "cat-file", "-e", f"{commit_sha}^{{commit}}")
    except GitError:
        return False
    return True


def root_commits(repo: str | Path, *shas: str) -> tuple[str, ...]:
    """Sorted, unique root commits reachable from the given commits."""
    try:
        out = _git_text(repo, "rev-list", "--max-parents=0", *shas)
    except GitError as exc:
        raise RevisionError(f"cannot enumerate root commits: {exc}") from exc
    roots = sorted({ln.strip() for ln in out.splitlines() if _is_sha(ln.strip())})
    if not roots:
        raise RevisionError("no root commits reachable (empty history?)")
    return tuple(roots)


def worktree_toplevel(repo: str | Path) -> str:
    try:
        return _git_text(repo, "rev-parse", "--show-toplevel").strip()
    except GitError as exc:
        raise RevisionError(f"not a git worktree: {exc}") from exc


def _worktree_head(repo: str | Path) -> tuple[str | None, bool]:
    """(HEAD commit sha or None if unborn, detached?)."""
    try:
        sha = _git_text(repo, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").strip()
    except GitError:
        return None, False
    try:
        sym = _git_text(repo, "symbolic-ref", "--quiet", "HEAD").strip()
        detached = not sym
    except GitError:
        detached = True
    return (sha if _is_sha(sha) else None), detached


def _dirty(repo: str | Path) -> bool:
    return bool(_git_text(repo, "status", "--porcelain").strip())


@dataclass(frozen=True)
class RevisionIdentity:
    """Immutable identity of the exact BASE/HEAD states under verification."""

    repository_id: str
    base_sha: str
    head_sha: str
    base_tree: str
    head_tree: str
    root_commits: tuple[str, ...]
    base_ref_input: str
    head_ref_input: str
    worktree_toplevel: str
    worktree_head_sha: str | None
    worktree_dirty: bool
    worktree_detached: bool

    @property
    def base_equals_head(self) -> bool:
        return self.base_sha == self.head_sha

    def canonical(self) -> dict[str, Any]:
        """The fields that constitute identity. Worktree state and symbolic inputs
        are deliberately excluded: they are observations, not identity."""
        return {
            "repository_id": self.repository_id,
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "base_tree": self.base_tree,
            "head_tree": self.head_tree,
            "root_commits": list(self.root_commits),
        }

    @property
    def identity_hash(self) -> str:
        return hash_json(self.canonical())

    def record(self) -> dict[str, Any]:
        """Full JSON-serializable record (identity + observations)."""
        return {
            **self.canonical(),
            "base_equals_head": self.base_equals_head,
            "inputs": {"base_ref": self.base_ref_input, "head_ref": self.head_ref_input},
            "worktree": {
                "head_sha": self.worktree_head_sha,
                "dirty": self.worktree_dirty,
                "detached": self.worktree_detached,
            },
            "identity_hash": self.identity_hash,
        }


def identify(repo: str | Path, base: str, head: str, *, repository_id: str) -> RevisionIdentity:
    """Positively identify BASE/HEAD in ``repo`` and freeze their identity."""
    if not isinstance(repository_id, str) or not _REPO_ID.match(repository_id):
        raise RevisionError(f"repository_id must be bounded ASCII, got {repository_id!r}")
    toplevel = worktree_toplevel(repo)
    base_sha = resolve_commit(repo, base)
    head_sha = resolve_commit(repo, head)
    base_tree = tree_of(repo, base_sha)
    head_tree = tree_of(repo, head_sha)
    roots = root_commits(repo, base_sha, head_sha)
    wt_head, detached = _worktree_head(repo)
    return RevisionIdentity(
        repository_id=repository_id,
        base_sha=base_sha,
        head_sha=head_sha,
        base_tree=base_tree,
        head_tree=head_tree,
        root_commits=roots,
        base_ref_input=base,
        head_ref_input=head,
        worktree_toplevel=toplevel,
        worktree_head_sha=wt_head,
        worktree_dirty=_dirty(repo),
        worktree_detached=detached,
    )


def check_binding(
    repo: str | Path, identity: RevisionIdentity, *, repository_id: str | None = None
) -> list[str]:
    """Re-examine ``repo`` against a frozen identity; return finding codes (empty == bound).

    Findings never alter the identity. A moved branch is reported but does not
    change what was tested — evidence stays bound to the resolved SHAs. A
    different repository (root commits differ) or a different worktree of the
    same repository is reported explicitly.
    """
    findings: list[str] = []
    if repository_id is not None and repository_id != identity.repository_id:
        findings.append(REPOSITORY_ID_MISMATCH)

    try:
        toplevel = worktree_toplevel(repo)
    except RevisionError:
        return findings + [REPOSITORY_MISMATCH]
    if toplevel != identity.worktree_toplevel:
        findings.append(WORKTREE_MISMATCH)

    if not object_exists(repo, identity.base_sha):
        findings.append(BASE_OBJECT_MISSING)
    elif tree_of(repo, identity.base_sha) != identity.base_tree:
        findings.append(BASE_TREE_MISMATCH)
    if not object_exists(repo, identity.head_sha):
        findings.append(HEAD_OBJECT_MISSING)
    elif tree_of(repo, identity.head_sha) != identity.head_tree:
        findings.append(HEAD_TREE_MISMATCH)

    if BASE_OBJECT_MISSING not in findings and HEAD_OBJECT_MISSING not in findings:
        try:
            roots = root_commits(repo, identity.base_sha, identity.head_sha)
        except RevisionError:
            roots = ()
        if roots != identity.root_commits:
            findings.append(REPOSITORY_MISMATCH)
    else:
        # Cannot establish shared history without the objects; treat as a
        # repository mismatch rather than guessing.
        try:
            roots = root_commits(repo, "HEAD")
        except RevisionError:
            roots = ()
        if not set(roots) & set(identity.root_commits):
            findings.append(REPOSITORY_MISMATCH)

    # Symbolic inputs that no longer resolve to the bound SHAs: reported, not followed.
    for ref, bound, code in (
        (identity.base_ref_input, identity.base_sha, BASE_REF_MOVED),
        (identity.head_ref_input, identity.head_sha, HEAD_REF_MOVED),
    ):
        if _is_sha(ref):
            continue
        try:
            now = resolve_commit(repo, ref)
        except RevisionError:
            now = ""
        if now != bound:
            findings.append(code)

    try:
        if _dirty(repo):
            findings.append(WORKTREE_DIRTY)
    except GitError:
        pass
    return findings


BLOCKING_BINDING_FINDINGS = frozenset(
    {
        BASE_OBJECT_MISSING,
        HEAD_OBJECT_MISSING,
        BASE_TREE_MISMATCH,
        HEAD_TREE_MISMATCH,
        REPOSITORY_MISMATCH,
        REPOSITORY_ID_MISMATCH,
        WORKTREE_MISMATCH,
    }
)
"""Findings that mean the evidence cannot be attributed to the repository/worktree
at hand. ``*_REF_MOVED`` and ``WORKTREE_DIRTY`` are informational: the evidence
remains bound to the immutable SHAs it was computed from."""


def binding_blocks(findings: list[str]) -> bool:
    return any(f in BLOCKING_BINDING_FINDINGS for f in findings)
