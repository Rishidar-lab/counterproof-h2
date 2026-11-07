# COUNTERPROOF_HANDOFF.md — Telegraph H2 closure & SWARMTRACE-W handoff

**Author:** Jennifer (Claude Opus 4.8), adversarial reconciliation pass
**Date:** 2026-11-04 (checks timestamped UTC below) · **Host:** CYPHERDOME · **User:** parzival
**Verdict:** Counterproof H2 is **READY-BUT-BLOCKED → ENTRY_NOT_CONFIRMED**. The block is
**human/time-gated** (submission form not open + operator auth/consent), *not* engineering. No new
build was started; the frozen implementation is preserved. **This is not "done."**

> This supersedes the running notes in `CONTINUE.md` for the 2026-11-04 pass. The requirements matrix
> below was independently re-verified by a 6-agent adversarial workflow (0 errors) **and** by first-hand
> checks on this machine; where a prior doc overclaimed, it is named, not smoothed over.

---

## 1. Repository / branch / ancestry (verified)

| Field | Value |
|---|---|
| Repo path | `/home/parzival/counterproof` |
| Current branch / HEAD | `agent/jen-faucet-live-recon-20261103` @ `0bde63e` (= `2a03afb` + the payload/validator checkpoint §6; carries the faucet fix) |
| Frozen submission code | `main` @ **`1d252b7`** "release: Counterproof Telegraph submission" |
| Submission revision | tag **`h2-submission`** (annotated obj `9a48382`) → commit **`6e9e830`** = branch `submission/h2-final` |
| Ancestry (verified) | `a43f54bb` (in-window run, 2026-11-01) ⊆ `1d252b7` (frozen, 2026-11-03) ⊆ `6e9e830` (tag) |
| Frozen vs submission delta | `6e9e830` changes **only** `SUBMISSION_CHECKLIST.md` + `submission/artifacts/key_facts.json`; **src tree identical** (`3b540665…`), confirmed by tree-hash |
| Dirty state (preserve) | timer-churned `ops/h2/{STATUS.md,form-checks.log,submission-state.json}`; untracked `CONTINUE.md`, `ops/h2/reviewer-site/`; **+ this session's edits (§6)** |

Working-branch `src` (`5670a250…`) differs from frozen because the faucet fix `1074ba8` lives on this
branch and is **deliberately excluded from the frozen submission**.

## 2. Test commands, exit codes, results (FRESH this session unless marked historical)

| Command | Tree | Result | Exit |
|---|---|---|---|
| `make check` (ruff+ruff format+mypy --strict+pytest -ra; offline, no money) | **HEAD `2a03afb`** | **852 passed / 0 / 0**, lint+format+mypy clean, 254.34 s — **FRESH 2026-11-04** | **0** |
| `ruff check .` / `ruff format --check .` | **frozen tag** | All checks passed / 181 files formatted (clean) — **FRESH 2026-11-04** | 0 |
| full `pytest -ra` | **frozen `1d252b7`** | **840 passed / 0 / 0** (801+17-skip bwrap-only) — **HISTORICAL** (RELEASE_FREEZE.md; *not* re-run this pass) | — |
| `python -I ops/h2/validate_payload.py` | payload | **PASS** (0 errors, 3 operator-gated warnings) — FRESH | 0 |
| `make verify-onchain` | sealed bundle | **INDEPENDENTLY_CONFIRMED** (read-only, 9 RPC calls, every field reproduced) — **FRESH 2026-11-04** | 0 |

Gotcha found & fixed this pass: the uncommitted ops helper `ops/h2/validate_payload.py` was not
`ruff format`-clean, so `make check` on the working tree failed (exit 2) until formatted. That file is
**absent from the frozen submission** (`1d252b7`/tag), so it never affected the submission's own gate.

## 3. Requirements → evidence matrix (10 areas; independently re-verified)

