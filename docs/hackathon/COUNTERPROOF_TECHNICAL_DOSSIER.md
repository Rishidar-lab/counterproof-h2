# COUNTERPROOF — Technical Dossier (FINAL)

### Autonomous intelligence procurement, independent verification, and tamper-evident evidence for machine-to-machine software assurance

**Telegraph Hackathon Season II — Track 03: Apps & Agents — Mission 10: Model Economy**

| | |
|---|---|
| **Document status** | **FINAL.** The qualifying H2 event-window run has executed, settled and been sealed. This revision replaces every prequalification placeholder with frozen evidence. |
| **Document date** | 2026-11-01 (machine clock, UTC) |
| **Version** | 2.0 — final |
| **Repository** | `/home/parzival/counterproof` — branch `main`, no remote configured |
| **Qualifying bundle sealed at** | commit `a43f54bb57b426dfedb10cd781e45a4ee67edf88` |
| **Network** | Ethereum Sepolia (`eip155:11155111`) — **testnet only** |
| **Asset** | test USDC `0xcc194e1a843B658526D0D5C431f670028582Ae17` (6 decimals) |
| **Product version** | `counterproof 0.2.0 (h2-2026)` |
| **Test baseline** | **840 collected: 840 passed / 0 failed / 0 skipped** (both sandbox backends available); 801 passed / 17 skipped where `bwrap` cannot create unprivileged user namespaces |
| **H2 signal hash** | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| **H2 manifest SHA-256** | `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725` |
| **H2 payment** | `CONFIRMED_UNDER_POLICY` — block `12037311`, 2 confirmations |
| **H2 verification verdict** | **`INCONCLUSIVE`** / patch effect `NO_EFFECT` |
| **Qualifying evidence** | `evidence/coordination/coord-cf847643ea71044b/` — 28 artifacts |

> **Read the labels.** `VERIFIED FACT` = re-checked against chain, code or files. `EXPERIMENTAL RESULT` = produced by a real run. `REASONABLE ENGINEERING INFERENCE` = argued, not measured. `PROPOSED FUTURE WORK`, `NOT YET DEMONSTRATED`.
>
> **Two `CONFIRMED`s, never interchangeable.** *Payment* `CONFIRMED` means settlement passed the named chain policy. *Verification* `CONFIRMED` would mean the purchased counterexample reproduced locally on BASE vs HEAD. The H2 run has the first and not the second.

---

## 1. Executive summary

**During the H2 event window, Counterproof autonomously bought security intelligence over Telegraph, paid for it once, received it, and then refused to believe it.**

On `2026-11-01T00:07Z`, epoch `h2-qualifying-1`, the agent discovered 21 live providers, selected
Telegraph Verity Intelligence, signed a bounded EIP-3009 authorization, submitted exactly once, and
settled under a named two-confirmation policy at block `12037311`. The provider delivered a
939-byte answer. Counterproof hashed it, parsed it, found **no runnable test block**, ran nothing,
and returned **`INCONCLUSIVE`** rather than manufacturing a `CONFIRMED`. The acquisition and the
decision are sealed in a 28-artifact bundle that re-verifies offline with zero findings.

That is the thesis, executed rather than described: **a successful payment is not a true answer.**

### The result at a glance

| | |
|---|---|
| Qualifying purchase | **YES** — one, inside the window, epoch consumed |
| Payment settlement | **`CONFIRMED_UNDER_POLICY`** — block `12037311`, depth 2 |
| Provider intelligence delivered | **YES** — 939 bytes, HTTP 200, signal `0x98bf74…` |
| Locally reproduced counterexample | **NO** — zero fenced Python blocks |
| Verdict about the intelligence | **`INCONCLUSIVE`** |
| Patch effect | **`NO_EFFECT`** |
| Integrity findings on re-verification | **ZERO** — 28/28 hashes and the verdict recompute |
| Provenance divergence preserved | **ACTIVE, non-fatal** — `SECURITY_REVIEW` vs `FACT_CHECK` |
| Second qualifying purchase | **BLOCKED** — same epoch consumed |

**What is built and what ran.** A ~25.7 kLOC Python system (113 source modules, 50 test modules)
covers the whole path from patch identity to sealed evidence. Seven bounded testnet purchases have
run — six pre-event, **one inside the window** — with zero duplicates and two lost-response
recoveries from chain state alone. All seven settle to `status = 1` with matching logs.

**What this does not prove.** One provider, one chain, one asset, small N. No external user, no
production money, no audit. Mainnet is configuration-shaped, operationally unproven. The provider's
assertion was neither proven nor disproven — only found non-executable. **`INCONCLUSIVE` is the
correct output, not a failure to hide.**

**Where to look next.** §2 is the complete H2 case study. §3 states the payment-vs-truth rule. §13
and §27 give the offline verification and reproduction commands.

---

## 2. H2 Qualifying Case Study

This is the run the dossier exists to document. It is reproduced from the sealed bundle, not from
memory. Signal, hashes and transaction identifiers are exact.

![The H2 result as five strict layers. Ticks are mechanical facts; the warning is a preserved provenance disagreement; the result is epistemic.](figures/fig09_epistemic_stack.png){width=14.5cm}


### 2.1 Request

Counterproof sent **one bounded brief** (5 123 bytes) over `POST /v1/intent`. It contained the exact
`git diff` between BASE and HEAD for the `authz_demo` fixture, the registered blocking property
`AUTH_NO_ANONYMOUS_WRITE`, and an output contract: *return exactly one fenced Python block
containing exactly one pytest function that passes on BASE and fails on HEAD*. The repository itself
was never uploaded.

### 2.2 Intent

- **Requested family:** **`SECURITY_REVIEW_GENERAL`** — `run_context.json#/intent`.
- **Quoted family:** `SECURITY_REVIEW_GENERAL` — `quote.json#/intent`.
- **Provider execution:** **`SECURITY_REVIEW`** — `provider_request.json#/payload/intent`,
  echoed at `provider_response.json#/result/intent`.
- **Telegraph routing:** **`FACT_CHECK`** — stored signal `result/routing/intent`.
- **Receipt claim:** **`FACT_CHECK`** — `payment_receipt_claims.json#/x_telegraph_receipt/decoded/intent`.

The family-to-argument mapping is declared (`verity_intent_v1`), not silent. The routing and receipt
values are not normalised into `SECURITY_REVIEW`; the disagreement is carried forward. §2.10
explains it.

### 2.3 Provider

**Telegraph Verity Intelligence**, slug `telegraph-verity-intelligence`. Two identifiers describe
this one provider and must not be read as two providers:

| Namespace | Value | Where it appears |
|---|---|---|
| API/YAML routing id | **`5530`** | quote, response `miner_id`, selection, signal routing `subnet_id` |
| Registration id | **`4831`** | Telegraph receipt claim `miner` |

The linking evidence is shared settlement, not an assumption: same `tx_hash`, same payer, same
quoted amount, same Telegraph intent, and a signal whose `subnet_id` is `5530` and whose name is
`Telegraph Verity Intelligence`. Counterproof models the namespaces separately and sets
`identity_conflict: false`.

Selection was deterministic — profile priority, then advertised price, then provider id — across 21
considered providers. `selection.json` records every rejection. **Selection is an acquisition
decision; it confers no truth value.**

### 2.4 Purchase

| | |
|---|---|
| Network | `eip155:11155111` — Ethereum Sepolia, testnet |
| Asset | test USDC `0xcc194e1a843B658526D0D5C431f670028582Ae17` |
| Amount | `10000` atomic (0.01 test USDC) |
| Payee | `0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b` |
| Authorization | EIP-3009, signer `0xeA426bDBfA2f10f95E56199C0360eBF254285254`, 120 s cap |
| Submission | exactly one, `00:07:42Z`, HTTP 200, 939 bytes |
| Settlement | `CONFIRMED_UNDER_POLICY` — block `12037311`, 2 confirmations, tx `0xbb192083…cb6dfd` |
| Observer | separate code path; `observer_is_not_the_submitter: true` |

The buyer holds **0 ETH** and never submits a transaction; the facilitator does. Thirteen preflight
checks passed before the signature existed, including recipient, asset, chain, amount and quote
freshness.

### 2.5 Signal

```
0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a
```

The signal is a free read-only lookup (`GET /engine/v1/signal/<hash>`), retrieved after the run and
preserved verbatim in the additive provenance overlay. It echoes the same transaction, payer, subnet
`5530` and provider name. No paid request was made to obtain it.

### 2.6 Intelligence

The answer is a bounded **static heuristic scan**, not a test:

```json
{"scope":"static-security-heuristics","findings":[],"lines_reviewed":141,
 "dependency_scan_performed":false}
```
Provider words: `verdict: "uncertain"`, `confidence: 0.55`, `duration_ms: 12642`, `cost_usd: 0.01`.
Two uncertainty notices accompany it — *"bounded static heuristic scan, not a full security audit"*
and *"dependency vulnerability feeds were not queried"*. There are **zero fenced Python blocks**.

### 2.7 Independent verification

`provider_action.json` records `kind: "NO_TEST"` and the extractor's reason: *unwrapped engine
envelope `result`; no fenced python block containing a test function*. `verification/result.json`
therefore says `{"ran": false, "reason": "no executable intelligence"}`.

Nothing about the provider's confident-sounding prose was allowed to move the verdict. The provider's
`uncertain` was recorded, then ignored; only local execution could have produced `CONFIRMED`, and
there was none to execute.

### 2.8 Verdict

**`INCONCLUSIVE`** about the purchased intelligence. Patch effect **`NO_EFFECT`**. The reason is
semantic, not economic: delivery happened, reproduction did not.

