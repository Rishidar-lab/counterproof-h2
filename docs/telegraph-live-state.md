# docs/telegraph-live-state.md — live Telegraph / Anjoman network state

**Captured:** 2026-11-03T15:21–15:24Z · **By:** Jennifer (Claude Opus 4.8)
**Method:** read-only HTTP probes, saved under `docs/telegraph-live-probe-20261103T152*Z/` and
`docs/live-probe/2026-11-03T152325Z/` (headers + bodies + SHA-256). Facts below are quoted from
those captures; nothing is reconstructed from memory.

> Scope: this documents the **network as observed today**, to confirm the committed submission still
> maps onto a live network. It is not a new purchase and spends nothing.

---

## 1. Network / endpoints

| Item | Value | Evidence |
|---|---|---|
| Chain | Ethereum **Sepolia** `eip155:11155111` | bundle `coordination_intent.json`; recon |
| Devnode root | `https://devnode.telegraphprotocol.com` → HTTP 200 | `…152134Z/root.hdr` |
| Miner catalogue | `/api/miners` (via catalogue probe) → HTTP 200, **2.9 MB** | `…152242Z/catalogue/miners.hdr` + `.body` + `.body.sha256` |
| Ask endpoint | `/engine/v1/ask/<provider-id>` (402 → 200) | `JUDGE_DOSSIER.md §3` |
| Some paths | `/miners`, `/openapi` at root returned **404** | `…152134Z/miners.hdr`, `openapi.hdr` |

## 2. Scale (2026-11-03)

- **Canonical on-chain intents: 136** (`anjoman/intents.json`: `count=136`, `canonical_on_chain=136`, `with_miners=136`).
- **Miners in catalogue: 1907** (`jq length` of `catalogue/miners.body`). At provider selection on
  2026-11-01 the catalogue held **1877** — it has grown by 30.
- High-population intents include `CRYPTO_PRICE_USD` (52), `ONCHAIN_METRIC_VERIFY_GENERAL` (37),
  `LIQUIDITY_DEPTH_VERIFY_GENERAL` (33), `EVENT_OUTCOME_RESOLUTION_GENERAL` (31),
  `FRAUD_DETECTION_GENERAL` (26), `CROSS_CHAIN_STATE_VERIFY_GENERAL` (26).

## 3. Chosen intent & provider — liveness confirmed

| Item | Value | Evidence |
|---|---|---|
| Intent | **`SECURITY_REVIEW_GENERAL`** — present today, **miner_count 24** | `anjoman/intents.json` |
| Bound provider | **5530 "Telegraph Verity Intelligence"**, slug `telegraph-verity-intelligence` | `catalogue/miners.body` (id 5530) |
| Provider status | **`active`**; `supported_intents` includes `SECURITY_REVIEW_GENERAL`; scored epoch 2004 (rank 3, score 1, 2026-11-03T13:46Z) | `catalogue/miners.body` object 5530 |

**Conclusion:** the submission's chosen intent and provider are still live and active. The judge
demo and any re-run would route to a real, currently-registered miner.

## 4. Faucets — all captcha / bot-gated (human-only)

The 2026-11-03 session attempted automated Sepolia funding. None is usable headlessly; this is a
human-gated path, and **no new funding is required** (the qualifying slot is already consumed).

| Faucet | Result | Evidence |
|---|---|---|
| `sepolia-faucet.pk910.de` | HTTP 200 page, but **Cloudflare Turnstile**-gated; mining never started; body `{"failedCode":"INVALID_CAPTCHA","failedReason":"captcha token missing"}` | `…152232Z/faucets/pk910.*`; `.counterproof-tmp/pk910_claim*.log` |
| QuickNode | HTTP **403** | `…152232Z/faucets/quicknode.hdr` |
| Triangle | HTTP **503** | `…152232Z/faucets/triangle.hdr` |

`scripts/browser/pk910_claim.mjs` is the keyless helper used; it detects a captcha iframe and
**does not attempt to solve or bypass it** — it simply cannot proceed past Turnstile. Treat faucet
funding as `HUMAN ACTION REQUIRED`.

## 5. Anjoman submission surface (today)

- Final App submission is an **on-site form on the H2 website** — **not** GitHub, **not** on-chain
  (`anjoman/rules.txt`: "Submit through the official H2 website by December 1, 2026, at 23:59 UTC").
- The form is **not open yet**: `dashboard_hackathon.html` renders "The final submission form opens
  later," and `submit.html` / `submit-app.html` / `apps-directory.html` are the **same 404 Next.js
  SPA shell** (identical hash) — the form fields cannot be read from static capture.
- The GitHub `/claim` flow and `telegraphprotocol/bounties` templates belong to the **separate**
  Evaluators/bounty track, not to Apps & Agents final submission.
- Milestones: **Nov 14** First Integration Milestone (progress check, *not* a deadline); Nov 20
  community showcase; **Dec 1 23:59 UTC** final deadline (all tracks); Dec 2–8 judging; from Dec 9
  provisional results + 72 h appeal.

## 6. Evidence index

```
docs/telegraph-live-probe-20261103T152134Z/   root/miners/openapi headers+bodies
docs/telegraph-live-probe-20261103T152232Z/   faucets/{pk910,quicknode,triangle}
docs/telegraph-live-probe-20261103T152242Z/   catalogue/miners.{hdr,body,body.sha256}  (1907 miners)
docs/telegraph-live-probe-20261103T152325Z/   anjoman/{intents.json,rules,timeline,missions,home}
docs/telegraph-live-probe-20261103T152403Z/   more/{how-it-works,build,intents}.html
docs/live-probe/2026-11-03T152325Z/            anjoman_ai/* , gh/* , more/*  (SPA shells + GitHub bounty captures)
```
Transient browser logs/screenshots live under `.counterproof-tmp/` (gitignored, not committed).
