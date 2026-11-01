# Counterproof ↔ Telegraph Season II alignment

Status: written 2026-10-31 UTC, before the event window opened. It states what is
implemented, what is *not* yet demonstrated, and why the Telegraph integration is
load-bearing rather than decorative.

- Track: **Apps & Agents**
- Mission: **Model Economy** (`hackathon.telegraphprotocol.com/missions/model-economy`)
- Selected Intent: **`SECURITY_REVIEW_GENERAL`** (profile-pinned, fallbacks recorded)
- Network: **Ethereum Sepolia testnet** (`eip155:11155111`), test USDC

---

## 1. The mission, and why this project belongs to it

Model Economy asks for machine demand tied to *verified correctness*: the mission
page names "a leaderboard denominated in cost per verified correct answer",
"supply chain verification priced per commit", and "a coding agent that buys the
answer instead of hallucinating it".

Counterproof implements the third, with a hard twist: it buys the answer **and
then refuses to believe it until it has reproduced it locally**. The unit of value
is not "an answer arrived", it is *one independently reproduced contradiction*,
which is exactly the denominator the mission describes.

The buyer is plain: a team whose coding agent produces patches faster than a human
can review them. The expensive part of review is not generating a hypothesis, it is
establishing whether the hypothesis is true. Counterproof pays a market price for
falsifiable hypotheses and pays local compute to settle them.

## 2. What is purchased, and what is verified

| | |
|---|---|
| **Purchased (untrusted)** | a security-review response containing a proposed counterexample: a concrete pytest that should pass on BASE and fail on HEAD |
| **Verified (local, trusted)** | that exact test, materialised into clean `git archive` snapshots of BASE and HEAD, executed 3×/side inside the sandbox, classified, and only then allowed to affect anything |
| **Never purchased/trusted** | the provider's own `verdict`, `confidence`, ranking, or "secure" claim |

The provider's words decide *what gets executed*. They never decide *what is true*.
The repository's own `.counterproof/invariants.yaml`, read at the BASE commit,
decides whether a reproduced failure may block.

## 3. Why the Intent was chosen honestly

The catalogue on 2026-10-31 exposes these live code-relevant families (all with a
`_GENERAL` suffix in the live catalogue):

| Intent | Live providers | Request contract | Why it fits / why not |
|---|---|---|---|
| `CODE_PATCH_VERIFY_GENERAL` | 16 | `patch`: repository + commit or CI run | narrowest, but several providers are GitHub/CI readers, so a *local* repo needs its objects on GitHub |
| `REGRESSION_VERIFY_GENERAL` | 12 | `change` | same CI-shaped intake |
| `CODE_REVIEW_GENERAL` | 12 | `code`: free-form code or link | accepts the local artifact directly |
| **`SECURITY_REVIEW_GENERAL`** | 20 | `target` / provider-level "code or configuration" | **selected**: accepts the exact local artifact, and the shipped demonstration is an authorization-guard removal, i.e. genuinely a security review |

`SECURITY_REVIEW_GENERAL` is pinned first in
[config/telegraph/sepolia.yaml](../config/telegraph/sepolia.yaml); if no live
provider can serve it the profile falls back deterministically and records the
fallback in `telegraph/selection.json`. The selected provider is **5530**
"Telegraph Verity Intelligence" — the only live provider in that family with a
documented native contract (`POST /v1/intent`, `{intent, input}`) and a pinned
route mapper (`verity_intent_v1`).

The provider is called through the **funded Engine direct route**
(`POST /engine/v1/ask/{minerId}`), so provider selection is explicit and
reproducible, while routing, cost and `signal_hash` still come from the network.

## 4. Why Telegraph is materially necessary

Remove Telegraph and Counterproof loses a specific, non-substitutable capability:
**a priced, ranked market of *other people's* falsification hypotheses.**

| Without Telegraph | With Telegraph |
|---|---|
| The patch author's own test suite — same blind spots as the patch | an independent party proposes the counterexample |
| Adding another model means another account, key, quota, billing integration | one HTTP contract, per-call price, no account: USDC in the `PAYMENT-SIGNATURE` header |
| Price/quality discovery is manual | `/api/miners` exposes live intents, prices, endpoints; the provider is *selected*, recorded and attributable |
| Nothing to attribute | `X-TELEGRAPH-RECEIPT` (`receipt_hash`, `miner`, `amount_uusdc`, `epoch_id`, `tx_hash`) and `signal_hash` give per-call accounting and lookup |

Concretely, in this repository the Telegraph layer owns: intent discovery, provider
selection and ranking metadata, the 402 quote, the EIP-3009 authorization, the
single paid submission, receipt claims, settlement reconciliation and the per-call
cost record. The verification layer never re-implements any of it.

## 5. What the end user receives

One command produces a sealed directory containing, in order of reading:

1. `telegraph/selection.json` — which provider, which intent, why (and the
   considered alternatives);
2. `telegraph/quote.json` — the exact 402 quote as observed;
3. `telegraph/payment.safe.json` — the signed authorization without the signature;
4. `telegraph/receipts.json` + `telegraph/settlement.json` — what the network
   claims, and what the chain observation independently shows (or `UNKNOWN`);
5. `verification/` — the provider's exact proposed test, six sandbox runs, the
   classification and the disposition;
6. `verdict.json` — `CONFIRMED | REJECTED | INCONCLUSIVE | ERROR` **about the
   purchased intelligence**, plus the conservative patch effect;
7. `manifest.json` / `hashes.sha256` — every artifact content-addressed.

A reviewer re-derives the verdict with `counterproof verify-job <dir>`: no network,
no key, no trust in the stored verdict.

## 6. Commercial framing (no invented statistics)

- **Buyer**: teams deploying coding agents; security triage; OSS maintainers.
- **Purchased unit**: one falsification attempt, at the provider's advertised floor
  (observed floor: `10000` = **0.01 test USDC**).
- **Measured so far**: exactly one thing — that the mechanism works end to end and
  that a *non-reproducing* purchase is rejected rather than forwarded (demo
  negative case). Provider-quality statistics require live samples and are
  reported as `null`/unmeasured until they exist.
- **Cost claim**: "0.01 test USDC per call, testnet, no production revenue
  demonstrated" — not "cheap production verification".

## 7. Honest gaps at freeze time

| Item | State |
|---|---|
| Live discovery / selection / 402 / signing | demonstrated against the live devnode (unpaid) |
| Real paid purchase | **done 6×, all `PRE_EVENT` on 2026-10-31** (0.06 test USDC, 0 duplicates) |
| Real paid purchase during the event window | **done** — one `QUALIFYING` run at `2026-11-01T00:07Z`, epoch `h2-qualifying-1`, settlement `CONFIRMED_UNDER_POLICY`; purchased intelligence `INCONCLUSIVE`; slot now `CONSUMED` (`evidence/coordination/coord-cf847643ea71044b`) |
| Mainnet support | config-only (`config/telegraph/*`), never exercised on chain |
| Provider usefulness statistics | unmeasured |
| Multi-provider diversity | the HIGH tier needs 2 attempts / 2 providers; the first run uses one |
| `escrow` scheme | observed and recorded, not signed (only `exact`/EIP-3009) |

See [LIMITATIONS.md](LIMITATIONS.md) for the full list, and
[SECURITY_MODEL.md](SECURITY_MODEL.md) for what the spend guards actually enforce.
