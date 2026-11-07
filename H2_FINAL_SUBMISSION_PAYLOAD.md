# H2_FINAL_SUBMISSION_PAYLOAD.md — Telegraph Season II final entry

**Status: PREPARED, NOT FILED.** The form is closed (404 on the H2 website and on `anjoman.ai`,
checked 2026-11-07T14:52Z). Deadline **2026-12-01 23:59 UTC**.
**Prepared:** 2026-11-07 by Jennifer · **Idempotency key:** `counterproof-h2-apps-1d252b7`

Structured to Rules §8 ("What to submit by December 1"), items 01–06, plus the Apps & Agents
evidence block and the five commercial questions. Machine-readable twin:
`ops/h2/submission-payload.json`.

> **Two corrections carried into this version** (both were wrong in the prior payload and on the
> live public page): the frozen ref's test result, and the provider-id reconciliation. Details in
> `COUNTERPROOF_CURRENT_STATUS.md` §0 (F1, F2).

---

## 01 · Project details

| Field | Value |
|---|---|
| **Project name** | **Counterproof** |
| **Track** | Apps & Agents |
| **Mission** | **10 — Model Economy** |
| **Intent** | `SECURITY_REVIEW_GENERAL` (provider 5530; see the divergence disclosure in §04.3 — Telegraph's own records classify the call as `FACT_CHECK`) |
| **One line** | Purchased intelligence is a claim, not proof — Counterproof independently reproduces it locally before any irreversible action is allowed. |
| **Team / contact** | ⚠️ **PENDING_OPERATOR** — confirm the exact name/email/handle to file. Not pre-filled: the account email is not baked into a submission artifact without your say-so. |
| **Reviewer access link** | **https://rishidar-counterproof-h2-reviewer.static.hf.space/** (live, HTTP 200) |
| **Source (signed bundle)** | https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/resolve/main/counterproof-h2-submission.bundle · sha256 `468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4` |
| **Submitted revision** | tag `h2-submission` → `6e9e830`; application commit `1d252b7` |

**On the mission choice:** one mission only. The rules say *"Merely attaching several mission labels
to the same trivial action does not count"* and *"each one needs its own meaningful, testable
result."* Counterproof has exactly one working end-to-end result, so it claims exactly one mission.
*Autonomous Systems (11)* is an arguable second fit — **do not claim it** without a second distinct
verified result.

---

## 02 · Short demo

Rules: *"A 2–5 minute video **or accessible equivalent** showing the real input, result, and
Telegraph integration. A screen recording is fine."*

| | |
|---|---|
| **Recorded demo** | ✅ **`ops/h2/demo/counterproof-h2-demo.cast`** — asciinema v2, **3 m 21 s**, inside the 2–5 min window; all 7 beats, real commands, genuine outputs. Playable with `asciinema play`; the file is plain JSON-lines so a reviewer can read it without playing it |
| **Video file (MP4/GIF)** | ⚠️ none — rendering a `.cast` needs `agg`/`svg-term`, not installed here. See `ops/h2/demo/README.md` §"Converting to a video file" |
| **Script, ready to record** | `COUNTERPROOF_DEMO_SCRIPT.md` — 7 beats, 4 min 00 s, every expected output is real measured output |
| **Recording is possible today** | `asciinema` (`~/.local/bin/asciinema`) and `ffmpeg` (`/usr/bin/ffmpeg`) are **both installed** (verified 2026-11-07). The demo is terminal-only apart from one Etherscan cutaway, so `asciinema rec` captures essentially all of it |
| **Accessible equivalent offered** | `COUNTERPROOF_DEMO_SCRIPT.md` (written walkthrough) + the live reviewer page + the one-command `./scripts/judge_demo.sh` (9 s, offline, $0) |

**Recommendation: record it.** The equivalent is explicitly permitted, but acceptance is the judges'
call, and 5 points of "Reproducibility, demo/tutorial, and verifiable proof" plus part of the
20 growth points turn on it. The blocker is ~10 minutes of your time, not tooling.

Superseded: `docs/hackathon/DEMO_3MIN_SCRIPT.md` (cites a stale "818-test suite").

---

## 03 · How to run it

Full version: **`COUNTERPROOF_REPRODUCIBILITY.md`** (steps, prerequisites, configuration, sample
request, expected result, network, costs, limitations — the full Rules §8 item 03 set).

```bash
curl -L -o cp.bundle https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/resolve/main/counterproof-h2-submission.bundle
sha256sum cp.bundle      # 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4
git bundle verify cp.bundle
git clone cp.bundle cp && cd cp && git checkout h2-submission
make bootstrap           # needs Docker and/or bubblewrap — see below
./scripts/judge_demo.sh  # 9 s, offline, $0 → "JUDGE DEMO: PASS", exit 0
make verify-onchain      # read-only → INDEPENDENTLY_CONFIRMED
make check               # 820 passed / 0 failed / 20 skipped, exit 0
```

**Prerequisite a reviewer must not miss:** a **sandbox backend is mandatory** (Docker image
`counterproof-sandbox:py3.12-pytest8.3.4`, or `bubblewrap` + the `.venv-sandbox` that
`make bootstrap` creates). The verifier executes untrusted purchased code and **fails closed** — it
will never run code unsandboxed. Without a backend, 5 integration tests **fail rather than skip**
(they lack the skip guard their siblings have). That is a known, documented defect, not a
regression: see `COUNTERPROOF_REPRODUCIBILITY.md` §2.1.

**Expected `git clone` warning:** `remote HEAD refers to nonexistent ref, unable to checkout` — the
bundle carries the tag and branch, not a `HEAD` symref. The explicit `git checkout h2-submission` is
what materialises the tree. Nothing is wrong.

| Network / cost | Value |
|---|---|
| Actual network | **Ethereum Sepolia testnet** `eip155:11155111`. No mainnet, ever. |
| Cost to reproduce | **$0.00** — demo and gate spend nothing |
| Spend ceiling | `max_total_usdc = 0` by default → `PAYMENT_AUTHORIZATION_REQUIRED`, nothing signed |
| Caps | per-call 10000 atomic, session 100000, `testnet_only: true`, at-most-once state machine |

---

## 04 · Evidence

### 04.1 The settled autonomous purchase

| Field | Value |
|---|---|
| Transaction | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` |
| Network | Ethereum Sepolia, `eip155:11155111` |
| Block / status | `12037311` · receipt status `1` · finality `finalized_head` (46 964 confirmations) |
| **Chain block timestamp** | **`2026-11-01T00:07:24Z`** — inside the event window, anchored on-chain, not by local clock |
| Rail | x402 `exact` / EIP-3009 `TransferWithAuthorization`, buyer gas 0, facilitator settles |
| Amount | `10000` atomic = 0.01 |
| Asset | `0xcc194e1a843B658526D0D5C431f670028582Ae17`, 6 dp — **a Telegraph test token, not Circle USDC** |
| Authorizer (buyer) | `0xeA426bDBfA2f10f95E56199C0360eBF254285254` |
| Payee | `0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b` (the x402 `payTo`) |
| Provider | `5530` "Telegraph Verity Intelligence" (`telegraph-verity-intelligence`), registered `2026-10-25T00:48:51Z`, active, 35 supported intents, `min_price_usdc 10000` |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| Response sha256 | `ac60eac8af3b7df9ef237beb9b54b2b0ee41ecd0e6b19b4f7321187036e044e5` |
| Intent hash | `sha256:0e335d02f06e89054b22f1deb879dd9f1292515070979719d5270cd124e9a35e` |
| Sealed bundle | `evidence/coordination/coord-cf847643ea71044b` (28+ artifacts, `verify-job` clean) |

**Independent on-chain re-check — re-run 2026-11-07T14:45:52Z: `INDEPENDENTLY_CONFIRMED`**, exit 0,
5 read-only RPC calls. Block, block hash, log indexes `25/26`, amount, authorizer, payee and token
all reproduced. Findings: **none**.

### 04.2 Measured gate on the submitted revision

Measured 2026-11-07T14:42:28Z on tag `h2-submission`, isolated worktree, imports PYTHONPATH-pinned
to that tree's `src` (verified), bubblewrap backend provisioned:

| Step | Result |
|---|---|
| `ruff check .` | All checks passed — exit 0 |
| `ruff format --check .` | 181 files already formatted — exit 0 |
| `mypy --strict` | no issues, 115 source files — exit 0 |
| **`pytest -ra`** | **820 passed · 0 failed · 20 skipped** (840 collected) — **exit 0** |
| `./scripts/judge_demo.sh` | **PASS**, exit 0, 9 s — all four gate outcomes |

The 20 skips are the Docker sandbox lane; they run once `make bootstrap` builds the image (the
development host is at 100 % disk, so it could not be built there).

> **Correction filed deliberately.** The prior payload and the live public page both stated
> **"852 tests pass, 0 skipped"** for `1d252b7`. That is wrong on both numbers. `852` is the
> **collection** count of the development branch `agent/jen-faucet-live-recon-20261103`
> (measured today: 833 passed / 0 failed / 19 skipped), which carries 12 extra tests for a faucet
> fix `1074ba8` that is **deliberately excluded from this submission**. `852 − 840 = 12`. The
> submitted revision collects **840**. Correcting this ourselves rather than letting a reviewer find
> it is the point of the project.

Historical figures preserved, not erased: `801/17` (bwrap-only environments), `806` (the
2026-11-01 purchase-era sealed log `evidence/target/pytest_summary.log`), `818` (stale doc figure),
`727/5/120` (an under-provisioned run on 2026-11-07T03:02Z — real observation, wrong diagnosis, see
`COUNTERPROOF_CURRENT_STATUS.md` §2.3).

**Known gap:** no *sealed* pytest log matches 840 or 820. If you want one in the manifest, seal a
`make check` run of the exact frozen revision before filing.

### 04.3 Telegraph intent/provider metadata divergence — disclosed, unresolved

Four layers disagree. All four are recorded verbatim in
`reconciliation.json → provider_claims`; none is silently resolved.

| Layer | Intent | Provider |
|---|---|---|
| Our bound intent (`coordination_intent.json`) | `SECURITY_REVIEW_GENERAL` | `5530` |
| **Transmitted payload** (`provider_request.json`) | **`SECURITY_REVIEW`** | `5530` |
| Response envelope | `SECURITY_REVIEW` | `5530` |
| **Telegraph signal record** (`engine/v1/signal/0x98bf74…`) | **`FACT_CHECK`** | subnet `5530` |
| **`x-telegraph-receipt` header** | **`FACT_CHECK`** | miner **`4831`** |

Against the live catalogue (1907 entries, captured 2026-11-03): `SECURITY_REVIEW_GENERAL` **is** one
of provider 5530's 35 supported intents, so the binding was legitimately chosen. `SECURITY_REVIEW`
and `FACT_CHECK` are **not** in that list (`FACT_CHECK_GENERAL` is). **`4831` does not appear
anywhere in the catalogue** — the schema has one `id` per provider plus a `registered_at`
*timestamp*, with no registration-id field.

> **Correction filed deliberately.** The prior payload and the public page said
> "routing id 5530 / registration id 4831 — **same provider**". **That claim is unsupported.** We
> cannot evidence it, so we no longer assert it. Both ids are recorded; the conflict stands open.
> Counterproof treats receipt headers as `claim_only` and never lets them override its own binding.

**A reviewer looking up our signal hash will see `FACT_CHECK`.** Flagging that up front.

**Second boundary:** the on-chain payee `0x3624eb01…` is the x402 `payTo`, **not** provider 5530's
registered `fee_address` `0xa5600c2b…cb436`. Consistent with facilitator settlement — but it means
the chain alone does not prove payment reached provider 5530; that link rests on Telegraph's signal
record. We do not claim otherwise.

### 04.4 Provenance

| | |
|---|---|
| Qualifying run commit | `a43f54bb` (2026-11-01, in-window) — **`git_dirty: true`** in `run_context.json` |
| Submission commit | `1d252b7` (frozen 2026-11-03), a **verified descendant** of `a43f54bb` |
| Tag | `h2-submission` → `6e9e830` (= `1d252b7` + two paperwork docs; src tree identical) |

**Stated plainly:** the sealed run executed from a dirty worktree, so the exact bytes run that night
are **not recoverable from a commit hash alone**. The sealed purchase artifacts are immutable and
were generated at `a43f54bb`; the post-purchase delta cannot retroactively alter them, and the
frozen code still independently re-confirms the settlement. Disclosed in
`docs/hackathon/SUBMISSION_EVIDENCE.md` and as finding **F23** in `SECURITY_FAILURE_REVIEW_H2.md`.

### 04.5 Apps & Agents evidence block

Rules: *"Apps should identify each working app, its missions/Intents, purchased intelligence, and
outcome."*

| App | Mission / Intent | Purchased intelligence | Outcome |
|---|---|---|---|
| **Counterproof** (CLI merge gate) | Model Economy / `SECURITY_REVIEW_GENERAL` | One x402 purchase from provider 5530: static security review of a 141-line authorisation diff. Returned `findings: []`, `confidence 0.55`, provider's own verdict `"uncertain"` | **payment CONFIRMED · intelligence INCONCLUSIVE · gate HOLD (rule G3)** — reproduction never ran (`ran: false`, `"no executable intelligence"`); the gate refused to promote an unverified paid claim |

One app, one mission, one distinct result.

---

## 05 · Short public summary

> **Counterproof — purchased intelligence is a claim, not proof.**
>
> When an agent buys an answer and then acts on it, the answer is an unaccountable claim. Counterproof
> is a merge gate that buys *adversarial tests* rather than opinions, and independently reproduces
> any purchased claim locally before permitting an irreversible action. It decides
> **ACCEPT / HOLD / REJECT** deterministically from sealed evidence, and it fails closed.
>
> **Mission:** Model Economy. **Intent:** `SECURITY_REVIEW_GENERAL`.
>
> **What works today.** On 1 Nov 2026 at 00:07:24 UTC (chain time) Counterproof autonomously bought
> one intelligence result over x402 from provider 5530 "Telegraph Verity Intelligence" — settled on
> Ethereum Sepolia, tx `0xbb1920…cb6dfd`, 10000 atomic, buyer gas 0 via EIP-3009. The settlement is
> independently re-confirmable from public chain data (`make verify-onchain` →
> `INDEPENDENTLY_CONFIRMED`).
>
> The paid answer came back with zero findings, confidence 0.55 and the provider's own verdict
> `"uncertain"` — nothing runnable. So Counterproof's independent reproduction **never ran**, and the
> gate returned **HOLD**. The answer was not refuted; it was **unverifiable**, and unverifiable is
> not good enough to act on. That refusal is the product working, and it is the honest headline:
> $0.01 bought a *decision*, not an answer, and the decision was "don't act yet."
>
> `./scripts/judge_demo.sh` demonstrates all four outcomes offline in nine seconds for $0: REJECT
> (G1) on a reproduced contradiction, ACCEPT (G2) on a claim that fails to reproduce — so a bad
> paid answer can never force a rejection — HOLD (G3) on the real purchase, and HOLD (G0) when the
> evidence itself is tampered with.
>
> **What is not claimed.** Testnet only. One provider, one chain, one asset, small N — provider
> *diversity*, not independence. **Zero external users and no revenue**; all evidence is first-party.
> ACCEPT/REJECT are demonstrated on a synthetic planted-regression fixture, never yet on paid input.
> Autonomy is labelled `PARTIAL_AUTONOMY`: the run was timer-fired against a pre-scripted need, and
> the key and faucet funding were human-onboarded. Telegraph's own records classify the call as
> `FACT_CHECK` while we bound `SECURITY_REVIEW_GENERAL` — we record the divergence rather than
> resolve it.
>
> **Try it:** clone the signed bundle (sha256 `468a7337…89a4`), `git checkout h2-submission`,
> `./scripts/judge_demo.sh`. Offline, no key, no payment.
> https://rishidar-counterproof-h2-reviewer.static.hf.space/
>
> Maintained by Rishidar D. Entered in Telegraph Hackathon Season II (Apps & Agents); prizes are on
> offer.

### 05.1 Growth / activation links (Rules §6, 20 points)

⚠️ **Currently empty — this is 20 of 100 points sitting at zero.**

| Required | Status |
|---|---|
| ≥3 meaningful original updates on separate dates | **0 posted** |
| Public explanation / demonstration | page live, but **no video**; page needs the §04 corrections published first |
| Technical tutorial or walkthrough | `COUNTERPROOF_DEMO_SCRIPT.md` + `COUNTERPROOF_REPRODUCIBILITY.md` exist locally, unpublished |
| Honest results / limitations / lessons | strong — `CLAIMS.md`, `docs/LIMITATIONS.md`, and the two corrections in §04 |
| Evidence an independent developer acted on the work | **none** |

The Nov 14 milestone post in `H2_MILESTONE_20261114.md` §6 is ready and would be update #1 of ≥3.
Posting is operator-only (authenticated accounts; the GitHub account is suspended).

---

## 06 · Showcase permission

⚠️ **PENDING_OPERATOR — deliberately not pre-decided.**

Rules §8 item 06: *"Tell us which text, images, recordings, tutorials, or Anjoman experiences may be
shared publicly, and whether you agree to possible buyer introductions. These choices do not affect
technical scores."*

| Decision | Proposed default | Your call |
|---|---|---|
| Public-safe materials (docs, reviewer page, demo scripts, evidence bundle) may be shared | **YES** | ☐ |
| Any recording that gets made may be shared | **YES** | ☐ |
| Buyer introductions | **operator's choice — no default proposed** | ☐ |

---

## Known limitations (filed with the entry)

One provider, one chain (Sepolia testnet), one asset, one action type, small N (provider diversity,
not independence) · zero external users, no revenue · x402 receipts treated as claims, not
cryptographically verified · Telegraph intent/provider metadata diverges across four layers and is
unresolved · the chain does not prove payment reached provider 5530 · the sealed run came from a
`git_dirty: true` worktree · no paid input has yet carried a runnable counterexample · no live
re-run is currently possible (epoch slot consumed; buyer wallet 2000 atomic vs 10000 price, 0 ETH)
· mainnet is config-only · no third-party audit, coverage or mutation gate · 5 tests lack a sandbox
skip guard · `LICENSE.PENDING` unresolved · no video.
Full: `CLAIMS.md`, `docs/LIMITATIONS.md`, `COUNTERPROOF_REPRODUCIBILITY.md` §6.

---

## Pre-flight checklist before filing

| # | Gate | Status |
|---|---|---|
| 1 | Submission form open | ❌ **404** on the H2 website and `anjoman.ai` (2026-11-07T14:52Z) |
| 2 | Registration confirmed | ✅ **CONFIRMED by the operator 2026-11-07** (rests on your confirmation — the site control is a JS `<button>` and the repo holds no artifact) |
| 3 | `team_contact` confirmed | ❌ PENDING_OPERATOR |
| 4 | `showcase_permission` confirmed | ❌ PENDING_OPERATOR |
| 5 | Corrected reviewer page published | ❌ **publish attempted 2026-11-07 and REFUSED** — `403 … must use a write token`; the only HF token on the host is `role: read`. Page staged at `ops/h2/reviewer-site/index.html`. **Needs a write token or a manual upload via the Space's Files tab** |
| 6 | Demo recorded | ✅ **`ops/h2/demo/counterproof-h2-demo.cast`**, 3 m 21 s (no MP4 render — `agg` absent) |
| 7 | Re-query entries for `counterproof-h2-apps-1d252b7` before filing | ⬜ do this to avoid a duplicate |
| 8 | Reviewer access verified | ✅ bundle public, three-way hash match, clone→tree identical |
| 9 | Gate measured on the frozen ref | ✅ 820/0/20, exit 0 |
| 10 | Settlement independently re-confirmed | ✅ `INDEPENDENTLY_CONFIRMED` 2026-11-07 |
| 11 | No secret in reviewer-facing artifacts | ✅ clone scan clean |

**Jennifer stops at PREFLIGHT.** The final submit is irreversible, requires your authenticated
account, and is **HUMAN_ACTION_REQUIRED**.
