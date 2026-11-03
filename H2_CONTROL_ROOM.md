# H2_CONTROL_ROOM.md — Counterproof Telegraph Season II control room

**Maintained by:** Jennifer (Claude Opus 4.8), adversarial verification pass
**Opened:** 2026-11-03 · **Last update:** 2026-11-03T16:10Z
**Source of truth.** Every row is either something I re-verified on this machine today, or
something explicitly marked *claimed / pending / human-gated*. Where today's state contradicts an
older judge-facing doc, the contradiction is named, not smoothed over.

---

## 0. One-paragraph reconciliation (read this first)

The task brief treated this as half-built work to drive to completion — *build the x402 path, fund a
wallet, execute the first live purchase, generate the first evidence bundle.* **That premise is
wrong.** The committed tree, and my own independent re-check of the sealed artifacts, show all of
that already happened and was verified on 2026-11-01/02. The x402 purchase settled on Sepolia; the
evidence bundle exists and `verify-job` recomputes it clean; the honest headline result is
`INCONCLUSIVE`. The only genuinely new work in the dead 2026-11-03 session was (a) a clean,
well-tested faucet brace-bug fix and (b) live recon of the Telegraph/Anjoman network. Re-running the
live purchase would re-spend a consumed epoch slot for nothing. The real remaining items are
**human-** and **time-gated**, not engineering.

---

## 1. Control-room fields

| Field | Value (certified 2026-11-03 unless noted) |
|---|---|
| COUNTERPROOF COMMIT | `main @ 1d252b7` "release: Counterproof Telegraph submission" (frozen); review branch `agent/jen-faucet-live-recon-20261103 @ 1074ba8` adds the faucet fix |
| TESTS | **852 passed / 0 failed / 0 skipped**; `ruff` + `ruff format --check` + `mypy --strict` (115 files) all clean; `make check` exit 0, 259.8 s, 2026-11-03T15:58Z — tree **including** the faucet fix. (Committed baseline was 840; +12 new faucet tests.) |
| TELEGRAPH NETWORK | Ethereum **Sepolia** `eip155:11155111`; devnode `https://devnode.telegraphprotocol.com` (discovery `/api/miners`, ask `/engine/v1/ask/<id>`) |
| LIVE INTENTS | **136** canonical on-chain intents (2026-11-03 recon) |
| CHOSEN INTENT | **`SECURITY_REVIEW_GENERAL`** — still live today, **24 miners** |
| ACTIVE MINERS | bound provider **5530 "Telegraph Verity Intelligence"** — present & `active` today, scored epoch 2004 (rank 3); catalogue grew 1877→**1907** miners since selection |
| TEST WALLET GAS | buyer `0xeA426bDBfA2f10f95E56199C0360eBF254285254`; x402 `exact` rail → buyer signs an **EIP-3009** authorization, **gas 0**, facilitator settles; balance pre-covered the buy. All three faucets captcha/bot-gated (see §4) → **human-gated** if ever refunding |
| TEST PAYMENT ASSET | test USDC `0xcc194e1a843b658526d0d5c431f670028582ae17`; **10000 atomic = $0.01** per call |
| x402 | **BUILT + exercised live**: HTTP 402 challenge → EIP-3009 authorization → paid retry (HTTP 200) → on-chain settle. One submission, 0 duplicates |
| FIRST LIVE PURCHASE | **DONE** 2026-11-01T00:07:54Z — tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`, block `12037311`, receipt status `1`, 2 confs |
| SIGNAL HASH | `signal_hash 0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a`; response body `sha256:ac60eac8…044e5`; intent hash `sha256:0e335d02…a35e` |
| RECEIPT | `x-telegraph-receipt` PRESENT (epoch 1951, 10000 uusdc, tx matches settlement); `settlement_proof.json` `SETTLED` under DEPTH_2; ledger one `SETTLED` row, qualifying slot **CONSUMED** |
| VERIFICATION | Independent reproduction **DID NOT RUN** — the paid answer carried no executable counterexample (`kind=NO_TEST`), so `verification/result.json: ran=false`. On-chain re-check `make verify-onchain` → **INDEPENDENTLY_CONFIRMED** (exit 0, 2026-11-02) |
| COUNTERPROOF VERDICT | **`INCONCLUSIVE`** — explicitly *about the purchased intelligence, not the patch*. `PARTIAL_AUTONOMY`, `patch_effect NO_EFFECT`, `reason CONFIRMED_UNDER_POLICY`. Judge-page gate maps this to **HOLD (G3)**. The gate correctly refused to treat an unverified paid answer as truth — **this gap is the thesis, not a defect** |
| EVIDENCE BUNDLE | `evidence/coordination/coord-cf847643ea71044b` (28 artifacts, sealed, `verify-job` clean) + `-provenance` overlay + 10 more bundles (validations/funding/recovery) |
| DEPLOYMENT | Offline judge page: `make review` → `docs/hackathon/site/index.html`, opens from `file://`, hosting *optional*. **No live server, no stable reviewer URL** (no git remote; operator GitHub suspended) |
| ANJOMAN LISTING | **Not listed.** Final entry = **H2 website form** (not GitHub, not on-chain); form **"opens later"** (404 on 2026-11-03); deadline **2026-12-01 23:59 UTC** |
| NOV 14 MILESTONE | "First Integration Milestone" is a **soft progress check — explicitly not a deadline or disqualification rule** (Rules §; timeline.txt). Snapshot prepared: `submission/milestone-14-nov.md` |
| INDEPENDENT TESTERS | **None.** Zero external users, all evidence first-party (stated honestly in `CLAIMS.md`) |
| FINAL SUBMISSION | Payload **prepared** (`SUBMISSION_COPY.md`, `SUBMISSION_CHECKLIST.md`, `submission/`); **NOT submitted** — form not yet open + irreversible human action |
| BLOCKERS | See §3 |
| NEXT ACTION | See §5 |