### 2.9 Evidence

| | |
|---|---|
| Directory | `evidence/coordination/coord-cf847643ea71044b/` |
| Artifacts | 28, every one hash-listed in `manifest.json` and `hashes.sha256` |
| Manifest SHA-256 | `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725` |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
# 28 artifacts checked · stored INCONCLUSIVE · recomputed INCONCLUSIVE · findings: none · exit 0
```

The stored verdict is not trusted: it is recomputed from `verification/result.json` and must agree.

### 2.10 Provenance observation

The run exposes a real metadata disagreement. The direct provider path says `SECURITY_REVIEW`; the
stored Telegraph routing record and the receipt say `FACT_CHECK`. Counterproof preserves all layers
and emits **`TELEGRAPH_INTENT_METADATA_DIVERGENCE`** — active, non-fatal, and explicitly forbidden
from changing settlement or the verdict.

![Every subsystem keeps its own words. The evidence model preserves all three intent values and emits a warning instead of silently normalising.](figures/fig10_provenance.png){height=8.5cm}

This is not called fraud, a confirmed Telegraph vulnerability, or a settlement error. It is an
observed Intent/provenance metadata divergence, recorded so a later reader can adjudicate it with
more evidence. §7.5 gives the full treatment.

---

## 3. Payment success and truth are different things

Most agent-marketplace demos stop at "the payment cleared and an answer arrived". Counterproof treats
that as two facts, not three:

| Proposition | H2 result | What establishes it |
|---|---|---|
| Money moved under a bounded mandate | **TRUE** | receipt status 1, matching logs, depth 2, separate observer |
| An answer was delivered and captured | **TRUE** | 939 exact bytes, HTTP 200, signal hash |
| The answer is a true/reproducible claim | **NOT ESTABLISHED** | no executable block; local differential never ran |

The verdict vocabulary keeps this honest. `CONFIRMED` is reachable **only** by a reproduced
contradiction — BASE 3×pass, HEAD 3×fail, attributable to project behaviour, for a property the
repository itself registered as blocking. `REJECTED` is reachable when execution contradicts the
claim. `INCONCLUSIVE` is everything else. A provider's own `verdict` and `confidence` have no vote.

That rule is enforced twice: the pure mapping in `derive_verdict`, and the offline verifier, which
ignores the stored verdict and recomputes it. The negative demo proves the sharp end — a provider
saying `"Secure"` with `0.9` confidence is `REJECTED` when its test passes on both revisions.

**Why `INCONCLUSIVE` is the correct H2 output.** The brief asked for a falsifiable artifact. The
provider returned an assessment. An assessment can be useful and still be untestable. Forcing
`CONFIRMED` because settlement succeeded would conflate the economic layer with the epistemic one;
forcing `ERROR` would blame infrastructure for a semantic gap. `INCONCLUSIVE` names exactly what is
missing.

> **Transaction autonomy may mature faster than semantic actionability.** The H2 run is the
> existence proof, in production-shaped form, that a market can sell a machine an answer the machine
> has good reason to distrust.

---

## 4. Problem, thesis, and the one-sentence definition

Modern review receives assertions from coding agents, scanners, auditors, bug reports and
intelligence providers. The scarce resource is not claims; it is a decision procedure that separates
a reproducible claim from a confident one.

| Failure shape | Why "ask a model and trust it" fails |
|---|---|
| Hallucinated vulnerability | fluent, specific, false; confidence is uncorrelated with reproducibility |
| Scanner false positive | real finding, wrong patch attribution — the defect exists on BASE too |
| Incorrect patch | the proposed fix does not change behaviour |
| Stale intelligence | true before the change, irrelevant after |
| Context mismatch | the provider saw a summary, not the repository |
| Non-reproducible report | true elsewhere, unobservable here |

Counterproof's answer is an **admissibility rule**, not a better model: nothing a provider says can
reject a patch. Only a locally reproduced contradiction, for a property the target repository
registered as blocking, can. `[Repo: src/counterproof/procurement/telegraph/reproduce.py]`

> **Purchased intelligence is not proof. It is an externally supplied hypothesis that must be
> independently reproduced before an autonomous system treats it as trustworthy.**

Three consequences shape the code:

1. **Acquisition ≠ truth establishment.** Buying is a market act; truth is a local act. Different
   modules, different trust classes. Network artifacts stay `UNTRUSTED` in the bundle even though
   they are hashed. `[Repo: src/counterproof/evidence/jobbundle.py]`
2. **The verifier owns authority.** Blocking status comes from the target repository's
   `.counterproof/invariants.yaml`, read at BASE. A provider cannot mint a blocking property by
   naming one, and a forged downgrade is detectable. `[Repo: src/counterproof/properties.py]`
3. **A receipt is not an answer.** It proves a transfer, says nothing about the delivered bytes, and
   nothing at all about their truth. `[Repo: docs/SECURITY_MODEL.md §7]`

This is not an accusation against Telegraph; it is architectural. Telegraph's own documentation says
it in one sentence: *"A shaped response is not, by itself, independent verification that a provider's
claim is true."* `[Ref 5]`

> **Counterproof is an autonomous verification agent that buys ranked software/security intelligence
> through Telegraph, independently reproduces the resulting claim in a local sandbox, and emits a
> tamper-evident record of what was purchased, what was tested, and what was actually proven.**

Everything in that sentence is implemented. The H2 run exercised every clause except the final
reproduction — which is precisely why its verdict is `INCONCLUSIVE`.

---

## 5. Why Telegraph is load-bearing

Counterproof could, in principle, call one hardcoded model API. It does not. Here is the specific
capability that would be lost, in the repository's own terms.

| Without Telegraph | With Telegraph (implemented and observed) |
|---|---|
| The patch author's own tests — same blind spots as the patch | An *independent party* proposes the counterexample |
| Another model means another account, key, quota, billing integration | One HTTP contract, per-call price, **no account**: a signed authorization in a header |
| Provider choice is a config line | `GET /api/miners` exposes live intents, prices and endpoints; the provider is *selected, recorded and attributable* |
| Nothing to attribute | `X-TELEGRAPH-RECEIPT` (`receipt_hash`, `miner`, `amount_uusdc`, `epoch_id`, `tx_hash`) plus `signal_hash` per call |
| Price discovery is manual | The 402 challenge prices the call; the spend policy validates it |

`[Repo: docs/TELEGRAPH_INTEGRATION.md] [Evidence: evidence/coordination/coord-cf847643ea71044b/provider_selection.json]`

Telegraph owns, in this repository: intent discovery, provider selection and ranking metadata, the
402 quote, the EIP-3009 authorization, the single paid submission, receipt claims, settlement
reconciliation and the per-call cost record. The verification layer re-implements none of it.

**Where Telegraph is *not* load-bearing — stated plainly.** Counterproof's verdict machinery would
work identically against any provider that returned a fenced pytest. Telegraph is load-bearing for
*procurement*: price, ranking, selection, receipts, per-call accountability and a standard contract.
That is a real dependency; it is not a claim that truth comes from the network.

---

## 6. System architecture

The pipeline, in order. Stage names match the real state machine and journal events.

| # | Stage | What it does |
|---|---|---|
| 1 | `NORMALISE` | fixed git diff, raw bytes hashed, registry read at BASE |
| 2 | `INTENT RESOLVER` | narrowest live intent match; alternatives recorded |
| 3 | `TELEGRAPH DISCOVERY` | catalogue hashed; deterministic selection |
| 4 | `PROVIDER / QUOTE` | HTTP 402 decoded, raw challenge kept |
| 5 | `PAYMENT GUARD` | chain, token, payee, domain, resource, amount, TTL, ceiling |
| 6 | `BOUNDED AUTHORIZATION` | budget reserved, EIP-3009 signed, nonce unique, recovered locally |
| 7 | `BROADCAST GATE` | `--live` plus the independent enable flag |
| 8 | `TELEGRAPH PURCHASE` | marker committed before the socket write; exactly one send |
| 9 | `PURCHASED INTELLIGENCE` | delivered bytes and digest, marked UNTRUSTED |
| 10 | `TRUST BOUNDARY` | bounded parse; only a fenced pytest becomes executable |
| 11 | `LOCAL VERIFIER` | sandbox, BASE ×3 vs HEAD ×3 |
| 12 | `DISPOSITION` | reproduced / not / irrelevant / no executable block / infra error |
| 13 | `RECONCILIATION` | recomputed from files; mismatches are findings |
| 14 | `EVIDENCE` | write-once seal; verdict re-derived by the verifier |

Two state machines exist and are deliberately separate:

* **job / coordination state machine** — the procedural pipeline. Illegal skips raise
  `IllegalCoordinationTransition`; entry to certain states *requires* evidence.
  `[Repo: src/counterproof/coordination/state.py]`
* **payment state machine** — the money.
  `UNINITIALIZED → DISCOVERED → CHALLENGE_RECEIVED → CHALLENGE_VALIDATED → AUTHORIZATION_CREATED →
  BROADCAST_ATTEMPTED → { SETTLEMENT_UNKNOWN, SETTLED } | FAILED_FINAL`, with terminal states having no
  successor and an attempt that may not precede its authorization.
  `[Repo: src/counterproof/procurement/telegraph/ledger.py]`

---

## 7. Telegraph intelligence procurement

### 7.1 The Intent that is actually used

Counterproof's requested family is **`SECURITY_REVIEW_GENERAL`**, a live canonical intent whose
intake accepts a local code artifact. It was mapped by the profile's declared `verity_intent_v1`
mapper to the provider's native argument, **`SECURITY_REVIEW`**.

The mapping is recorded rather than hidden, and the two values are never collapsed: §2.2 keeps them
in separate layers, and §7.5 explains why. The live catalogue is moving — `miner_count` read 20 when
the pin was frozen and 21 at qualification — which is why the repository stores the catalogue bytes
and their hash.

**Why this intent and not a narrower-looking one.** The alternatives and their disqualifiers were
recorded rather than chosen for narrative convenience `[Repo: docs/TELEGRAPH_H2_ALIGNMENT.md §3]`:

| Intent | Live providers | Why not the primary |
|---|---|---|
| `CODE_PATCH_VERIFY_GENERAL` | 16 | intake is GitHub/CI-shaped; the target repo is local |
| `REGRESSION_VERIFY_GENERAL` | 12 | same CI-shaped intake |
| `CODE_REVIEW_GENERAL` | 12 | accepts the artifact, but the regression is an authorization-guard removal |
| **`SECURITY_REVIEW_GENERAL`** | 20 → 21 | **selected**: accepts the exact local artifact; genuinely a security review |

The mission page independently lists `SECURITY_REVIEW` among Model Economy examples. `[Ref 8]`

### 7.2 What actually crosses the wire

Only a bounded brief (5 123 bytes). **The repository is never uploaded.** The brief contains the
exact `git diff` between BASE and HEAD, the registered blocking property's description, and the
output contract ("return exactly ONE fenced python block containing exactly one pytest function;
must PASS on BASE and FAIL on HEAD") — and explicitly not the repository.
`[Evidence: evidence/coordination/coord-cf847643ea71044b/provider_request.json]`

Request envelope, verbatim from the qualifying run:

```json
{"method":"POST","endpoint":"/v1/intent",
 "payload":{"intent":"SECURITY_REVIEW","input":{"code":"COUNTERPROOF SECURITY REVIEW REQUEST\n…"}}}
