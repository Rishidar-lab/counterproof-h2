"""Shared sandbox workspace helpers: clean snapshots and harness plumbing.

Used by both the reproduction engine and the local-check runner so there is one
definition of "a clean snapshot of commit X" and one harness output parser.
``git archive`` is used deliberately: it exports the commit's tree only, so no
working-tree state can bleed into a run.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def git_snapshot(repo: str, sha: str, dest: str) -> None:
    """Extract the tree of ``sha`` into ``dest`` (no .git, no working-tree state)."""
    ar = subprocess.run(["git", "-C", repo, "archive", "--format=tar", sha], capture_output=True)
    if ar.returncode != 0:
        raise RuntimeError(f"git archive {sha} failed: {ar.stderr.decode('utf-8', 'replace')}")
    tar = subprocess.run(["tar", "-x", "-C", dest], input=ar.stdout, capture_output=True)
    if tar.returncode != 0:
        raise RuntimeError(f"tar extract failed: {tar.stderr.decode('utf-8', 'replace')}")


def parse_harness(stdout: bytes) -> dict[str, Any] | None:
    """Decode the single JSON object the in-sandbox harness emits, or None."""
    try:
        doc = json.loads(stdout.decode("utf-8"))
    except Exception:
        return None
    if not isinstance(doc, dict):
        return None
    junit = doc.get("junit_b64")
    return {
        "pexit": doc.get("pytest_exit"),
        "pstdout": base64.b64decode(doc["stdout_b64"]) if doc.get("stdout_b64") else b"",
        "pstderr": base64.b64decode(doc["stderr_b64"]) if doc.get("stderr_b64") else b"",
        "junit": base64.b64decode(junit) if junit else None,
    }


def make_harness_dir() -> str:
    """Temp dir containing the in-sandbox entry script, for a read-only mount.

    Rooted through :mod:`counterproof.sandbox.tmp`: the directory is mounted into
    the sandbox, so it must live somewhere the backend can actually read.
    """
    from counterproof.sandbox.tmp import sandbox_mkdtemp

    d = sandbox_mkdtemp("cp_harness_")
    import counterproof.sandbox as _sb

    shutil.copy2(Path(_sb.__file__).parent / "_entry.py", Path(d) / "_entry.py")
    return d