---

## 2. Phase-by-phase map vs the brief (what is actually done)

| Brief phase | Status | Evidence / note |
|---|---|---|
| 1 Faucet bug | **DONE** | `render_body_template()` + `tests/unit/test_faucet_probe.py`; gate green; committed `1074ba8` |
| 2 Full test gate | **DONE** | 852/0/0, ruff/format/mypy clean, exit 0 (today) |
| 3 Live Telegraph/Anjoman state | **DONE (this pass)** | `docs/telegraph-live-state.md` + timestamped probe dirs |
| 4 Golden intent | **ALREADY CHOSEN** | `SECURITY_REVIEW_GENERAL` / provider 5530 — re-confirmed live |
| 5 Wallet funding | **DONE historically** | preexisting balance covered the buy; faucets captcha-gated → human-only; **no new funding needed** |
| 6 x402 purchase path | **BUILT + LIVE** | settled tx above |
| 7 Spending safety | **DONE** | timer `disabled`/`inactive`, slot consumed; bounded limits in profile |
| 8 Payment idempotency | **DONE** | `one_submission_only=true`, 0 duplicates; 18-firing at-most-once evidence |
| 9 Counterproof verification | **IMPLEMENTED** | purchased-claim vs independent reproduction vs deterministic result vs verdict; live run → INCONCLUSIVE (correct) |
| 10 First evidence bundle | **EXISTS** | `coord-cf847643ea71044b`, 28 artifacts |
| 11 Failure demonstrations | **LARGELY DONE** | `judge_demo.sh` replays REJECT/ACCEPT/HOLD + tamper-detection; see §4 for the 10-case map |
| 12 App UI | **EXISTS** | judge page separates Telegraph intelligence / independent check / evidence / verdict |
| 13 Deployment | **PARTIAL** | offline page only; no stable URL (remote + GitHub gap) |
| 14 Anjoman submission | **PREPARED, HUMAN+TIME-GATED** | website form opens later; Dec 1 deadline |
| 15 Nov-14 milestone | **DONE (snapshot)** | `submission/milestone-14-nov.md`; it is a progress check, not a gate |
| 16 Judging matrix | **COVERED** | `JUDGE_DOSSIER.md` (a `docs/judging-matrix.md` could be added if wanted) |
| 17 Developer activation | **DEFERRED / partly GitHub-gated** | article + tutorial + reusable example not written; testing-invitation needs working GitHub |
| 18 Final submission package | **MOSTLY DONE** | `submission/` has README, architecture, demo, threat-model, artifacts |

---

## 3. Findings & blockers (Jen)

