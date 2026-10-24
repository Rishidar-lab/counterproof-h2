"""Canonical patch identity (spec §4).

The patch is identified by the raw bytes of a fixed git command run between two
commit SHAs. Because it is commit-to-commit, the working tree's cleanliness
cannot alter the identity — we record dirtiness for transparency but never let it
change the hash.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from counterproof.evidence.hashing import hash_bytes

# The exact, fixed diff command (flags matter and are part of the contract).
PATCH_DIFF_FLAGS: tuple[str, ...] = (
    "--binary",
    "--full-index",
    "--no-color",
    "--no-ext-diff",
    "--no-renames",
)


class GitError(RuntimeError):
    pass


def _git_text(repo: str | Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.quotePath=false", *args],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GitError(
            f"git {' '.join(args)} failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', 'replace').strip()}"
        )
    return proc.stdout.decode("utf-8", "replace")


def _git_bytes(repo: str | Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.quotePath=false", *args],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GitError(
            f"git {' '.join(args)} failed ({proc.returncode}): "
            f"{proc.stderr.decode('utf-8', 'replace').strip()}"
        )
    return proc.stdout


def resolve_commit(repo: str | Path, rev: str) -> str:
    """Resolve a revision to a full 40-hex commit SHA, or raise GitError."""
    out = _git_text(repo, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").strip()
    if len(out) != 40 or any(c not in "0123456789abcdef" for c in out):
        raise GitError(f"could not resolve {rev!r} to a commit SHA (got {out!r})")
    return out


def working_tree_dirty(repo: str | Path) -> bool:
    """True if the working tree or index has any changes (tracked or untracked)."""
    return bool(_git_text(repo, "status", "--porcelain").strip())


def patch_command(base_sha: str, head_sha: str) -> list[str]:
    """The exact argv (sans ``git -C <repo>``) used to produce the canonical patch."""
    return ["git", "diff", *PATCH_DIFF_FLAGS, base_sha, head_sha]


def _raw_patch(repo: str | Path, base_sha: str, head_sha: str) -> bytes:
    return _git_bytes(repo, "diff", *PATCH_DIFF_FLAGS, base_sha, head_sha)


def _changed_paths(repo: str | Path, base_sha: str, head_sha: str) -> list[tuple[str, str]]:
    """List of (status, path). ``-z`` avoids quoting/whitespace ambiguity.

    With ``--no-renames`` every record is STATUS\\0PATH\\0.
    """
    raw = _git_text(repo, "diff", "--name-status", "--no-renames", "-z", base_sha, head_sha)
    toks = [t for t in raw.split("\0") if t != ""]
    out: list[tuple[str, str]] = []
    for i in range(0, len(toks) - 1, 2):
        out.append((toks[i], toks[i + 1]))
    return out


def _stats(repo: str | Path, base_sha: str, head_sha: str) -> dict[str, int]:
    raw = _git_text(repo, "diff", "--numstat", "--no-renames", base_sha, head_sha)
    files = insertions = deletions = binary = 0
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add, dele = parts[0], parts[1]
        files += 1
        if add == "-" or dele == "-":
            binary += 1
        else:
            insertions += int(add)
            deletions += int(dele)
    return {
        "files_changed": files,
        "insertions": insertions,
        "deletions": deletions,
        "binary_files": binary,
    }


@dataclass(frozen=True)
class PatchIdentity:
    repository: str
    base_sha: str
    head_sha: str
    patch_command: list[str]
    patch_bytes: bytes
    patch_hash: str
    patch_stats: dict[str, int]
    changed_paths: list[tuple[str, str]] = field(default_factory=list)
    working_tree_dirty: bool = False

    def manifest_fragment(self) -> dict[str, object]:
        """The JSON-serializable subset recorded in RUN_MANIFEST (no raw bytes)."""
        return {
            "base_sha": self.base_sha,
            "head_sha": self.head_sha,
            "patch_command": self.patch_command,
            "patch_hash": self.patch_hash,
            "patch_stats": self.patch_stats,
            "changed_paths": [{"status": s, "path": p} for s, p in self.changed_paths],
            "working_tree_dirty": self.working_tree_dirty,
        }


def compute_patch_identity(repo: str | Path, base: str, head: str) -> PatchIdentity:
    """Compute the full, hashable patch identity between two revisions."""
    base_sha = resolve_commit(repo, base)
    head_sha = resolve_commit(repo, head)
    raw = _raw_patch(repo, base_sha, head_sha)
    return PatchIdentity(
        repository=str(repo),
        base_sha=base_sha,
        head_sha=head_sha,
        patch_command=patch_command(base_sha, head_sha),
        patch_bytes=raw,
        patch_hash=hash_bytes(raw),
        patch_stats=_stats(repo, base_sha, head_sha),
        changed_paths=_changed_paths(repo, base_sha, head_sha),
        working_tree_dirty=working_tree_dirty(repo),
    )
