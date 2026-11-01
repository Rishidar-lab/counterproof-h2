# Phase 1 — end-of-phase report

Date: 2026-10-24 (UTC) · Implementation commit: `d64bb4dfe97674e1c28ea76ecdf1d6f082f70dd3`

Phase 2 (live Telegraph integration) has **not** been started, as instructed — it
has since shipped; see `docs/PHASE3_REPORT.md` and the Season II docs.

---

## 1. Repository state

| | |
|---|---|
| Repository | `~/counterproof` (fresh standalone, not nested in any existing repo) |
| Branch | `main` |
| Commit | `d64bb4dfe97674e1c28ea76ecdf1d6f082f70dd3` |
| Files | 98 added, 9,499 insertions (initial commit) |
| Worktree | clean |
| Pushed | **no** — local only |

Source: 45 Python files / ~4,200 lines. Tests: 16 files / ~3,400 lines.
7 JSON Schemas, 1 policy, 5 candidate fixtures, 1 demo fixture repository.

Licensing is deliberately unresolved (`LICENSE.PENDING`); no license asserted, no
attribution invented.

## 2. Tests

All green. `ruff check` clean, `ruff format --check` clean, `mypy` strict clean
(45 files).

| Suite | Count |
|---|---|
| unit | **272** |
| integration | **50** |
| adversarial | **55** |
| **total** | **377** |

Cross-cutting markers: 58 tests are end-to-end (full pipeline + bundle tamper),
105 execute code inside a real sandbox. Whole suite: 377 passed in ~110 s.

Per file: `test_risk` 54, `test_schemas` 38, `test_verdict` 30,
`test_classification` 29, `test_e2e` 27, `test_tamper` 31,
`test_sandbox_isolation` 24, `test_preflight` 24, `test_policy_and_properties` 22,
`test_local_checks` 19, `test_evidence` 17, `test_candidates` 16,
`test_sandbox_backends` 14, `test_hashing` 14, `test_reproduction` 9,
`test_patch_identity` 9.

## 3. Demo result

Fixture target: `fixtures/repos/authz_demo`. Between base and head an "agent
refactor" replaces an explicit anonymous-write guard with a role-table lookup
that defaults absent principals to `writer`.

**The repository's own suite passes 4/4 at base AND 4/4 at head** — a local-only
gate sees no regression.

| | |
|---|---|
| base SHA | `5b232d86d039f3bf3580db9f3be1e0956696f10a` |
| head SHA | `cee88ed0ec8141e74a24e305b5a4a22ee9eec9b8` |
| patch hash | `sha256:30da083a4155cf5bbd35c022e3d95ddba33dcabdd6c4586e9742e8250f98aa90` |
| risk tier | **HIGH** (rule `auth`), `gate_modified = false` |
| local checks | `pytest=PASS`, `mypy=NOT_APPLICABLE`, `ruff=NOT_APPLICABLE` |
| candidate ID | `mock-cand-authz-anon-write` (adapter `mock`, provider label `mock-provider-alpha`, receipt `null`) |
| base 3-run | `PASS/NONE/exit 0`, `PASS/NONE/exit 0`, `PASS/NONE/exit 0` |
| head 3-run | `FAIL/PROJECT/exit 1`, `FAIL/PROJECT/exit 1`, `FAIL/PROJECT/exit 1` |
| differential | `base_all_pass=true, head_all_fail=true, consistent=true, reproduced=true` |
| property | `AUTH_NO_ANONYMOUS_WRITE` → `SECURITY_PROPERTY_REF`, `blocking=true`, `source=REGISTRY` |
| classification | **REPRODUCED_BLOCKING** |
| verdict | **REJECT** (CLI exit 20) |
| bundle | `counterproof-evidence-cp-20261024T185815Z-1fc89b4f.tar.gz` (9.4 KB, 33 indexed artifacts: 8 trusted / 25 untrusted) |
| verifier | **VALID LOCAL/TEST BUNDLE** — claimed `REJECT`, recomputed `REJECT`, **findings: none** |

Patch-hash determinism: rebuilding the fixture repository from scratch produced
different commit SHAs but the **identical** patch hash, because the identity is a
function of the two trees only.

Other policy paths, all exercised end-to-end:

| Scenario | Tier | Result |
|---|---|---|
| docs-only commit (head → docs) | LOW | **MERGE** (exit 0) |
| HIGH patch, no candidates procured | HIGH | **HOLD** (`PROCUREMENT_NOT_LIVE`) |
| HIGH patch, behavioral + non-reproduced candidates | HIGH | **HOLD** (`REPRODUCED_BEHAVIORAL` + `PROCUREMENT_NOT_LIVE`) |

Full classification matrix from one run of all five fixtures:
`REPRODUCED_BLOCKING`, `REPRODUCED_BEHAVIORAL`, `INVALID_CANDIDATE` (forbidden
constructs), `NON_REPRODUCED`, `INVALID_CANDIDATE` (candidate-only crash) →
verdict `REJECT`. Notably the malformed candidate claimed the *real* registered
blocking property and still could not reject anything.

**This proves the Counterproof mechanism only.** The candidate is a fixture we
wrote. It says nothing about whether a paid external provider would find such a
bug.

## 4. Security boundary — enforced vs merely checked

Full detail in `SECURITY.md`. Both backends were observed, not assumed.

**Enforced on both backends** (verified by test): network denied; host
environment/secrets not inherited (incl. `SSH_AUTH_SOCK`); source snapshot
read-only with the host file provably unmodified; host paths outside the mounts
invisible; workspace ephemeral between runs; wall-clock timeout; output cap
(over-cap drained and discarded, so a 64 MiB stdout cannot exhaust the host);
never root.

