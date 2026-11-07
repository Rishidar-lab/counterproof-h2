# CONTINUE.md — Counterproof H2 (competition task log)

**Updated:** 2026-11-07T15:00Z by Jennifer. **Verdict: READY-BUT-BLOCKED → ENTRY_NOT_CONFIRMED.**
Nothing submitted, posted, published or spent. **This is not "done."**

## Read these first (written 2026-11-07)

| File | What it is |
|---|---|
| **`COUNTERPROOF_CURRENT_STATUS.md`** | Full status + the 6 findings (F1–F6). **Start here.** |
| `COUNTERPROOF_REPRODUCIBILITY.md` | How to run it (Rules §8 item 03) + the sandbox prerequisite |
| `COUNTERPROOF_DEMO_SCRIPT.md` | 4-minute demo, 7 beats, real measured outputs |
| `H2_MILESTONE_20261114.md` | Nov-14 milestone record + ready-to-post short form |
| `H2_FINAL_SUBMISSION_PAYLOAD.md` | The official entry, Rules §8 items 01–06 |
| `H2_SUBMISSION_RECEIPT.md` | NO RECEIPT + the fill-at-submission template |

Earlier passes: `COUNTERPROOF_HANDOFF.md` (2026-11-04), `H2_CONTROL_ROOM.md`, `ops/h2/STATUS.md`.
**Superseded:** `ops/h2/milestone/milestone-update-20261107.md` (03:02Z) — its root-cause diagnosis
is wrong, see `COUNTERPROOF_CURRENT_STATUS.md` §2.3.

## Refs (verified 2026-11-07)

- Repo `/home/parzival/counterproof`, **no git remote**
- Branch `agent/jen-faucet-live-recon-20261103` @ **`0bde63e`**
- Frozen app commit `main` @ **`1d252b7`**; submission tag **`h2-submission`** → `6e9e830`
- Ancestry: `a43f54bb` (sealed run) ⊆ `1d252b7` ⊆ `6e9e830`
- Public reviewer page **LIVE**: `https://rishidar-counterproof-h2-reviewer.static.hf.space/`
- Public bundle verified 3 ways, sha256 `468a7337…89a4`; clone tree `d873022c…40b8` = local tag's tree

## Measured this pass (all fresh, UTC)

| Command | Ref | Result |
|---|---|---|
| ruff + format + mypy + pytest | **tag `h2-submission`** | clean · **820 passed / 0 failed / 20 skipped** (840 collected) · **exit 0** |
| pytest | branch `0bde63e` | 833 passed / 0 failed / 19 skipped (852 collected) · exit 0 |
| `./scripts/judge_demo.sh` | working tree | **PASS**, exit 0, 9 s — G0/G1/G2/G3 all exercised |
| `make verify-onchain` | sealed bundle | **INDEPENDENTLY_CONFIRMED**, exit 0 |
| `ops/h2/validate_payload.py` | payload | **PASS** (0 errors, 2 operator-gated warnings) |
| `ops/h2/check_form.sh` | 9 URLs | all **CLOSED** (404 on the H2 website *and* anjoman.ai) |

**Test-count reconciliation:** `852` = development-branch **collection** count; `840` = frozen
collection count; `852 − 840 = 12` faucet-fix tests excluded from the submission. The 20 skips are
the Docker sandbox lane (host disk 100 % full). Historical `801/17`, `806`, `818`, `727/5/120` all
preserved in `COUNTERPROOF_CURRENT_STATUS.md` §2.2.

## Changes made this pass (all reversible, frozen refs untouched)

| File | Change | Revert |
|---|---|---|
| `ops/h2/check_form.sh` | **F4 fix** — watch the official H2 website, not just anjoman.ai (9 URLs) | `git checkout -- ops/h2/check_form.sh` |
| `ops/h2/submission-payload.json` | corrected test report, withdrew the 4831 "same provider" claim, added rules-fit + exact cost + registration risk | backup in scratchpad |
| `ops/h2/submission-state.json` | appended a transition entry (no state change) | — |
| `ops/h2/reviewer-site/index.html` | **corrected page, STAGED but NOT published** (publish 403'd on a read-only HF token); pre-correction version backed up in the session scratchpad | restore from the scratchpad backup |
| 6 × `*.md` deliverables | new | delete |

`main` = `1d252b7`, tag obj = `9a48382` — **unchanged**. Lint/format/mypy clean after the edits.

## Decisions taken 2026-11-07

| Decision | Outcome |
|---|---|
| Publish the corrected reviewer page | **Approved → publish FAILED.** Only a `role: read` HF token exists here (`403 … must use a write token`). Page **staged** at `ops/h2/reviewer-site/index.html`. **The live Space still serves both wrong claims.** |
| Registration | ✅ **Confirmed by the operator** (rests on your word — no artifact exists) |
| One more bounded purchase | **Plan only, do not run** → `ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md`. No spend authorization created |
| Demo | ✅ **Recorded** → `ops/h2/demo/counterproof-h2-demo.cast`, 3 m 21 s |

## Open — operator only

1. **⚠️ TOP PRIORITY — publish the corrected page.** Two false claims are live on your entry's
   public page right now. Either `export HF_TOKEN=<write-scoped token>` and tell me (one command),
   or upload `ops/h2/reviewer-site/index.html` via the Space's **Files → Add file** tab. It is one
   self-contained 9.4 KB file, no build step.
2. **Post the Nov-14 milestone** (`H2_MILESTONE_20261114.md` §6) — update #1 of the ≥3 the 20 growth
   points require. Currently 0 posted. Publish the corrected page **first**, since the post links it.
3. **Decide** `showcase_permission` (and re-confirm `team_contact` for filing).
4. **Before any extra purchase:** do step 1 of the runbook (`mapping.py` extraction, offline, free).
   Spending without it most likely buys a third HOLD.
5. **Free disk** — 708 MB on `/`, 100 % full. Blocks the Docker sandbox image, `make bootstrap`,
   and any `agg` install needed to render the cast to MP4.

## Next command

`cat COUNTERPROOF_CURRENT_STATUS.md` · then `tail ops/h2/form-checks.log` (watcher runs every 45 min).

No purchase, payment, signing, mainnet tx, deploy, post, publication or submission occurred.
