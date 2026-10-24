"""Resource limits for a sandboxed execution (spec §10).

Which limits are *hard-enforced* depends on the backend:

  * docker  — memory, pids, cpu via cgroup v2 (kernel-enforced); network off;
              read-only rootfs; dropped caps; non-root; wall timeout; output cap.
  * bwrap   — network/fs/env/pid isolation via namespaces; cpu-time and file-size
              via setrlimit; wall timeout; output cap. Memory and process-count
              are BEST-EFFORT only (see SECURITY.md); for a hard memory/pids
              guarantee use the docker backend.
"""

from __future__ import annotations

from dataclasses import dataclass

MiB = 1024 * 1024


@dataclass(frozen=True)
class SandboxLimits:
    wall_timeout_s: float = 60.0
    cpu_time_s: int = 30  # bwrap: RLIMIT_CPU; docker: via --cpus + wall
    memory_bytes: int = 256 * MiB  # docker: cgroup; bwrap: best-effort/not hard
    pids_max: int = 128  # docker: cgroup pids.max; bwrap: best-effort
    cpus: float = 1.0  # docker --cpus
    output_cap_bytes: int = 1 * MiB  # per stream (stdout, stderr)
    workspace_size_bytes: int = 64 * MiB  # tmpfs /work size
    tmp_size_bytes: int = 16 * MiB  # tmpfs /tmp size
    fsize_bytes: int = 64 * MiB  # bwrap: RLIMIT_FSIZE
    nofile: int = 256  # bwrap: RLIMIT_NOFILE

    def docker_tmpfs_work(self) -> str:
        return f"/work:rw,size={self.workspace_size_bytes},mode=1777"

    def docker_tmpfs_tmp(self) -> str:
        return f"/tmp:rw,size={self.tmp_size_bytes},mode=1777"
