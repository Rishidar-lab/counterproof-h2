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
