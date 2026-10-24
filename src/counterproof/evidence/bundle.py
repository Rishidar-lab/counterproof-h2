"""Evidence bundle assembly and SAFE extraction (spec §17, §18).

Extraction is hostile-input handling: a bundle may come from anywhere. Members
are validated explicitly (no absolute paths, no ``..``, no symlinks/hardlinks, no
device/fifo members, nothing resolving outside the destination) and extracted
with the stdlib ``data`` filter as a second layer.
"""

from __future__ import annotations

import os
import tarfile
from pathlib import Path, PurePosixPath


class UnsafeArchive(ValueError):
    """The archive contains a member that is unsafe to extract."""


def bundle_name(run_id: str) -> str:
    return f"counterproof-evidence-{run_id}.tar.gz"


def write_bundle(src_dir: str | Path, bundle_path: str | Path) -> Path:
    """Pack every regular file under ``src_dir`` into a gzipped tar."""
    src = Path(src_dir)
    out = Path(bundle_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz") as tar:
        for p in sorted(src.rglob("*")):
            if p.is_file() and not p.is_symlink():
                tar.add(p, arcname=str(p.relative_to(src)))
    return out


def _validate_member(m: tarfile.TarInfo) -> None:
    name = m.name
    if name.startswith("/") or name.startswith("\\") or (len(name) > 1 and name[1] == ":"):
        raise UnsafeArchive(f"absolute path in archive: {name!r}")
    if any(part == ".." for part in PurePosixPath(name).parts):
        raise UnsafeArchive(f"path traversal in archive: {name!r}")
    if m.issym() or m.islnk():
        raise UnsafeArchive(f"link member not allowed: {name!r}")
    if not (m.isfile() or m.isdir()):
        raise UnsafeArchive(f"non-regular member not allowed: {name!r} (type {m.type!r})")


def safe_extract(bundle_path: str | Path, dest: str | Path) -> list[str]:
    """Validate then extract. Returns the member names extracted."""
    d = Path(dest).resolve()
    d.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    with tarfile.open(bundle_path, "r:gz") as tar:
        members = tar.getmembers()
        for m in members:
            _validate_member(m)
            target = (d / m.name).resolve()
            if target != d and not str(target).startswith(str(d) + os.sep):
                raise UnsafeArchive(f"member escapes destination: {m.name!r}")
            names.append(m.name)
        tar.extractall(d, members=members, filter="data")
    return names