**Enforced on Docker only** (cgroup v2, and claimed only there): memory limit;
process-count limit (`pids.max`) — bounded fork pressure blocked at 15/16 with
the host unaffected.

**Merely checked, NOT enforced:**
- `candidates/preflight.py` is a static filter. A test deliberately asserts that
  obfuscated payloads pass it, so the "sandbox is the boundary" framing cannot
  rot into a containment claim.
- bubblewrap memory is **not** hard-capped (`RLIMIT_AS` deliberately unset — it
  bounds virtual address space, which CPython over-reserves).
- bubblewrap process count is **not** hard-capped (`RLIMIT_NPROC` is per-UID
  system-wide; a value low enough to contain a fork bomb could break unrelated
  host processes). Fork-bomb containment is claimed for Docker only.
- No seccomp beyond backend defaults.

**Fail-closed:** no backend usable → `SandboxUnavailable`, run aborts. There is
no code path that executes a candidate unsandboxed. Bundle extraction rejects
absolute paths, `..`, symlinks, hardlinks, device members and anything resolving
outside the destination.

## 5. Two defects found and fixed during this phase

Recorded because both were overclaims, which is exactly what review is for:

1. **A false determinism claim of mine.** A test asserted byte-equal captured
   stdout across engine runs; it passed by luck. pytest embeds elapsed time in
   its own output (`1 failed in 0.03s`), so raw streams are *not* byte-stable.
   Fixed the test to assert the verdict-relevant result (classification,
   differential, origin, property resolution, per-run outcome/exit-code) and
   corrected the matching sentence in `CLAIMS.md`. Nothing in the system depended
   on it — stream hashes are only compared within a single bundle.

2. **A real integrity hole.** The property registry decides whether a reproduced
   differential is blocking, but it was read from the **working tree** and never
   captured in the bundle. A forged `property_resolution.blocking: false` would
   have quietly turned a REJECT into a HOLD, and verdict recomputation could not
   see it (it consumes the stored classification). Fixed: the registry is now read
   from the head commit, captured at `evidence/registry/invariants.yaml` as a
   TRUSTED indexed artifact, and the verifier **re-resolves every property**
   against it. Four new adversarial tests cover the downgrade attack.

## 6. Remaining gaps

Ordered by how much they constrain the claims.

1. **No dependency installation for targets.** Snapshots run against the
   sandbox's pinned pytest with no `pip install` step. Only targets importable
   from the repository root work. This is the single biggest limitation for
   "any public Python repository" and should be addressed before real targets.
2. **mypy/ruff are detection hooks, not executions.** The sandbox image carries
   pytest only; a configured typechecker/linter yields `ERROR` with an explicit
   "this is not a PASS" note, and the policy marks them not-required so they do
   not gate. Phase 1 therefore does **not** gate on typecheck or lint.
3. **Only `PYTEST_FILE` candidates**, injected at a fixed snapshot-root path
   (`cp_candidate_test.py`). Other artifact types and import layouts unsupported.
4. **FLAKY is proven at the unit level**, not via a genuinely nondeterministic
   sandbox fixture — deliberate, so CI stays deterministic. The classifier and
   verdict paths are covered; a real flaky candidate has never been observed.
5. **No budget controls** and no provider-quality accounting beyond preserving
   `INVALID_CANDIDATE` records.
6. **Schema discovery** assumes a repo-root `schemas/` directory or
   `COUNTERPROOF_SCHEMA_DIR`; a non-editable install needs the env var.
7. **Licensing decision pending.**
8. Run identity (`run_id`, timestamps) varies per run by design and is not part
   of any reproducibility claim.

### Needed specifically before live Telegraph integration

- **Resolve U3 with a live probe.** Determine whether the real Telegraph/x402 API
  exposes a per-call receipt or signal identifier, or a verifiable nonce
  relationship binding a *call* to a *payment*. Current behaviour is correct and
  should stay until then: the verifier **cannot** emit a live classification, and
  fails closed on any bundle asserting `telegraph_enabled` or carrying a receipt.
  Do not implement receipt verification against a shape that has not been
  observed.
- **Decide how a payload is bound to a purchase** (the artifact that proves *this
  candidate* came from *that* paid call). Without it, "procured" is unverifiable
  regardless of receipts.
- **Budget enforcement and spend ceilings** before any USDC can be spent.
- **Dependency installation** (gap 1), or live procurement will only ever be
  exercisable against trivial targets.

## 7. Stop conditions

None triggered.

| Condition | Status |
|---|---|
| RFC 8785/JCS implementable reliably | OK — `rfc8785==0.1.4`; key-order and whitespace invariance, value sensitivity and NaN rejection all tested |
| Sandbox meets the secret/network/filesystem minimum | OK — observed on both backends; resource-limit gaps documented rather than papered over |
| base/head execution deterministic enough for the contract | OK — `git archive` snapshots, 3×/3× agreement, stable environment digest; raw-stream byte-stability explicitly *not* claimed |
| Verdict recomputation free of hidden mutable state | OK — `compute_verdict` is pure; `evidence_complete` is a pure count comparison derived identically by run and verifier |
| Artifact schemas consistent with the specification | OK — 7 schemas enforced on write and verify; `additionalProperties: false`; dropping any required field fails closed |

No blocker was resolved by weakening an evidence requirement.

## 8. Phase 1 verdict

**READY_FOR_LIVE_PROBE**

The Phase-1 goal chain executes end-to-end and the evidence it produces is
independently verifiable, including against a tamperer who re-seals every hash.
The remaining unknown (U3 — the real call-to-payment binding) is precisely what
the live probe exists to answer, and the system currently fails closed on it
rather than guessing.

Phase 2 has not been started. Handing back for review.
