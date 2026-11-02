# COUNTERPROOF — Technical Dossier (Pre-Qualification)

### Autonomous intelligence procurement, independent verification, and tamper-evident evidence for machine-to-machine software assurance

**Telegraph Hackathon Season II — Track 03: Apps & Agents — Mission 10: Model Economy**

| | |
|---|---|
| **Document status** | **QUALIFYING RUN SEALED — source updated, PDF not yet regenerated.** The one qualifying event-window purchase has run and is frozen (`2026-11-01T00:07Z`, epoch `h2-qualifying-1`). All six earlier testnet payments remain labelled `PRE_EVENT`. |
| **Document date** | 2026-10-31, with a qualifying-run addendum on 2026-11-01 (machine clock, UTC) |
| **Repository** | `/home/parzival/counterproof` — branch `main`, **no git remote configured** |
| **Commit inspected** | `691c1da242e5801d8f6661826d98740d8bb8d33b` (pre-event audit) · qualifying bundle sealed at `a43f54bb57b426dfedb10cd781e45a4ee67edf88` |
| **Follow-up commits from this audit** | `e258a2b` (this dossier and its assets) · `ed5c3f3` (documentation corrections, `AUDIT_FINDINGS.md`) · qualifying-run documentation on 2026-11-01 |
| **Working tree at audit start** | clean (`git status --short` empty) |
| **Network** | Ethereum Sepolia (`eip155:11155111`), **testnet only** |
| **Asset** | test USDC `0xcc194e1a843B658526D0D5C431f670028582Ae17` (6 decimals) |
| **Product version** | `counterproof 0.2.0 (h2-2026; v1 spine phase 1)` |
| **Test baseline** | 751 passed / 0 failed / 0 skipped at the audit baseline; 840 collected, **840 passed / 0 skipped** after the provenance, reviewer, break-it and on-chain re-check tests (801 / 17 where `bwrap` is unusable) |
| **Evidence root** | `evidence/h2/`, `evidence/coordination/`, `evidence/demo/` |
| **Qualifying sentinel** | **`PRESENT`** — epoch `h2-qualifying-1`, settlement `CONFIRMED`, one purchase |

> **Read the labels.** `VERIFIED FACT` = re-checked in this audit against chain, code, or files.
> `REPOSITORY-DERIVED` = asserted by repository artifacts. `EXPERIMENTAL RESULT` = produced by a real run.
> `REASONABLE ENGINEERING INFERENCE` = argued, not measured. `PROPOSED FUTURE WORK`, `NOT YET DEMONSTRATED`.

---

## 1. Executive summary

A coding agent's own tests are written by the same process that wrote the patch, so they inherit
the patch's blind spots. Counterproof separates an **assertion** ("this change is unsafe") from
**reproduced evidence** (a test that passes on the base revision, fails on the head revision, three
times out of three, inside a sandbox, for a property *the repository itself declared*).

Counterproof buys the assertion from strangers on Telegraph at a market price, and then refuses to
believe it.

```
CLAIM  ──▶ NORMALISE ──▶ TELEGRAPH ──▶ provider 5530 ──▶ UNTRUSTED bytes
                              │                              │
                              │  HTTP 402, EIP-3009          │ bounded parse
                              │  ONE bounded payment         ▼
                              │                        SANDBOX  base×3 vs head×3
                              │                              │
                              └──▶ receipt + settlement ──▶ VERDICT  (about the intelligence)
                                       (observed separately)     │
                                                                 ▼
                                                    RECONCILE ──▶ SEALED EVIDENCE
```

**What is genuinely built.** A ~25.7 kLOC Python system (113 source modules, 50 test modules) with:
exact patch identity; a deterministic risk policy; a real Telegraph x402 `exact` client (discovery,
402 parsing, EIP-3009 signing, one-shot paid transport); a durable SQLite payment ledger with
at-most-once semantics and hash-linked events; a signed-and-recovered authorization validated against
a stored protocol pin; a read-only chain observer with an explicit finality policy and reorg
demotion; a bounded response→action extractor; a Docker/bubblewrap sandbox executor; a reconciler
that recomputes intent-vs-observation drift from files; and a write-once evidence sealer whose verdict
is **re-derived**, not trusted, by an offline verifier.

**What has actually run on chain.** Six real, bounded, one-shot testnet purchases across six
epochs — not dry runs, not fixtures. Total spend: **0.06 test USDC**. Zero duplicate payments.
Two of the six deliberately lost the HTTP response and were recovered **from chain state alone,
without re-sending**. All six settlement transactions were independently re-fetched from a
read-only Sepolia RPC during this audit: `status = 1`, correct token, exactly two logs
(`AuthorizationUsed` + `Transfer`), 10 000 base units to the pinned payee.

**What has since happened, inside the window.** One qualifying purchase ran at
`2026-11-01T00:07Z` under epoch `h2-qualifying-1` (`coord-cf847643ea71044b`). It was paid once,
settled under policy, and sealed; the sentinel now blocks a second purchase in the same epoch.
**The transaction succeeded; the semantic verification did not.** The provider returned the same
kind of non-executable static scan, so the independently computed verdict is `INCONCLUSIVE` and
the result is `PARTIAL_AUTONOMY`. Full record: `H2_QUALIFYING_RUN.md`.
**The qualifying evidence is now indexed; the PDF has not yet been regenerated.**

**The honest headline finding.** Paid intelligence arrived, settlement confirmed — and *the answer
was not executable*. The provider returned a static heuristic scan (`findings: []`,
`verdict: uncertain`) with no runnable test block, so Counterproof ran nothing locally and reported
`INCONCLUSIVE`, not "the patch is fine". The run scored `PARTIAL_AUTONOMY`. That is the single most
useful result in the repository: **transaction autonomy matured faster than semantic actionability.**

---

## 2. Problem definition

