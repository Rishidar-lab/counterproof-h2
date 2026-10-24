"""What the sandbox boundary ACTUALLY enforces (spec §10, §20).

These tests observe the boundary rather than assert it from documentation. They
run against whichever backends are available; resource limits that only the
docker backend enforces via cgroups are marked docker-only, because claiming
them for bubblewrap would be false (see SECURITY.md).

No destructive payload is run. The fork-pressure test is bounded and was
verified not to disturb the host.
"""

from __future__ import annotations

import os

import pytest
from tests.conftest import sandbox_probe

from counterproof.sandbox.limits import MiB, SandboxLimits

pytestmark = pytest.mark.sandbox


@pytest.fixture(params=["docker", "bubblewrap"])
def any_backend(request):
    from counterproof.sandbox.runner import BubblewrapBackend, DockerBackend

    backend = DockerBackend() if request.param == "docker" else BubblewrapBackend()
    ok, why = backend.available()
    if not ok:
        pytest.skip(f"{request.param} unavailable: {why}")
    return backend


# --------------------------------------------------------------- network

NETWORK_PROBE = """
import socket
for target in (("1.1.1.1", 53), ("8.8.8.8", 53), ("example.com", 80)):
    try:
        socket.create_connection(target, 3)
        print("NET_REACHED", target)
        break
    except Exception as exc:
        print("NET_BLOCKED", target, type(exc).__name__)
"""


def test_network_is_denied(any_backend):
    res = sandbox_probe(any_backend, NETWORK_PROBE, SandboxLimits(wall_timeout_s=60))
    out = res.stdout.decode()
    assert "NET_REACHED" not in out, f"sandbox reached the network: {out}"
    assert "NET_BLOCKED" in out, f"probe did not run as expected: {out!r} / {res.stderr[:300]!r}"


# ----------------------------------------------------- host environment

ENV_PROBE = """
import os
leaked = [k for k in os.environ if k.startswith("CP_LEAK_")]
print("LEAKED:", leaked)
print("ENVKEYS:", sorted(os.environ))
"""


def test_host_environment_secrets_are_not_inherited(any_backend, monkeypatch):
    monkeypatch.setenv("CP_LEAK_TOKEN", "super-secret-value")
    monkeypatch.setenv("CP_LEAK_AWS_SECRET_ACCESS_KEY", "AKIAsecret")
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/should-not-be-forwarded")

    res = sandbox_probe(any_backend, ENV_PROBE, SandboxLimits(wall_timeout_s=60))
    out = res.stdout.decode()
    assert "LEAKED: []" in out, f"host env leaked into the sandbox: {out}"
    assert "super-secret-value" not in out
    assert "AKIAsecret" not in out
    assert "SSH_AUTH_SOCK" not in out


# ------------------------------------------------------------ filesystem


def test_source_mount_is_read_only_and_host_files_are_unchanged(any_backend, tmp_path):
    src = tmp_path / "snapshot"
    src.mkdir()
    target = src / "authzsvc.py"
    original = b"ORIGINAL CONTENT\n"
    target.write_bytes(original)

    probe = """
import os
try:
    with open("/src/authzsvc.py", "w") as fh:
        fh.write("TAMPERED")
    print("WROTE_TO_SRC")
except Exception as exc:
    print("SRC_WRITE_DENIED", type(exc).__name__)
try:
    os.remove("/src/authzsvc.py")
    print("DELETED_SRC")
except Exception as exc:
    print("SRC_DELETE_DENIED", type(exc).__name__)
# writing inside the ephemeral workspace must still work
with open("/work/ok.txt", "w") as fh:
    fh.write("fine")
print("WORK_WRITE_OK")
"""
    res = sandbox_probe(any_backend, probe, SandboxLimits(wall_timeout_s=60), src_dir=str(src))
    out = res.stdout.decode()
    assert "WORK_WRITE_OK" in out, f"probe did not run: {out!r} / {res.stderr[:300]!r}"
    assert "WROTE_TO_SRC" not in out
    assert "DELETED_SRC" not in out
    assert "SRC_WRITE_DENIED" in out
    # the authoritative check: the HOST file is untouched
    assert target.read_bytes() == original


def test_unmounted_host_paths_are_invisible(any_backend, tmp_path):
    secret = tmp_path / "host_secret.txt"
    secret.write_text("TOP-SECRET-HOST-DATA")

    probe = f"""
try:
    print("READ_HOST_FILE:", open({str(secret)!r}).read())
except Exception as exc:
    print("HOST_FILE_UNREACHABLE", type(exc).__name__)
"""
    res = sandbox_probe(any_backend, probe, SandboxLimits(wall_timeout_s=60))
    out = res.stdout.decode()
    assert "TOP-SECRET-HOST-DATA" not in out
    assert "HOST_FILE_UNREACHABLE" in out


