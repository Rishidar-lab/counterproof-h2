# SECURITY.md — what is actually enforced vs merely checked

Counterproof executes **untrusted code**: candidate counterexamples of unknown
provenance, and the patch under evaluation. This file states precisely where the
boundary is, and is written to be falsifiable rather than reassuring.

**No external security audit has been performed.** Everything below is enforced
by mechanisms this repository's own adversarial tests exercise
(`tests/adversarial/test_sandbox_isolation.py`).

---

## The boundary is the sandbox

> Static forbidden-construct detection is **candidate preflight**, not
> containment. Containment is the sandbox.

`candidates/preflight.py` performs a conservative AST scan for obviously
prohibited constructs (`subprocess`, `socket`, `ctypes`, `os.system`,
`eval`/`exec`, write-mode `open`, …). A payload that fails preflight is marked
`INVALID_CANDIDATE` and never executed — defense in depth, not the guarantee.

A payload that *passes* preflight is still fully contained, because the sandbox
does not care what the code says. `test_preflight_is_not_a_security_boundary_obfuscation_passes`
deliberately asserts that obfuscated payloads slip past preflight, so this
limitation cannot be silently forgotten.

**Counterproof fails closed.** If no sandbox backend is usable,
`select_backend()` raises `SandboxUnavailable` and the run aborts. There is no
code path that executes a candidate outside a sandbox.

---

## Backend 1 — Docker (primary / default)

Resource limits are enforced by the **kernel via cgroup v2**, which is why this
is the default and the backend whose memory/pids guarantees we are willing to
state.

Exact flags (`sandbox/runner.py`):

```
docker run --rm --name cp_<rand>
  --network none                          # no network namespace connectivity
  --memory <bytes> --memory-swap <bytes>  # cgroup memory cap, swap disabled
  --pids-limit <n>                        # cgroup pids.max (fork-bomb containment)
  --cpus <n>                              # cpu quota
  --read-only                             # immutable container root filesystem
  --tmpfs /work:rw,size=<n>,mode=1777     # size-capped ephemeral workspace
  --tmpfs /tmp:rw,size=<n>,mode=1777
  --cap-drop ALL                          # no Linux capabilities
  --security-opt no-new-privileges        # no setuid escalation
  --user <host uid>:<host gid>            # never root
  -e HOME=/work -e PYTHONDONTWRITEBYTECODE=1   # the ONLY env vars passed
  -v <payload>:/payload:ro                # the harness, read-only
  -v <snapshot>:/src:ro                   # the commit snapshot, read-only
  -w /work
  <image> python3 -I /payload/_entry.py ...
```

Notes:

- **Why the host uid rather than `65534`.** The read-only mounts are host-owned
  `0700` directories, so `nobody` cannot read them. The container is still
  unprivileged with all capabilities dropped, and **only** `/payload` and `/src`
  are mounted — no host secrets are reachable regardless of uid. Running as the
  host uid buys mount readability, not privilege.
- The image (`sandbox_assets/Dockerfile`) is `python:3.12-slim` plus a pinned
  `pytest`. It is built once by `sandbox_assets/provision.sh`. If the image is
  missing, the backend reports unavailable rather than improvising.
- No network is granted at run time even though the image was built with network.

## Backend 2 — bubblewrap (daemon-less fallback)

Used when no Docker daemon is reachable. Isolation comes from unprivileged
namespaces; resource caps come from `setrlimit`.

```
bwrap --ro-bind /usr /usr --ro-bind /bin /bin --ro-bind /lib /lib --ro-bind /lib64 /lib64
      --ro-bind /etc/alternatives ... --ro-bind /etc/ssl ...
      --ro-bind <sandbox venv> <sandbox venv>
      --ro-bind <payload> /payload   --ro-bind <snapshot> /src
      --proc /proc --dev /dev
      --tmpfs /work --tmpfs /tmp
      --chdir /work
      --unshare-all          # net, pid, ipc, uts, mount, user, cgroup
      --die-with-parent      # the tree cannot outlive the run
      --new-session          # no controlling terminal (blocks TIOCSTI)
      --clearenv             # every host env var dropped
      --setenv PATH /usr/bin:/bin --setenv HOME /work
      <venv python> -I /payload/_entry.py ...
```

