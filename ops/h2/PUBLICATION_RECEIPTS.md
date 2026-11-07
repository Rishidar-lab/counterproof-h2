# ops/h2/PUBLICATION_RECEIPTS.md

**Author:** Jennifer · **Date:** 2026-11-07 (UTC) · **Scope:** what was actually published, with
read-back evidence. Nothing here is claimed without a verified read-back.

---

## 1. Hugging Face Space — PUBLISHED ✅

**Space:** `https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer`
**Live page:** `https://rishidar-counterproof-h2-reviewer.static.hf.space/`
**Type:** `sdk: static`, public, runtime stage `RUNNING`, entrypoint `index.html`

### Revision chain

| Step | Revision | What |
|---|---|---|
| before | `d0e5ae67f8801fdd38aca9371dd2ba22687357aa` | the page carrying two wrong claims |
| commit 1 | **`4b9ce50c3dc3cea7eceda6fbe30d9e734e785719`** | corrected `index.html` |
| commit 2 | **`d42ddcceff13e7d5ba2608b71d467ff5c9e03111`** | corrected `README.md` |
| **live now** | **`d42ddcceff13e7d5ba2608b71d467ff5c9e03111`** | `lastModified 2026-11-07T16:05:35Z` |

Commit URLs:
* `https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/commit/4b9ce50c3dc3cea7eceda6fbe30d9e734e785719`
* `https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/commit/d42ddcceff13e7d5ba2608b71d467ff5c9e03111`

### Files on the live revision

| Path | Bytes |
|---|---|
| `index.html` | 9 445 |
| `README.md` | 7 115 |
| `counterproof-h2-submission.bundle` | 7 179 807 |
| `style.css` | 388 (pre-existing, unreferenced — preserved, not touched) |
| `.gitattributes` | 1 589 (preserved) |

Only `index.html` and `README.md` were written. The bundle, `style.css` and `.gitattributes` were
left untouched, and the bundle's digest is unchanged.

### Read-back verification (independent, after publishing)

Published bytes fetched back from the live Space and hashed:

```
e8fe781d…dd5a7  PUBLISHED index.html  ==  LOCAL ops/h2/reviewer-site/index.html   IDENTICAL
5e330b95…c479e  PUBLISHED README.md   ==  LOCAL ops/h2/reviewer-site/README.md    IDENTICAL
468a7337…89a4   BUNDLE (live download) == ops/h2/reviewer-bundle.sha256            IDENTICAL
```

`index.html` content checks against the frozen evidence — **25/25 PASS**:

| Verified present | Verified absent |
|---|---|
| project description; real tx `0xbb1920…cb6dfd`; block 12037311; chain ts `2026-11-01T00:07:24Z`; 10000 atomic; Ethereum Sepolia; response sha256; signal hash; INCONCLUSIVE → HOLD (G3); `ran: false` / "no executable intelligence"; **correct counts 820/0/20 of 840**; bundle sha256; **working bundle download link**; reproduction instructions; sandbox prerequisite; intent divergence; payee ≠ `fee_address`; test-token-not-USDC; `git_dirty` provenance; "Zero external users" + "no revenue" | the false **"Full gate: 852 tests pass, 0 skipped"**; the unsupported **"same provider"** gloss; the misleading **"Recorded demonstration"** banner; any credential or private data |

`'852'` now appears exactly **once** on the live page — inside the self-correction sentence
*"An earlier version of this page claimed …"*.

`README.md` read-back — **10/10 PASS**, including the three corrections it now carries:
sandbox is **required not optional**; the measured 820/0/20 figure replaces
`5 failed / 727 passed / 120 skipped`; "recorded demonstration page" → static evidence page with
**no video recording**.

### What was corrected, and why it mattered

| # | Claim removed | Why it was wrong |
|---|---|---|
| 1 | `index.html`: "Full gate: 852 tests pass, 0 skipped" for `1d252b7` | 852 is the **collection** count of a development branch, not a pass count and not the submitted revision. The frozen tag collects 840 and measures 820 passed / 0 failed / 20 skipped. |
| 2 | `index.html`: "routing 5530 / registration 4831 — same provider" | `4831` appears **zero times** in the live 2055-entry provider catalogue, which carries one `id` per provider and a `registered_at` *timestamp* — there is no registration-id field. The reconciliation had no supporting artifact. |
| 3 | `README.md`: "Sandboxed replay … is optional and skips cleanly when unavailable" | The opposite is true. Without a sandbox backend the verifier fails closed and **5 integration tests fail rather than skip**. This was the most actively misleading of the three. |
| 4 | `README.md`: "`make check` currently reports 5 failed / 727 passed / 120 skipped on both the working HEAD and the frozen tag" | That described an **under-provisioned environment**, not the code. |

---

## 2. Authentication used

