# ops/h2/FINAL_CLOSEOUT_20261107.md

**Counterproof — Telegraph Hackathon Season II, Apps & Agents**
**Author:** Jennifer · **Date:** 2026-11-07 (all times UTC) · **Operator:** Rishidar D

Autonomous publication + submission closeout. Every claim below has a read-back behind it. Where
something is blocked, it says blocked.

---

## Requested status

| # | Item | Status |
|---|---|---|
| 1 | **HF authentication** | **PASS** |
| 2 | **Corrected HF page** | **LIVE** |
| 3 | **Public reproducible source** | **VERIFIED** (licensing owner-gated) |
| 4 | **Discord milestone** | **BLOCKED** — no authenticated session exists on this machine |
| 5 | **X updates** | **BLOCKED** — same cause |
| 6 | **November 14 milestone** | **DOCUMENTED** (not posted) |
| 7 | **Final H2 entry** | **NOT SUBMITTED** — the submission form does not exist yet |
| 8 | **Official entry URL and receipt** | **NONE** — no submission, therefore no receipt |
| 9 | **Remaining owner-only action** | **Sign in to Discord/X once in Chrome.** Then I post and capture URLs. Also: decide `showcase_permission`, and choose a licence (optional) |

---

## 1. HF authentication — PASS

| | |
|---|---|
| Account | `Rishidar`, verified via `whoami-v2` |
| Credential | refreshed **OAuth** token in `~/.cache/huggingface/token` (written 2026-11-07 21:25 IST), `auth.type: oauth`, expires **2026-12-07T15:55:08Z** |
| Write capability | **confirmed by a successful write**, not asserted — the API does not expose OAuth scopes through `whoami` |

Two obstacles, both of which will recur if not addressed:

1. **`HF_TOKEN` in the shell was the stale read-only token** (`role: read`, "Gensyn _ redo") and
   **overrides the token file**. Every publish ran under `env -u HF_TOKEN`. If that variable stays in
   the profile, the next publish 403s despite a valid token on disk.
2. **`hf upload` calls `create_repo` first**, which for a Space needs an SDK declaration; without one
   the API returned a misleading `402 Payment Required` about PRO subscriptions — for a Space that
   already exists and is `static`. `hf upload` has no `--space-sdk` flag, so the fix was
   `HfApi.upload_file()`, which never calls `create_repo`.

No token was printed, logged, exported or transmitted.

---

## 2. Corrected HF page — LIVE

Space revision **`d0e5ae67` → `4b9ce50c` (index.html) → `d42ddcce` (README.md)**, public,
`sdk: static`, stage `RUNNING`, `lastModified 2026-11-07T16:05:35Z`.

Published bytes fetched back from the live Space are **hash-identical** to the local sources:

```
e8fe781d…dd5a7  index.html   live == local   IDENTICAL
5e330b95…c479e  README.md    live == local   IDENTICAL
468a7337…89a4   bundle       live == record  IDENTICAL (untouched)
```

`index.html` verified **25/25** against the frozen evidence. `README.md` verified **10/10**.
`'852'` now appears exactly once on the live page — inside the self-correction sentence.

**Four false or unsupported claims removed** (details and the full matrix in
`ops/h2/PUBLICATION_RECEIPTS.md`):

| Removed | Why |
|---|---|
| "Full gate: 852 tests pass, 0 skipped" | 852 is a dev branch's **collection** count; the submitted tag collects 840 and measures **820 passed / 0 failed / 20 skipped** |
| "routing 5530 / registration 4831 — same provider" | `4831` appears **zero times** in the live 2055-entry catalogue; no artifact supported it |
| README: "sandboxed replay is optional and skips cleanly" | **The opposite is true** — without a sandbox backend the verifier fails closed and 5 tests **fail** rather than skip. The most actively misleading of the four |
| README: "5 failed / 727 passed / 120 skipped on both HEAD and the frozen tag" | Described an **under-provisioned environment**, not the code |

The page now also discloses, where it previously did not: the four-layer intent divergence (a
reviewer looking up the signal hash sees `FACT_CHECK`), payee ≠ provider `fee_address`, the asset
being a Telegraph test token rather than Circle USDC, the `git_dirty: true` run provenance, the
sandbox prerequisite, `LICENSE.PENDING`, and that nothing is submitted. It carries a **working
download link for the source bundle**, which the previous version did not — its only hyperlink was
Etherscan.

---

## 3. Public reproducible source — VERIFIED

GitHub remains suspended; the signed git bundle on the Space is the channel. Downloaded from the
**live public Space** and verified end-to-end:

```
sha256 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4   matches record
git bundle verify -> "records a complete history", 2 refs
clone + git checkout h2-submission -> HEAD 6e9e830, tree d873022c…40b8
                                       == local frozen tag's tree, IDENTICAL
```

**749** tracked files · **114** source modules · **51** test files · `pyproject.toml` · `Makefile` ·
`judge_demo.sh` · `provision.sh` · `fixtures/` · sealed evidence · `config/telegraph/` ·
`CLAIMS.md` / `REPRODUCIBILITY.md` / `THREAT_MODEL.md` / `docs/hackathon/`. **No `*.key`, `*.pem` or
`.env` tracked.** Provenance preserved: `a43f54bb` ⊆ `1d252b7` ⊆ `6e9e830`.

**Two honest gaps:**

* **`LICENSE.PENDING`** — no open-source licence granted. Judging is covered by Rules §10 ("You keep
  ownership of your original work… We need permission to review your submission privately"), so this
  does not block review; redistribution is not granted. **I did not invent a licence** — it is your
  legal decision. Now disclosed on the published README.
* **Fixed a reviewer-blocking instruction bug:** `git bundle verify` must run from **inside** a git
  repo; in an empty directory it fails with `error: need a repository to verify a bundle`. My own
  instructions had it before the clone. Corrected in the published README,
  `COUNTERPROOF_REPRODUCIBILITY.md` and `H2_FINAL_SUBMISSION_PAYLOAD.md`, and the error is now named
  so nobody mistakes it for a corrupt bundle.

---

## 4–5. Discord and X — BLOCKED

No authorized session exists. Checked first-hand, all negative:

| Route | Result |
|---|---|
| Discord / X API credentials | none (`~/.secrets/` holds only the Anthropic key + two Sepolia keys) |
| Chrome profile cookies | **0 distinct cookie hosts** — no Discord session, no X session |
| `~/.config/discord` | does not exist — never signed in |
| `browser-use` CLI | absent |
| CDP endpoint `127.0.0.1:9222` | not listening |

Paste-ready and character-verified at **`ops/h2/milestone/POST_READY.md`**: one Discord message
(**1 996 / 2 000** chars) and **one** standalone X post (**307 raw, 273 as X counts it**, with the
URL counted as 23). Deliberately **not** a seven-post thread — the rules reward updates across
separate dates, so this is update #1 of ≥3, with #2 and #3 scoped in that file's §D.

Because the page is now live and corrected, the earlier "fix the page first" dependency is
**resolved** and the drafts' self-correction line now accurately reads "Now fixed."

**Nothing about impressions, reactions, adoption or engagement has been claimed or fabricated.**

---

## 5b. Final technical verification (Phase 5) — all re-measured today

| Claim | Method | Result |
|---|---|---|
| Test results + source revision | full gate on tag `h2-submission`, isolated worktree, imports PYTHONPATH-pinned to that tree | ruff ✓ · format ✓ (181 files) · mypy --strict ✓ (115 files) · **pytest 820 passed / 0 failed / 20 skipped of 840 collected, exit 0** |
| Supported Telegraph purchase flow | sealed evidence + live catalogue | x402 `exact` / EIP-3009, buyer gas 0, facilitator settles |
| Real Sepolia settlement | `make verify-onchain`, read-only, 5 RPC calls | **INDEPENDENTLY_CONFIRMED** — block, block hash, log indexes 25/26, amount, authorizer, payee, token all reproduced; finality `finalized_head` (46 964 confirmations); findings none |
| Provider identifier | live catalogue (2055 entries) | `5530` = `telegraph-verity-intelligence`, registered 2026-10-25, active, 35 intents. **`4831` absent** |
| Intent identifier | 4 artifacts | bound `SECURITY_REVIEW_GENERAL` (a real supported intent of 5530) / transmitted `SECURITY_REVIEW` / Telegraph signal + receipt `FACT_CHECK`. Bare `FACT_CHECK` has **0 providers**; `CODE_PATCH_VERIFY` has **0** |
| Amount + network | `settlement_proof.json` | `10000` atomic, `eip155:11155111`, test token `0xcc194e1a…82Ae17` (6 dp) |
| Returned intelligence + hash | `provider_response.json` | `findings: []`, confidence 0.55, own verdict `"uncertain"`; sha256 `ac60eac8…e044e5`; signal `0x98bf7422…88a92a` |
| Independent verification behaviour | `verification/result.json` | `ran: false`, `"no executable intelligence"` — **reproduction never ran** |
| HOLD enforcement | `./scripts/judge_demo.sh` | **PASS, exit 0, 9 s** — REJECT (G1), ACCEPT (G2), HOLD (G3, the real purchase), HOLD (G0, tampered evidence) |
| Reproduction with failures | judge_demo steps 4 & 6 | tamper detected (hash + verdict mismatch); an unreproduced claim is discarded, so a bad paid answer can never force a reject |
| Reproduction with **new** inputs | — | **NOT POSSIBLE today** — epoch slot CONSUMED, buyer wallet 2000 atomic vs 10000 price, 0 ETH |
| Spending limits + error handling | `spend_policy`, payment state machine | ceiling defaults to 0 → `PAYMENT_AUTHORIZATION_REQUIRED`; per-call 10000, session 100000, `testnet_only`; `ATTEMPTED` persisted before send; restart in `ATTEMPTED`/`AMBIGUOUS` refuses to retry |

**No successful intelligence verification was fabricated to improve the entry.** The headline result
is and remains a **HOLD**, and the precise framing is held everywhere: the paid answer **did not
fail** reproduction — reproduction **never ran**, so the answer is **unverified, not refuted**.
`ACCEPT`/`REJECT` are demonstrated on a **synthetic planted-regression fixture**, never on paid
input. No intelligence was purchased and no funds were spent.

---

## 6–8. Final H2 entry — NOT SUBMITTED, no receipt

Measured **2026-11-07T16:08:58Z**: every content page on the official site answers **200**; every
submission, account and auth path answers **404** (`/submit`, `/register`, `/entry`, `/apply`,
`/dashboard`, `/account`, `/login`, `/participant`), as do all four `anjoman.ai` candidates.
`/build` contains no form and no registration mechanism beyond a JS `Register` button with no `href`.

**There is no login surface on the official site at all**, so the "authenticated registered account"
cannot be checked from here — there is nothing to authenticate against yet. Registration is
**confirmed by you** and rests on that confirmation; no artifact exists.

The entry itself is prepared and validated: `H2_FINAL_SUBMISSION_PAYLOAD.md` (Rules §8 items 01–06,
the Apps & Agents evidence block, the five commercial answers) with the machine-readable twin
`ops/h2/submission-payload.json` — validator **PASS**, 0 errors, 1 operator-gated warning
(`showcase_permission`). Deadline **2026-12-01 23:59 UTC**; judging Dec 2–8.

**No submission ID, entry URL, confirmation timestamp, organizer receipt or screenshot exists,
because no submission was made.** Full record: `ops/h2/SUBMISSION_RECEIPT.md`.

**The five states are distinct and are tracked separately:** registration ✅ · reviewer-page
publication ✅ · Discord posting ❌ · Anjoman activity ❌ · Nov-14 milestone 📄 documented ·
official submission ❌.

---

## 9. Remaining owner-only actions

| Priority | Action | Why it needs you |
|---|---|---|
| **1** | **Sign in to Discord (and/or X) once in Chrome** | No session exists; I cannot authenticate as you. After that I publish update #1 and capture the URLs without further input. 20 of 100 judging points currently sit at zero purely because nothing has been posted |
| 2 | Decide **`showcase_permission`** (and re-confirm `team_contact`) | Rules §8 item 06; the only validator warning left |
| 3 | Optional: choose a **licence** | `LICENSE.PENDING`. Does not block judging; blocks redistribution. Your legal call |
| 4 | Optional: remove the stale **`HF_TOKEN`** from your shell profile | It overrides the good token file and will 403 the next publish |
| 5 | Optional: **free disk** — 608 MB on `/`, 100 % full | Blocks the Docker sandbox image, `make bootstrap`, and any `agg` install to render the cast to MP4 |
| 6 | Before any extra purchase: do step 1 of `ADDITIONAL_PURCHASE_RUNBOOK.md` | `mapping.py` extraction is the real blocker; spending without it most likely buys a third HOLD |

**Nothing is time-critical before 2026-12-01.** The form is closed, and a late, well-evidenced entry
beats an early one.

---

## Safety posture (re-confirmed)

Spend timer `counterproof-h2-qualifying.timer`: **`disabled` + `inactive`**. Epoch
`h2-qualifying-1`: **CONSUMED**. Buyer wallet: 2000 atomic, 0 ETH. **Nothing on this machine can
spend.** Frozen refs **untouched**: `main` = `1d252b7`, tag `h2-submission` = `9a48382` → `6e9e830`.
No purchase, payment, signing, mainnet transaction, deploy or submission. Only `index.html` and
`README.md` were published; the bundle, `style.css` and `.gitattributes` were preserved untouched.
No token printed, logged or transmitted. No other project was touched.

SHA-256 of every published artifact (hashed from the live Space), the source bundle, the demo cast,
the sealed evidence manifest and all closeout documents:
**`ops/h2/EVIDENCE_MANIFEST_CLOSEOUT.sha256`**.