Modern software change review receives assertions from LLM coding agents, security scanners,
external auditors, bug reports, automated reviewers, CI systems and third-party intelligence
providers. The scarce resource is not claims. It is a *decision procedure that can tell a
reproducible claim from a confident one*.

Six concrete failure shapes, each of which Counterproof's architecture has a specific answer to:

| Failure shape | Why a naive "ask a model and trust it" fails |
|---|---|
| Hallucinated vulnerability | The claim is fluent, specific, and false. Confidence is uncorrelated with reproducibility. |
| False positive from a scanner | Real finding, wrong patch attribution: the defect exists on base too. |
| Incorrect patch | The proposed fix does not actually change behaviour. |
| Stale intelligence | The claim was true before the change and is now irrelevant. |
| Context mismatch | The provider never saw the repository; it saw a summarised diff. |
| Non-reproducible bug report | True on the author's machine, unobservable here. |

Counterproof's answer is not "a better model". It is an **admissibility rule**: nothing a provider
says can reject a patch. Only a locally reproduced contradiction, for a property the repository
itself registered as blocking, can. `[Repo: src/counterproof/procurement/telegraph/reproduce.py]`

---

## 3. The thesis

> **Purchased intelligence is not proof. It is an externally supplied hypothesis that must be
> independently reproduced before an autonomous system should treat it as trustworthy.**

Three consequences that shape every design decision in the repository:

1. **Acquisition ≠ truth establishment.** Buying is a *market* act: price, ranking, routing,
   receipt. Establishing truth is a *local* act: snapshot, execute, compare, classify. Counterproof
   keeps these in different modules with different trust classes, and the evidence bundle marks
   network artifacts `UNTRUSTED` even though they are hashed.
   `[Repo: src/counterproof/evidence/jobbundle.py]`

2. **The verifier owns the authority, not the provider.** Blocking status comes from the target
   repository's own `.counterproof/invariants.yaml`, read **at the BASE commit** — so a provider
   cannot mint a blocking invariant by naming one, and a forged downgrade of a registered property is
   detectable. `[Repo: src/counterproof/properties.py]`

3. **A payment does not establish an answer.** A receipt proves a transfer. It says nothing about the
   delivered bytes and nothing at all about their truth. The repository states this in its own
   evidence, in its own vocabulary, and refuses to simulate the stronger claim.
   `[Repo: docs/SECURITY_MODEL.md §7]`

**This is not an accusation against Telegraph.** It is architectural: *any* externally supplied
intelligence source should remain epistemically distinct from the verifier. Telegraph's own
documentation says the same thing in one sentence — "A shaped response is not, by itself, independent
verification that a provider's claim is true." `[Ref 5]`

---

## 4. Counterproof in one sentence

> **Counterproof is an autonomous verification agent that buys ranked software/security intelligence
> through Telegraph, independently reproduces the resulting claim in a local sandbox, and emits a
> tamper-evident record of what was purchased, what was tested, and what was actually proven.**

Everything in that sentence is implemented. Nothing in it is a roadmap item.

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

