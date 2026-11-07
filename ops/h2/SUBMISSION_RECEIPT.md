# ops/h2/SUBMISSION_RECEIPT.md

**Subject:** Telegraph Hackathon Season II — Counterproof, Apps & Agents
**Author:** Jennifer · **Date:** 2026-11-07 (UTC)

> Canonical receipt-state file. The repo-root `H2_SUBMISSION_RECEIPT.md` holds the longer
> readiness narrative; **this file is the authoritative receipt record.**

---

## STATUS: **NOT SUBMITTED**

There is **no submission ID, no entry URL, no confirmation timestamp, no organizer receipt and no
confirmation screenshot — because no submission has been made.**

Per the mission's own rule: *"If no official receipt exists, status remains NOT SUBMITTED."*
It does.

```
state                : READY
blocker              : EXTERNAL_BLOCKER:FORM_NOT_OPEN
submitted.done       : false
submission_id        : null
entry_url            : null
confirmation_ts      : null
organizer_receipt    : null
confirmation_shot    : null
verified             : false
idempotency_key      : counterproof-h2-apps-1d252b7
application_commit   : 1d252b7a2ec212e910084531fc235cbc0e9c307c
submission_tag       : h2-submission (9a48382 -> 6e9e830)
```

Machine-readable source of truth: `ops/h2/submission-state.json`.

---

## Why: the form does not exist yet

Measured **2026-11-07T16:08:58Z**, read-only, 9 candidate URLs plus a broader probe of the official
site. Every content page answers 200; **every submission, account and auth path answers 404.**

| Path on `hackathon.telegraphprotocol.com` | Code |
|---|---|
| `/`, `/rules`, `/timeline`, `/tracks`, `/missions`, `/intents`, `/build`, `/winners`, `/season-1` | **200** |
| `/submit`, `/register`, `/entry`, `/apply` | **404** |
| `/dashboard`, `/account`, `/login`, `/participant` | **404** |
| `anjoman.ai/{submit, submit-app, dashboard/submit, hackathon/submit}` | **404** |

`/build` — the page the rules link as the starting point — contains no submission form and no
registration mechanism beyond the same JS `Register` button with no `href`.

**There is no login surface on the official site at all**, which is also why the "authenticated
registered account" cannot be checked from here: there is nothing to authenticate against yet.
Registration itself is **confirmed by the operator** (2026-11-07) and rests on that confirmation,
since no artifact exists either locally or publicly.

Rules §1 is explicit that *"Final entries go through the H2 website"*, and the rules never name
`anjoman.ai` as the submission host — it appears once, as a community session. The watcher now
covers both hosts.

**Deadline 2026-12-01 23:59 UTC.** Judging Dec 2–8; provisional results from Dec 9 with a 72-hour
appeal window. The final submission belongs in the final week; there is no advantage to filing the
instant the form opens.

---

## These five states are distinct — do not conflate them

| State | Status |
|---|---|
| **Registration** | ✅ **CONFIRMED** by the operator (2026-11-07). No artifact; rests on their confirmation |
| **Reviewer-page publication** | ✅ **LIVE** — HF Space revision `d42ddcce`, read-back verified (see `PUBLICATION_RECEIPTS.md`) |
| **Discord posting** | ❌ **NOT POSTED** — no authenticated session on this machine |
| **Anjoman activity** | ❌ **NONE** — not listed, nothing posted |
| **November 14 milestone** | 📄 **DOCUMENTED, NOT POSTED** — `H2_MILESTONE_20261114.md` + `ops/h2/milestone/POST_READY.md` |
| **Official final H2 submission** | ❌ **NOT SUBMITTED** — form does not exist yet |

---

## Receipt template — fill at the moment of submission

Capture this **while the confirmation is still on screen.** Do not reconstruct it from memory.

```
=== H2 SUBMISSION RECEIPT (fill at submission time) ===
submitted_at_utc      :
submitted_by          :
submission_host       :                 # exact URL the form was served from
entry_url             :
submission_id         :
organizer_receipt     :                 # confirmation email / on-screen id / message id
screenshot_path       :                 # evidence/h2/submission-confirmation-<UTC>.png
track                 : Apps & Agents
mission               : Model Economy
intent_declared       : SECURITY_REVIEW_GENERAL
application_commit    : 1d252b7a2ec212e910084531fc235cbc0e9c307c
submission_tag        : h2-submission (6e9e830)
reviewer_url_filed    : https://rishidar-counterproof-h2-reviewer.static.hf.space/
source_url_filed      : https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/resolve/main/counterproof-h2-submission.bundle
bundle_sha256_filed   : 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4
demo_form_filed       :                 # "video" | "accessible equivalent (asciinema cast)"
team_contact_filed    :
showcase_permission   :
milestone_links_filed :                 # Discord / X URLs, once posted
duplicate_check_done  :                 # MUST be yes before filing
=== END ===
```

**Then:**

1. Save the screenshot under `evidence/h2/` with a UTC-stamped filename.
2. Update `ops/h2/submission-state.json`: `state: SUBMITTED`, `submitted.done: true`, the id, url and
   timestamp, and append to `transitions_log`.
3. Re-open the entry URL **logged out** to confirm it resolves; only then set
   `submitted.verified: true`.
4. Re-hash the closeout manifest (`ops/h2/EVIDENCE_MANIFEST_CLOSEOUT.sha256`) so it covers the
   receipt, and commit.
5. Do **not** retag and do **not** move `main` or `h2-submission`.

---

## Order of operations when the form opens

```
1. [DONE] Registration confirmed by the operator
2. [DONE] Corrected reviewer page + README published and read-back verified
3. Sign in to Discord/X once -> I post update #1 and capture the URLs
4. Decide showcase_permission; re-confirm team_contact for filing
5. Re-query existing entries for idempotency_key counterproof-h2-apps-1d252b7
6. Authenticate on the H2 website
7. File the entry from H2_FINAL_SUBMISSION_PAYLOAD.md
8. Capture the receipt block above WHILE the confirmation is on screen
9. Verify the entry URL logged-out, then set submitted.verified: true
```

---

## Standing safety statement

No purchase, payment, signing, mainnet transaction, deploy or submission occurred. The spend timer
`counterproof-h2-qualifying.timer` is **`disabled` + `inactive`**; epoch `h2-qualifying-1` is
**CONSUMED**; the buyer wallet holds **2000 atomic** against a **10000** price with **0 ETH**.
**Nothing on this machine can spend.** Frozen refs `1d252b7` and `h2-submission` are untouched.

No additional intelligence was purchased and no funds were spent. Any such activity requires
explicit operator authorization; the costed plan is in `ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md`
(**$0.00 real money**, an 8000-atomic testnet top-up, one human-solved faucet captcha — and the real
blocker is `mapping.py` engineering, not funding).
