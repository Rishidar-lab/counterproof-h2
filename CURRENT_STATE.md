# CURRENT_STATE.md — internal working report

**Written:** 2026-11-01 ~15:30Z · **Repo:** `/home/parzival/counterproof` · **Branch:** `main`
**HEAD at handover:** `a43f54bb57b426dfedb10cd781e45a4ee67edf88`
**Working tree at handover:** *dirty* — 185 entries (24 modified, 128 deleted, 33 untracked)

This is the Phase-0 forensic report for the continuation pass. It records what
existed before anything was edited, so every later change can be diffed against
it. Nothing here is aspirational.

> Path note: the harness session workspace is `/home/parzival/telegraph-h2-evaluator`
> (an unrelated Evaluator-track checkout). The Counterproof project lives at
> `/home/parzival/counterproof`. Both resolve to the same inode on this machine;
> all work in this pass targets `/home/parzival/counterproof`.

---

## 1. What the project is

Counterproof buys a falsifiable counterexample from Telegraph over HTTP 402 /
x402, then **independently reproduces it locally** before letting it influence a
merge decision. Purchased claims are never trusted; only a locally reproduced
contradiction — passing on BASE, failing on HEAD, 3/3, against a property the
repository itself declared — may reject a patch.

The product question is the trust boundary: *is purchased intelligence
trustworthy enough to trigger an irreversible action?* Answer: ACCEPT / HOLD /
REJECT, with the exact deterministic rule.

## 2. Module map (pre-existing, unchanged by this pass)

| Area | Path | Role |
|---|---|---|
| evidence spine | `src/counterproof/evidence/**` | hashing, DAG, job bundle seal + `verify-job` |
| verification | `src/counterproof/verification/**`, `reproduction/**` | BASE/HEAD differential, classification, oracles |
| policy | `src/counterproof/policy/**`, `risk/**`, `properties.py` | verdict priority REJECT > HOLD > MERGE |
| local checks | `src/counterproof/local/**` | the target repo's own suite inside a sandbox |
| sandbox | `src/counterproof/sandbox/**` | docker / bubblewrap backends, limits |
| Telegraph procurement | `src/counterproof/procurement/telegraph/**` | discovery, 402 challenge, quote validation, payment machine, `payer/eip3009.py`, `payer/exact_evm.py`, ledger, spend policy, settlement |
| coordination experiment | `src/counterproof/coordination/**` | autonomous orchestration, observer, reconciliation, recovery, sentinel, journal, provenance |
| CLI | `src/counterproof/cli.py` | `run verify inspect verify-evidence doctor procure verify-job provenance ledger demo coordinate telegraph-probe` |

## 3. Evidence inventory

| Bundle | What it is | State |
|---|---|---|
| `evidence/coordination/coord-cf847643ea71044b` | **the one qualifying live purchase**, epoch `h2-qualifying-1`, `IN_EVENT_WINDOW` | sealed, frozen, 28 artifacts, `verify-job` recomputes verdict `INCONCLUSIVE` with zero findings |
| `evidence/coordination/coord-cf847643ea71044b-provenance` | additive provenance overlay (free read-only signal lookup) | hash-listed, `--check` clean |
| `evidence/coordination/coord-*` (10 more) | six real PRE_EVENT testnet payments + a gate-closed boundary run + 3 recovery attempts | sealed |
| `evidence/h2/20261031T130231Z-…`, `…T223702Z-…` | H2 dry-run bundles (no payment) | sealed |
| `evidence/demo/{positive,negative}/20261101T1527*` | offline replay bundles: reproduced contradiction vs unreproduced claim | sealed, regenerable; **job ids are not stable across runs** — see the correction below |
| `state/h2_coordination_complete.json` | qualifying sentinel | present, `settlement CONFIRMED` |
| `evidence/ledger/payments.sqlite3` | durable payment ledger | epoch `h2-qualifying-1` reserved=consumed=10000, one `SETTLED` row, event chain ok |

Live transaction: `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`,
block `12037311`, Ethereum Sepolia `eip155:11155111`, 10 000 atomic test USDC,
2 confirmations, `CONFIRMED_UNDER_POLICY`, observed by a process that is not the
submitter. Provider routing id `5530`, registration id `4831`.

## 4. Verdict semantics actually implemented

`inspect`/`verify` use MERGE / HOLD / REJECT for the patch; `procure`/`coordinate`
use CONFIRMED / REJECTED / INCONCLUSIVE / ERROR **about the purchased
intelligence**, with `patch_effect` separate. The ACCEPT / HOLD / REJECT
presentation language existed only in prose — no code produced it (see §6).

## 5. Validation at handover (measured in this pass, not inherited)