**Findings (verified today):**
1. **Commit-hash drift — RESOLVED 2026-11-03.** Was: `SUBMISSION_CHECKLIST.md` said `8c95ca4`, `submission/artifacts/key_facts.json` cited `9f8e539`, `main` HEAD `1d252b7`. Fixed by tagging the submission revision `h2-submission` → commit `6e9e830` (= `1d252b7` + the two paperwork fixes, on branch `submission/h2-final`); both files now name tag `h2-submission` (`1d252b7`) and the lineage `8c95ca4 → 9f8e539 → 1d252b7`. Nothing rewritten; `main` untouched. Canonical reviewer bundle `out/counterproof-h2-submission.bundle` regenerated from the tag.
2. **Provenance divergence — disclosed, non-fatal.** The paid receipt labels miner `4831` / intent `FACT_CHECK`; the response envelope says `5530` / `SECURITY_REVIEW`; the binding is `5530` / `SECURITY_REVIEW_GENERAL`. `4831` and `5530` are the **registration-id and routing-id of the same provider**. `reconciliation.json` records all three with binding `mismatches: []`, and `JUDGE_DOSSIER.md §6` names it `TELEGRAPH_INTENT_METADATA_DIVERGENCE` (non-fatal). It does not weaken the settlement (independently on-chain-confirmed) and actually illustrates the thesis. No action beyond keeping the disclosure visible.
3. **Secrets audit clean.** pk910 script keyless; `funding.py` uses an accessor, no literal key; probe 64-hex strings are content hashes/prose; no auth headers, no mnemonic, operator email absent.
4. **Timer confirmed dormant.** `counterproof-h2-qualifying.timer` `is-enabled=disabled`, `is-active=inactive`, no row in `list-timers --all`. No standing spend authorization. (Supersedes the stale "re-fires every 2 h" note.)

**Blockers (human / external — none are locally fixable):**
| # | Blocker | Why | Who |
|---|---|---|---|
| B1 | Anjoman final-submission form not open | Form "opens later"; every submit/dashboard URL 404s a client-rendered SPA shell today; deadline 2026-12-01 23:59 UTC | revisit near deadline; operator submits |
| B2 | No reviewer URL | No git remote configured **and** operator GitHub (Rishidar-lab) suspended → GitHub Pages/clone path dead | operator: pick a non-GitHub host, or ship the portable bundle in `out/` |
| B3 | Activation-scoring exposure | Rules §6 (~20/100 pts) rewards GitHub issues/PRs/repro reports; a suspended account cannot produce that evidence | operator: restore GitHub or accept the scoring hit |
| B4 | Form submission is irreversible | Publication; only the operator may do it | operator |

---

## 4. Failure-mode coverage (brief Phase 11) — mapped, not rebuilt

`./scripts/judge_demo.sh` + the sealed fixtures already exercise: malformed/absent intelligence
(→ INCONCLUSIVE/HOLD, the live run itself), unreproduced claim (negative demo → REJECTED/NO_EFFECT),
reproduced contradiction (positive demo → CONFIRMED/REJECT), evidence mutation (`verify-job`
[TAMPER] on an edited copy — `site-tampered-live-HOLD`), budget/at-most-once (18 blocked firings,
0 spend), duplicate payment (`one_submission_only`). Not separately demonstrated as live network
outages (correctly — those are faked with deterministic fixtures, never by taking the network down).

---

## 5. Next actions

**Jen can still do locally (reversible):** ship a portable reviewer artifact (`git bundle` of `main`
in `out/`) so reviewer-access does not depend on GitHub; optionally add `docs/judging-matrix.md`;
optionally draft Phase-17 developer-activation content.

**Operator-only (do not automate):**
1. Decide commit-freeze: tag/`re-freeze` the submission against `1d252b7` and reconcile
   `SUBMISSION_CHECKLIST.md` / `key_facts.json` (finding #1).
2. Choose reviewer-access host (non-GitHub) or publish the `out/*.bundle`.
3. When the H2 form opens (before 2026-12-01 23:59 UTC): submit using `SUBMISSION_COPY.md` /
   `SUBMISSION_CHECKLIST.md §A`.
4. **No new live purchase is required** — the qualifying slot is consumed and the result is final.
