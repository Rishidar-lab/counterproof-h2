# Counterproof — Nov-14 milestone update (2026-11-07 verification pass)

*Supersedes nothing; `milestone-report.md` (2026-11-03) remains the post-ready text.
This file is the **dated evidence refresh + two corrections** to apply before posting.*

Runs the H2 "First Integration Milestone (Apps & Agents)" requirement: *"Show your
first working Telegraph intelligence request or purchase, an attempt, or what is
blocking you."* It is a progress check, not a submission deadline.

---

## 1. What is now verified first-hand (2026-11-07, UTC)

| claim | how checked | result |
|---|---|---|
| Repo intact, release preserved | `git rev-parse HEAD` / `git tag -l` | HEAD `0bde63e` on `agent/jen-faucet-live-recon-20261103`; frozen `main@1d252b7`, tag `h2-submission` → `6e9e830` |
| Frozen revision is an ancestor of the tag | `git merge-base --is-ancestor 1d252b7 h2-submission` | **true** |
| Bundle unmodified | `sha256sum out/counterproof-h2-submission.bundle` vs `ops/h2/reviewer-bundle.sha256` | **match** `468a7337…89a4` |
| Bundle actually yields the frozen submission | fresh `git clone` from a *downloaded copy* → `git checkout h2-submission` | HEAD `6e9e830`, tree `d873022c…40b8`; `key_facts.json` cites `1d252b7`; no `.env`, no keys |
| **NEW: public reviewer URL** | static HF Space, no compute | `https://rishidar-counterproof-h2-reviewer.static.hf.space/` — page 200, bundle download sha256 matches |
| Official form open? | `ops/h2/check_form.sh` (read-only, 4 URLs) | **CLOSED** — 4/4 HTTP 404 at `2026-11-06T21:04:05Z` |
| On-chain settlement | `make verify-onchain` (read-only, historical) | INDEPENDENTLY_CONFIRMED per 2026-11-04 record; tx `0xbb1920…6dfd`, block 12037311, Sepolia `eip155:11155111` |

The public Space removes the "PRIMARY CLONE-URL still needs a non-GitHub git host"
blocker recorded in `ops/h2/STATUS.md`: an HF Space **is** a public git remote, and
its bundle download is hash-identical to the sealed local artefact.

## 2. Correction A — the "852 tests pass" line is not reproducible today

`milestone-report.md` says *"Full gate: 852 tests pass, 0 skipped."* Measured now:

```
$ make check            # on HEAD 0bde63e
ruff check / ruff format --check : All checks passed!
mypy --strict                    : Success: no issues found in 115 source files
pytest -ra                       : 5 failed, 727 passed, 120 skipped in 18.21s
```

and the **same 5 tests fail on the frozen tag `h2-submission`** (verified in a
throwaway `git worktree`, so it is not a working-branch regression and not caused
by this pass):

```
tests/integration/test_coordination_offline.py::test_live_run_reaches_observation_and_verification
tests/integration/test_coordination_offline.py::test_second_live_run_on_same_epoch_does_not_resubmit
tests/integration/test_coordination_offline.py::test_qualifying_run_writes_the_one_shot_sentinel
tests/integration/test_coordination_offline.py::test_second_qualifying_invocation_spends_zero
tests/integration/test_coordination_offline.py::test_offline_run_uses_isolated_state_and_leaves_production_untouched
```

**Narrowed cause (not fixed — the frozen revision is frozen):** all five fail on the
same assertion, `res.result in (AUTONOMOUS_SUCCESS, AUTONOMOUS_SUCCESS_WITH_RECOVERY)`,
receiving `PARTIAL_AUTONOMY`. In `src/counterproof/coordination/reconciliation.py`
the `human_required` branch (~line 252) takes precedence over the
`AUTONOMOUS_SUCCESS` branch (~line 255), and `human_required` is set from
`autonomy_boundary.json` in the run directory. The offline replay therefore records
a human dependency and downgrades the label. `pytest` also reports **120 skipped**
vs the recorded 17 — the extra skips are the sandbox lanes (`bwrap` cannot create
namespaces here; `counterproof-sandbox:py3.12-pytest8.3.4` docker image not built).

**Postable wording:** "852 tests, 0 failures" → *"the full gate is
ruff + ruff-format + mypy --strict clean; pytest is 727 passed / 5 failed / 120
skipped, the 5 being autonomy-label assertions in the offline coordination replay
that now resolve to PARTIAL_AUTONOMY (a human boundary is recorded). The label
behaviour is the honest one per `CLAIMS.md`; the assertions are stale."*

## 3. Correction B — the milestone is not posted

`ops/h2/STATUS.md` says MILESTONE REPORT: NOT SENT. Still true at 2026-11-07.
Posting is human-gated (no official form; channel is Discord/X). The public URL
above is what the post should link.

## 4. Exact next technical step

1. Post the milestone update (short form), linking
   `https://rishidar-counterproof-h2-reviewer.static.hf.space/`.
2. Decide the stale-assertion question: either update the 5 assertions to accept
   `PARTIAL_AUTONOMY` (matches `CLAIMS.md`), or make `autonomy_boundary.json`
   absent from the offline fixture. Do this on a *new* branch; do not retag.
3. Watch the form (timer already runs every 45 min); when it opens, submit
   `ops/h2/submission-payload.json` after the operator confirms the two
   PENDING_OPERATOR fields.
4. Optional: a real 2–5 min screen recording, replacing the "recorded
   demonstration" page as the primary demo evidence.

## 5. Honest boundary

A settled testnet transaction plus a clean reviewer clone still does **not** prove
the purchased intelligence was *useful* — `verification/result.json` is
`ran:false / kind=NO_TEST`, so the gate correctly returns **INCONCLUSIVE → HOLD**.
Keep that framing; it is the product, not a defect.