![Counterproof's position relative to the Telegraph market. The point is architectural: any external intelligence source stays epistemically distinct from the verifier. Source: `figures/fig01_position.mmd`.](figures/fig01_position.png)

`[Repo: docs/TELEGRAPH_INTEGRATION.md] [Evidence: evidence/h2/…/telegraph/selection.json]`

Telegraph owns, in this repository: intent discovery, provider selection and ranking metadata, the
402 quote, the EIP-3009 authorization, the single paid submission, receipt claims, settlement
reconciliation and the per-call cost record. The verification layer re-implements none of it.

**Where Telegraph is *not* load-bearing — stated plainly.** Counterproof's verdict machinery would
work identically against any provider that returned a fenced pytest. Telegraph is load-bearing for
*procurement*: price, ranking, selection, receipts, per-call accountability and a standard contract.
That is a real dependency; it is not a claim that truth comes from the network.

---

## 6. System architecture

![The implemented pipeline. Stage names match the real state machine and journal events. Source: `figures/fig02_pipeline.mmd`.](figures/fig02_pipeline.png)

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

**`SECURITY_REVIEW_GENERAL`** — a live, canonical intent, independently re-queried during this audit
from the public node:

```
GET https://devnode.telegraphprotocol.com/engine/v1/intents
  → "SECURITY_REVIEW_GENERAL", canonical: true, miner_count: 21
  → "Query supplies code, dependencies, endpoints or configuration and asks for security findings
     with severity: known CVEs in dependencies, leaked credentials, misconfiguration, injection…"
```

`miner_count` read 20 on 2026-10-31 when the repository froze its pin and 21 at re-audit: the
catalogue is live and moving, which is exactly why the repository stores the catalogue bytes and
their hash.

**Why this intent and not a narrower-looking one.** The repository recorded the alternatives and
their disqualifiers rather than picking for narrative convenience
`[Repo: docs/TELEGRAPH_H2_ALIGNMENT.md §3]`:

| Intent | Live providers | Why not the primary |
|---|---|---|
| `CODE_PATCH_VERIFY_GENERAL` | 16 | intake is GitHub/CI-shaped; the target repo is local |
| `REGRESSION_VERIFY_GENERAL` | 12 | same CI-shaped intake |
| `CODE_REVIEW_GENERAL` | 12 | accepts the artifact, but the demo regression is an authorization-guard removal |
| **`SECURITY_REVIEW_GENERAL`** | 20 → 21 | **selected**: accepts the exact local artifact; genuinely a security review |

The mission page independently lists `SECURITY_REVIEW` among the Intents Model Economy examples buy.
`[Ref 8]`

### 7.2 What actually crosses the wire

Only a bounded brief. **The repository is never uploaded.**
`[Evidence: evidence/h2/…/telegraph/brief.txt, 4 755 bytes]`

The brief contains: the exact `git diff` between BASE and HEAD, the registered blocking property's
description, an output contract ("return exactly ONE fenced python block containing exactly one
pytest function; must PASS on BASE and FAIL on HEAD"), and explicitly *not* the repository.

Request envelope, verbatim from the sealed live run:

```json
{"method":"POST","endpoint":"/v1/intent",
 "payload":{"intent":"SECURITY_REVIEW","input":{"code":"COUNTERPROOF SECURITY REVIEW REQUEST\n…"}}}
```
`[Evidence: evidence/coordination/coord-d373f8021b658583/provider_request.json]`

### 7.3 Selection is deterministic and reproducible

`selection.json` records every considered provider, its advertised price, whether it supported the
intent, and whether a native route mapper existed — then the chosen one, and why.

```
provider: 5530  "Telegraph Verity Intelligence"  slug telegraph-verity-intelligence
mapper  : verity_intent_v1  endpoint /v1/intent
rule    : profile priority, then advertised price, then provider id
note    : "Provider selection is an acquisition decision; it confers no truth value."
considered: 21 providers, all advertised_price_atomic 10000, mapped: 5530 only
```
`[Evidence: evidence/coordination/coord-d373f8021b658583/provider_selection.json]`

### 7.4 The purchased response — and why it mattered

Verbatim, from the sealed run:

```json
{"cost_usd":0.01,"duration_ms":332,"miner_id":"5530","miner_name":"Telegraph Verity Intelligence",
 "result":{"answer":{"dependency_scan_performed":false,"findings":[],"lines_reviewed":141,
   "scope":"static-security-heuristics"},"confidence":0.55,"evidence":[],
   "intent":"SECURITY_REVIEW","retrieved_at":"2026-10-31T17:11:54.187Z",
   "uncertainty":[{"code":"static_security_review_only","message":"…no findings do not prove the
     system is secure."}],"verdict":"uncertain"},"result_shape":"raw",
 "signal_hash":"0xab636911d3d358078936be155bbd842fb89c3cae31ddc864c82c4161079760d1"}
```
`[Evidence: evidence/coordination/coord-d373f8021b658583/provider_response.json]`

Confidence `0.55`, verdict `uncertain`, **zero fenced python blocks**. Counterproof therefore
executed nothing and set `verification/result.json` to `{"ran": false, "reason": "no executable
intelligence"}`. `[Evidence: …/provider_action.json, kind: "NO_TEST"]`

### 7.5 Receipt claims are recorded, never assumed

Two independent claim channels were decoded and preserved. They differ in two dimensions, and the
difference is now classified as **Intent/provenance metadata divergence** rather than a provider
identity conflict:

| Channel | Provider identifier | Intent |
|---|---|---|
| Response envelope | `miner_id: 5530` | `SECURITY_REVIEW` |
| Stored Telegraph signal (`result.routing`) | `subnet_id: 5530` | `FACT_CHECK` |
| `X-TELEGRAPH-RECEIPT` in the same response | `miner: 4831` | `FACT_CHECK` |

`5530` and `4831` are modelled as **two identifier namespaces over one provider** (API/YAML routing
id vs registration id), not as automatically conflicting values. Shared settlement bindings — same
`tx_hash`, payer, amount and Telegraph intent — are what connect them. The intents stay in separate
layers; `FACT_CHECK` is not normalised into `SECURITY_REVIEW`.

The provenance layer emits one non-fatal warning, `TELEGRAPH_INTENT_METADATA_DIVERGENCE`. It does
not touch settlement, the provider output, or the verdict. `[Evidence: …/reconciliation.json;
docs/hackathon/TELEGRAPH_PROVENANCE_NOTE.md]`

Telegraph's own docs explain why `tx_hash` alone is an unsafe reconciliation key — one facilitator
transaction can carry several calls, measured by the protocol at 40 payments sharing 25 transactions.
That is exactly why `receipt_hash` exists, and why Counterproof keys on intent, provider, amount and
`authorizationState` instead of a tx hash. `[Ref 4]`

---

## 8. Bounded payment and authorization

![The fail-closed guard chain. Every exit before the reserve/sign step costs nothing; the chain admits exactly one send. Source: `figures/fig08_guards.mmd`.](figures/fig08_guards.png)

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

![The seven-layer ladder. Grey = cheap; blue = observed but policy-scoped; green = the only layers allowed to change a decision. Source: `figures/fig03_layers.mmd`.](figures/fig03_layers.png)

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

![The sealed bundle. Actual pre-event H2 bundle: 17 artifacts. Source: `figures/fig05_evidence.mmd`.](figures/fig05_evidence.png)

### 13.1 Integrity properties actually implemented

* SHA-256 over exact bytes; `sha256:<64hex>` in JSON and `hashes.sha256` in coreutils format.
* `manifest.json` carries its own `manifest_sha256` computed **with that field removed**, so the
  manifest cannot be edited without detection.
* Every artifact is tagged `TRUSTED` / `UNTRUSTED`. **Network artifacts are `UNTRUSTED` even though
  hashed**: a hash proves the bytes were captured, not that they are true.
* Bundle writes are **write-once**: overwriting a path with different bytes raises.
* `verify-job` recomputes every artifact hash, the manifest self-hash, then **ignores the stored
  verdict and re-derives it** from `verification/result.json`. A verdict that disagrees with its own
  evidence is a *finding*.
* Re-verified during this audit: `17 artifacts checked · stored INCONCLUSIVE · recomputed
  INCONCLUSIVE · findings: none · exit 0`.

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

![The logical actors of the coordination experiment. They are roles, not processes. Source: `figures/fig06_actors.mmd`.](figures/fig06_actors.png)

### 14.1 What the actors actually are — no pretending

The journal writes five distinct `actor` labels: `ORCHESTRATOR`, `BUYER_AGENT`, `FUNDING_AGENT`,
`OBSERVER`, `RECONCILER`. **They are roles inside one Python process boundary**, not separate
services and not separate models. The only genuine process separation is that the observer uses a
different code path — and a read-only RPC surface — from the code that released the signature.

Claim boundary, stated as the repository states it: this is an agent-coordination experiment with one
process and several roles.

### 14.2 The sequence that actually executed

![Validation-6, 18 transitions, reconstructed from the sealed journal. Source: `figures/fig07_sequence.mmd`.](figures/fig07_sequence.png)

```
JOB_CREATED → RESOURCE_REQUIREMENTS_CALCULATED → WALLET_DISCOVERED → BALANCE_CHECKED
→ FUNDING_REQUIRED → FUNDING_ROUTE_DISCOVERED → FUNDING_REQUIRED(exec) → FUNDING_OBSERVED
→ FUNDING_CONFIRMED → PROVIDER_DISCOVERY → QUOTE_OBTAINED → AUTHORIZATION_CREATED
→ PAYMENT_SUBMITTED → PAYMENT_OBSERVED → SETTLEMENT_CONFIRMED → INTELLIGENCE_RECEIVED
→ RECONCILIATION → EVIDENCE_FINALIZED
```

**Counting note, so a judge reproduces the same number.** That is 17 state-machine moves. The
published `transitions: 18` additionally counts the journal's first event
(`COORDINATION_CREATED`, `null → JOB_CREATED`), because the metric's own definition is
*"autonomous_transitions / total_transitions over journaled state changes"*. Both readings are
correct; neither is inflated. 18 of 18 were autonomous, and the sealed journal's SHA-256-linked
event chain makes this countable by hand.
`[Evidence: evidence/coordination/coord-d373f8021b658583/coordination_trace.jsonl]`

### 14.3 Measured results

| Metric | Value | Provenance |
|---|---|---|
| real testnet payments | **6** | 6 payment txs, all re-fetched from RPC in this audit |
| duplicate payments | **0** | ledger `duplicate_payments = 0` in every metric file |
| total test-USDC spent | **0.06** (60 000 atomic) | sum of 6 × `amount_atomic = 10000` |
| funding mint transactions | **6** | sponsor `0x8fd37924…`, all `status = 1` |
| funding gas consumed | **254 052** gas / **8 468 400 wei** | recomputed from receipts during this audit |
| settlement gas (facilitator-paid) | 985 440 gas | the buyer holds **0 ETH** and never submits |
| buyer wallet end state | 0.002 test USDC, **0 ETH** | balance read on chain |
| sealed coordination bundles | **7** (5 distinct coordination ids) | `evidence/coordination/*/manifest.json` |
| transitions across all 7 bundles | **96** total / 95 autonomous / 1 human-required | `autonomy_metrics.json` |
| transitions in the 5 distinct sealed runs | **79 / 79 / 0** | the figure the run report publishes |
| best run (validation-6) | 18/18 autonomous, settlement confirmed **in-run** | `coord-d373f8021b658583` |

The metric's own definition is stored beside it, so it cannot be over-read:

> `ratio_definition`: "autonomous_transitions / total_transitions over journaled state changes; an
> experiment-specific engineering metric, not a measure of intelligence".

**`transition autonomy ratio = 1.0` is therefore a statement about labelled journal transitions in
this harness. It is not a universal measurement of AI autonomy.** The ratio only drops below 1.0 when
a run deliberately stops at a gate and records it.

![The coordination state machine, including the autonomy-boundary and recovery edges. Source: `figures/fig04_state_machine.mmd`.](figures/fig04_state_machine.png)

---

## 15. Funding as an autonomy problem

Six funding mints executed autonomously, from a *route ladder* that was evaluated and recorded before
acting. Route 0 was skipped because the balance genuinely was short. The chosen route rehearsed
`mint(address,uint256)` with `eth_call`, minted **exactly the calculated shortfall**, then observed
its own funding transaction and re-read the balance before declaring `FUNDING_CONFIRMED`.

```
route: SPONSOR_MINT   sponsor: 0x8fd379246834eac74B8419FfdA202CF8051F7A03
gap  : required 12000 atomic, have 2000, buyer gas required 0 wei
tx   : 0xf9a81325…  block 12035246  gasUsed 42342  status 1
after: buyer token 12000 (>= 12000)
```
`[Evidence: evidence/coordination/coord-d373f8021b658583/funding_*.json,
 wallet_state_before.json, wallet_state_after_funding.json]`

**Two boundary findings, both recorded rather than worked around:**

1. **The public faucet is a hard autonomy boundary.** Two legitimate no-login faucets were *probed,
   not assumed*: `sepolia-faucet.pk910.de` returned `INVALID_CAPTCHA` (a browser-fingerprint token
   is required), and QuickNode's API surface answered `403` while its own docs state bot requests are
   reCAPTCHA-blocked. Classification: `HUMAN_DEPENDENCY`, limitation kind `TECHNICAL`.
   `[Repo: MANUAL_ACTION_REQUIRED.md]`
2. **The buyer needs no gas at all.** Because x402 `exact` is facilitated, the buyer only signs. The
   route ladder records this explicitly as `GAS_SPONSORSHIP_EVALUATION … changes_boundary: false`.
   An agent that insists on funding gas for this rail wastes effort *and adds a boundary*.

**Where the boundary really is: onboarding and credentialing, not settlement.** A human created two
key files once. Everything after that — funding, discovery, authorization, submission, observation,
recovery, verification, reconciliation — ran without a human in the loop.

---

## 16. Failure taxonomy and results

The repository has a real taxonomy in code, not prose: 18 failure classes, 13 human-intervention
categories, 5 autonomy-boundary kinds, 6 coordination results, all in
`coordination/taxonomy.py` with the classifier unit-tested so an outcome cannot be hand-waved.
`[Repo: docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md]`

Two rules it enforces: *a technical failure is not an autonomy boundary* (a dead RPC is `NETWORK`;
a captcha is `HUMAN_DEPENDENCY`), and *a boundary is a result* — if an external system legitimately
needs a human, the experiment stops there and records it.

### 16.1 What the real runs actually broke (all fixed, all with tests)

| # | Failure | Detection | Response | Residual risk |
|---|---|---|---|---|
| F1 | A zero-balance, code-less recipient costs ~10× gas. `eth_estimateGas` returned **207 391** (21 000 to a funded account), on two independent RPCs, so a "sensible" 30 000 cap produced an **out-of-gas revert**, not an error message. | reverted funding tx | use estimate × multiplier, bound by *affordability*, never by clamping down | estimate-vs-actual drift on other chains; `RESOURCE`/`IMPLEMENTATION` |
| F2 | A lost HTTP response after release | 30 s read timeout | recover from chain state only, never re-send (**two independent signals**) | requires the token to expose `authorizationState`; bounded log scan is capped |
| F3 | Confirmation ≠ inclusion; Sepolia's `finalized` tag lagged the receipt by ~68 blocks (≈13.6 min) | sealed run could only say `PENDING` | name the policy (`DEPTH_2`) in the record; `--reobserve` produces a **late revision** | finality semantics are chain-specific |
| F4 | Receipt metadata disagreed with the response envelope (`miner 4831 / FACT_CHECK` vs `5530 / SECURITY_REVIEW`) | reconciliation + provenance layer | model two identifier namespaces, keep five intent layers separate, emit the non-fatal `TELEGRAPH_INTENT_METADATA_DIVERGENCE` warning, refuse to pick silently | a receipt is a claim, not an attestation |
| F5 | Paid intelligence was semantically unusable (static heuristic scan, no runnable block) | extractor returned `NO_TEST` | verdict `INCONCLUSIVE`, result `PARTIAL_AUTONOMY` | see §19 — this is the headline |
| F6 | Public faucet is captcha-gated | probe, twice | route around via a configured sponsor; keep the faucet boundary on the record | sponsor key must itself be funded once |

| Detection class | Count | Meaning |
|---|---|---|
| `FINALITY` | 3 sealed runs | settled on chain, but depth not yet provable inside the run |
| `SEMANTIC` | 1 run (F5) | delivered answer carried no executable artifact |
| `HUMAN_DEPENDENCY` | 1 run | deliberate gate-closed boundary run |

### 16.2 The pre-event sentinel bug — the best engineering story here

**What happened.** `state/h2_coordination_complete.json` was written by a *pytest* run. It held a
schema-v1 pre-event validation record whose `evidence_dir` pointed inside a pytest temporary tree.
The runner blocked on **any** file at the sentinel path.

**Why it was dangerous.** The armed one-shot systemd timer would have aborted **without spending and
without ever qualifying** — a silent, permanent failure of the single thing the whole H2 week depends
on. The evidence directory inside a `pytest-of-parzival` temp tree made it worse: the record looked
valid while pointing at a path that would not survive.

**How it was found.** By *testing the retry path* rather than the happy path. Two intermediate bugs
surfaced first, each from a real run: a live run accepted `--live` without checking the second opt-in
gate (`12ea104`), and a qualifying retry that found the slot already released would never write the
sentinel at all — so the timer would have retried forever (`6bd83c3`). Then: *does a validation run
consume the real slot?* (`e408a57`, `691c1da`).

**Why generic `FORCE` was rejected as the normal fix.** `COUNTERPROOF_FORCE_QUALIFYING=1` as the
default would have made the sentinel advisory and pushed the real decision into an operator's
memory. Force now unlocks **only a different, explicitly named epoch** and can *never* bypass a valid
sentinel for the same epoch. The systemd service sets **no** force flag.

**How validation was separated from qualifying.** Two concepts, one file each:

* `state/h2_coordination_complete.json` — **reserved for a QUALIFYING completion only**;
* `state/history/*.json` — preserved non-qualifying records (moved, never deleted).

A record counts as qualifying only if **all** hold: schema is v2 · `run_class == "QUALIFYING"` ·
`acquisition_epoch == h2-qualifying-1` · `completed_at >= 2026-11-01T00:00:00Z` ·
`event_window_validated == true` · `settlement == "CONFIRMED"` · coordination and purchase ids exist ·
`purchase_count == 1` · a persistent evidence dir exists and contains a sealed manifest whose recorded
digest agrees. `AUTONOMOUS_SUCCESS` alone is **not** qualification.

The accidental record was preserved at `state/history/pre_event_validation-20261031T172356Z.json`.
`[Repo: state/README.md] [Test: tests/unit/test_h2_sentinel.py — 19 tests (A–G), [Test:
tests/integration/test_h2_sentinel_script.py]]`

**How acquisition epochs prevent duplicate qualifying purchases.** The epoch is part of the purchase
identity *and* part of the sentinel predicate. A same-epoch retry spends zero; a different epoch is
explicitly a new slot. Gate ordering is deliberate: **window first**, then sentinel — so a pre-event
run is blocked by the *window*, never mislabelled by the sentinel.

**The lesson, stated as the repository states it.** Autonomous coordination requires **semantic state
correctness**, not merely successful RPC calls. Every bug in this sequence would have passed a
"did the transaction work?" test.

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

---

## 19. Provider intelligence vs executability — the headline finding

This is the most interesting thing the live runs produced, and it is stated here only because the
evidence supports it.

Across the sealed live deliveries, the selected provider returned a **static heuristic classification**
— `scope: static-security-heuristics`, `findings: []`, `verdict: uncertain`, `confidence: 0.55`,
`lines_reviewed: 141` — with **no executable block**. It is semantically useful (it names the scope and
its own limits, and even warns "no findings do not prove the system is secure") and it is *not*
machine-actionable: nothing can be executed against BASE and HEAD.

The offline demo fixtures, by contrast, *do* carry a fenced pytest, and there the mechanism completes
end to end (`CONFIRMED → REJECT`).

So the gap is real and it is **at the semantic layer, not the transaction layer**:

```
semantic intelligence           machine-actionable verification artifact
"here is my assessment"         "here is a test you can run that falsifies me"
    ▲                                        ▲
    │ delivered, paid for, settled            │ delivered only in the fixtures
    └──────────── the observed gap ──────────┘
```

> **Transaction autonomy may mature faster than semantic actionability.**

Claim boundary, stated: this rests on **one provider and a small number of deliveries**. It is an
observed gap, not a measured provider-quality statistic. The repository reports provider quality as
`null`/unmeasured until a real sample exists, and it says so in its own documents.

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

```
                    ┌── without purchased intelligence ──▶ local suite passes 4/4 on BOTH sides ──▶ no signal
the same patch  ────┤
                    └── with purchased intelligence ────▶ a specific test ──▶ BASE pass / HEAD fail
                                                                             ──▶ REJECT
```

The demo's `authz_demo` fixture is a real git repository with a planted authorization regression; the
repository's own suite passes 4/4 on base *and* head, so a local-only gate sees nothing. The
counterexample — which only exists because it was purchased — is what produces `REJECT`.

And the causality cuts both ways: the `negative` case shows a purchase that produced **no** change
(`REJECTED`, `NO_EFFECT`), because the purchased test did not differentiate the sides. Under a payment
demo, both runs would have looked successful.

---

## 22. Commercial case

**The narrow beachhead is not "security teams". It is the merge queue of teams that deploy LLM-written
patches.**

| | |
|---|---|
| **Who buys it first** | A platform/product team of ~20–200 engineers whose coding agents open more PRs per day than a human reviewer can meaningfully read. Continuous integration, not a quarterly audit. |
| **What exact problem** | The PR already passed CI. The reviewer's real question is *"is there a failure mode the author's own tests cannot see?"* Today that question is answered by a human skimming a diff, or by a scanner that reports into a queue nobody drains. |
| **What they use instead** | (a) the author's suite, (b) one LLM review comment stream, (c) a SAST/SCA product, (d) a senior engineer's attention. All three of (a)–(c) produce *claims*; only (d) produces a decision — slowly. |
| **What Counterproof automates** | Turning a purchased claim into a *reproduced, attributable, sealed* fact, with a deterministic verdict that cannot be moved by prose. It replaces the "is this finding real?" triage loop, not the code review itself. |
| **Why adoption is plausible** | It returns a decision an existing CI pipeline already understands (`MERGE` / `HOLD` / `REJECT`, exit codes 0/10/20) and it fails closed: an unusable purchase degrades to `HOLD`, never to a false `REJECT`. |

**Not forced for narrative convenience.** The Model Economy mission literally names "a coding agent
that buys the answer instead of hallucinating it" `[Ref 8]`, and the mission's Intents include
`SECURITY_REVIEW`. The mapping is the mission's own words.

**Honest commercial status:** zero external users, zero customers, zero revenue. Every claim below is
`REPOSITORY-DERIVED` or `PROPOSED`, never "adopted". See `COMMERCIAL_SUMMARY.md`.

### 22.1 Unit-economics framework (a framework, not invented numbers)

```
cost(one verification) = Telegraph intelligence purchase      [MEASURED on testnet: 0.01 test USDC / call]
                       + blockchain gas                      [MEASURED: buyer 0 on `exact`; sponsor 42 342 gas/mint]
                       + local compute                       [sandbox: ≤60 s wall, 1 CPU, 256 MiB, ×6 runs]
                       + optional external tool cost         [NOT IMPLEMENTED]
                       + evidence storage                    [MEASURED: ~128 KiB per sealed bundle]

manual cost(one decision) = engineer investigation time
                          + external security tooling
                          + repeated model/API calls
                          + false-positive triage
```

**Do not extrapolate test USDC to production economics.** On testnet the token is free to mint, so
`0.01` is a *network number*, not a price point. The structural comparison that survives is:
Counterproof converts a **per-claim** cost into a **per-decision** cost, and only pays for claims it
actually executes.

### 22.2 Business-model options (all `PROPOSED FUTURE WORK`)

| Structure | Shape | Readiness |
|---|---|---|
| Per verification | price per reproduced decision, Telegraph cost passed through at cost | closest to what exists |
| CI integration | a job in the merge queue, caps in the repo config | requires packaging, not new science |
| Team subscription + Telegraph pass-through | flat seat fee; the variable intelligence cost is visible as a line item | requires a licence decision (currently `LICENSE.PENDING`) |
| Enterprise verification gateway | own sandbox, own pins, own evidence store, provider allow-list | requires the audit that has not happened |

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

**Counterproof is not NexEscrow, and the two are not integrated.** One is a harness; the other is a
future settlement primitive. `[Repo: docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md]`

| Counterproof artefact (real) | Future settlement analogue | What transfers |
|---|---|---|
| `CoordinationIntent` — hashed, immutable bindings | machine-readable agreement | terms must be a *hash*, and every later step bound to it |
| `Bindings.require(...)` before signing | pre-execution agreement checks | refuse on drift; never silently adopt a new counterparty |
| recipient/provider pinned before payment | counterparty identity binding | identity is *bound*, not inferred at execution time |
| `maximum_payment` + epoch cap + ledger reservation | bounded escrow authority | a mandate, enforced before a signature exists |
| `UNIQUE(chain,token,authorizer,nonce)` + attempt marker before send | replay protection | idempotency belongs in durable state **before** the irreversible act |
| observer in a different code path from the submitter | settlement observation | the payer is not the witness |
| `CONFIRMED_UNDER_POLICY`, never "irreversible" | indexer/finality policy | name the policy; don't claim finality the chain cannot give |
| `reconcile_directory()` recomputed from files | escrow state reconciliation | reconcile from evidence, not from memory |
| reorg fixtures + demotion rules | production indexer recovery | a reorg must *demote*, never silently rewrite |
| `autonomy_boundary.json` + intervention categories | agent onboarding limits | record the human step; don't hide it |

### The principle this experiment exists to expose

> **Deterministic settlement correctness does not imply complete autonomous coordination.**

A contract can be perfect while the agents around it fail at obtaining gas, establishing identity,
authorizing, agreeing semantically, observing finality, surviving RPC flakiness, reconciling, or
recovering. **Neither observed failure class was a contract bug.** Both were in the layers around it:
an included-but-shallow transaction treated as done, and a block hash that changed under a reader. The
one thing that scaled gracefully under failure was a rule with no contract at all —
**reconcile, then never re-pay.**

**Explicitly deferred:** session keys / smart accounts / EIP-7702 were left at
`SESSION_KEY_EXPERIMENT = DEFERRED`. The buyer uses a plain key file, so "restricted session authority
vs full wallet key" remains an **untested design hypothesis here**.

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

**Provider intelligence.** No measured provider quality: one provider, three deliveries, one sample in
the sealed run. No multi-provider agreement — the HIGH tier wants two providers and the first run used
one; quorum/voting is explicitly not implemented. `signal_hash` is recorded but not recomputed from a
miner payload by Counterproof. Provider selection is deterministic, not adaptive.

**Process.** The event-window label comes from the **local clock** (cross-checked once against an HTTP
`Date` header); a wrong clock would mislabel a run and never *re*-label it. `LICENSE.PENDING` is
unresolved — no licence is granted. No external security audit has occurred. No production SLA, no
monitoring, no deployment.

**Evidence.** Content addressing proves internal consistency, not that execution happened. Hash
consistency is not authenticity.

---

## 26. Season II evidence — what is qualifying and what is not

**This section is the qualifying ledger.**

| | Status |
|---|---|
| **Qualifying purchase inside 2026-11-01…2026-12-01** | **EXECUTED AND SEALED** — `2026-11-01T00:07Z`, epoch `h2-qualifying-1`, exactly one purchase, settlement `CONFIRMED` |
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

Full detail in `H2_EVIDENCE_INDEX.md` §5 and `LIVE_DEMO_CHECKLIST.md`. The short version:

```bash
# 0. prerequisites: python 3.12, uv, git; bubblewrap (docker optional but preferred)
uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh          # one-time, needs network

# 1. deterministic offline demo — NO network, NO key, NO money
./scripts/demo.sh                         # CONFIRMED/REJECT + REJECTED/NO_EFFECT
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*    # exit 0 = intact
.venv/bin/counterproof verify-job evidence/demo/negative/*-job-*    # verdict REJECTED recomputes

# 2. prove the committing baseline
.venv/bin/python -m pytest -ra            # 751 passed, 0 failed

# 3. re-verify a real sealed testnet bundle offline
.venv/bin/counterproof verify-job evidence/h2/20261031T130231Z-job-9e3df0319f89b75e

# 4. optional: unpaid dry run against the LIVE node (real 402, real signature, no money)
./scripts/h2_run.sh

# 5. optional: ONE live testnet purchase (needs a funded key, ~0.01 test USDC)
COUNTERPROOF_ENABLE_REAL_PURCHASE=true ./scripts/h2_run.sh --live
```

No secret is required for step 1. The live configuration is separate and documented in
`MANUAL_ACTION_REQUIRED.md`.

---

## 28. Novelty and competitive position

**Do not claim "first ever".** Season I's `ProofPact` already described "purchases independent
intelligence through Telegraph's ranked Miner network, and applies deterministic settlement policy"
`[Ref 7]`. Counterproof is a **distinctive combination**, not an unprecedented one:

* marketplace-sourced intelligence **plus**
* independent machine reproduction in a sandboxed differential **plus**
* settlement/observation/reconciliation as separately-audited artifacts **plus**
* an admissibility rule in which a purchased claim *cannot* decide anything on its own.

The last bullet is the differentiating one. Most "verify the model" systems produce a second claim.
Counterproof produces a **third artifact: a reproduction**, and it is the only thing with authority.

---

## 29. Hackathon scorecard — conservative self-assessment

Both currently published formulations are addressed. The Rules page's apparatus is the authoritative
one (slider + "Minimum: 24/35 … plus a working Telegraph purchase"), with novelty as a **tie-breaker**
rather than a scored category `[Ref 1]`. The secondary formulation from the task brief is scored
separately in `CLAIM_EVIDENCE_MATRIX.md` §6.

### Formulation A — Official Rules (`/rules` §6, Apps & Agents)

| Criterion | Max | Est. | Evidence (real) | Gap | Highest-value fix |
|---|---|---|---|---|---|
| Technical quality and mainnet readiness | 35 | **26** | 751 tests, strict mypy, adversarial tamper/isolation tests, real ledger, observer, reconciler; mainnet gap table written honestly | qualifying purchase **done 2026-11-01T00:07:54Z**; concurrency and escrow unproven; no audit | run the qualifying purchase, then one *second* provider |
| Commercial viability | 30 | **19** | buyer named, problem sharp, workflow returned as CI exit codes, cost line observed | no users, no retention, no pricing validation | one real third-party trial of `verify-job` on an outside repo |
| Real independent adoption and retention | 15 | **5** | all evidence is first-party; **zero** third-party use | nothing external yet | get one outside repository gated once |
| Quality of Telegraph integration and use | 10 | **9** | live discovery, live 402, signed EIP-3009, one paid submission, receipt claims, settlement observation, real provider, real intent, spend ceilings | one provider; `escrow` unused; `signal_hash` not re-derived | add a second provider to the HIGH tier |
| Clear proof, demo, tutorial, repeatable results | 10 | **8** | offline demo reproducible now, evidence re-verified offline, 60 s and 3 min scripts, checklist, spend panel spec | no recorded video yet; live demo needs funded key | record the 2–5 min demo and publish it |

**Estimate: ≈ 67/100.** Clears the 70 threshold only marginally — hence "conservative". The single
structural fix is the qualifying run; the single highest-quality fix after that is a second provider.

### Formulation B — the secondary formulation from the task brief

| Criterion | Max | Est. | Note |
|---|---|---|---|
| Mainnet readiness | 35 | **25** | configuration-only money path; operational envelope incomplete; escrow unproven |
| Commercial viability | 30 | **19** | same as above; a framework, not numbers |
| Verifiable transaction volume | 20 | **9** | six real testnet payments, zero duplicates, all independently re-verified; but small and pre-event |
| Network usage | 10 | **6** | one intent, one provider, one chain; discovery used properly; no multi-intent fan-out |
| Novelty | 5 | **4** | distinctive combination; not first-ever |

**Estimate: ≈ 63/100** under the stricter volume/usage reading.

**Verdict, stated plainly: Counterproof is currently below the comfortable competitive threshold, and
the reason is volume and external adoption — not mechanism.** The mechanism is finished. The missing
thing is one event-window run plus a second provider plus one outside user.

---

## 30. Future work, prioritised

**Near term (days, before 2026-12-01)**
1. Execute the scheduled qualifying purchase; seal and publish it.
2. Add a **second provider** to the HIGH tier (the policy already requires `min_provider_diversity: 2`;
   the first run used one). Two independent deliveries make the semantic-gap finding evidential
   rather than anecdotal.
3. Record the 2–5 minute demo and publish it.
4. Land a provider-facing output contract: require a runnable block, and *rank* on it.

**Medium term**

5. A second action type beyond `RUN_PYTEST_FILE` (structured oracle, patch-in-place), which is the real
   answer to the semantic gap.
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

1. **Machines can autonomously discover, price, authorize and pay for external intelligence.** Six
   times, unattended, with zero duplicates and a hard ceiling that was never raised by success.
2. **Economic settlement is separable from epistemic trust.** A payment cleared, and the answer was
   still unusable. Nothing in the settlement layer detected that.
3. **A successful payment does not establish a true answer.** This had to be enforced
   *architecturally* — by giving the provider's own `verdict` and `confidence` no vote.
4. **Independent verification is required and it must be local.** The only artifact with authority is
   a test that ran here, on both revisions, and disagreed with itself across them.
5. **Autonomous Web3 coordination depends on many non-contract layers.** Gas estimation to a code-less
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
event-window transaction** (`coord-cf847643ea71044b`, `2026-11-01T00:07Z`, settlement `CONFIRMED`,
verdict `INCONCLUSIVE`). Detailed record: `H2_QUALIFYING_RUN.md`.

## Appendix B — Reproduction

See §27 and `H2_EVIDENCE_INDEX.md` §5.

## Appendix C — Claim/evidence matrix

See `CLAIM_EVIDENCE_MATRIX.md` (every row: verdict, location, reproducible?, confidence; unsupported
claims marked `NOT YET DEMONSTRATED`).

## Appendix D — Test summary

| Suite | Files | Tests | Result |
|---|---|---|---|
| `tests/unit` | 34 | 612 | pass |
| `tests/integration` | 9 | 78 | pass |
| `tests/adversarial` | 3 | 61 | pass |
| **total** | **47** | **751** | **751 passed / 0 failed / 0 skipped in 249.25 s** (247.64 s on a re-run at `c5bab5e`) |

Static gates: `ruff check .` → clean; `ruff format --check .` → 169 files already formatted;
`mypy` (strict) → success, 113 source files. CI runs lint, format, typecheck, unit, integration,
adversarial, plus an end-to-end demo gate that must `REJECT`.

What the count means: 612 unit tests are fast, pure, and mostly single-behaviour; 78 integration tests
are the ones that matter for the claims here (real git repos, real sandbox backends, real ledger,
offline end-to-end); 79 adversarial tests are tamper, sandbox-isolation and malicious-miner cases.
**The count is not coverage.** There is no coverage gate, `shannon/`-style 100 % thresholds, or
mutation testing. `doctor` additionally asserts live-telegraph reachability, but is not in the suite.

## Appendix E — Failure taxonomy

See §16 and `docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md` (18 classes, 13 intervention categories,
5 boundary kinds, 6 coordination results — all in `coordination/taxonomy.py`, classifier unit-tested).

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

## Appendix G — References

**Internal** (cited as `[Repo: …]`, `[Evidence: …]`, `[Test: …]`) — paths are repository-relative at
commit `691c1da`.

**External**

1. Telegraph Hackathon Season II — *Official Competition Rules*, `https://hackathon.telegraphprotocol.com/rules` (fetched 2026-10-31).
2. Telegraph Hackathon Season II — *Why* (`/why`) and *Timeline* (`/timeline`), same host (fetched 2026-10-31).
3. Telegraph Hackathon Season II — *Overview* (`/`), including the live-network counters and "Jan 2027 Mainnet" (fetched 2026-10-31).
4. Telegraph Docs — *Pay per Request (x402)*, `https://docs.telegraphprotocol.com/docs/using/x402-inference` (updated 2026-10-30).
5. Telegraph Docs — *Intents*, `/docs/using/intents` (quoted: "A shaped response is not, by itself, independent verification that a provider's claim is true.").
6. Telegraph Docs — *Pay from Escrow*, `/docs/using/escrow-inference` (the alternative rail; EIP-191, `X-PAYMENT`).
7. Telegraph Hackathon — *Season I winners*, `https://hackathon.telegraphprotocol.com/winners` (`ProofPact` prior art).
8. Telegraph Hackathon — *Mission 10: Model Economy*, `/missions/model-economy` (buyers, example builds, Intents including `SECURITY_REVIEW`).
9. Live node, re-queried in this audit: `GET https://devnode.telegraphprotocol.com/engine/v1/intents` (75 475 bytes; `SECURITY_REVIEW_GENERAL` canonical, `miner_count: 21`).
10. Live chain, re-queried in this audit: `eth_chainId`, `eth_blockNumber`, `eth_getTransactionReceipt` against `https://ethereum-sepolia-rpc.publicnode.com`.
11. EIP-3009 — *Transfer With Authorization*, Ethereum EIPs.
12. EIP-712 — *Typed structured data hashing and signing*, Ethereum EIPs.
