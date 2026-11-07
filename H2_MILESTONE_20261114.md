# H2_MILESTONE_20261114.md — First Integration Milestone (Apps & Agents)

**Project:** Counterproof · **Track:** Apps & Agents · **Entrant:** Rishidar D
**Prepared:** 2026-11-07 (UTC) by Jennifer · **Milestone date:** 2026-11-14
**Status: PREPARED — NOT POSTED.** Posting requires the operator's authenticated account.

**Supersedes** `ops/h2/milestone/milestone-report.md` (2026-11-03) and
`ops/h2/milestone/milestone-update-20261107.md` (2026-11-07T03:02Z). Both contain test figures I
could not reproduce and the second contains a root-cause diagnosis that is wrong — see §4.

---

## 0. What the rules actually ask for

Verbatim, from `hackathon.telegraphprotocol.com/rules` (fetched 2026-11-07, HTTP 200):

> **Nov 14 — First Integration Milestone (Apps & Agents).** Show your first working Telegraph
> intelligence request or purchase, an attempt, or what is blocking you. **This is a progress check,
> not a submission deadline or a disqualification rule.**

And:

> The November 14 milestone is a way to find and fix integration problems early. You do not need a
> finished app that day. A final Apps & Agents submission still needs a working purchase through
> Telegraph.

**There is no official milestone form.** The rules say "show" it; the channel is the community
(Discord / X). Confirmed 2026-11-07: no milestone submission endpoint exists on the H2 website.

**Against that bar, this milestone is comfortably met:** the purchase is not an attempt, it is
settled and independently re-confirmed on chain.

---

## 1. Headline — the integration works, and the honest result is a refusal

A genuinely autonomous machine-to-machine purchase over x402 settled on **Ethereum Sepolia** on
**2026-11-01 at 00:07:24 UTC** (chain block timestamp, inside the event window), and the app's
independent verification gate then **refused to act on what it bought**.

| | |
|---|---|
| Transaction | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` |
| Network | Ethereum Sepolia, `eip155:11155111` |
| Block | `12037311`, receipt status 1, finality `finalized_head` (46 964 confirmations) |
| Provider | `5530` "Telegraph Verity Intelligence" (`telegraph-verity-intelligence`) |
| Rail | x402 `exact` / EIP-3009 — buyer gas 0, facilitator settles |
| Cost | `10000` atomic of test token `0xcc194e1a…82Ae17` (6 dp) = 0.01 |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| Response sha256 | `ac60eac8af3b7df9ef237beb9b54b2b0ee41ecd0e6b19b4f7321187036e044e5` |
| **Outcome** | **payment CONFIRMED · intelligence INCONCLUSIVE · gate HOLD (rule G3)** |

Re-verified **today** with `make verify-onchain` (read-only, 5 RPC calls):
**`INDEPENDENTLY_CONFIRMED`** — block, block hash, log indexes, amount, authorizer, payee and token
all reproduced from a public endpoint. Findings: none.

---

## 2. Verified first-hand on 2026-11-07

| Claim | How checked | Result |
|---|---|---|
| Repo intact, release preserved | `git rev-parse` / `git tag -l` | HEAD `0bde63e`; frozen `main@1d252b7`; tag `h2-submission` → `6e9e830` |
| Frozen revision is an ancestor of the tag | `git merge-base --is-ancestor` | **true** |
| Bundle unmodified | `sha256sum` vs `ops/h2/reviewer-bundle.sha256` | **match** `468a7337…89a4` |
| **Bundle is genuinely public** | downloaded from the Space (2 paths) | both HTTP 200, 7 179 807 B, **both hash `468a7337…89a4`** |
| **Public bundle yields the frozen tree** | `git bundle verify` → clone → `checkout h2-submission` | HEAD `6e9e830`, tree `d873022c…40b8` = **identical to the local tag's tree** |
| Clone is secret-free | scan for `*.key`, `*.pem`, `.env` | **none** |
| Gate on the frozen tag | `ruff`/`ruff format`/`mypy --strict`/`pytest` | clean / clean / clean / **820 passed · 0 failed · 20 skipped** (840 collected), exit 0 |
| All four gate outcomes | `./scripts/judge_demo.sh` | **PASS**, exit 0, 9 s |
| On-chain settlement | `make verify-onchain` | **INDEPENDENTLY_CONFIRMED** |
| Official form open? | `ops/h2/check_form.sh` (9 URLs, read-only) | **CLOSED** — 404 on the H2 website *and* anjoman.ai |
| Spend timer disarmed | `systemctl --user` | `disabled` + `inactive` |

---

## 3. Integration problems found — which is what this milestone is for

### 3.1 Telegraph intent/provider metadata diverges across four layers

This is a genuine platform-interaction finding and the most useful thing we can report upstream.

| Layer | Source | Intent | Provider |
|---|---|---|---|
| Our bound intent | `coordination_intent.json` | `SECURITY_REVIEW_GENERAL` | `5530` |
| **Transmitted payload** | `provider_request.json` | **`SECURITY_REVIEW`** | `5530` |
| Response envelope | `provider_response.json` | `SECURITY_REVIEW` | `5530` |
| **Telegraph signal record** | `engine/v1/signal/0x98bf74…` | **`FACT_CHECK`** | subnet `5530` |
| **x402 receipt header** | `x-telegraph-receipt` | **`FACT_CHECK`** | miner **`4831`** |

Checked against the live catalogue (1907 entries, captured 2026-11-03): provider 5530 **does**
support `SECURITY_REVIEW_GENERAL` (one of 35 intents), so our binding was legitimate. But:

- `SECURITY_REVIEW` — the string actually sent — is **not** in 5530's supported list.
- `FACT_CHECK` is **not** in it either (`FACT_CHECK_GENERAL` is).
- **`4831` does not appear anywhere in the catalogue.** The schema carries one `id` per provider and
  a `registered_at` *timestamp* — there is no registration-id field for `4831` to occupy.

**Consequence for judging:** a reviewer who looks up our signal hash will see `FACT_CHECK`, not the
intent we declare. We record all layers verbatim and resolve none of them, because we cannot
evidence a resolution. Our earlier public page asserted "routing 5530 / registration 4831 — same
provider"; **that claim is unsupported and is being corrected.**

**Question for Telegraph:** is `intent_id` on a `direct_result` signal expected to carry the
routing-level intent rather than the requested one, and is there a documented mapping between
receipt `miner` ids and catalogue `id`s?

### 3.2 A settled payment does not prove the provider was paid

The on-chain payee is `0x3624eb01…5eb99b` (the x402 `payTo`), **not** provider 5530's registered
`fee_address` `0xa5600c2b…cb436`. Consistent with facilitator settlement — but it means the chain
alone cannot bind payment to a provider. The binding rests on Telegraph's signal record. We flag
this because an app that claimed "chain proves I paid provider X" would be overclaiming.

### 3.3 The purchased answer carried nothing runnable

The provider behaved *well* and was honest: `findings: []`, `confidence: 0.55`, its own verdict
`"uncertain"`, plus explicit caveats that this is a bounded static heuristic scan and that
"no findings do not prove the system is secure."

Our gate's response:

```json
verification/result.json : { "disposition": null, "ran": false,
                             "reason": "no executable intelligence" }