```

### 7.3 Selection is deterministic and reproducible

`provider_selection.json` records all 21 considered providers, their advertised price, whether they
supported the intent, whether a native route mapper existed — then the chosen one and why.

```
provider: 5530  "Telegraph Verity Intelligence"  slug telegraph-verity-intelligence
mapper  : verity_intent_v1  endpoint /v1/intent
rule    : profile priority, then advertised price, then provider id
note    : "Provider selection is an acquisition decision; it confers no truth value."
considered: 21 providers, all advertised_price_atomic 10000, mapped: 5530 only
```
`[Evidence: evidence/coordination/coord-cf847643ea71044b/provider_selection.json]`

### 7.4 The purchased response — and why it mattered

Verbatim, from the qualifying run (939 bytes):

```json
{"cost_usd":0.01,"duration_ms":12642,"miner_id":"5530","miner_name":"Telegraph Verity Intelligence",
 "result":{"answer":{"dependency_scan_performed":false,"findings":[],"lines_reviewed":141,
   "scope":"static-security-heuristics"},"confidence":0.55,"evidence":[],
   "intent":"SECURITY_REVIEW","retrieved_at":"2026-11-01T00:07:42.530Z",
   "uncertainty":[{"code":"static_security_review_only","message":"…no findings do not prove the
     system is secure."}],"verdict":"uncertain"},"result_shape":"raw",
 "signal_hash":"0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a"}
```
`[Evidence: evidence/coordination/coord-cf847643ea71044b/provider_response.json]`

Confidence `0.55`, verdict `uncertain`, **zero fenced python blocks**. Counterproof therefore
executed nothing and set `verification/result.json` to `{"ran": false, "reason": "no executable
intelligence"}`. `[Evidence: …/provider_action.json, kind: "NO_TEST"]`

### 7.5 Identifier namespaces and Intent provenance

The same call carries two provider identifiers and three different Intent representations. Both
facts are preserved.

| Dimension | Observation | Stored at |
|---|---|---|
| Routing id | `5530` | `quote.json`, `provider_response.json#/miner_id`, `provider_selection.json`, signal routing |
| Registration id | `4831` | `payment_receipt_claims.json#/x_telegraph_receipt/decoded/miner` |
| Provider execution Intent | `SECURITY_REVIEW` | request `/payload/intent`, response `/result/intent` |
| Telegraph routing Intent | `FACT_CHECK` | stored signal `result/routing/intent` |
| Receipt Intent | `FACT_CHECK` | receipt `/x_telegraph_receipt/decoded/intent` |

`5530` and `4831` are **two namespaces over one provider** — API/YAML routing vs registration — not
an identity conflict. Shared settlement fields connect them: same `tx_hash`, same payer, same quoted
amount, same Telegraph intent, and a signal naming `subnet_id: 5530` and
`subnet_name: "Telegraph Verity Intelligence"`.

The Intent disagreement is **`TELEGRAPH_INTENT_METADATA_DIVERGENCE`**: active, non-fatal, and
explicitly forbidden from altering settlement or the verdict. The provenance document retains five
layers with their JSON pointers and copies payment and verdict through with
`modified_by_provenance: false`. `[Evidence: …-provenance/provenance.json;
docs/hackathon/TELEGRAPH_PROVENANCE_NOTE.md]`

This is presented neutrally. It is **not** fraud, a confirmed Telegraph vulnerability, a settlement
error, or two providers. It is an observed metadata divergence that a later reader can adjudicate.

### 7.6 Receipt claims are recorded, never assumed

Two independent claim channels were decoded and preserved: the `payment-response` header and the
`X-TELEGRAPH-RECEIPT`. The receipt carries `receipt_hash`, `miner`, `amount_uusdc`, `epoch_id`,
`tx_hash` and `intent`; both raw base64 values and their digests are stored. A receipt is a **claim**,
not an attestation.

Telegraph's own docs explain why `tx_hash` alone is an unsafe reconciliation key — one facilitator
transaction can carry several calls, measured by the protocol at 40 payments sharing 25 transactions.
That is exactly why `receipt_hash` exists, and why Counterproof keys on intent, provider, amount and
`authorizationState` instead of a tx hash. `[Ref 4]`

---

## 8. Bounded payment and authorization

### 8.1 The spend envelope (real values from the pinned profile)

| Control | Value | Enforced by |
|---|---|---|
| Per-call ceiling | `0.01` USDC = `10000` atomic | profile pin, compared in integer base units |
| Wallet-epoch ceiling | `0.10` USDC = `100000` atomic | SQLite reservation under `BEGIN IMMEDIATE` |
| Default mode | dry run | `--live` required |
| Second, independent opt-in | `COUNTERPROOF_ENABLE_REAL_PURCHASE=true` | live gate |
| Challenge TTL | ≤60 s, ≥10 s must remain | monotonic local TTL |
| Max signing lifetime | ≤120 s, hard-capped | `MAX_WINDOW_SECONDS` in the payer |
| Requests per run | exactly one | `send_paid_once`, no redirect, no library retry |

`[Repo: config/telegraph/sepolia.yaml] [Repo: src/counterproof/procurement/telegraph/spend_policy.py]`

### 8.2 What is validated before a signature exists

The spend policy is a *pure* function of the parsed challenge plus the intended request. Any one of
these failing is a `STOP`, not an adoption:

chain id · asset contract · payee address · EIP-712 domain name and version · resource URL ·
exact amount (no recomputation, no rounding) · scheme support · quote freshness · per-call ceiling.

The live preflight in the sealed run recorded thirteen executed checks, each with a detail string —
including `PREFLIGHT_recipient: "payee pinned in profile, intent and quote"` and
`PREFLIGHT_amount: "10000 <= 10000"`. `[Evidence: …/coordination_trace.jsonl]`

### 8.3 At-most-once, durably — the part that actually matters

* **Purchase identity** is `H(acquisition_epoch, chain_id, authorizer, repository_id, base_sha,
  head_sha, slot_id)` — it **excludes** run ids, output paths, quote bytes, provider and policy
  version, so "just run it again" hits the same durable row.
* **The attempt marker is committed before the socket write**, so a crash between commit and send is
  recoverable as `SETTLEMENT_UNKNOWN` rather than "unpaid".
* **Nonce uniqueness** is a SQLite `PRIMARY KEY (chain, token, authorizer, nonce)` constraint spanning
  all epochs.
* **Reservations are `RESERVED` until chain evidence moves them to `CONSUMED`**; `RELEASED` happens
  only on a *proven pre-release abort*. Unsettled money is still spent money.
* **The event log is append-only and hash-linked**; `verify_event_chain()` detects a rewritten row.
* **Recovery never re-signs.** Every post-release recovery stage has `may_spend = False`.
  `[Repo: src/counterproof/coordination/recovery.py]`

Stated limit, in the repository's own words: this is *at-most-once submission under a durable ledger*,
not exactly-once delivery, and it does not prove the token's semantics against a malicious token.

---

## 9. EIP-3009 and the authorization exactly as used

Counterproof signs **EIP-3009 `TransferWithAuthorization`** typed data and does **not** submit a
transaction. The facilitator does. Field origins are documented in the module
`[Repo: src/counterproof/procurement/telegraph/payer/eip3009.py]`:

| Field | Origin | Counterproof's rule |
|---|---|---|
| `domain.name`, `domain.version` | challenge `accept.extra.name` / `.version` | must equal the profile pin (`USD Coin` / `2`) |
| `domain.chainId` | challenge `accept.network` `eip155:<id>` | must equal the pinned chain (11155111) |
| `domain.verifyingContract` | challenge `accept.asset` | must equal the pinned token contract |
| `message.from` | signer address derived from the key | must equal the ledger authorizer |
| `message.to` | challenge `accept.payTo` | pinned; drift is a STOP |
| `message.value` | challenge `accept.amount` | signed **verbatim**; no recomputation |
| `message.validAfter` | `0` | immediate |
| `message.validBefore` | `now + min(accept.maxTimeoutSeconds, 120)` | hard-capped at 120 s |
| `message.nonce` | `os.urandom(32)` | fresh; allocated in the ledger before release |

After signing, the signature is **recovered locally** and must return the signer address. The
*pending signature itself is not persisted* — it is a spend capability; the bundle stores the
non-secret fields plus an authorization digest.

**Version note.** The domain pin was independently confirmed against the deployed token:
the on-chain `DOMAIN_SEPARATOR()` matches the EIP-712 separator computed from
(`domain_name`, `domain_version`, `chain_id`, `token`). `[Repo: config/telegraph/sepolia.yaml]`

**Not implemented.** The `escrow` accept is *parsed and recorded but not signed* — the live 402
offers it (an asset-less accept with an EIP-191 `personal_sign` template). Counterproof uses the
`x402 exact` scheme only. `[Evidence: evidence/h2/…/telegraph/quote.json] [Ref 6]`

---

## 10. Independent local verification

### 10.1 The trust boundary

`intelligence/extract.py` is the isolation joint. Purchased prose is *data*: it may not invoke a
shell, name a binary, choose a working directory, or select a policy. It is parsed into a bounded
structure and only then handed to an allowlisted verifier.

* Bounded walk: depth ≤ 8, ≤ 256 strings, ≤ 256 KiB per string, ≤ 16 candidate blocks.
* Only fenced blocks containing `def test` become executable.
* The **single supported action** today is `RUN_PYTEST_FILE`. Everything else degrades to `NO_TEST`
  and *cannot* reject a patch.
* Extraction is deliberately dumb and reproducible: no model, no fuzzy matching, no network.
  First qualifying block wins, and its bytes are hashed.
  `[Repo: src/counterproof/intelligence/extract.py]`

### 10.2 Execution

The extracted bytes are materialised into clean `git archive` snapshots of BASE and HEAD and run
**3× per side** in a real isolation boundary. Enforced on the Docker backend, and demonstrated by the
repository's own adversarial tests: `--network none`, read-only root, no capabilities, no
`no-new-privileges`, non-root, only two environment variables passed, read-only source mount,
size-capped tmpfs workspace, host-side wall-clock kill, host-side output cap, cgroup v2 memory and
PID limits. `[Repo: SECURITY.md] [Test: tests/adversarial/test_sandbox_isolation.py]`

Verification environment recorded in the sealed demo evidence:

```json
{"sandbox_backend":"docker",
 "sandbox_descriptor":{"backend":"docker","image":"counterproof-sandbox:py3.12-pytest8.3.4"},
 "python":"3.12.3","network_disabled":true,
 "limits":{"wall_timeout_s":60.0,"memory_bytes":268435456,"pids_max":128,
           "output_cap_bytes":1048576,"fsize_bytes":67108864,"nofile":256,
           "tmp_size_bytes":16777216,"cpu_time_s":30,"cpus":1.0}}
```
`[Evidence: evidence/demo/positive/…/verification/environment.json]`

### 10.3 Disclosed incompleteness

Static preflight (an AST scan for `subprocess`, `socket`, `ctypes`, `eval`…) is **candidate
preflight, not containment**. A dedicated test asserts that obfuscated payloads slip past it, so the
limitation cannot be quietly forgotten. The sandbox is the boundary.
`[Test: tests/unit/test_preflight.py]`

---

## 11. Verdict model

Two separate vocabularies, never conflated.

**About the purchased intelligence** (`verdict.json.verdict`):

| Verdict | Precise definition |
|---|---|
| `CONFIRMED` | The provider's proposed counterexample reproduced locally: BASE 3×PASS, HEAD 3×FAIL, attributable, for a registry property. |
| `REJECTED` | Local execution **contradicts** the claim: the test did not distinguish BASE from HEAD, or the failure pre-existed. |
| `INCONCLUSIVE` | Neither established — most often no executable block was delivered. |
| `ERROR` | Our own reproduction infrastructure failed. |

**About the patch** (`verdict.json.patch_effect`) — deliberately conservative:

| Effect | Reachable from |
|---|---|
| `REJECT` | a reproduced **blocking** contradiction only |
| `HOLD` | a reproduced *non-blocking* behavioural disagreement |
| `NO_EFFECT` | everything else, including a malformed, irrelevant or infra-failed claim |

The mapping is a pure function with a stated guarantee: *no malformed, irrelevant, unreproduced,
flaky or infrastructure result can ever yield `REJECT`.*
`[Repo: src/counterproof/procurement/telegraph/reproduce.py],
[Repo: src/counterproof/evidence/jobbundle.py::derive_verdict]`

**The provider's own `verdict` and `confidence` are recorded and then ignored.** Both demo cases
prove it: the negative case's provider said `verdict: "Secure"`, `confidence: 0.9`, and was
`REJECTED`. The positive case's provider said `verdict: "Needs changes"`, `confidence: 0.8`, and the
*reproduction*, not the words, produced `CONFIRMED`. `[Evidence: evidence/demo/*/verdict.json]`

---

## 12. Blockchain observation and reconciliation

### 12.1 Observation is a different code path from submission

`coordination/observer.py` connects to the chain **read-only**. It distinguishes
`SUBMITTED → OBSERVED → INCLUDED → CONFIRMED`, plus `FAILED`, `REORGED`, `UNKNOWN`. Two rules:

1. **"Included" is not "confirmed".** Depth is enforced *unconditionally* against an explicit,
   named `FinalityPolicy` (`DEPTH_2`). The record says `CONFIRMED_UNDER_POLICY`, never
   "irreversible".
2. **A previously recorded block hash that no longer matches demotes the record** to `REORGED`, and
   an inclusion height that decreases does too. Nothing finalises prematurely.

The sealed run's own policy record:

```json
{"require_finalized_tag": true, "min_confirmations": 2, "mode": "FINALITY_TAG",
 "require_receipt_success": true, "require_authorization_used": true,
 "terms": "CONFIRMED_UNDER_POLICY (not 'irreversible')"}
```

### 12.2 Reconciliation is recomputed from files

`reconcile_directory()` re-reads the bundle and emits an explicit `mismatches` list — a disagreement
is a first-class finding, not a footnote. It checks the journal hash-chain, the intent's recorded
hash, the authorization bindings, the observation, finality, the provider response digest, and the
verification result. `[Repo: src/counterproof/coordination/reconciliation.py]`

### 12.3 The ambiguity case — the most transferable finding

Validation-1 released the authorization and then the HTTP read timed out. Because the durable attempt
marker was already committed, the agent **did not re-send**. Recovery used two *independent* signals
from chain state alone:

1. `authorizationState(payer, nonce)` on the pinned token returned `true`;
2. a bounded `eth_getLogs` search for `AuthorizationUsed(authorizer, nonce)` recovered the settlement
   transaction `0xe0f60cc0…` **without any response bytes**.

The late revision was written as a *new revision*; the sealed revision was never rewritten. The same
happened on validation-2 (crash after a successful delivery).
`[Evidence: evidence/coordination/coord-c80bd5b3d6bffaa6/RECOVERY_NOTE.md]
[Evidence: …/finality_observation.late.json]`

**Reconcile, then never re-pay.** That is the sentence for future agent↔agent settlement.

---

## 13. Evidence and reproducibility

![The sealed bundle. Actual H2 qualifying bundle: 28 artifacts. Network bytes are hashed but stay UNTRUSTED; the verdict is re-derived by the verifier. Source: `figures/fig05_evidence.mmd`.](figures/fig05_evidence.png){width=15cm}

### 13.1 Integrity properties actually implemented

* SHA-256 over exact bytes; `sha256:<64hex>` in JSON and `hashes.sha256` in coreutils format.
* `manifest.json` carries its own `manifest_sha256` computed **with that field removed**, so the
  manifest cannot be edited without detection. A plain `sha256sum -c` therefore reports only the
  manifest line as `FAILED`; `verify-job` recomputes it the same way and passes.
* Every artifact is tagged `TRUSTED` / `UNTRUSTED`. **Network artifacts are `UNTRUSTED` even though
  hashed**: a hash proves the bytes were captured, not that they are true.
* Bundle writes are **write-once**: overwriting a path with different bytes raises.
* `verify-job` recomputes every artifact hash, the manifest self-hash, then **ignores the stored
  verdict and re-derives it** from `verification/result.json`. A verdict that disagrees with its own
  evidence is a *finding*.
* Re-verified during the final audit on the qualifying bundle: `28 artifacts checked · stored
  INCONCLUSIVE · recomputed INCONCLUSIVE · findings: none · exit 0`.
* Re-verified on the pre-event dry bundle: `17 artifacts checked · findings: none · exit 0`.
* A provenance pass is read-only. `counterproof provenance … --check` recomputes the sealed hashes
  first and reports `sealed drift: none`; the qualifying bundle was byte-identical after the pass.

**Terminology discipline.** This is **tamper-evident**, not tamper-proof. Content addressing proves
internal consistency and detects post-hoc edits. It does **not** prove that execution happened: a
host that re-seals everything consistently can still lie. Independent rerun or an externally retained
root is the stronger check and is not automated. `[Repo: SECURITY_MODEL.md §6]`

### 13.2 The demo, reproduced during this audit

`./scripts/demo.sh` spends nothing and needs no network. It runs two cases against the **same** planted
regression and re-verifies both bundles offline:

| case | provider says | local reproduction | verdict | patch effect |
|---|---|---|---|---|
| `positive` | "drops the explicit anonymous/unknown guard" + a pytest | BASE 3/3 pass, HEAD 3/3 fail, `origin: PROJECT` | **CONFIRMED** | `REJECT` |
| `negative` | same summary, `verdict: "Secure"`, `confidence: 0.9` | passes on **both** sides — `NON_REPRODUCED` | **REJECTED** | `NO_EFFECT` |

The negative case is the entire thesis in one artifact: **a paid answer that does not reproduce is
thrown away instead of forwarded.** `[Evidence: evidence/demo/negative/…/verification/result.json]`

---

## 14. The autonomous Web3 coordination experiment

The journal writes five actor labels — `ORCHESTRATOR`, `BUYER_AGENT`, `FUNDING_AGENT`,
`OBSERVER`, `RECONCILER`. They are **roles inside one Python process**, not separate services or
models. The genuine separation is that the observer uses a different code path and a read-only RPC
surface from the code that released the signature.

The qualifying run executed:

```
JOB_CREATED → RESOURCE_REQUIREMENTS → WALLET_DISCOVERED → BALANCE_CHECKED → FUNDING_SUFFICIENT
→ PROVIDER_DISCOVERY → QUOTE_OBTAINED → AUTHORIZATION_CREATED → PAYMENT_SUBMITTED
→ PAYMENT_OBSERVED → SETTLEMENT_CONFIRMED → INTELLIGENCE_RECEIVED → RECONCILIATION
→ EVIDENCE_FINALIZED
```

Fourteen state-machine moves, fourteen autonomous, zero human-required. The 45-event journal is
SHA-256-linked, so the count is checkable by hand. The earlier validation-6 run had 18 moves; the
qualifying run reused the existing balance and therefore skipped funding. Counts are never combined
across run shapes without saying so.
`[Evidence: evidence/coordination/coord-cf847643ea71044b/coordination_trace.jsonl]`

| Metric | Value | Provenance |
|---|---|---|
| real testnet payments | **7** (6 pre-event + 1 qualifying) | all re-fetched from RPC |
| duplicate payments | **0** | ledger `duplicate_payments = 0` in every metric file |
| total test-USDC spent | **0.07** (70 000 atomic) | 7 × `amount_atomic = 10000` |
| funding mints | **6** | qualifying reused balance; all `status = 1` |
| sealed coordination bundles | **8** (6 distinct coordination ids) | `manifest.json` each |
| transitions, all 8 bundles | **110** / 109 autonomous / 1 human-required | `autonomy_metrics.json` |
| qualifying run | **14 / 14 / 0** | `coord-cf847643ea71044b` |

`transition_autonomy_ratio = 1.0` is explicitly an experiment-specific metric over labeled journal
transitions, not a measure of intelligence. It drops only when a run stops at a gate and records it.

---

## 15. Funding as an autonomy problem

Six pre-event funding mints executed autonomously from a recorded route ladder. The qualifying run
needed none: the balance already covered the 10 000-atomic ceiling. Where funding was needed, the
agent rehearsed `mint(address,uint256)` with `eth_call`, minted exactly the shortfall, observed its
own transaction, and re-read the balance before `FUNDING_CONFIRMED`.

Two boundaries were recorded, not worked around:

1. **The public faucet is a hard autonomy boundary.** `pk910` returned `INVALID_CAPTCHA`; QuickNode
   answered `403` and documents reCAPTCHA-blocked bots. Classification: `HUMAN_DEPENDENCY`.
2. **The buyer needs no gas on the `exact` rail.** The facilitator submits; the buyer only signs.
   Insisting on gas sponsorship would add a boundary for nothing.

The real boundary is **onboarding and credentialing, not settlement**. A human created two key files
once. `[Repo: MANUAL_ACTION_REQUIRED.md]`

---

## 16. Failure taxonomy and results

The taxonomy is code, not prose: 18 failure classes, 13 human-intervention categories, 5
autonomy-boundary kinds, 6 coordination results, with a unit-tested classifier. Two rules: a
technical failure is not an autonomy boundary, and a boundary is a result.
`[Repo: coordination/taxonomy.py]`

| # | Failure | Detection | Response | Residual |
|---|---|---|---|---|
| F1 | Code-less recipient costs ~10× gas; a 30 000 cap reverted | reverted tx | estimate × multiplier, bound by affordability | estimate drift on other chains |
| F2 | Lost HTTP response after release | read timeout | recover from chain only, never re-send | token must expose `authorizationState` |
| F3 | Finality tag lagged inclusion ~68 blocks | sealed run `PENDING` | name `DEPTH_2`; late revision | chain-specific finality |
| F4 | Receipt metadata diverged from envelope | reconciliation + provenance | two namespaces, five layers, non-fatal warning | receipt is a claim |
| F5 | Paid intelligence not executable — validation-6 **and qualifying** | extractor `NO_TEST` | `INCONCLUSIVE`, `PARTIAL_AUTONOMY` | headline, §19 |
| F6 | Faucet captcha | two probes | configured sponsor; boundary recorded | sponsor needs one funding |

The sentinel bug is the best engineering story. A pytest run wrote a schema-v1 record to the
production sentinel path. The armed one-shot timer would have aborted **without spending and without
ever qualifying**. It was found by testing the retry path, not the happy path. Two earlier bugs —
`--live` accepted without the second opt-in, and a retry that never wrote the sentinel — were fixed
with tests. The accidental record is preserved at `state/history/`, never deleted.

A record counts as qualifying only if **all** hold: schema v2, `run_class: QUALIFYING`, the exact
epoch, completion inside the window, `event_window_validated`, `settlement: CONFIRMED`, coordination
and purchase ids, `purchase_count: 1`, and a sealed manifest whose digest agrees. Generic `FORCE` was
rejected as the normal fix; force now unlocks only a different, explicitly named epoch and can never
bypass a valid same-epoch record. The systemd service sets no force flag.
`[Test: tests/unit/test_h2_sentinel.py]`

**Lesson:** autonomous coordination needs semantic state correctness, not merely successful RPC
calls. Every bug here would pass a "did the transaction work?" test.

---

## 17. Threat model

### 17.1 Malicious provider

| Attack | Mitigation | Residual |
|---|---|---|
| Malformed response | bounded walk; `NO_TEST`; cannot reject | nothing — degrades safely |
| Prompt injection in prose | text is parsed, never executed as instructions; `VERDICT.md` is built only from trusted structured fields | a *test* it writes is arbitrary Python, contained by the sandbox |
| Malicious code in the proposed test | sandbox: no network, cleared env, read-only host, tmpfs workspace, caps | kernel-level escape |
| Deceptive counterexample that "passes base, fails head" for the wrong reason | `origin: PROJECT` attribution from captured reports; `IRRELEVANT_CLAIM` if pre-existing | attribution heuristics are not a proof |
| Provider names an unregistered blocking property | registry is read at BASE and re-resolved by the verifier; unknown refs downgrade to `BEHAVIORAL_EXPECTATION` | — |

### 17.2 Payment attack

| Attack | Mitigation |
|---|---|
| Recipient substitution | `payTo` pinned in profile; drift is a `STOP` |
| Wrong network / wrong token | chain and asset pinned; `chain_id == CAIP-2` consistent at profile load |
| Quote manipulation | amount signed *verbatim*, re-checked against the decision, integer base units |
| Domain substitution | `extra.name/version` must equal the pin |
| Replay of a previous authorization | fresh 32-byte nonce + `UNIQUE(chain,token,authorizer,nonce)` |
| Double spend through retry | attempt marker committed before send; every post-release stage `may_spend = False` |
| A *second machine* sharing the wallet | out of scope — SQLite locking is per-ledger; disclosed |

### 17.3 State, observation, evidence, secret attacks

| Attack | Mitigation | Residual |
|---|---|---|
| Stale sentinel consumes the real slot | machine-verifiable predicate + archive-not-delete | — |
| Process restart mid-payment | persisted state machine; `PAYMENT_OUTCOME_AMBIGUOUS`; no automatic repayment | — |
| RPC lag or unavailability | explicit finality policy; `UNKNOWN` + reason, never a guess | an RPC that lies consistently |
| Reorg | block-hash and inclusion-height demotion to `REORGED`; re-observe only | fixture-tested, **no real reorg observed** |
| Post-run evidence modification | manifest self-hash; recalculation of every artifact; verdict re-derivation | a host that re-seals *everything* consistently |
| Forged verdict | `derive_verdict` is pure and re-run by the verifier | — |
| Private key leak | key never in git, logs, exceptions or evidence; `KeyProvider.__repr__` redacted | the key file is a plain file with default FS permissions |
| Signature persisted | deliberately not — it is a bearer spend capability; only digests stored | — |

---

## 18. Mainnet readiness gap analysis

Telegraph mainnet is planned for **January 2027** with "the same contracts, same settlement path,
same proof format" `[Ref 2]`, so mainnet readiness is about *migration shape*, not about being live.
See `MAINNET_READINESS.md` for the full table; the classifications are summarised here.

| Component | Classification | Core change |
|---|---|---|
| Chain id, token address, payee, RPC URL | **CONFIGURATION ONLY** | a new profile file; the code is already pin-driven and chain-agnostic |
| EIP-712 domain | **CONFIGURATION ONLY** + one verification | confirm mainnet USDC `DOMAIN_SEPARATOR()` |
| Price source / dynamic pricing | **MINOR ENGINEERING** | floor × demand multiplier can quote **above** the pinned ceiling; the ceiling must become a policy input, not a constant |
| Intra-epoch concurrency | **SUBSTANTIAL ENGINEERING** | one coordinator per wallet today; the ledger is single-writer SQLite |
| Secret handling | **OPERATIONAL** | key file → KMS/session key; no code change forced |
| Gas | **OPERATIONAL** | buyer needs none on `exact`; the sponsor path needs a funded mainnet key |
| Finality / RPC redundancy | **MINOR ENGINEERING** | multi-RPC quorum, per-chain finality policy profiles |
| Observability / monitoring / alerting | **OPERATIONAL**, currently thin | no metrics endpoint, no alerting |
| Spend policy ceilings | **SECURITY REVIEW REQUIRED** | real money; `0.01`/`0.10` are testnet-shaped |
| Escrow rail (`X-PAYMENT`, EIP-191) | **NOT YET PROVEN** | parsed and recorded, never signed; it is the cheaper rail at volume |
| Evidence storage | **OPERATIONAL** | local filesystem → durable store; the write-once contract should stay |
| Sandbox for untrusted mainnet-era code | **SECURITY REVIEW REQUIRED** | no external audit; `pytest`-only target support |
| Recovery | **MINOR ENGINEERING** | works for the observed class; add multi-RPC and a cursor |

**Bottom line:** the *money path* migrates on configuration. The *operational envelope around it*
does not.

**What the H2 run actually adds to this table.** It proves the complete autonomous lifecycle on a
real public testnet: discovery, binding, bounded authorization, one submission, independent
settlement observation, delivery capture, reconciliation and sealing. That retires the
"unexercised end to end" risk for `x402 exact` on a testnet.

It does **not** retire the table. Same-chain testnet success cannot demonstrate mainnet token
semantics and custody, real-money ceilings, a second provider, concurrent coordinators, external
audit, durable storage, RPC redundancy or production observability. The correct phrase remains
**testnet-demonstrated, mainnet-shaped — not mainnet-ready**.

---

## 19. Provider intelligence vs executability — the headline finding

This is the most interesting thing the live runs produced, and it is stated here only because the
evidence supports it.

Across the sealed live deliveries — including the **qualifying** H2 run — the selected provider
returned the same **static heuristic classification**
— `scope: static-security-heuristics`, `findings: []`, `verdict: uncertain`, `confidence: 0.55`,
`lines_reviewed: 141` — with **no executable block**. It is semantically useful (it names the scope and
its own limits, and even warns "no findings do not prove the system is secure") and it is *not*
machine-actionable: nothing can be executed against BASE and HEAD.

The offline demo fixtures, by contrast, *do* carry a fenced pytest, and there the mechanism completes
end to end (`CONFIRMED → REJECT`).

So the gap is real and it is **at the semantic layer, not the transaction layer**:

| Semantic intelligence | | Machine-actionable artifact |
|---|---|---|
| "here is my assessment" | ← observed gap → | "here is a test you can run that falsifies me" |
| delivered, paid for, settled | | delivered only in the fixtures |

> **Transaction autonomy may mature faster than semantic actionability.**

Claim boundary, stated: this rests on **one provider and four live deliveries**, two of them sealed
semantic samples. It is an observed gap, not a measured provider-quality statistic. The repository
reports provider quality as `null`/unmeasured until a real sample exists, and it says so in its own
documents.

**REASONABLE ENGINEERING INFERENCE**, clearly labelled as such: the fix is not "better prompting". It
is a *contracted output shape* — the `RUN_PYTEST_FILE` action is the repository's own attempt, the
brief states the contract explicitly, and the next step is a provider-facing schema the market can be
ranked against.

---

## 20. Why this is not an LLM wrapper

Because removing the language model leaves the system intact.

| Layer | Exists without any model |
|---|---|
| Patch identity | a fixed `git diff` command, raw bytes hashed |
| Risk classification | a deterministic YAML policy, glob rules, max-tier |
| Property registry | repository-declared, read at BASE |
| Spend policy | a pure function over a parsed challenge |
| Authorization | EIP-712 typed data, signed and locally recovered |
| Ledger | SQLite with hash-linked events and at-most-once |
| Observer | JSON-RPC, depth policy, reorg demotion |
| Sandbox | Docker/bubblewrap, caps, no network |
| Reproduction | 3×BASE vs 3×HEAD, exit-code attribution |
| Verdict | a pure mapping with a stated reachability guarantee |
| Evidence | SHA-256 manifest, write-once, offline re-derivation |

The "AI" in Counterproof is on **both sides**: a provider model *proposes*, and a deterministic engine
*disposes*. No model decides a verdict. The repository is explicit that there is "no hidden LLM
scoring" in its value-of-information function. `[Repo: docs/ECONOMICS.md]`

---

## 21. Why this is not a payment demo

Because the payment **buys an input that changes the downstream job**, demonstrated twice on the same
patch.

| Same patch | Purchased intelligence | Result |
|---|---|---|
| Base vs head | none | local suite passes 4/4 on both sides — no signal |
| Base vs head | a specific counterexample test | BASE passes, HEAD fails — `REJECT` |

The demo's `authz_demo` fixture is a real git repository with a planted authorization regression; the
repository's own suite passes 4/4 on base *and* head, so a local-only gate sees nothing. The
counterexample — which only exists because it was purchased — is what produces `REJECT`.

And the causality cuts both ways: the `negative` case shows a purchase that produced **no** change
(`REJECTED`, `NO_EFFECT`), because the purchased test did not differentiate the sides. Under a payment
demo, both runs would have looked successful.

---

## 22. Commercial case

**The commercial value is not "Counterproof always finds vulnerabilities."** The H2 run proves the
opposite is normal: a paid answer can arrive, settle correctly, and still fail to become evidence.

The value is a **verification gate between purchased machine intelligence and an automated decision**.
A security team may pay Telegraph for vulnerability intelligence, code review, patch verification or
regression analysis. Counterproof decides whether that intelligence is *admissible*: did it arrive,
is it bound, can it be reproduced locally, and what may it change? Only then does anything reach CI.

| Without the gate | With Counterproof |
|---|---|
| A provider's confidence becomes the decision | Provider confidence is recorded and ignored |
| A prose answer is forwarded to a reviewer as "a finding" | Prose that cannot execute becomes `INCONCLUSIVE`, explicitly |
| A payment is treated as evidence of quality | Payment and truth are separate verdicts |
| Two providers disagree and a human reconciles prose | Layer values are preserved; disagreements become auditable warnings |
| The audit trail is a chat log | The bundle is hash-sealed and re-verifiable offline |

**Narrow beachhead:** CI and security pipelines that already operate **multiple AI/code-intelligence
providers** and need one admission layer before any of them can block a merge. That buyer already has
the demand and the provider sprawl; what is missing is a gate that does not privilege any provider.

| | |
|---|---|
| **Who buys it first** | A platform/security engineering team, roughly 20–200 engineers, whose agents and scanners open more findings per day than a reviewer can adjudicate. Continuous integration, not a quarterly audit. |
| **What exact problem** | The PR already passed CI. The question is *"is there a failure mode the author's own tests cannot see, and is the purchased claim about it real?"* |
| **What they use instead** | The author's suite, an LLM review stream, SAST/SCA queues, and senior attention. All but the last produce claims; the last is slow. |
| **What Counterproof automates** | The admissibility loop: buy a hypothesis, constrain the spend, reproduce it, seal the record, return a CI-native decision (`MERGE` / `HOLD` / `REJECT`, exit 0/10/20). |
| **Why adoption is plausible** | It fails closed — an unusable purchase degrades to `HOLD`, never a false `REJECT` — and it returns a result an existing pipeline already understands. |

The Model Economy mission names "a coding agent that buys the answer instead of hallucinating it"
`[Ref 8]`, and lists `SECURITY_REVIEW`. The mapping is the mission's own words.

**Honest commercial status:** zero external users, zero customers, zero revenue. Every commercial
claim is `REPOSITORY-DERIVED` or `PROPOSED`. See `COMMERCIAL_SUMMARY.md`.

### 22.1 Unit-economics framework (a framework, not invented numbers)

```
cost(one verification) = Telegraph intelligence purchase      [MEASURED: 0.01 test USDC / call]
                       + blockchain gas                      [MEASURED: buyer 0 on `exact`; sponsor 42 342 gas/mint]
                       + local compute                       [sandbox: ≤60 s wall, 1 CPU, 256 MiB, ×6 runs]
                       + evidence storage                    [MEASURED: ~168 KiB for the qualifying bundle]

manual cost(one decision) = engineer investigation time
                          + external security tooling
                          + repeated model/API calls
                          + false-positive triage
```

**Do not extrapolate test USDC to production economics.** On testnet the token is free to mint, so
`0.01` is a network number, not a price point. The structural comparison that survives is:
Counterproof converts a **per-claim** cost into a **per-decision** cost, and only pays for claims it
actually executes.

### 22.2 Business-model options (all `PROPOSED FUTURE WORK`)

| Structure | Shape | Readiness |
|---|---|---|
| Per verification | price per reproduced decision, Telegraph cost passed through at cost | closest to what exists |
| CI integration | a job in the merge queue, caps in repo config | packaging, not new science |
| Team subscription + Telegraph pass-through | flat seat fee; variable intelligence visible as a line item | needs a licence decision (`LICENSE.PENDING`) |
| Enterprise verification gateway | own sandbox, pins, evidence store, provider allow-list | needs the audit that has not happened |

The H2 result sharpens the pitch: a buyer is not paying for a guaranteed finding. They are paying to
stop unverified findings from becoming automated truth.

---

## 23. Autonomy boundary where it actually is

| Stage | Autonomous today? | Human needed for |
|---|---|---|
| Buyer identity / key | yes (key file) | creating the key **once** |
| Test ETH + test token | yes, via a configured sponsor | funding the sponsor **once** (any faucet) |
| Faucet-only funding | **no** | a browser (captcha / fingerprint) |
| Counterparty discovery and selection | yes | — |
| Bounded authorization | yes | — |
| Submission (one shot) | yes | — |
| Observation / finality | yes | — |
| Recovery from a lost response | yes (log recovery) | — |
| Local verification | yes | — |
| Reconciliation, evidence | yes | — |

The boundary is **onboarding and credentialing, not settlement.** The sponsor is a shared workspace
test key: its bounded authority is enforced by *the code*, not by the nature of the key.
`[Evidence: docs/COORDINATION_RESULTS.md §4]`

---

## 24. NexEscrow implications

**Counterproof is not NexEscrow and the two are not integrated.** One is a harness, the other a
future settlement primitive. `[Repo: docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md]`

What transfers is the discipline, not code: a hashed intent as the binding root; counterparty,
asset and ceiling fixed before a signature; a nonce constraint and attempt marker committed before
the irreversible act; an observer in a different code path from the payer; `CONFIRMED_UNDER_POLICY`
instead of “irreversible”; reconciliation from files; reorg demotion; and a recorded human boundary.

> **Deterministic settlement correctness does not imply complete autonomous coordination.**

Neither observed failure class was a contract bug. Both were around the contract: an
included-but-shallow transaction treated as done, and a block hash changing under a reader. The rule
that scaled best had no contract at all — **reconcile, then never re-pay.**

Session keys / smart accounts / EIP-7702 stayed `SESSION_KEY_EXPERIMENT = DEFERRED`; restricted
session authority versus a full wallet key remains an untested hypothesis here.

---

## 25. Limitations

Stated, not discovered by a judge.

**Money and network.** Testnet only; zero production revenue. One chain, one asset, one scheme
(`x402 exact` / EIP-3009); `escrow` parsed but unsigned; no facilitator logic of our own. No tx-hash
search when a receipt omits the hash. One coordinator per wallet/ledger; a second machine sharing a
wallet is out of scope. A same-epoch re-run deliberately does not buy again and reports
`INCONCLUSIVE` rather than replaying the previous delivery.

**Verification.** A purchased response is **not** cryptographically bound to the payment: the receipt
proves a transfer, the delivered bytes are bound only by Counterproof's own capture digest. The
provider must return a fenced pytest — a prose-only answer yields `INCONCLUSIVE` even if it is
correct. One action type only. One property family in the shipped demo; other repositories must bring
their own registry. Local git objects only: no submodules, no LFS, no non-Python targets. Targets
cannot install dependencies at run time.

**Provider intelligence.** No measured provider quality: one provider, four live deliveries, two
sealed semantic samples (validation-6 and the qualifying run), both non-executable.
No multi-provider agreement — the HIGH tier wants two providers and the first run used
one; quorum/voting is explicitly not implemented. `signal_hash` is recorded but not recomputed from a
miner payload by Counterproof. Provider selection is deterministic, not adaptive.

**Process.** The event-window label comes from the **local clock** (cross-checked once against an HTTP
`Date` header); a wrong clock would mislabel a run and never *re*-label it. `LICENSE.PENDING` is
unresolved — no licence is granted. No external security audit has occurred. No production SLA, no
monitoring, no deployment.

**Evidence.** Content addressing proves internal consistency, not that execution happened. Hash
consistency is not authenticity.

```{=latex}
\newpage
```

## 26. Season II evidence — what is qualifying and what is not

**This section is the qualifying ledger.**

| | Status |
|---|---|
| **Qualifying purchase inside 2026-11-01…2026-12-01** | **EXECUTED AND SEALED** — `2026-11-01T00:07Z`, epoch `h2-qualifying-1`, exactly one purchase, settlement `CONFIRMED_UNDER_POLICY` |
| Qualifying evidence | `evidence/coordination/coord-cf847643ea71044b/` — 28 artifacts, `verify-job` exit 0 |
| Qualifying verdict | `INCONCLUSIVE` about the purchased intelligence; patch effect `NO_EFFECT` |
| Qualifying provenance warning | `TELEGRAPH_INTENT_METADATA_DIVERGENCE` — non-fatal; see `TELEGRAPH_PROVENANCE_NOTE.md` |
| Pre-event dry run bundle | `evidence/h2/20261031T130231Z-job-9e3df0319f89b75e` — `PRE_EVENT`, `DRY_RUN`, 17 artifacts, `verify-job` exit 0 |
| Pre-event live purchases (`VALIDATION` ×6) | 2026-10-31T16:54Z…17:12Z, all `PRE_EVENT`, deliberately run *before* the window to de-risk the qualifying run |
| Qualifying sentinel | **`PRESENT`** (`state/h2_coordination_complete.json`); additional purchases in the same epoch are `BLOCKED` |
| Scheduled run | `counterproof-h2-qualifying.timer`, `OnCalendar=*-*-* 00:07:00 UTC`, `Persistent=true`, retry `OnUnitInactiveSec=2h`; the smoke-test fire completed the slot |
| Spend actually released | 10 000 atomic (0.01 test USDC), one release; ceiling 0.10 USDC per epoch |
| Wallet at audit | `0xeA426bDBfA2f10f95E56199C0360eBF254285254`, 0 ETH; buyer never submits a transaction |

The six pre-event payments must **not** be counted as qualifying volume. The qualifying run used
slot id `slot-qualifying`, distinct from the dry run's `slot-dry_run`, and added one 10 000-atomic
reservation inside its own epoch — well under the 100 000 cap.

`H2_EVIDENCE_INDEX.md` holds the per-transaction appendix, split visually and unmistakably between
`PRE_EVENT VALIDATION` and `H2 QUALIFYING EVENT TRANSACTIONS`.

---

## 27. Reproducibility

The H2 epoch is consumed. **Every command below is read-only; none spends.** Full workflow in
`H2_EVIDENCE_INDEX.md` §5 and `LIVE_DEMO_CHECKLIST.md`.

```bash
# 0. prerequisites: python 3.12, uv, git; bubblewrap (docker optional but preferred)
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh          # one-time, needs network

# 1. deterministic local demo — NO network, NO key, NO money
./scripts/demo.sh
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*    # CONFIRMED recomputes
.venv/bin/counterproof verify-job evidence/demo/negative/*-job-*    # REJECTED recomputes

# 2. full deterministic evidence suite — 818 tests, no network, no money
.venv/bin/python -m pytest -ra
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy

# 3. verify the frozen H2 qualifying bundle — 28 artifacts, offline
.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b
# expected: findings: none, stored INCONCLUSIVE, recomputed INCONCLUSIVE, exit 0

# 4. read-only provenance inspection + sealed-drift check
.venv/bin/counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json \
  --check
# expected: five intent layers, two identifier namespaces,
#           TELEGRAPH_INTENT_METADATA_DIVERGENCE, sealed drift: none

# 5. provenance overlay integrity
cd evidence/coordination/coord-cf847643ea71044b-provenance && sha256sum -c hashes.sha256
```

**Same-epoch duplicate spend.** `counterproof.coordination.sentinel gate` returns exit `3` / `BLOCK`
for epoch `h2-qualifying-1` with “no signing, no spending”. A second qualifying purchase needs an
explicit new epoch. `./scripts/h2_autonomous_coordination.sh --status` prints
`qualifying slot: CONSUMED`.

**Plain `sha256sum -c` note.** The sealed `hashes.sha256` includes the manifest self-hash, which is
computed with its own field removed. `manifest.json` alone reports `FAILED`; all 28 artifact lines
verify. `verify-job` recomputes the self-hash correctly.

No secret is required for any command above. The live key configuration is documented in
`MANUAL_ACTION_REQUIRED.md`.

---

## 28. Novelty and competitive position

**Do not claim "first ever".** Season I's `ProofPact` already described "purchases independent
intelligence through Telegraph's ranked Miner network, and applies deterministic settlement policy"
`[Ref 7]`. Counterproof is a **distinctive combination**, not an unprecedented one:

* marketplace-sourced intelligence **plus**
* independent machine reproduction in a sandboxed differential **plus**
* settlement/observation/reconciliation as separately-audited artifacts **plus**
* an admissibility rule in which a purchased claim *cannot* decide anything on its own **plus**
* a provenance model that preserves Intent/identifier disagreements instead of normalising them.

The admissibility rule is the differentiating one. Most "verify the model" systems produce a second claim.
Counterproof produces a **third artifact: a reproduction**, and it is the only thing with authority.

---

## 29. Hackathon scorecard — conservative self-assessment

Two published formulations differ, so both are scored. The Rules page is authoritative: five
criteria, **minimum 24/35 technical plus a working Telegraph purchase**, 70/100 overall, novelty only
as a tie-breaker `[Ref 1]`. The task-brief formulation is harsher on volume.

### Formulation A — Official Rules (`/rules` §6, Apps & Agents)

| Criterion | Max | Est. | Gap |
|---|---|---|---|
| Technical quality and mainnet readiness | 35 | **28** | mainnet untouched; concurrency/escrow unproven; no audit |
| Commercial viability | 30 | **19** | no users, retention or pricing validation |
| Real independent adoption and retention | 15 | **5** | zero third-party use |
| Quality of Telegraph integration and use | 10 | **10** | one provider; `escrow` unused |
| Clear proof, demo, tutorial, repeatable results | 10 | **9** | no recorded video |

**≈ 71/100.** Clears 70 by one point and the 24/35 minimum by four. The H2 run retired the
“no qualifying purchase” gap; it created no users, provider diversity or audit.

### Formulation B — task-brief formulation

| Criterion | Max | Est. |
|---|---|---|
| Mainnet readiness | 35 | **26** |
| Commercial viability | 30 | **19** |
| Verifiable transaction volume | 20 | **12** |
| Network usage | 10 | **7** |
| Novelty | 5 | **4** |

**≈ 68/100** under the stricter reading — below the line. That spread is the honest disagreement
between the formulations, not a choice of the flattering one.

**Largest remaining weakness: independent adoption.** Zero external users is 5/15 and no amount of
mechanism argues it away. Second: one provider, two non-executable semantic samples.

---

## 30. Future work, prioritised

**Near term (days, before 2026-12-01)**
1. Add a **second provider** to the HIGH tier (the policy already requires `min_provider_diversity: 2`;
   the qualifying run used one). Two executable deliveries would make the semantic-gap finding
   evidential rather than anecdotal.
2. Record the 2–5 minute demo and publish it.
3. Land a provider-facing output contract: require a runnable block, and *rank* on it.
4. Get one outside repository through the gate once — the adoption score is the weakest dimension.

**Medium term**

5. A second action type beyond `RUN_PYTEST_FILE` (structured oracle, patch-in-place), the real answer
   to the semantic gap.
6. Multi-provider corroboration with *contradiction de-duplication* (the aggregation module exists and
   is unit-tested, with no live sample).
7. CI integration and a replayable evidence viewer.

**Longer term**

8. Restricted session keys / smart accounts (currently `DEFERRED`).
9. Gas sponsorship and the `escrow` rail — lower latency than facilitator round-trips and no
   per-request on-chain settlement `[Ref 6]`.
10. Agent↔agent agreement research toward NexEscrow-shaped settlement.

---

## 31. Conclusion — what this actually taught us

Not "Counterproof works". The deeper answers:

1. **Machines can autonomously discover, price, authorize and pay for external intelligence.** Seven
   times, unattended, with zero duplicates and a hard ceiling that was never raised by success. One
   of those times was inside the qualifying window.
2. **Economic settlement is separable from epistemic trust.** A payment cleared, and the answer was
   still unusable. Nothing in the settlement layer detected that.
3. **A successful payment does not establish a true answer.** This had to be enforced
   *architecturally* — by giving the provider's own `verdict` and `confidence` no vote.
4. **Independent verification is required and it must be local.** The only artifact with authority is
   a test that ran here, on both revisions, and disagreed with itself across them.
5. **Provenance must survive contact with production.** The qualifying call returned `FACT_CHECK` from
   routing and receipt metadata while executing `SECURITY_REVIEW`. A system that normalised the
   layers would have lost that. Counterproof preserved all five and emitted a non-fatal warning.
6. **Autonomous Web3 coordination depends on many non-contract layers.** Gas estimation to a code-less
   address, a finality tag 13 minutes behind inclusion, a receipt that disagreed with its own
   envelope, a captcha at onboarding, a lost HTTP read after an irreversible release. **Not one was a
   contract bug.**
6. **Evidence and reconciliation matter as much as execution.** The best moment in the whole
   experiment was a run that produced *no usable answer* and still produced a sealed, re-verifiable,
   honestly-labelled record proving the payment and the gap — and which never re-sent.

Tied back to Telegraph's goal of machine-purchased intelligence: the network successfully sold a
machine an answer the machine had good reason to distrust. **That is the market working.** The next
thing the market needs is not more confidence — it is a contracted shape in which a purchased answer
is *falsifiable by the buyer*, and a receipt that says which kind of answer was sold.

Counterproof's contribution is that the machine can now tell the difference, and can prove to a
stranger which one it got.

---

## Appendix A — H2 transactions

See `H2_EVIDENCE_INDEX.md`. Summary: **6 pre-event validation transactions** and **1 qualifying
event-window transaction** (`coord-cf847643ea71044b`, `2026-11-01T00:07Z`, settlement `CONFIRMED_UNDER_POLICY`,
verdict `INCONCLUSIVE`). Detailed record: `H2_QUALIFYING_RUN.md`.

## Appendix B — Reproduction

See §27 and `H2_EVIDENCE_INDEX.md` §5.

## Appendix C — Claim/evidence matrix

The full matrix is `CLAIM_EVIDENCE_MATRIX.md`. The strict judge-facing rows, including negatives:

| Claim | Status |
|---|---|
| Counterproof can discover Telegraph providers | **VERIFIED** |
| Counterproof can autonomously purchase Telegraph intelligence | **VERIFIED** |
| H2 purchase occurred inside the event window | **VERIFIED** |
| Payment settled | **VERIFIED** |
| Duplicate same-epoch qualifying purchase blocked | **VERIFIED** |
| Provider response delivered | **VERIFIED** |
| Evidence bundle integrity checks pass | **VERIFIED** |
| Verdict independently recomputes | **VERIFIED** |
| Provider security claim was proven | **NOT DEMONSTRATED** |
| Provider security claim was disproven | **NOT DEMONSTRATED** |
| Intent metadata is perfectly consistent across all Telegraph layers | **FALSE FOR OBSERVED RUN** |
| Counterproof is mainnet-production-ready | **NOT DEMONSTRATED** |
| Independent external adoption exists | **NOT YET DEMONSTRATED** |

Evidence for each row is the qualifying bundle and its verifier output; §2.9, §13 and §27 name the
exact paths and commands.

## Appendix D — Test summary

| Suite | Files | Tests | Result |
|---|---|---|---|
| `tests/unit` | 36 | 671 | pass |
| `tests/integration` | 9 | 78 | pass (7 bubblewrap-only skips) |
| `tests/adversarial` | 6 | 91 | pass (10 bubblewrap-only skips) |
| **total** | **51** | **840** | **840 passed / 0 failed / 0 skipped** (801 / 17 where `bwrap` is unusable) |

Static gates: `ruff check .` → clean; `ruff format --check .` → 181 files already formatted;
`mypy` (strict) → success, 115 source files. CI runs lint, format, typecheck, unit, integration,
adversarial, plus an end-to-end demo gate that must `REJECT`.

What the count means: 626 unit tests are fast, pure and mostly single-behaviour; 78 integration tests
cover the claims here (real git repos, real sandbox backends, real ledger, offline end-to-end); 61
adversarial tests are tamper, sandbox-isolation and malicious-miner cases. **The count is not
coverage.** There is no coverage gate, 100 % threshold, or mutation testing.

## Appendix E — Failure taxonomy

See §16 and `docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md` (18 classes, 13 intervention categories,
5 boundary kinds, 6 coordination results — all in `coordination/taxonomy.py`, classifier unit-tested).

```{=latex}
\needspace{7cm}
```

## Appendix F — Terminology

| Term | Meaning here |
|---|---|
| **admissible** | a purchased claim that reproduced locally and may affect a patch |
| **BLOCKING** | a registry property whose violation may reject a patch |
| **CONFIRMED_UNDER_POLICY** | settled under a named depth policy, never "irreversible" |
| **acquisition epoch** | the spend slot identity; part of the purchase hash |
| **provider diversity** | distinct provider *labels*. Never org/model/training/failure "independence" |
| **tamper-evident** | internal consistency provable; not tamper-proof |
| **CLAIM vs OBSERVATION** | what the protocol said vs what Counterproof independently checked |
| **AUTONOMY_BOUNDARY** | a recorded, legitimate human dependency — a result, not a bug |
| **routing id / registration id** | two identifier namespaces over one provider (`5530` / `4831`), not two providers |
| **provenance divergence** | a preserved disagreement between subsystem claims; non-fatal and auditable |

## Appendix G — References

**Internal** (cited as `[Repo: …]`, `[Evidence: …]`, `[Test: …]`) — paths are repository-relative at
the qualifying-bundle commit `a43f54b`, with provenance additions in the 2026-11-01 working tree.

**External**

1. Telegraph Hackathon Season II — *Official Competition Rules*.

   <https://hackathon.telegraphprotocol.com/rules> (fetched 2026-11-01).
2. Telegraph Hackathon Season II — *Why* and *Timeline*.

   <https://hackathon.telegraphprotocol.com/timeline> (fetched 2026-11-01).
3. Telegraph Hackathon Season II — *Overview*, live counters and "Jan 2027 Mainnet".

   <https://hackathon.telegraphprotocol.com/> (fetched 2026-11-01).
4. Telegraph Docs — *Pay per Request (x402)*.

   <https://docs.telegraphprotocol.com/docs/using/x402-inference> (updated 2026-10-30).
5. Telegraph Docs — *Intents*, quoted: "A shaped response is not, by itself, independent
   verification that a provider's claim is true."

   <https://docs.telegraphprotocol.com/docs/using/intents>
6. Telegraph Docs — *Pay from Escrow*, the alternative rail (EIP-191, `X-PAYMENT`).

   <https://docs.telegraphprotocol.com/docs/using/escrow-inference>
7. Telegraph Hackathon — *Season I winners*, `ProofPact` prior art.

   <https://hackathon.telegraphprotocol.com/winners>
8. Telegraph Hackathon — *Mission 10: Model Economy*, buyers and Intents including
   `SECURITY_REVIEW`.

   <https://hackathon.telegraphprotocol.com/missions/model-economy>
9. Live node, re-queried: `GET /engine/v1/intents` (75 475 bytes;
   `SECURITY_REVIEW_GENERAL` canonical, `miner_count: 21`).

   <https://devnode.telegraphprotocol.com/engine/v1/intents>
10. Live chain, re-queried: `eth_chainId`, `eth_blockNumber`, `eth_getTransactionReceipt`.
    <https://ethereum-sepolia-rpc.publicnode.com>
11. EIP-3009 — *Transfer With Authorization*.
    <https://eips.ethereum.org/EIPS/eip-3009>
12. EIP-712 — *Typed structured data hashing and signing*.
    <https://eips.ethereum.org/EIPS/eip-712>