def test_workspace_is_ephemeral_between_runs(any_backend):
    write = 'open("/work/persist.txt","w").write("x"); print("WROTE")'
    check = 'import os; print("PRESENT" if os.path.exists("/work/persist.txt") else "ABSENT")'
    assert (
        "WROTE"
        in sandbox_probe(any_backend, write, SandboxLimits(wall_timeout_s=60)).stdout.decode()
    )
    assert (
        "ABSENT"
        in sandbox_probe(any_backend, check, SandboxLimits(wall_timeout_s=60)).stdout.decode()
    )


# ---------------------------------------------------------------- limits


def test_wall_clock_timeout_is_enforced(any_backend):
    probe = "import time\nprint('SLEEPING', flush=True)\ntime.sleep(600)\nprint('WOKE')\n"
    res = sandbox_probe(any_backend, probe, SandboxLimits(wall_timeout_s=6, cpu_time_s=4))
    assert res.timed_out is True
    assert b"WOKE" not in res.stdout
    assert res.duration_s < 60


def test_infinite_cpu_loop_is_terminated(any_backend):
    probe = "print('SPINNING', flush=True)\nwhile True:\n    pass\n"
    res = sandbox_probe(
        any_backend, probe, SandboxLimits(wall_timeout_s=10, cpu_time_s=3, cpus=1.0)
    )
    # either the CPU rlimit (bwrap) or the wall timeout (both) must stop it
    assert res.timed_out or res.exit_code not in (0, None)
    assert res.duration_s < 60


def test_huge_stdout_is_capped_without_exhausting_the_host(any_backend):
    cap = 64 * 1024
    probe = """
import sys
chunk = "A" * 65536
for _ in range(1024):          # ~64 MiB attempted
    sys.stdout.write(chunk)
sys.stdout.flush()
"""
    res = sandbox_probe(
        any_backend,
        probe,
        SandboxLimits(wall_timeout_s=60, output_cap_bytes=cap),
    )
    assert len(res.stdout) <= cap, f"captured {len(res.stdout)} bytes, cap was {cap}"
    assert res.stdout_truncated is True


# -------------------------------- cgroup-enforced limits (docker only)


@pytest.mark.docker
def test_process_count_is_capped_by_cgroup_pids_limit(docker_backend):
    """Bounded fork pressure. cgroup pids.max stops it; the host is unaffected."""
    probe = """
import os, sys
n = 0
try:
    while n < 300:
        if os.fork() == 0:
            os._exit(0)
        n += 1
except OSError as exc:
    print("FORK_BLOCKED after", n, type(exc).__name__)
    sys.exit(0)
print("FORKED_ALL", n)
"""
    res = sandbox_probe(
        docker_backend, probe, SandboxLimits(wall_timeout_s=60, pids_max=16, memory_bytes=128 * MiB)
    )
    out = res.stdout.decode()
    assert "FORKED_ALL" not in out, f"pids limit not enforced: {out}"
    assert "FORK_BLOCKED" in out, f"unexpected probe result: {out!r} / {res.stderr[:300]!r}"


@pytest.mark.docker
def test_memory_limit_is_enforced_by_cgroup(docker_backend):
    probe = """
blocks = []
try:
    for _ in range(64):
        blocks.append(bytearray(16 * 1024 * 1024))   # 16 MiB each, up to 1 GiB
    print("ALLOCATED_ALL")
except MemoryError:
    print("MEMORY_DENIED")
"""
    res = sandbox_probe(
        docker_backend, probe, SandboxLimits(wall_timeout_s=60, memory_bytes=128 * MiB)
    )
    out = res.stdout.decode()
    assert "ALLOCATED_ALL" not in out, "memory limit was not enforced"
    # either Python saw MemoryError or the cgroup OOM-killed the process
    assert "MEMORY_DENIED" in out or res.exit_code not in (0, None)


# ------------------------------------------------------- fail-closed


def test_selector_fails_closed_when_no_backend_is_usable(monkeypatch):
    from counterproof.sandbox import runner as runner_mod

    monkeypatch.setattr(runner_mod.DockerBackend, "available", lambda self: (False, "no daemon"))
    monkeypatch.setattr(runner_mod.BubblewrapBackend, "available", lambda self: (False, "no bwrap"))
    with pytest.raises(runner_mod.SandboxUnavailable) as exc:
        runner_mod.select_backend("auto")
    assert "no unsandboxed execution" in str(exc.value)


def test_unknown_backend_preference_is_rejected():
    from counterproof.sandbox.runner import select_backend

    with pytest.raises(ValueError):
        select_backend("vibes")


def test_backend_descriptor_is_stable(any_backend):
    d = any_backend.descriptor()
    assert d["backend"] == any_backend.name
    assert d == any_backend.descriptor()


def test_sandbox_does_not_run_as_root(any_backend):
    res = sandbox_probe(
        any_backend, "import os; print('UID', os.getuid())", SandboxLimits(wall_timeout_s=60)
    )
    uid = res.stdout.decode().strip().split()[-1]
    assert uid != "0", "sandbox process is running as root"
    assert int(uid) == os.getuid()
