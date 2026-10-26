"""Write-once, content-addressed stage artifact store (ARCHITECTURE_SPEC §12 step 1).

Artifacts are keyed by a validated relative path. Writing a path that already
holds DIFFERENT bytes is refused; writing identical bytes is an idempotent
no-op. Nothing is ever overwritten or deleted. ``resolver`` exposes the store
to the DAG verifier so every node can be checked against actual bytes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import hash_bytes
from counterproof.evidence.nodes import safe_relpath


class ArtifactConflict(ValueError):
    """An existing artifact path was offered different bytes."""


class ArtifactStore:
    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    def put(self, relpath: str, data: bytes) -> str:
        """Store bytes at ``relpath``; return their hash. Refuses conflicting rewrites."""
        rel = safe_relpath(relpath)
        if not isinstance(data, bytes | bytearray):
            raise TypeError("artifact bytes required")
        data = bytes(data)
        existing = self._data.get(rel)
        if existing is not None:
            if existing != data:
                raise ArtifactConflict(
                    f"{rel}: refusing to overwrite {hash_bytes(existing)} with {hash_bytes(data)}"
                )
            return hash_bytes(existing)
        self._data[rel] = data
        return hash_bytes(data)

    def get(self, relpath: str) -> bytes | None:
        return self._data.get(relpath)

    def __contains__(self, relpath: str) -> bool:
        return relpath in self._data

    def paths(self) -> list[str]:
        return sorted(self._data)

    def items(self) -> list[tuple[str, bytes]]:
        return [(p, self._data[p]) for p in self.paths()]

    def resolver(self, node: dict[str, Any]) -> bytes | None:
        """DAG resolver: bytes for a node's ``path`` (None if absent)."""
        path = node.get("path")
        if not isinstance(path, str):
            return None
        return self._data.get(path)

    def write_to(self, out_dir: str | Path) -> list[str]:
        """Materialize to disk under ``out_dir``; refuses to overwrite differing files."""
        root = Path(out_dir)
        written: list[str] = []
        for rel, data in self.items():
            p = root / rel
            if p.exists():
                if p.read_bytes() != data:
                    raise ArtifactConflict(f"{rel}: on-disk bytes differ from the store")
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            written.append(rel)
        return written


def disk_resolver(root: str | Path) -> Any:
    """A resolver over an extracted artifact tree (safe relative paths only)."""
    base = Path(root).resolve()

    def _resolve(node: dict[str, Any]) -> bytes | None:
        path = node.get("path")
        if not isinstance(path, str):
            return None
        try:
            safe_relpath(path)
        except ValueError:
            return None
        p = (base / path).resolve()
        if not str(p).startswith(str(base)) or not p.is_file() or p.is_symlink():
            return None
        return p.read_bytes()

    return _resolve