plus, applied to the launching process and inherited:
`RLIMIT_CPU`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`.

---

## Enforced vs merely checked

| Control | Docker | bubblewrap | Verified by |
|---|---|---|---|
| Network denied | **enforced** (`--network none`) | **enforced** (`--unshare-net`) | `test_network_is_denied` |
| Host env/secrets not inherited | **enforced** (only 2 vars passed) | **enforced** (`--clearenv`) | `test_host_environment_secrets_are_not_inherited` |
| No SSH agent / cloud creds | **enforced** (not mounted, env dropped) | **enforced** | same test (`SSH_AUTH_SOCK` absent) |
| Source snapshot read-only | **enforced** (`:ro` bind) | **enforced** (`--ro-bind`) | `test_source_mount_is_read_only_and_host_files_are_unchanged` |
| Host paths outside mounts invisible | **enforced** | **enforced** | `test_unmounted_host_paths_are_invisible` |
| Workspace ephemeral | **enforced** (tmpfs, `--rm`) | **enforced** (tmpfs) | `test_workspace_is_ephemeral_between_runs` |
| Wall-clock timeout | **enforced** (host-side kill + `docker kill`) | **enforced** (host-side killpg) | `test_wall_clock_timeout_is_enforced` |
| Output cap | **enforced** (host-side, over-cap drained and discarded) | **enforced** | `test_huge_stdout_is_capped_without_exhausting_the_host` |
| Not root | **enforced** (`--user`, `--cap-drop ALL`) | **enforced** (userns, no caps) | `test_sandbox_does_not_run_as_root` |
| Memory limit | **enforced** (cgroup) | ⚠️ **best-effort only** | `test_memory_limit_is_enforced_by_cgroup` (docker) |
| Process-count limit | **enforced** (cgroup `pids.max`) | ⚠️ **best-effort only** | `test_process_count_is_capped_by_cgroup_pids_limit` (docker) |
| CPU time | enforced (quota + wall) | **enforced** (`RLIMIT_CPU`) | `test_infinite_cpu_loop_is_terminated` |

### The honest gaps

- **bubblewrap does not hard-enforce memory.** `RLIMIT_AS` is deliberately *not*
  set: it bounds virtual address space, which CPython routinely over-reserves, so
  setting it breaks legitimate runs without reliably stopping real exhaustion.
  Hard memory capping needs cgroups — use the Docker backend.
- **bubblewrap does not hard-enforce process count.** `RLIMIT_NPROC` is keyed on
  the real UID *system-wide*, so a value low enough to contain a fork bomb can
  also break unrelated host processes owned by the same user. We refuse that
  trade. PID-namespace teardown (`--die-with-parent`) guarantees the tree dies
  with the run, but does not bound its size. Fork-bomb containment is therefore
  claimed **only** for Docker, and the fork-pressure test is docker-only.
- **No seccomp profile is applied** beyond the backend defaults. Docker's default
  seccomp profile applies; bubblewrap applies none.
- **Phase 1 does not install the target's dependencies.** Snapshots are executed
  with the sandbox's own pinned `pytest` and no `pip install` step, so targets
  requiring dependency installation are out of scope for this phase.
- **Local checks run in the sandbox too.** The target repository's own suite is
  untrusted code (it is the patch under evaluation), so it is never run on the
  host.

---

## Bundle handling is hostile-input handling

An evidence bundle may come from anywhere. `evidence/bundle.py::safe_extract`
validates every member before extraction and rejects:

- absolute paths (`/etc/passwd`, `C:\...`)
- any `..` component (including nested, e.g. `a/b/../../../out`)
- symlink and hardlink members
- device/FIFO/non-regular members
- any member resolving outside the destination directory

and then extracts with the stdlib `filter="data"` as a second layer.
*Verified:* `tests/unit/test_evidence.py`.

The verifier additionally treats all candidate/provider content as **data, never
instructions**: `VERDICT.md` is generated exclusively from trusted structured
artifacts, and no provider or candidate text is ever interpolated into it
(`test_verdict_md_is_built_only_from_trusted_structured_fields`).

---

## Reporting

This is pre-release software with no deployment. If you find a boundary failure,
the useful artifact is a minimal payload plus the backend it escaped, filed
against this repository.
