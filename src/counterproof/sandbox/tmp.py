"""Temp directories that the *selected sandbox backend* can actually read.

Sandboxed work runs in a different process — a container or a namespace — which
does not necessarily share the caller's ``/tmp``. When that happens, a payload or
snapshot mounted out of the system temp dir appears **empty** inside the
sandbox and every run fails with ``can't open file '/payload/_entry.py'``. This
is not hypothetical: a Docker daemon running outside the caller's mount namespace
(a daemon on the host while the CLI runs inside a container, VM, or bind-mounted
workspace) cannot see the caller's ``/tmp`` at all.

``sandbox_mkdtemp`` therefore roots its directories somewhere the backend can
read, in this order:

1. ``$COUNTERPROOF_SANDBOX_TMPDIR`` when set (an explicit operator choice);
2. the system temp dir, when it is writable **and** the backend can see it;
3. a workspace-local ``.counterproof-tmp/`` beside the checkout.

Bubblewrap shares the caller's mount namespace, so step 2 always succeeds for it
and no probe runs. The visibility probe is only performed for Docker, once per
directory, and degrades to "not visible" (never to an exception) so a slow or
absent daemon cannot turn into a crash.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

# Directory -> backend-visible? Cached: the probe spawns a container.
_VISIBILITY: dict[str, bool] = {}
_ROOT: str | None = None
_BACKEND_NAME: str | None = None
_BACKEND_IMAGE: str | None = None
_BACKEND_CHECKED = False


def reset_cache() -> None:
    """Forget every cached decision (used by tests)."""
    global _ROOT, _BACKEND_NAME, _BACKEND_IMAGE, _BACKEND_CHECKED
    _VISIBILITY.clear()
    _ROOT = None
    _BACKEND_NAME = None
    _BACKEND_IMAGE = None
    _BACKEND_CHECKED = False


def _backend() -> tuple[str | None, str | None]:
    """(name, image) of the backend that a default run would select, or (None, None)."""
    global _BACKEND_NAME, _BACKEND_IMAGE, _BACKEND_CHECKED
    if _BACKEND_CHECKED:
        return _BACKEND_NAME, _BACKEND_IMAGE
    _BACKEND_CHECKED = True
    try:
        from counterproof.sandbox.runner import select_backend

        b = select_backend("auto")
    except Exception:  # noqa: BLE001 - no backend is not our problem, let the caller fail closed
        return None, None
    _BACKEND_NAME = b.name
    _BACKEND_IMAGE = getattr(b, "image", None)
    return _BACKEND_NAME, _BACKEND_IMAGE


def _writable(d: str | Path) -> bool:
    try:
        p = Path(d)
        if not p.is_dir():
            return False
        fd, name = tempfile.mkstemp(dir=str(p), prefix=".cp_write_")
        os.close(fd)
        os.unlink(name)
        return True
    except OSError:
        return False


def _docker_can_see(d: str | Path, image: str | None) -> bool:
    if not image:
        return False
    key = str(Path(d).resolve())
    cached = _VISIBILITY.get(key)
    if cached is not None:
        return cached
    try:
        fd, name = tempfile.mkstemp(dir=key, prefix=".cp_visible_")
        os.close(fd)
    except OSError:
        return False
    ok = False
    try:
        rel = Path(name).name
        proc = subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-v",
                f"{key}:/probe:ro",
                image,
                "cat",
                f"/probe/{rel}",
            ],
            capture_output=True,
            timeout=60,
        )
        ok = proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    _VISIBILITY[key] = ok
    return ok


def _visible(d: str | Path) -> bool:
    name, image = _backend()
    if name != "docker":
        return True  # bubblewrap/in-process backends share the mount namespace
    return _docker_can_see(d, image)


def _fallback_root() -> Path:
    candidates: list[Path] = []
    try:
        import counterproof

        pkg = Path(counterproof.__file__).resolve().parent  # .../src/counterproof
        candidates.append(pkg.parent.parent)  # the checkout root
    except Exception:  # noqa: BLE001 - installed oddly; cwd is still a reasonable guess
        pass
    candidates.append(Path.cwd())
    for base in candidates:
        if (base / "pyproject.toml").is_file():
            return base / ".counterproof-tmp"
    return Path(tempfile.gettempdir()) / "counterproof-tmp"


def sandbox_tmp_root() -> Path:
    """A writable temp root the selected backend can read. Cached."""
    global _ROOT
    if _ROOT is not None:
        p = Path(_ROOT)
        if p.is_dir():
            return p

    override = os.environ.get("COUNTERPROOF_SANDBOX_TMPDIR")
    if override:
        p = Path(override).expanduser()
        p.mkdir(parents=True, exist_ok=True)
        if not _writable(p):
            raise RuntimeError(f"COUNTERPROOF_SANDBOX_TMPDIR is not writable: {p}")
        _ROOT = str(p)
        return p

    sys_tmp = tempfile.gettempdir()
    if _writable(sys_tmp) and _visible(sys_tmp):
        _ROOT = sys_tmp
        return Path(sys_tmp)

    fallback = _fallback_root()
    fallback.mkdir(parents=True, exist_ok=True)
    _ROOT = str(fallback)
    return fallback


def sandbox_mkdtemp(prefix: str) -> str:
    """``tempfile.mkdtemp`` rooted where the sandbox backend can read it."""
    safe = prefix.replace("/", "_")
    return tempfile.mkdtemp(prefix=safe, dir=str(sandbox_tmp_root()))