verdict.json             : { "verdict": "INCONCLUSIVE", "patch_effect": "NO_EFFECT" }
→ gate HOLD (rule G3)
```

**Read that precisely: the answer did not *fail* reproduction — reproduction never ran, because
there was nothing to run.** The paid answer is not asserted false; it is unverified. The gate
refused to promote it. That is the product working as designed, and it is also the honest limit of
what this run demonstrates.

### 3.4 Sepolia faucet access is bot-gated — a real blocker for M2M agents

All three faucets tried are captcha/bot-gated (pk910 Turnstile, QuickNode 403, Triangle 503). For a
project whose whole thesis is autonomous machine-to-machine purchasing, **the funding step is the
one part that cannot be automated**, which is why our autonomy label is honestly
`PARTIAL_AUTONOMY` and not full autonomy. Worth raising with the organisers: testnet funding is the
practical ceiling on M2M autonomy demos.

---

## 4. Corrections to our own earlier milestone drafts

Both prior drafts are wrong in ways that matter, and correcting them publicly is better than
quietly restating.

**Correction A — the test figure.** `milestone-report.md` says *"Full gate: 852 tests pass,
0 skipped."* That was never a measurement of the submitted revision:

| Ref | Collected | Measured 2026-11-07 |
|---|---|---|
| **tag `h2-submission`** (the submission) | **840** | **820 passed · 0 failed · 20 skipped**, exit 0 |
| branch `agent/jen-faucet-live-recon-20261103` | **852** | 833 passed · 0 failed · 19 skipped, exit 0 |

`852 − 840 = 12` — the 12 tests of a faucet fix (`1074ba8`) that is deliberately **excluded** from
the submission. So "852" described a development branch, and it was a **collection** count, not a
pass count. The 20 skips are the Docker sandbox lane, unbuildable here because the host disk is
100 % full.

**Correction B — the root cause in the 2026-11-07T03:02Z note was wrong.** That note reported 5
failures in `test_coordination_offline.py`, attributed them to `autonomy_boundary.json` recording a
human dependency, called the assertions "stale", and recommended relaxing them. Instrumenting the
run shows:

```
autonomy_boundary.json exists : False        <-- the claimed cause does not exist
human_required_transitions    : 0
human_interventions           : []
failure_classes               : {'VERIFICATION': 1}
verification/result.json      : "no usable sandbox backend (failing closed, …)"
```

The real cause is **no provisioned sandbox backend** → the verifier fails closed → `ran: false` →
the autonomy label downgrades. Provisioning the bubblewrap backend made **all 5 pass with no code
change.** Relaxing those assertions would have permanently destroyed a correct check so that a
missing sandbox no longer showed up. **Not done.** The real (minor) defect is that those 5 tests
lack the `docker`/`bwrap` skip guard their siblings have; it is documented as a prerequisite in
`COUNTERPROOF_REPRODUCIBILITY.md` §2.1 rather than patched, because patching would require
re-freezing the submitted tag and its published digest.

**Correction C — the milestone is still not posted.** `ops/h2/STATUS.md` says
`MILESTONE REPORT: NOT SENT`. Still true on 2026-11-07.

---

## 5. Honest blockers

| # | Blocker | Owner | Note |
|---|---|---|---|
| B1 | Final submission form not open | time | 404 on `hackathon.telegraphprotocol.com/{submit,register,entry,apply}` **and** `anjoman.ai/*` at 2026-11-07T14:52Z. Deadline 2026-12-01 23:59 UTC |
| B2 | ~~Registration unconfirmed~~ | — | ✅ **RESOLVED** — operator confirmed registration 2026-11-07 |
| B3 | No live re-run possible | operator | epoch slot `h2-qualifying-1` CONSUMED; buyer wallet has **2000 atomic** vs a **10000** price and **0 ETH**. Shortfall 8000 atomic ($0.00 real) — but faucets are captcha-gated |
| B4 | ~~No video~~ | — | ✅ **RESOLVED** — cast recorded 2026-11-07: `ops/h2/demo/counterproof-h2-demo.cast`, 3 m 21 s. A rendered MP4/GIF would still need `agg` (not installed) |
| B5 | Zero public updates | operator | 20 of 100 judging points need ≥3 updates on separate dates + evidence an independent developer acted on the work. Currently **0**. Cheapest points available |
| B6 | Public page carries two wrong claims | **operator** | ⚠️ **STILL OPEN — publish attempted and refused.** The only HF token here is `role: read`, so `hf upload` returns `403 … must use a write token`. Corrected page is staged at `ops/h2/reviewer-site/index.html`. Needs a write token, or upload it via the Space's Files tab |
| B7 | Host disk 100 % full (708 MB) | operator | blocks the Docker sandbox image and `make bootstrap` on this host |

---

## 6. The post itself (short form — ready to publish)

> **Counterproof — Nov 14 integration milestone (Telegraph H2, Apps & Agents)**
>
> The integration works, and the result it produced is a refusal.
>
> On 1 Nov 2026 at 00:07:24 UTC an autonomous x402 purchase settled on Ethereum Sepolia —
> tx `0xbb1920…cb6dfd`, block 12037311, 10000 atomic to provider 5530 "Telegraph Verity
> Intelligence", buyer gas 0 via EIP-3009. I re-verified it today against a public RPC:
> every field reproduced, finality `finalized_head`.
>
> Then the interesting part. Counterproof is a merge gate: it treats purchased intelligence as a
> *claim* and tries to independently reproduce it before allowing any irreversible action. The paid
> answer came back with zero findings, confidence 0.55 and the provider's own verdict `"uncertain"`.
> So there was nothing to run — `ran: false`, `"no executable intelligence"` — and the gate returned
> **HOLD**.
>
> That's the honest outcome, and I'd rather report it than dress it up. The answer wasn't *refuted*;
> it was *unverifiable*, and unverifiable isn't good enough to merge on. A system that promoted that
> reply into "security reviewed, ship it" would have been worse than useless.
>
> Three integration findings worth sharing:
> 1. **Intent metadata diverges across four layers.** I bound `SECURITY_REVIEW_GENERAL`, the payload
>    transmitted `SECURITY_REVIEW`, and Telegraph's signal record + receipt both say `FACT_CHECK`
>    (receipt miner `4831`). `4831` doesn't appear anywhere in the 1907-entry provider catalogue, so
>    I record all four and resolve none. @Telegraphprotoc — is `intent_id` on a `direct_result`
>    signal meant to carry the routing intent rather than the requested one?
> 2. **A settled payment doesn't prove the provider was paid.** The payee is the x402 `payTo`, not
>    5530's registered `fee_address`. The chain proves the money moved on the facilitator route; the
>    provider link rests on the signal record.
> 3. **Faucet access is the real ceiling on M2M autonomy.** Every Sepolia faucet I tried is
>    captcha-gated, so the one step a machine can't do is get funded. My autonomy label is
>    `PARTIAL_AUTONOMY` for exactly that reason.
>
> Also correcting myself: an earlier page of mine said "852 tests pass, 0 skipped". Measured on the
> actual submitted tag it's **820 passed / 0 failed / 20 skipped of 840 collected** — the 852 was a
> development branch's collection count. Fixed.
>
> Reproduce all of it in nine seconds, offline, for $0:
> ```
> git clone counterproof-h2-submission.bundle cp && cd cp
> git checkout h2-submission && ./scripts/judge_demo.sh
> ```
> Source + sealed evidence (sha256 `468a7337…89a4`):
> https://rishidar-counterproof-h2-reviewer.static.hf.space/
>
> Testnet only. One provider, one chain, small N. Zero external users, no revenue — all evidence is
> first-party. Entered in Telegraph Hackathon Season II (Apps & Agents); prizes are on offer.

**Before posting:** publish the corrected reviewer page first (B6) — the post links to that page and
the live version still contains the "852 / 0 skipped" and "same provider" claims the post corrects.

**Disclosure note:** the last paragraph discloses hackathon participation and the prize incentive,
which Rules §6 requires.
