# CHANGES_THIS_PASS.md

Scope discipline: no new payment, no signing, no broadcast, no history rewrite, no
deletion of sealed evidence, no submission. Only locally verifiable work.

## Added

| Path | What |
|---|---|
| `src/counterproof/reviewer/render.py` | the missing half of the reviewer package: a self-contained, no-JS, no-network HTML renderer plus the deterministic `gate_for` / `action_gate` rule table |
| `src/counterproof/cli.py` (`review`) | `counterproof review [--bundle …] [--out …]` — read-only, writes only into `--out` |
| `tests/unit/test_reviewer.py` | 18 tests: gate table, fail-closed order, live-bundle gate, "every field names its source", byte-stable render, evidence untouched |
| `tests/adversarial/test_jobbundle_hardening.py` | 14 tests for the F2/F3/F4/F20 hardening |
| `tests/adversarial/test_journal_and_ledger_robustness.py` | 4 tests for F12/F15 |
| `scripts/evidence_manifest.sh` | deterministic SHA-256 manifest over the immutable evidence, with `--check` |
| `JUDGE_DOSSIER.md` | judge-facing entry point |
| `docs/hackathon/SUBMISSION_EVIDENCE.md` | independent verification package |
| `docs/hackathon/EVIDENCE_MANIFEST.sha256` | 90+ hashed entries |
| `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md` | the security audit, with a remediation table |
| `docs/hackathon/STALE_CLAIM_SWEEP.md` | the 70-row stale-claim audit |
| `SUBMISSION_COPY.md`, `SUBMISSION_CHECKLIST.md` | submission payload and manual boundaries |
| `CURRENT_STATE.md` | the Phase-0 forensic report |
| `docs/hackathon/site/` | the rendered read-only judge page (index.html, model.json, gate.json) |
| `Makefile` (`make review`) | one command to rebuild the page |

## Changed

| Area | Change |
|---|---|
| `reviewer/model.py` | fixed the syntax error that made `mypy` unrunnable and the F841 that failed `ruff`; added the bundle's action target, a settlement-proof field, richer demo entries, `unlisted_files` |
| `evidence/jobbundle.py` | `derive_verdict` honours `verification_ran`; the verifier validates manifest paths, `artifact_count`, the `hashes.sha256` listing, claimed executions and unlisted files |
| `policy/verdict.py`, `policy/decision.py` | a required non-decisive check (`NOT_APPLICABLE`/`SKIPPED`) and an unrecognised required status are now HOLD, not silent passes |
| `procurement/telegraph/ledger.py` | read-only fallback (`mode=ro&immutable=1`, `read_only` flag); deterministic nonce lookup |
| `coordination/journal.py` | a corrupt line is a reported chain finding, not an exception |
| `procurement/telegraph/settlement.py` | docstring corrected to match the height-only comparison |
| docs | 61 stale-claim corrections across 30 files; `docs/hackathon/README.md` and the root `README.md` now point at the page and the dossier |

## Not changed (deliberately)

* **no evidence bytes**: `evidence/**` sealed bundles are untouched and all twelve
  still verify with `findings: none`;
* the six `PRE_EVENT` runs stay labelled pre-event; `CONFIRMED_UNDER_POLICY` is not
  upgraded; the `INCONCLUSIVE` verdict is not rewritten;
* the F1 overlapping-run window is documented, not re-architected;
* `LICENSE.PENDING` stays unresolved.

## Regenerated (not new evidence)

`evidence/demo/{positive,negative}/20261101T1527*-job-*` — the offline replay
bundles, rebuilt by `./scripts/demo.sh`, which reproduces **identical job ids**.
Earlier timestamped copies remain in git history.

---

# Release-candidate / submission pass (2026-11-01, later)