| # | Requirement | Status | Evidence (verbatim anchor) | Gap / residual risk |
|---|---|---|---|---|
| 1 | Working application | **SATISFIED (frozen)** | `scripts/judge_demo.sh`, `docs/hackathon/site/index.html`, Makefile `judge-demo` — all in tag `h2-submission` | cold-start `make bootstrap` needs PyPI+Docker; sandboxed replay needs a backend; judge_demo RUN itself is offline |
| 2 | Autonomous M2M Telegraph purchase | **SATISFIED (evidenced)** | sealed journal: EIP-3009 self-signed, `payment_attempts:1`, `human_interventions:[]`; label **PARTIAL_AUTONOMY** | "no human signature" is first-party (on-chain indistinguishable); run timer-fired on a pre-scripted need; key+faucet were human-onboarded (disclosed, `CLAIMS.md`) |
| 3 | Meaningful use of purchased intel | **INCONCLUSIVE BY DESIGN (correct)** | `verification/result.json` `ran:false`, `kind=NO_TEST` → gate **HOLD (G3)** | paid answer carried no runnable counterexample; this is the thesis (fail-closed), **not** a defect — do not "upgrade" it |
| 4 | Supported network + event-period | **SATISFIED (evidenced + chain-anchored)** | `run_context.json` `IN_EVENT_WINDOW`; **block 12037311 chain ts `2026-11-01T00:07:24Z`**; Sepolia `eip155:11155111` | margin is ~7.4 min past 00:00 UTC; rules state the *date* ("Nov 1", "all times UTC") not an exact opening instant — chain ts removes the local-clock risk but not a hypothetical "later kickoff" reading |
| 5 | Realistic new-input reproduction | **INCONCLUSIVE BY DESIGN** | 3/3 pass-BASE/fail-HEAD exists **only** on the synthetic planted-regression fixture; live input → INCONCLUSIVE | no live/paid input has carried a runnable counterexample; honest-unresolved arm only (payload §6 corrected to stop conflating the two) |
| 6 | Negative / failure case | **SATISFIED (evidenced)** | tested assertions: wrong-chain→REJECT, ambiguous settlement→no-retry, at-most-once ledger, tamper→HOLD (`tests/…`, `judge_demo.sh` step 6) | vocabulary collision: demo "REJECTED"/gate "ACCEPT" wording could confuse a judge (clarity defect, not logic); suite not re-executed this pass |
| 7 | Reviewer access | **PARTIAL / HUMAN-GATED** | bundle sha256 **MATCH**; clone+checkout **verified**; `reproduce` fixed | OBTAIN half gated: `hosted_url:NONE` (GitHub suspended, no remote), form not open → judge cannot self-serve today |
| 8 | Commercial explanation | **SATISFIED (after §6 fix)** | `COMMERCIAL_SUMMARY.md`: "still no external user / zero revenue", mission cos = "example buyers" | was a usefulness overclaim in `what_it_does_today` (fixed this pass) |
| 9 | Educational / demo evidence | **PARTIAL / HUMAN-GATED** | demo video **NOT RECORDED** (disclosed ≥3 places); proposed equivalent = offline judge page + `judge_demo.sh` | acceptance of the equivalent is a judge decision (NOT_VERIFIABLE_HERE); `reviewer-site/index.html` "Recorded demonstration" wording is misleadable; `DEMO_3MIN_SCRIPT.md` cites stale "818" |
| 10 | Submission fields + consent | **SATISFIED (held)** | `human_gated_before_submit[]`; `team_contact`+`showcase_permission` = **PENDING_OPERATOR**; final submit "irreversible" | consent correctly *not* pre-decided; submission act = ENTRY_NOT_CONFIRMED by design |

**Critical honesty check (held):** a successful payment / testnet tx / integrity check does **not**
prove the purchased result was useful. INCONCLUSIVE / NO_EFFECT / HOLD are preserved everywhere; the
cross-cutting overclaim critic found **no** external-user/customer/adoption/revenue claim (189 honesty
anchors; "none / none / none"). Secrets scan of reviewer-facing artifacts: **clean** (no key/mnemonic,
operator email not baked in).

## 4. Official entry status

**ENTRY_NOT_CONFIRMED.** Distinguishing the layers:
- **Local frozen package** — READY (tag `h2-submission`, bundle `out/counterproof-h2-submission.bundle`, sha recorded).
- **Anjoman/forum listing** — none ("Not listed").
- **Official entry draft** — payload prepared & validated (`ops/h2/submission-payload.json`), not filed.
- **Official submitted entry** — **NO.** `ops/h2/submission-state.json`: `state=READY`, `submitted.done=false`, `confirmation_id=null`.
- **Accepted/confirmed entry** — NO.

Live re-check 2026-11-04T15:30Z (first-hand curl): `hackathon.telegraphprotocol.com/rules` & `/timeline`
→ **200** (rules host reachable); `anjoman.ai/` apex → 200 but `anjoman.ai/submit` + `/dashboard/submit`
→ **404 / CLOSED** (submission form not open). Event window **2026-11-01 → 2026-12-01 23:59 UTC**;
final submission belongs to the final week (24 Nov–1 Dec). Nov 14 is a soft progress check, not a gate.

## 5. Outstanding requirement, exact blocker, next action

**Outstanding technical requirement for the submission itself: NONE that is locally fixable.** The
qualifying event-period purchase is done, in-window (chain-anchored), on-chain re-confirmed; the code is
frozen, gated green, and secret-clean. What remains is human/time-gated:

| # | Blocker | Owner | Note |
|---|---|---|---|
| B1 | Anjoman submission form not open | time | watch `ops/h2/form-checks.log` (read-only `counterproof-h2-formwatch.timer`, every 45 min) or `ops/h2/check_form.sh`; deadline 2026-12-01 23:59 UTC |
| B2 | No reviewer URL | operator | GitHub (Rishidar-lab) suspended, no remote → ship `out/counterproof-h2-submission.bundle` or pick a non-GitHub host for the judge page |
| B4 | Final submit is irreversible + needs operator-authenticated `anjoman.ai` account | operator | **HUMAN_ACTION_REQUIRED** — Jen stops at PREFLIGHT |

