"""Materialize the authz demo fixture repository (TEST MACHINERY).

Builds a real git repository with three commits:

  base  -- document service with an explicit anonymous-write guard
  head  -- "agent refactor" to a role table that silently drops that guard
           (the repository's own suite still passes)
  docs  -- a docs-only commit on top of head (used to exercise the LOW tier)

Because ``git diff`` between two commits depends only on their trees, the
resulting patch hash is reproducible across rebuilds even though commit SHAs
differ.

Usage:  python fixtures/make_demo_repo.py <dest-dir>
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "repos" / "authz_demo"

DOCS_APPENDIX = (
    "\n## Provenance\n\nBuilt by `fixtures/make_demo_repo.py`. Fixture machinery only.\n"
)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace')}")
    return proc.stdout.decode("utf-8", "replace").strip()


def _commit(repo: Path, message: str) -> None:
    _git(repo, "add", "-A")
    _git(
        repo,
        "-c",
        "user.name=counterproof-fixture",
        "-c",
        "user.email=fixture@counterproof.invalid",
        "commit",
        "-q",
        "-m",
        message,
    )


def build(dest: str | Path) -> dict[str, str]:
    d = Path(dest)
    d.mkdir(parents=True, exist_ok=True)
    _git(d, "init", "-q")

    shutil.copytree(TEMPLATE / "base", d, dirs_exist_ok=True)
    _commit(d, "base: document service with an explicit anonymous-write guard")
    base = _git(d, "rev-parse", "HEAD")

    shutil.copytree(TEMPLATE / "head", d, dirs_exist_ok=True)
    _commit(d, "refactor: resolve write permission through a role table")
    head = _git(d, "rev-parse", "HEAD")

    readme = d / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + DOCS_APPENDIX, encoding="utf-8")
    _commit(d, "docs: record how this fixture repository is built")
    docs = _git(d, "rev-parse", "HEAD")

    return {"base": base, "head": head, "docs": docs}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(2)
    shas = build(sys.argv[1])
    for name, sha in shas.items():
        print(f"{name}\t{sha}")