Same boundaries: no new payment, no signing, no broadcast, no history rewrite, no
deletion of sealed evidence, no submission, no push. See
[`docs/hackathon/RELEASE_FREEZE.md`](docs/hackathon/RELEASE_FREEZE.md) for the
frozen record and `docs/hackathon/FINAL_PREFLIGHT.md` for the go/no-go.

## Added

| Path | What |
|---|---|
| `scripts/judge_demo.sh` | ONE judge command: verify frozen evidence → replay both gate outcomes → gate the live purchase → tamper a copy and fail closed. No money, no key, no network. Asserts every expectation |
| `Makefile` (`judge-demo`) | the same command as a target |
| `src/counterproof/sandbox/tmp.py` | sandbox temp roots that the *selected backend* can actually read (see below) |
| `tests/adversarial/test_break_it_gate.py` | 12 deterministic tamper cases against a copy of the **live** bundle; asserts `G0` and that the canonical bundle is untouched |
| `docs/hackathon/COMPLIANCE_MATRIX.md` | Telegraph reviewer rules → code / command / artifact / expected output, nothing PASS without evidence |
| `docs/hackathon/DEMO_SCRIPT.md` | the 3-minute take, keyed to exact commands |
| `docs/hackathon/JUDGE_QUICKSTART.md` | no-context reviewer walkthrough |
| `docs/hackathon/RELEASE_FREEZE.md` | frozen revision, totals, limitations |
| `docs/hackathon/FINAL_PREFLIGHT.md` | READY TO SUBMIT and the manual steps |

## Fixed (both were real, both were reproducible here)

1. **Sandbox mounts from a daemon-invisible temp dir.** A Docker daemon outside
   the caller's mount namespace cannot see the caller's `/tmp`; every payload and
   snapshot mounted from it appeared empty and runs failed with
   `can't open file '/payload/_entry.py'`. Reproduced before the fix (many
   integration/adversarial tests red, `./scripts/demo.sh` red), fixed by rooting
   sandbox temp dirs where the backend can read them, with a one-shot visibility
   probe and an honest fallback. `sandbox_mkdtemp` is now used by the harness,
   the local-check runner and all three snapshot sites.
2. **Shell scripts died on an unwritable `$TMPDIR`.** `mktemp` obeys `TMPDIR`
   blindly; the environment exported a read-only one, so
   `scripts/evidence_manifest.sh --check` aborted before checking anything.
   The scripts now pick the first writable candidate.
3. **`counterproof inspect` refused a sealed job-bundle directory** (`Is a
   directory`), so the obvious way to inspect the frozen purchase failed.
   It now lists a job bundle from its own `hashes.sha256`, and `--artifact`
   pretty-prints a named file; the `run` tar-bundle path is unchanged.

## Changed (docs/UX, evidence bytes untouched)

| Area | Change |
|---|---|
| `JUDGE_DOSSIER.md`, `README.md`, `SUBMISSION_COPY.md`, `SUBMISSION_CHECKLIST.md`, `docs/hackathon/SUBMISSION_EVIDENCE.md`, `docs/hackathon/COMMERCIAL_SUMMARY.md` | point at `judge_demo.sh`; corrected test totals to measured values; removed a duplicated heading; added the commercial fields table (buyer/user/workflow/failure cost/integration/pricing/why Telegraph) |
| `reviewer/render.py` | the page's Reproduce block now shows the one command and the tamper case; footer names the matrix and freeze record |
| `docs/hackathon/EVIDENCE_MANIFEST.sha256` | resealed over the changed claim-bearing docs (still 90 entries) |
| `docs/hackathon/site/` | regenerated from the sealed bundle |

## Not changed (deliberately)

* No evidence bytes: all twelve sealed bundles still verify `findings: none`.
* No new purchase; the epoch slot stays `CONSUMED`.
* The open security items F1/F7/F9/F11/F13/F14/F16–F19/F21–F23 stay open and
  documented in `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md` (F1 is the
  overlapping-run double-send window; single-process at-most-once is safe).