**Next action (operator, when the form opens):** (1) confirm `team_contact` + `showcase_permission`;
(2) *(recommended)* seal a `make check` log of the exact frozen revision `1d252b7` into the evidence
manifest, and normalize the doc test-counts to 840-frozen; (3) **re-query existing entries for
idempotency_key `counterproof-h2-apps-1d252b7`** before filing (avoid duplicate); (4) attach the bundle
or publish the reviewer host; (5) authenticate on `anjoman.ai` and submit `ops/h2/submission-payload.json`.
**No new live purchase is required** (slot consumed; result final). No spend / no mainnet.

## 6. This session's changes (reversible; for operator review)

The two files below were **committed at `0bde63e`** on this feature branch (checkpoint requested by the
operator, 2026-11-04); the frozen `1d252b7` and tag `h2-submission` are untouched. Revert the whole
checkpoint with `git revert 0bde63e`, or restore a single file with `git checkout 2a03afb -- <path>`.
The timer-churned `ops/h2/{STATUS,form-checks,submission-state}` and the untracked docs were deliberately
left out of the commit.

- `ops/h2/validate_payload.py` — `ruff format` only (cosmetic list reflow; unblocks `make check`). AST-verified.
- `ops/h2/submission-payload.json` — four honesty/consistency corrections (validator still PASS):
  1. `reviewer_access` → canonical sha-recorded bundle `out/counterproof-h2-submission.bundle` + a **verified** `reproduce` (`git clone … && git checkout h2-submission && …`); `reproduce_note` records the clean-clone alternative (main bundle **verified** to clone directly to `main @ 1d252b7`).
  2. `test_report` → split **frozen 1d252b7 = 840** (documented) vs **HEAD = 852** (fresh this session); prior payload had misattributed 852 to `1d252b7`. Sealed-log caveat added.
  3. `commercial_questions.what_it_does_today` → de-conflated: LIVE paid buy = INCONCLUSIVE/HOLD; the **3/3** reproduction is the **synthetic fixture**, not the paid answer.
  4. Added `x402_proof.block_timestamp_utc` (chain-anchored `2026-11-01T00:07:24Z`) + a `provenance_linkage` block reconciling `a43f54bb` (sealed run) → `1d252b7` (submission).

## 7. Flagged — NOT changed (operator decides; some are baked into frozen `1d252b7`)

Editing frozen docs would break the freeze, so these are flagged, not rewritten:
- `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER.md:1304` labels the event-window membership "VERIFIED", but the dossier's own taxonomy reserves VERIFIED for chain/code/file re-checks; it was a local-clock label. (Now chain-anchorable via block ts — see §3/§6 — but the frozen wording stands.)
- `JUDGE_DOSSIER.md §3` "observed by a third party" overstates "a non-submitter **local** process."
- `docs/hackathon/DEMO_3MIN_SCRIPT.md` cites stale "818-test suite".
- `docs/hackathon/TELEGRAPH_REQUIREMENTS.md:40` status still "AMBER; integrated send absent" (stale vs the sealed Nov 1 run).
- `MANUAL_ACTION_REQUIRED.md` still says the qualifying timer is "still armed / re-fires every 2h" — **superseded**: `counterproof-h2-qualifying.timer` is `disabled`+`inactive` (control-room finding #4, re-confirmed by `systemctl --user` 2026-11-04). No standing spend authorization.
- `ops/h2/reviewer-site/index.html` describes itself as a "Recorded demonstration" (could imply a video exists).
- Test-count drift across docs (806 sealed / 818 / 840 frozen / 852 HEAD) — normalize to **840 frozen / 852 HEAD**.

## 8. Safety posture (re-confirmed 2026-11-04)

- Spend timer `counterproof-h2-qualifying.timer`: **disabled + inactive** (no standing authorization). Read-only `counterproof-h2-formwatch.timer`: active (form-watch only).
- Qualifying slot **consumed**; no second qualifying purchase possible in-epoch. No mainnet; buyer wallet needs no key handling for submission.
- Disk: 2.4 G free (99% used) — generated nothing large; scratchpad clones cleaned.

## 9. SWARMTRACE-W readiness (handoff target)

Separate repo `~/swarmtrace-w` (Counterproof work did **not** touch it). State 2026-11-04:
- Branch `agent/deepseek-swarmtrace-w-20261102` @ `4582bdc`, **clean working tree**.
- Has `release: SWARMTRACE-W competition submission` (`94d8f20`), "10/10 steps REPRODUCE COMPLETE" (`6dc3b9c`), precision/recall/F1 committed, tag `preexisting-baseline-pre-sprint-20261104`, refreshed `README.md`/`CONTINUE.md`.
- The memory note "run uncommitted / write-up missing" is **stale** — the run is committed and a write-up layer exists.
- Sprint window Nov 6–8. Its own `CONTINUE.md` governs; **do not re-prereg after the run**.

**System is ready to switch to SWARMTRACE-W:** Counterproof holds no locks or spend timers, is cleanly
checkpointed (this doc + `CONTINUE.md`), and its only open items are the human/time-gated submission.