| Check | Result |
|---|---|
| `pytest -ra -q` | **767 passed / 0 failed / 0 skipped** in 253 s (2026-11-01T15:18Z) |
| `ruff check .` | **1 error** — `reviewer/model.py:203` F841 unused `settle` |
| `ruff format --check .` | **1 file would reformat** — `reviewer/model.py` |
| `mypy` (strict) | not runnable — `reviewer/model.py:218` was a syntax error (`{}` + statement on one line) |
| `./scripts/demo.sh` | passed; positive → CONFIRMED/REJECT, negative → REJECTED/NO_EFFECT, both `verify-job` clean |
| `counterproof verify-job <qualifying>` | 28 artifacts, findings none, verdict recomputes |
| `counterproof ledger` | events ok: True, one SETTLED row |
| `counterproof doctor` | all critical checks passed (warns: broadcast gate off, 2000 base-unit balance) |
| `./scripts/h2_autonomous_coordination.sh --status` | window OPEN, qualifying slot CONSUMED |

## 6. Unfinished / in-flight work inherited (all uncommitted)

| Item | State found |
|---|---|
| `src/counterproof/reviewer/` | `__init__.py` + `model.py` (644 lines) only. `__init__` imports `render_site` from a **`render.py` that did not exist**, so importing the package raised `ModuleNotFoundError`. Nothing imported it; no CLI command; no tests. |
| `src/counterproof/coordination/provenance.py` | complete (519 lines), wired to `counterproof provenance`, 14 tests |
| `docs/hackathon/*` | 20+ judge docs incl. a 78 KB dossier, its PDF, demo scripts, spend-panel spec — written against a pre-qualifying state |
| `docs/hackathon/site/` | did not exist |
| root `README.md` | stale: "qualifying purchase … has not happened yet … sentinel path is empty" |
| untracked evidence | `evidence/coordination/*/wallet_state_*.json`, `evidence/h2/2026…`, `state/h2_coordination_complete.json` |
| uncommitted deletions | 4 older timestamped `evidence/demo/*` bundles, replaced by newer regenerations of the same job ids |

## 7. Boundary conditions honoured in this pass

No new payment, no wallet signing, no broadcast, no key or secret change, no
history rewrite, no deletion of sealed (committed) evidence, no submission.

## 8. Defects found (before any fix)

1. `reviewer/render.py` missing → package import fails. **FIXED**
2. `reviewer/model.py` syntax error → `mypy` cannot run at all. **FIXED**
3. `reviewer/model.py` F841 + format drift → `ruff check` / `format --check` fail, so `make check` is red. **FIXED**
4. No ACCEPT / HOLD / REJECT gate anywhere in code. **FIXED** (`render.gate_for`, rule table `G0`–`G5`, fail-closed)
5. No judge-facing artefact that can be read in seconds (docs only, no rendered page). **FIXED** (`counterproof review`, `make review`)
6. Root `README.md` contradicts the sealed qualifying run. **FIXED** (+61 stale claims across 30 files)
7. `docs/hackathon/site/` absent; `Makefile` has no target to build a reviewer page. **FIXED**

Independently found by the delegated security audit and fixed in this pass:
verify-job blind spots (claimed execution, unauthenticated `hashes.sha256`, path
escape, false `artifact_count`), non-decisive required checks silently passing the
policy, a read-only checkout killing `counterproof ledger`, and a corrupt journal
line raising out of `verify()`. See `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md`
§4b for the fix list and the still-open items (F1 overlapping-run window, F7, F9,
F11, F13, F14, F16–F19).

Items 1–7 are addressed in this pass; see `CHANGES_THIS_PASS.md` and the final
report.

---

## 9. Correction (2026-11-02, measured in a later pass)

§3 above said the demo bundles' "job ids [are] deterministic". That is true of the
function and **false of a demo run**. `deterministic_job_id()`
(`src/counterproof/job/schema.py`) is a pure function of (repository id, base SHA,
head SHA, claim, input type, intent preference, profile hash, acquisition epoch) —
but the demo rebuilds its fixture repository every run and
`fixtures/make_demo_repo.py::_commit` pins `user.name`/`user.email` and *not*
`GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE`, so the base/head SHAs change, and with them
the job id and the bundle directory name.

Measured: committed `positive/…-job-3283bf60c75f42ae` vs a fresh run's
`positive/…-job-c6749b43a9696d4b`. Everything the demo actually claims **is**
reproducible: both verdicts, 30 artifacts per bundle, `verify-job` clean on both.

Full statement, with the other three nondeterminism sources and why pinning the
dates is not a one-line fix: `REPRODUCIBILITY.md` §7 and `POST_HACKATHON.md` §1.

The §5 validation table above remains the measurement of *that* pass. The current
baseline is 840 passed / 0 failed / 0 skipped; see
`docs/hackathon/RELEASE_FREEZE.md` "Amendment — 2026-11-02".
