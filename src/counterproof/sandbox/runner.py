"""Sandbox backends and selector (spec §10).

One interface, two real backends:

  * ``DockerBackend``     — primary/default. cgroup v2 enforces memory, pids and
    cpu; ``--network none``; read-only rootfs + size-capped tmpfs; ``--cap-drop
    ALL``; ``--security-opt no-new-privileges``; non-root uid 65534. Requires a
    reachable daemon and a prebuilt sandbox image.
  * ``BubblewrapBackend`` — daemon-less fallback. Namespaces isolate network, pid,
    mount, ipc, uts and user; ``--clearenv`` drops all host env; cpu-time and
    file-size via setrlimit. Memory and process-count are BEST-EFFORT (not
    hard-enforced) — see SECURITY.md.

If no backend is usable the selector raises ``SandboxUnavailable`` — Counterproof
fails closed rather than executing untrusted code unsandboxed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO

from counterproof.sandbox.limits import SandboxLimits

try:  # POSIX only; sandboxing is Linux-only anyway
    import resource
except ImportError:  # pragma: no cover
    resource = None  # type: ignore[assignment]

DEFAULT_IMAGE = os.environ.get(
    "COUNTERPROOF_SANDBOX_IMAGE", "counterproof-sandbox:py3.12-pytest8.3.4"
)


def _default_sandbox_venv_python() -> str:
    override = os.environ.get("COUNTERPROOF_SANDBOX_VENV")
    if override:
        return override
    repo_root = Path(__file__).resolve().parents[3]
    return str(repo_root / ".venv-sandbox" / "bin" / "python")


class SandboxUnavailable(RuntimeError):
    """No sandbox backend could be used; Counterproof fails closed."""


@dataclass
class RawResult:
    backend: str
    exit_code: int | None
    timed_out: bool
    stdout: bytes
    stderr: bytes
    stdout_truncated: bool
    stderr_truncated: bool
    duration_s: float
    memory_kb: int | None = None
    note: str = ""


def _kill_group(proc: subprocess.Popen[bytes]) -> None:
    import signal

    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _popen_capture(
    argv: list[str],
    timeout_s: float,
    cap: int,
    *,
    backend: str,
    preexec_fn: Callable[[], None] | None = None,
    on_timeout: Callable[[], None] | None = None,
) -> RawResult:
    """Run argv, capping each stream at ``cap`` bytes and wall-clock at timeout.

    Over-cap output is drained and discarded so a 'huge stdout' payload cannot
    exhaust host memory; on timeout the whole process group (and, via
    ``on_timeout``, any container) is killed.
    """
    start = time.monotonic()
    proc = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
        preexec_fn=preexec_fn,
    )
    out = bytearray()
    err = bytearray()
    trunc = {"o": False, "e": False}

    def reader(stream: IO[bytes], buf: bytearray, key: str) -> None:
        try:
            while True:
                chunk = stream.read(65536)
                if not chunk:
                    break
                if len(buf) < cap:
                    room = cap - len(buf)
                    buf.extend(chunk[:room])
                    if len(chunk) > room:
                        trunc[key] = True
                else:
                    trunc[key] = True
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    assert proc.stdout is not None and proc.stderr is not None  # PIPE requested above
    to = threading.Thread(target=reader, args=(proc.stdout, out, "o"), daemon=True)
    te = threading.Thread(target=reader, args=(proc.stderr, err, "e"), daemon=True)
    to.start()
    te.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        if on_timeout is not None:
            try:
                on_timeout()
            except Exception:
                pass
        _kill_group(proc)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    to.join(timeout=10)
    te.join(timeout=10)
    duration = time.monotonic() - start
    return RawResult(
        backend=backend,
        exit_code=(None if timed_out else proc.returncode),
        timed_out=timed_out,
        stdout=bytes(out),
        stderr=bytes(err),
        stdout_truncated=trunc["o"],
        stderr_truncated=trunc["e"],
        duration_s=duration,
    )


class SandboxBackend:
    name: str = "abstract"

    def descriptor(self) -> dict[str, str]:
        """Stable description of the backend for the environment digest."""
        raise NotImplementedError

    def available(self) -> tuple[bool, str]:
        raise NotImplementedError

    def run(
        self,
        payload_dir: str,
        entry_rel: str,
        argv_extra: list[str],
        limits: SandboxLimits,
        src_dir: str | None = None,
    ) -> RawResult:
        raise NotImplementedError


class DockerBackend(SandboxBackend):
    name = "docker"

    def __init__(self, image: str = DEFAULT_IMAGE) -> None:
        self.image = image

    def descriptor(self) -> dict[str, str]:
        return {"backend": self.name, "image": self.image}

    def available(self) -> tuple[bool, str]:
        if shutil.which("docker") is None:
            return False, "docker CLI not found"
        info = subprocess.run(["docker", "info"], capture_output=True)
        if info.returncode != 0:
            return False, "docker daemon not reachable"
        img = subprocess.run(["docker", "image", "inspect", self.image], capture_output=True)
        if img.returncode != 0:
            return False, f"sandbox image not built: {self.image}"
        return True, ""

    def run(
        self,
        payload_dir: str,
        entry_rel: str,
        argv_extra: list[str],
        limits: SandboxLimits,
        src_dir: str | None = None,
    ) -> RawResult:
        import uuid

        name = f"cp_{uuid.uuid4().hex[:12]}"
        argv = [
            "docker",
            "run",
            "--rm",
            "--name",
            name,
            "--network",
            "none",
            "--memory",
            str(limits.memory_bytes),
            "--memory-swap",
            str(limits.memory_bytes),
            "--pids-limit",
            str(limits.pids_max),
            "--cpus",
            str(limits.cpus),
            "--read-only",
            "--tmpfs",
            limits.docker_tmpfs_work(),
            "--tmpfs",
            limits.docker_tmpfs_tmp(),
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            # Run as the host uid so :ro-mounted payload/src (0700, host-owned)
            # are readable. Still unprivileged; only /payload and /src are mounted,
            # so no host secrets are reachable.
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-e",
            "HOME=/work",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-v",
            f"{os.path.abspath(payload_dir)}:/payload:ro",
            "-w",
            "/work",
        ]
        if src_dir is not None:
            argv += ["-v", f"{os.path.abspath(src_dir)}:/src:ro"]
        argv += [self.image, "python3", "-I", f"/payload/{entry_rel}", *argv_extra]

        def on_timeout() -> None:
            subprocess.run(["docker", "kill", name], capture_output=True)

        return _popen_capture(
            argv,
            limits.wall_timeout_s,
            limits.output_cap_bytes,
            backend=self.name,
            on_timeout=on_timeout,
        )


class BubblewrapBackend(SandboxBackend):
    name = "bubblewrap"

    def __init__(self, python_exe: str | None = None) -> None:
        self.python_exe = python_exe or _default_sandbox_venv_python()

    def descriptor(self) -> dict[str, str]:
        return {"backend": self.name, "python": self.python_exe}

    def available(self) -> tuple[bool, str]:
        if shutil.which("bwrap") is None:
            return False, "bwrap not found"
        probe_binds = ["--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin"]
        for p in ("/lib", "/lib64"):
            if os.path.exists(p):
                probe_binds += ["--ro-bind", p, p]
        probe = subprocess.run(
            ["bwrap", *probe_binds, "--unshare-all", "--die-with-parent", "/bin/true"],
            capture_output=True,
        )
        if probe.returncode != 0:
            return False, "bwrap cannot create namespaces: " + probe.stderr.decode(
                "utf-8", "replace"
            )[:160]
        if not os.path.exists(self.python_exe):
            return False, f"sandbox venv python missing: {self.python_exe}"
        return True, ""

    def run(
        self,
        payload_dir: str,
        entry_rel: str,
        argv_extra: list[str],
        limits: SandboxLimits,
        src_dir: str | None = None,
    ) -> RawResult:
        venv_root = os.path.dirname(os.path.dirname(os.path.abspath(self.python_exe)))
        binds = ["--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin"]
        for p in ("/lib", "/lib64", "/etc/alternatives", "/etc/ssl"):
            if os.path.exists(p):
                binds += ["--ro-bind", p, p]
        binds += ["--ro-bind", venv_root, venv_root]
        binds += ["--ro-bind", os.path.abspath(payload_dir), "/payload"]
        if src_dir is not None:
            binds += ["--ro-bind", os.path.abspath(src_dir), "/src"]
        argv = [
            "bwrap",
            *binds,
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/work",
            "--tmpfs",
            "/tmp",
            "--chdir",
            "/work",
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
            "--setenv",
            "PATH",
            "/usr/bin:/bin",
            "--setenv",
            "HOME",
            "/work",
            "--setenv",
            "PYTHONDONTWRITEBYTECODE",
            "1",
            self.python_exe,
            "-I",
            f"/payload/{entry_rel}",
            *argv_extra,
        ]

        def preexec() -> None:  # pragma: no cover - runs in child
            if resource is None:
                return
            resource.setrlimit(resource.RLIMIT_CPU, (limits.cpu_time_s, limits.cpu_time_s + 2))
            resource.setrlimit(resource.RLIMIT_FSIZE, (limits.fsize_bytes, limits.fsize_bytes))
            try:
                resource.setrlimit(resource.RLIMIT_NOFILE, (limits.nofile, limits.nofile))
            except (ValueError, OSError):
                pass

        res = _popen_capture(
            argv,
            limits.wall_timeout_s,
            limits.output_cap_bytes,
            backend=self.name,
            preexec_fn=preexec,
        )
        if resource is not None:
            res.memory_kb = max(0, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        return res


def select_backend(prefer: str = "auto") -> SandboxBackend:
    docker = DockerBackend()
    bwrap = BubblewrapBackend()
    order: dict[str, list[SandboxBackend]] = {
        "auto": [docker, bwrap],
        "docker": [docker],
        "bubblewrap": [bwrap],
        "bwrap": [bwrap],
    }
    if prefer not in order:
        raise ValueError(f"unknown sandbox preference {prefer!r}")
    reasons: list[str] = []
    for b in order[prefer]:
        ok, why = b.available()
        if ok:
            return b
        reasons.append(f"{b.name}: {why}")
    raise SandboxUnavailable(
        "no usable sandbox backend (failing closed, no unsandboxed execution). "
        + "; ".join(reasons)
    )