| | |
|---|---|
| Account | `Rishidar` (verified via `whoami-v2`) |
| Credential | the refreshed **OAuth** token in `~/.cache/huggingface/token` (written 2026-11-07 21:25 IST), `auth.type: oauth`, expires **2026-12-07T15:55:08Z** |
| Write capability | **confirmed by successful write** — the API does not expose OAuth scopes via `whoami`, so it was established by the upload succeeding, not asserted in advance |

**Two obstacles worth recording, because both would recur:**

1. **`HF_TOKEN` in the environment was the stale read-only token** (`role: read`, named
   "Gensyn _ redo") and **takes precedence over the token file** in the CLI and SDK. Every publish
   command had to run under `env -u HF_TOKEN`. If that env var stays in the shell profile, the next
   publish attempt will 403 again despite a good token on disk.
2. **`hf upload` calls `create_repo` first**, which for a Space requires an SDK declaration, and
   without one the API returned `402 Payment Required` — *"hosting Gradio and Docker Spaces on free
   cpu-basic requires a PRO subscription"*. That is misleading: the Space already exists and is
   `static`. `hf upload` has no `--space-sdk` flag, so the fix was `HfApi.upload_file()`, which does
   not call `create_repo` at all.

No token was printed, logged, exported or transmitted.

---

## 3. Public source access — VERIFIED ✅

GitHub remains suspended; the signed git bundle on the Space is the distribution channel.

Downloaded from the **live public Space** and verified end-to-end:

```
sha256  468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4   (matches record)
git bundle verify  ->  "records a complete history", 2 refs
git clone + git checkout h2-submission  ->  HEAD 6e9e8307537fcbd3453e5a1de662922da4661562
                                            tree d873022c7d13aed29405a0b9fd1815f6ebef40b8
                                            == the local frozen tag's tree, IDENTICAL
```

Completeness of the published source:

| Present | Count / size |
|---|---|
| tracked files | **749** |
| source modules (`src/**/*.py`) | **114** |
| test files (`tests/**/*.py`) | **51** |
| `pyproject.toml`, `Makefile`, `README.md` | yes |
| `scripts/judge_demo.sh`, `sandbox_assets/provision.sh` | yes |
| `fixtures/` (example inputs) | 284 K |
| sealed evidence `evidence/coordination/coord-cf847643ea71044b` | 168 K |
| `config/telegraph/` (network + contract details) | 12 K |
| `CLAIMS.md`, `REPRODUCIBILITY.md`, `THREAT_MODEL.md`, `docs/hackathon/` | yes |
| key material (`*.key`, `*.pem`, `.env`) tracked | **none** |

Provenance preserved: run commit `a43f54bb` ⊆ frozen `1d252b7` ⊆ tag `h2-submission` (`6e9e830`).

**Two gaps, both honest:**

* **Licensing is `LICENSE.PENDING`** — *"No open-source license is granted by this repository yet."*
  Reviewing the submission is covered by Rules §10 ("You keep ownership of your original work… We
  need permission to review your submission privately"), so this does not block judging. It does
  mean redistribution is not granted. **Choosing a license is an owner decision and I did not invent
  one.** Now disclosed on the published README.
* A reviewer-blocking instruction bug, found and fixed: **`git bundle verify` must run from inside a
  git repository.** In an empty directory it fails with `error: need a repository to verify a
  bundle`. The published instructions now clone first and verify from within the clone, and name the
  error so nobody mistakes it for a corrupt bundle. (`sha256sum` works anywhere and is the check
  that matters.)

---

## 4. Milestone communications — NOT POSTED ❌

No authenticated session exists on this machine. Checked first-hand, all negative:

| Route | Result |
|---|---|
| Discord / X API credentials | none — no `DISCORD_*`/`TWITTER_*` env vars or config files |
| Chrome profile cookies | **0 distinct cookie hosts** in `~/.config/google-chrome/Default/Cookies` |
| `~/.config/discord` | does not exist — the desktop app has never been signed in |
| `browser-use` CLI | absent |
| CDP endpoint `127.0.0.1:9222` | not listening |

So there is no "authorized existing session" to publish through. Paste-ready, character-verified
text is at **`ops/h2/milestone/POST_READY.md`**: one Discord message (1 996 / 2 000 chars) and
**one** standalone X post (307 raw, 273 as X counts it), deliberately **not** a seven-post thread,
since the rules reward updates across separate dates. Updates #2 and #3 are outlined for later
dates in that file's §D.

**Minimal action needed from you:** sign in to Discord (and/or X) once in Chrome. After that I can
publish and capture the URLs without further input.

**Nothing about impressions, reactions, adoption or engagement has been claimed or fabricated.**

---

## 5. Closeout manifest

`ops/h2/EVIDENCE_MANIFEST_CLOSEOUT.sha256` — SHA-256 of every published artifact (hashed from the
live Space, not from the local copy), the source bundle, the demo cast, the sealed evidence manifest
and all closeout documents. Generated 2026-11-07, pinned to Space revision `d42ddcce` and the repo
HEAD at generation time.
