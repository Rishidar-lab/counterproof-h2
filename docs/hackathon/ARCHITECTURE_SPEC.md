# Counterproof — frozen Season II technical contract

Contract: `cp-season2-v1`. Date: 2026-10-26 UTC. Inspected implementation:
`a96eff5a56d7641c00237fb8a9bd387ee523f14e`, initially clean worktree.
This document specifies downstream work; it does not claim that work exists.
Implementation evidence and gaps are in [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).
Competition obligations are in [TELEGRAPH_REQUIREMENTS.md](TELEGRAPH_REQUIREMENTS.md).
For downstream implementation this contract supersedes conflicting phase-era
design prose. Existing v1 behavior and evidence retain their historical meaning;
public readiness claims still require the new acceptance evidence.

**Intelligence is purchased. Truth is reproduced.** Counterproof purchases
adversarial hypotheses through Telegraph and independently tests them on exact
BASE and HEAD states. Its useful output is a reproducible regression witness,
bounded verification result, and attributable acquisition cost. It is not a
Telegraph-powered opinion poll or a proof of general software safety.

## 1. Boundary and minimum deployable shape

Keep the Python CLI, existing sandbox/reproduction machinery, pure verdict
function, and offline bundle verifier. Add narrowly scoped contracts and wiring;
do not replace them with a new agent framework, backend service, or frontend app.
One local coordinator, one durable SQLite payment ledger, one dedicated wallet
per network, bounded sandbox workers, and a generated static HTML spend report
are sufficient. SQLite is the authority for payments; exported JSON is evidence,
not a mutable second authority. Only one ledger/writer deployment may control a
wallet. Multiple machines sharing a wallet are out of scope.

Inputs: a local Git repository already supplied by the coding-agent workflow,
full BASE/HEAD commits, an operator-selected policy/profile, approved public
source context, and a pre-authorized spend budget. Outputs: `MERGE`, `HOLD`, or
`REJECT`, a sealed evidence bundle/DAG, transaction records, and judge-readable
history. A verdict never performs a Git merge, deployment, or remote write.

V1 supports public Python projects runnable with the provisioned offline sandbox
dependencies. Unsupported languages, missing dependencies, missing mandatory
property checks, and sandbox failure produce explicit HOLD/unsupported results.
No runtime package installation or automatic acquisition of credentials.

There are three distinct outputs: patch verdict, purchase status, and evidence
verification status. A valid regression can justify REJECT even if payment is
unknown; it cannot justify claiming a settled purchase. A successful purchase
cannot justify MERGE. Unknown required work prevents MERGE.

## 2. Components and ownership

Paths below are relative to `src/counterproof/`; `(new)` means proposed.

| Component | Implementation boundary | Sole responsibility |
|---|---|---|
| Run coordinator | `pipeline.py`, `cli.py` | Freeze run inputs, invoke stages, persist completion/abort records |
| Need decision | `risk/engine.py`, `verification/voi.py` | Explain local need and bounded purchase plan; no model scoring |
| Protocol profile | `procurement/telegraph/config.py` (new) | Validate explicit network, token, domain, origin, recipient and budget configuration |
| Discovery/selection | `discovery.py`, `routing.py`, `mapping.py` under `procurement/telegraph/` | Capture catalogue/schema, select compatible intent/provider, build immutable request |
| Transport/challenge | `procurement/telegraph/http.py`, `challenge.py`, `spend_policy.py` | Bounded HTTPS, strict x402 validation and immutable approved quote |
| Payment coordinator | `procurement/telegraph/payment_machine.py`, `ledger.py` (new) | Durable transitions, unique purchase/nonce, atomic budget reservations |
| Signer | `procurement/telegraph/payer/eip3009.py`, `payer/exact_evm.py` | Sign exactly the approved authorization; no networking |
| Paid transport/reconciliation | `procurement/telegraph/adapter.py`, `settlement.py` (new) | Single payment-bearing submission; read-only chain reconciliation |
| Candidate normalization | `procurement/telegraph/mapping.py`, `candidates/model.py`, `validate.py` | Untrusted delivery to bounded candidate records; no verdict fields |
| Property authority | `properties.py`, `verification/oracles.py` (new) | Resolve an operator-approved, pinned executable property and input schema |
| Reproducer | `reproduction/engine.py`, `verification/differential.py`, `sandbox/*` | Clean BASE/HEAD executions, complete raw artifacts, strict differential |
| Reduction/expansion | `verification/minimize.py`, `expand.py` | Bounded locally replayed reductions and input mutations |
| Evidence/verdict | `evidence/*`, `policy/verdict.py`, `verify/*` | Hash, account for all work, recompute classification and verdict |
| Spend/history view | `verification/dashboard.py`, `verification/report.py` (new) | Escaped static HTML/JSON over verified artifacts; no wallet or model execution |

No module except the payment coordinator may authorize a payment-bearing send.
No module except the local verdict function may produce the patch decision.

## 3. Flow and trust boundaries

```text
untrusted patch -> frozen BASE/HEAD + trusted policy/environment
  -> sandbox local checks -> deterministic verification-need decision
  -> Telegraph discovery -> intent/provider selection -> immutable request
  -> unsigned request -> 402 -> strict challenge validation + budget reservation
  -> EIP-3009 authorization -> durable attempt marker -> one paid HTTP request
      |-> untrusted receipt -> read-only chain validation -> settlement record
      |-> untrusted response -> candidate extraction -> trusted property binding
  -> three fresh BASE + three fresh HEAD executions per admissible candidate
  -> bounded minimization -> bounded deterministic adversarial expansion/replay
  -> evidence DAG + completeness checks -> pure verdict -> sealed bundle/report
```

Stages append evidence as they occur, including failed and interrupted stages.
Receipt reconciliation can continue after response capture. An unresolved payment
does not authorize a second purchase. Completed run artifacts are never edited;
later reconciliation produces a new evidence revision referencing the previous
root and ledger event sequence.

Trust zones:

* Trusted control: installed verifier version, operator policy/profile, durable
  ledger, host OS, approved BASE property oracles, sandbox implementation.
* Untrusted data: repository/patch, catalogue, endpoint descriptions, provider
  identity claims, rankings, 402 fields, response text, HTTP receipt fields,
  candidate code, and sandbox stdout/stderr/JUnit. A local capture establishes
  what was observed, not that its contents are true.
* Signing boundary: the signer receives only a frozen validated purchase, never
  provider text, arbitrary typed-data requests, or target-repository configuration.
* Execution boundary: repo/candidate code has no network, signer environment,
  payment ledger, host socket, host home mount, or evidence-store write access.
* Chain boundary: allowlisted RPCs provide chain observations. V1 verifies
  receipts/events and finalized-block ancestry through a configured trusted RPC;
  it is not a light client or consensus proof. Record this dependency explicitly.
* Display boundary: escape all external text; never execute provider HTML/JS,
  use its URLs as explorer links, or interpret its status labels as verdicts.

A compromised host, fabricated source evidence resealed by that host, or a
compromised trusted oracle is outside the guarantee. Hash consistency alone
cannot prove that execution occurred. Independent rerun against pinned inputs
and an independently retained evidence root provide stronger verification.

## 4. Frozen inter-component records

All new artifacts use strict versioned JSON schemas, reject duplicate keys and
unexpected authority-bearing fields, and are validated on write and read.
`sha256:<64 lowercase hex>` identifies exact artifact bytes. Structured evidence
uses RFC 8785 canonical JSON. Addresses are validated as 20 bytes and compared by
bytes, with checksummed rendering. Token values and uint256 fields are decimal
strings in artifacts and integers internally; no float currency arithmetic.
Times are UTC RFC 3339; EIP-3009 times are integer Unix seconds. Optional unknown
protocol metadata is preserved as raw untrusted bytes, not promoted into fields.

| Record/interface | Required contents | Producer -> consumer |
|---|---|---|
| `RunContext` | schema, run ID, repo ID, BASE/HEAD commits and tree IDs, raw patch hash, policy/profile/verifier hashes, BASE registry/oracle hashes, environment digest, start time | coordinator -> all local components |
| `NeedDecision` | input hashes, tier, gate-modified flag, every score factor/weight, threshold, policy-required attempts/diversity, effective decision and reason, bounded purchase slots | risk/VoI -> selector |
| `Selection` | catalogue bytes hash/time, API schema hash, intent ID/version if advertised, route mode, selected provider ID or null, endpoint/mapping version, rejection reasons/tie-break | discovery -> request builder |
| `RequestEnvelope` | method, exact HTTPS URL, allowed non-secret headers, exact body bytes reference/hash, context hash, selection hash, logical purchase key | request builder -> challenge and transport |
| `ValidatedChallenge` | raw 402 hash/time, exact selected accept/index/hash, profile and request hashes, canonical network/token/payee, amount, domain fields, validity deadline, budget reservation ID | validator -> signer/ledger |
| `AuthorizationRecord` | purchase ID, signer, chain/token/payee/value, raw 32-byte authorization nonce, validAfter/validBefore, EIP-712 digest, safe-artifact SHA-256, challenge/request hashes | signer -> ledger/transport; signature stays in memory |
| `PaymentEvent` | ledger sequence, purchase ID, previous/next state, event time, reason code, referenced artifact hashes, previous event hash | ledger -> bundle/report |
| `DeliveryRecord` | purchase ID, HTTP status, complete safe response header/body refs and hashes, completeness flag, receipt claims, mapping version, capture time | transport -> extractor |
| `SettlementRecord` | chain ID, tx hash, block number/hash/time, receipt status, matching token logs/log indexes, authorizer/nonce/payee/value, finality block/hash, RPC observation provenance | reconciler -> ledger/evidence |
| `CandidateV2` | candidate ID, purchase/delivery IDs, raw payload hash, extraction method/version, untrusted claimed property, structured test input or diagnostic pytest bytes, scope, synthetic/live origin | extractor -> property resolver/reproducer |
| `ReproductionRecordV2` | context/candidate/oracle/input hashes, exact runs and commands, environment, exit/status/report/stream hashes, truncation/skip/error flags, pair classes, final disposition | reproducer -> reducer/verdict/verifier |
| `Reduction/ExpansionRecord` | parent IDs, original/derived bytes hashes, ordered trials, seed/algorithm version, budget, stop reason, per-trial reproduction references | local generators -> evidence |
| `ProcurementSummary` | expected slots, completed/failed/unknown slots, verified settled purchases, delivered responses, distinct observed providers, candidate dispositions, reserved/settled totals | coordinator + ledger -> verdict/report |

V1 bundle schemas remain readable with their current meaning. Add V2 schema
dispatch in `schemas/loader.py`; do not change v1 constants to silently reclassify
old fixtures as live. New candidate source records use `synthetic=false` only for
captured live delivery, and `paid_verified=true` only from validated settlement.
Neither boolean may be copied from provider JSON. `ProcurementOutcome.live` alone
is insufficient authority. Unknown schema versions fail closed.
Place new schemas in `schemas/v2/`, using record names in kebab case with
`.schema.json` suffix (for example `run-context.schema.json`,
`validated-challenge.schema.json`, `authorization-record.schema.json`,
`payment-event.schema.json`, `candidate.schema.json`, `reproduction-record.schema.json`).
Every record carries `schema_version="2"` and its schema identity. Retain explicit
V1 dispatch for existing names; no version guessing from artifact contents.

## 5. Verification-need and selection contract

Keep the existing path-risk and transparent VoI scorer. Effective need is:
policy-required procurement OR score at/above the pinned threshold. VoI may add
work; it may never relax policy, reduce required provider diversity, ignore
gate modifications, or convert baseline errors into success. A known complete
blocking local regression may stop spending early and retain REJECT with a
`SKIPPED_ALREADY_REJECTED` plan record.

Keep `policies/default-v1.yaml` unchanged for historical runs. Add an explicit
Season II policy retaining LOW=0, MEDIUM=1, HIGH=2 required purchase attempts and
HIGH=2 distinct observed provider IDs. A single paid request demonstrates the
purchase leg; it does not meet HIGH-tier verification. A low-risk patch with no
required procurement may MERGE only through complete local checks. Budget
shortfall or unsupported selection leaves required slots unresolved and HOLD.

Default direct-selection preference: `CODE_PATCH_VERIFY`; then
`SECURITY_REVIEW` for security paths; then `CODE_REVIEW`. A fallback is allowed
only if enumerated in the profile, advertised by a current active provider, and
supported by a pinned request/response mapper. Record every fallback. No reuse
of miner 901's chat schema for an unrelated endpoint. Catalogue prices are
advisory; the validated 402 supplies the quoted price within operator ceilings.
Filter by compatible schema, intent, active status, pinned origin/recipient
policy, and budget; tie-break deterministically by configured provider priority,
advertised atomic price when available, then provider ID. Missing price cannot
override the challenge ceiling. Capture advertised rankings without treating
them as correctness evidence or invented economic yield.

DIRECT is the minimal supported demo path and still traverses Telegraph's
dispatcher. ENGINE is optional until a paid response's schema and provider
attribution are captured. `ENGINE` is a route label, never a provider identity.
Unknown engine provider IDs do not satisfy diversity or a judge-visible miner
claim. No direct call to a provider's advertised `base_url`.

Discover before each purchase slot (maximum catalogue age 300 seconds). The
request contains the exact patch/context hashes, bounded approved source
context, trusted property descriptions/input schemas, and a request for
counterexample inputs. Do not transmit secrets, environment variables, unrelated
files, or private source without an explicit egress policy. No paid request for
an unsupported property/input contract.

## 6. Protocol and configuration contract

Use x402 V2 HTTP `PAYMENT-REQUIRED`, `PAYMENT-SIGNATURE`, and `PAYMENT-RESPONSE`.
Only `exact` + EIP-3009 is implemented. In the [exact-EVM specification](https://raw.githubusercontent.com/x402-foundation/x402/main/specs/schemes/exact/scheme_exact_evm.md),
the client signs and the facilitator submits the token transfer. Counterproof's
"broadcast attempt" therefore means releasing the signed header in the paid
HTTP request, not submitting a second transaction itself. The facilitator pays
gas; ordinary client ETH funding is not a prerequisite for this path.

Two independent profiles, selected explicitly; no environment inference:

| Field | `base-sepolia` | `base-mainnet` |
|---|---|---|
| Network / chain ID | `eip155:84532` / 84532 | `eip155:8453` / 8453 |
| USDC | `0x036CbD53842c5426634e7929541eC2318f3dCF7e` | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` |
| Decimals | 6 | 6 |
| Node | historical `https://devnode.telegraphprotocol.com`; revalidate | unset until official supported endpoint is established |
| Recipient, EIP-712 domain, RPC | required explicit validated values | required separate validated values; never copied from testnet |
| Explorer | configured Base Sepolia explorer transaction prefix | configured Base mainnet explorer transaction prefix |
| Budget / broadcast default | zero / disabled | zero / disabled |
| Wallet/ledger namespace | dedicated testnet wallet | separate dedicated mainnet wallet |

Token addresses are confirmed by [Circle's address list](https://developers.circle.com/stablecoins/usdc-contract-addresses).
Profiles additionally pin approved HTTPS origins/ports, route and intent
mappings, recipient per route/provider, expected token domain name/version,
price source (`validated_x402_challenge`), per-call/run/wallet-epoch caps,
timeout/size limits, finality mode, signer reference, and ledger location.
Never expose credential-bearing RPC URLs in exported configuration. The profile
stores a redacted endpoint identifier and separately resolved secret reference.
Missing required values disable purchasing. A config-only mainnet switch is a
testable implementation property, not proof that Telegraph mainnet is available.

Before signing: RPC `eth_chainId` must match the profile, token code must exist,
decimals must match, and the computed EIP-712 domain separator must match the
token contract's `DOMAIN_SEPARATOR()` at a recorded block. Challenge `name` and
`version` must also equal the approved profile. Historical captures advertise
`USDC`/`2`; local signature recovery does not prove that is the deployed token's
domain. A mismatch is STOP, never silently corrected. Check spendable balance
against the reservation; balance is a preflight, never settlement evidence.

## 7. Strict challenge, transport and signing invariants

1. Allowlisted HTTPS origins only; no credentials in URLs, fragments, alternate
   schemes, private/loopback/link-local targets, redirects, or provider-defined
   proxy URLs. Resolve/validate DNS at connection time and bind the connection to
   the validated address while preserving TLS hostname verification. RPC follows
   its separately approved endpoint policy. Do not inherit ambient proxy settings.
2. Bound discovery to 32 MiB, request to 256 KiB, response to 1 MiB, challenge
   header to 32 KiB encoded and 24 KiB decoded, accepts to 16 entries. Reject
   oversize/truncated bodies explicitly; never parse a silently truncated prefix.
   Bound connect/total request times; disable all payment-request redirects and
   library/proxy retries. Unpaid discovery may be retried twice within its budget.
3. Require HTTP 402 and exactly one challenge header, strict base64 and JSON
   without duplicate keys, integer `x402Version=2` (not bool), and matching
   `resource.url`. No coercion of numbers/objects into strings. Require ASCII
   positive decimal amount <= uint256 max, valid nonzero 20-byte asset/payee,
   positive integer `maxTimeoutSeconds`, and typed `extra` domain values.
4. Select exactly one supported full-tuple match `(scheme, method, network,
   token, recipient, resource, domain)`; identical duplicate offers may be
   collapsed, conflicting matching offers are rejected. Unsupported sibling
   offers such as historical asset-less `escrow` are retained as opaque data and
   never signed. An explicit Permit2/ERC-7710 method must not be overwritten with
   EIP-3009. Unsupported mandatory extensions/payment-flow changes stop the slot.
5. Enforce per-call, per-run and wallet-budget-epoch ceilings atomically in base
   units. Include unsettled reservations. Reject zero/negative/non-finite or
   over-precision budget inputs. Default ceiling zero. No signer or provider may
   increase it. Persist the epoch; process restart cannot reset it.
6. Freeze exact method, URL, relevant headers, body, selected offer including
   `maxTimeoutSeconds`/extra/resource, profile, policy and context hashes before
   authorization. Deep immutability is required; frozen dataclasses containing
   mutable dictionaries are insufficient. Recheck hashes immediately before send.
   EIP-3009 does not sign HTTP/body hashes; this is a local binding, not a claim
   of remote cryptographic request/content authentication.
7. Start a monotonic freshness timer on receipt. Local challenge TTL is at most
   60 seconds, further bounded by advertised timeout/expiry. Expiry or clock
   rollback invalidates it. Challenge freshness is local observation, not proof
   of a server-signed issue time. An old persisted challenge is never signed on
   restart. `validBefore = min(received_at + TTL, signed_at + 120 seconds,
   advertised_absolute_expiry if present)`; require at least 10 seconds left
   before send and respect the token's strict time bounds. `validAfter=0` remains
   compatible; short `validBefore` bounds exposure.
8. Sign only EIP-712 `TransferWithAuthorization(from,to,value,validAfter,
   validBefore,nonce)` with the approved domain/chain/token. Generate a random
   32-byte nonce exactly once per purchase; persist it under a UNIQUE
   `(chain,token,authorizer,nonce)` constraint before signature release. Nonce is
   public, unlike the usable signature; retaining only a nonce hash prevents
   reliable on-chain reconciliation. Verify recovery and all fields against the
   immutable approval independently at the signer boundary.
9. Private keys, seed phrases, usable signatures, payment headers, cookies,
   auth headers and provider echoes of them never enter logs, exceptions,
   dataclass reprs, public artifacts, HTML or crash dumps. Use field allowlists.
   Keep the signature in memory only; the non-secret authorization fields and
   digests are enough for later lookup. Reject/quarantine a response that echoes
   signing material; public redactions are explicit derivatives with their own
   hashes, never mislabelled as exact original bytes. Do not persist a full signed
   request merely to satisfy raw-evidence completeness.

## 8. Durable payment state machine

The ledger resides outside per-run output folders on local durable storage. Use
SQLite transactions with `synchronous=FULL`, foreign keys, unique constraints,
and compare-and-swap transitions under `BEGIN IMMEDIATE`. Commit the attempt
event and budget state **before** invoking transport. A corrupt, missing-after-use,
locked-unavailable, mismatched-wallet, or non-durable ledger blocks signing and
send. No automatic initialization over existing payment history. Export an
append-only hash-linked event stream with schema version and UTC timestamps.

The logical purchase key hashes the operator-issued acquisition epoch, chain,
configured authorizer, normalized repo identity, BASE/HEAD and deterministic
verification slot. It excludes random run IDs, output paths, policy/profile
versions, selected provider, fallback intent and changing quote bytes: rerunning
the same task, changing configuration, switching providers, or receiving a new
quote cannot evade it. A separate exact-request hash binds its bytes and approved
policy/profile/intent. A collision with changed bindings stops, rather than
creating a second purchase. A deliberate repurchase needs a new operator-issued
acquisition epoch and budget after prior uncertainty is resolved.
Repository identity is an operator-registered stable ledger ID, not a checkout
directory or a caller-selected alias; moving/copying the checkout cannot create
a fresh acquisition identity. The acquisition epoch is persisted and never
regenerated automatically on process launch.
One logical slot has at most one released authorization and one paid send.

| State | Allowed next state | Guard/action |
|---|---|---|
| `UNINITIALIZED` | `DISCOVERED`, `FAILED_FINAL` | Create unique logical slot; capture valid selection |
| `DISCOVERED` | `CHALLENGE_RECEIVED`, `FAILED_FINAL` | Freeze request and record unsigned 402 |
| `CHALLENGE_RECEIVED` | `CHALLENGE_VALIDATED`, `FAILED_FINAL` | Full profile/protocol/freshness validation and atomic reservation |
| `CHALLENGE_VALIDATED` | `AUTHORIZATION_CREATED`, `FAILED_FINAL` | Persist nonce and safe signing intent; locally verify signature |
| `AUTHORIZATION_CREATED` | `BROADCAST_ATTEMPTED`, `FAILED_FINAL` | Revalidate context/TTL/reservation; commit attempt before releasing header; dry-run never advances |
| `BROADCAST_ATTEMPTED` | `SETTLEMENT_UNKNOWN`, `SETTLED`, `FAILED_FINAL` | One send; final states require reconciliation evidence below |
| `SETTLEMENT_UNKNOWN` | `SETTLED`, `FAILED_FINAL` | Read-only reconciliation only; no re-sign, replay or second send |
| `SETTLED` | none | Finalized matching transfer; count actual settled amount once |
| `FAILED_FINAL` | none | No automatic retry; record terminal reason and proof of no remaining spend exposure |

No backward transition or general `set_state` API. Existing seven-state names
may be recognized only by a legacy importer: ATTEMPTED/AMBIGUOUS become locked
UNKNOWN records, claimed SETTLED stays unverified until chain proof, and other
legacy records cannot authorize a send. Dry-run mode is a mode flag, not a way
to reset payment state. A legacy record lacking request/nonce binding needs
manual reconciliation; do not infer a fresh purchase.

Recovery rules:

* Crash before durable attempt: signature is gone and was never released by this
  transport; close slot as `FAILED_FINAL/ABORTED_BEFORE_RELEASE`, release its
  reservation, never reconstruct/re-sign automatically.
* Crash after attempt commit, even before socket write: recover as
  `SETTLEMENT_UNKNOWN`; keep reservation. Conservative ambiguity is intentional.
* Timeout, disconnect, 2xx without verifiable receipt, 402 after submission,
  malformed receipt, `settlement_pending`, 5xx, partial body, or provider error
  does not prove no spend. All remain UNKNOWN until reconciled. Delivery can
  succeed while settlement is unknown, or fail after settlement succeeds.
* A transaction hash, balance drop, HTTP success, receipt header, or used nonce
  alone never means SETTLED. A reverted transaction alone does not prove the
  authorization cannot settle in another transaction.
* Post-release FAILED_FINAL requires finalized evidence of expiry with unused
  authorization, or finalized cancellation with complete log checks excluding a
  prior transfer. A `used=true` state without a matching transfer remains UNKNOWN.
  V1 never submits cancellation transactions itself. Reconciliation that cannot
  establish these facts stays UNKNOWN, without a time-based automatic reset.
* Terminal records are never erased. A later contradictory observation produces
  an incident event and freezes that wallet's further purchases; it cannot
  silently rewrite a settled run or release money twice.

This is at-most-once submission, not exactly-once delivery. The token nonce
prevents reuse of the same authorization; the ledger prevents issuing a second
authorization for the same logical purchase. Neither promises a useful response.

## 9. Settlement and transaction evidence

Parse a bounded `PAYMENT-RESPONSE` according to the pinned
[x402 V2 schema](https://raw.githubusercontent.com/x402-foundation/x402/main/specs/x402-specification-v2.md).
It is initially a claim. Record raw safe header bytes and nullable provider/request
IDs without inventing fields. Obtain the transaction via the profile RPC, validate
chain ID and receipt `status=1`, canonical block hash, and finality. V1 finality
is a block at/below the RPC's `finalized` head with canonical ancestry rechecked;
pending/included-only receipts stay UNKNOWN. If that RPC cannot establish
finality, do not downgrade to an arbitrary confirmation count.

Require logs emitted by the pinned token in that same transaction:
`AuthorizationUsed(authorizer, nonce)` for our persisted authorization and
`Transfer(from,to,value)` matching exact payer, payee and amount. Verify decoded
call or trace binding when a batched transaction makes event pairing ambiguous;
otherwise remain UNKNOWN. Distinguish the facilitator transaction sender from
the token authorizer. Reject reused tx/log bindings to different purchase IDs.
The [EIP-3009 specification](https://eips.ethereum.org/EIPS/eip-3009) defines the
authorization fields, nonce state and events; chain observations remain distinct
from delivered content.

Without a returned tx hash, bounded read-only searches use token/authorizer/nonce
and the captured pre-send block through the finalized head. Query
`authorizationState` at that block and collect matching use/cancellation logs.
RPC failure, pruned history, inconsistent chain IDs, or ambiguous matches leave
UNKNOWN. Record query parameters, block references and full safe RPC responses.
Polling may resume after restart; no polling operation transmits a signature.

Settlement record includes paid token amount, network, token/payee/payer, tx hash,
block/time, exact log indexes, receipt and verification hashes. Record transaction
gas and its actual payer separately; do not call facilitator gas the buyer's
USDC cost. Explorer links are generated from the configured network prefix and
validated hash. A receipt establishes a transfer, not response authenticity,
usefulness, delivery, or a security verdict.

## 10. Candidate admission and deterministic reproduction

Candidate state machine:
`RECEIVED -> EXTRACTED -> VALIDATED -> REPRODUCING -> DISPOSITION`.
Extraction/schema failure goes to `MALFORMED`; unavailable execution goes to
`REPRODUCTION_ERROR`. Every received candidate, including rejected ones, has a
disposition record. Provider prose, confidence, verdict, ranking, claimed test
outcome and claimed invariant strength are never admissible verdict inputs.

**Property binding is necessary in addition to reproduction.** The present
registry resolves a name/kind; it does not check that a supplied assertion tests
that property. A miner could test an intentional implementation difference and
name a real security invariant. Therefore V2 blocking admission accepts bounded
structured inputs to a trusted executable property oracle pinned from BASE (or
operator-approved external policy), with the same oracle bytes on both sides.
The oracle and input schema are hashed before procurement. Provider-defined
expected outputs/assertions cannot replace it. V1 pytest extraction remains a
diagnostic path; a reproduced arbitrary pytest differential is behavioral/HOLD
until a trusted oracle confirms it. No LLM interprets property correspondence.

Minimum first oracle: the existing demo's anonymous-write prohibition, expressed
as a trusted property over caller/document/value inputs. This is a demonstration
fixture, not evidence of provider quality. Other properties need explicit
repository-owner oracle contracts; Fable must not invent their semantics. The
trusted check owns the assertion; candidate data cannot choose the executable,
module path, filesystem path, command, expected answer, or policy strength.

Freeze BASE/HEAD snapshots via exact commits and raw snapshot hashes, policy,
registry/oracle bytes, sandbox image content digest (not a mutable image tag),
runtime/dependency inventory, harness digest, resource limits, locale, timezone,
seed and invocation. A dirty working tree is recorded and never read into a
snapshot; callers must identify the intended committed patch. Reject unavailable
Git objects, unsupported submodule/LFS dependencies, missing snapshots, or target
dependencies outside the prebuilt environment. Use Docker with tested memory/PID
limits for live untrusted candidates; a weaker backend is explicit local-only
diagnostic mode, not an automatic equivalent fallback.

Each candidate runs three fresh BASE executions and three fresh HEAD executions,
paired by repeat index. Require all six complete, non-skipped, matching the same
candidate/input/oracle/environment identity. No `min(len(base),len(head))`
truncation, majority vote, configurable fractional admission, or outcome-dependent
retry. Parseable complete reports with the expected executed property are
mandatory. Exit 0 with zero/all-skipped tests is not PASS; exit 1 without a report
is not a proven project failure. Raw JUnit labels alone do not prove semantic
attribution. Trusted oracle observations determine the property outcome; missing,
tampered, truncated or contradictory execution records are inadmissible.

| Stable BASE / HEAD | Differential | Verdict contribution |
|---|---|---|
| PASS / FAIL | reproduced contradiction | REJECT only with a blocking trusted oracle; otherwise behavioral HOLD |
| PASS / PASS | no contradiction | no positive safety evidence |
| FAIL / FAIL | non-specific/pre-existing | no patch rejection from this candidate |
| FAIL / PASS | supportive observation | may be displayed, never alone authorizes MERGE |
| any error, mismatch, missing repeat or mixed result | error/flaky | no rejection; required verification remains unresolved/HOLD |

Malformed or irrelevant miner output cannot directly reject the patch. It also
cannot satisfy a required reproduction slot. The acquisition can be completed
and charged while verification remains unresolved. Required procurement is
complete only when each planned slot has verified settlement, complete delivery,
known provider identity, and at least one in-scope candidate with a complete
stable trusted-oracle reproduction. An explicit "no bugs/safe" response provides
none. This intentionally favors HOLD over optimistic approval.

Freeze verdict precedence: discard invalid evidence first; REJECT for any
remaining complete patch-attributable blocking result; otherwise HOLD for any
required uncertainty, gate modification, behavioral contradiction, incomplete
procurement or evidence; otherwise MERGE with the existing bounded-checks
disclaimer. Gate modifications include policy, oracle/registry, test harness and
verification controls. HEAD cannot install a new authoritative oracle for its
own judgement. Unknown/error statuses are never treated as absence of failure.

## 11. Minimization and adversarial expansion

Reuse `ddmin` for diagnostics; for blocking V2 witnesses reduce only structured
oracle input (lists/strings/optional fields) under a deterministic ordering.
Never minimize away the trusted assertion. Each accepted reduction must pass
the same six-run oracle; record trial hashes, disposition and execution refs.
Budget: at most 32 reduction trials and 120 seconds, plus one final six-run
confirmation. The budget includes its sandbox executions; a trial that cannot
complete within it is unresolved and not accepted. Keep the original reproduced
witness if no smaller candidate is confirmed. Describe the result as a bounded
reduction or 1-minimal only if established, never globally smallest. Preserve the
original byte hash even when normalization occurs or reduction fails.

Expansion uses a recorded integer seed, generator version and AST/input location,
changes one input at a time, and never changes oracle/assertion constants.
Reuse existing boundary/empty/Unicode/duplication generators, capped at 16 unique
derived tests and 120 seconds. Materialize concrete executable inputs; a list of
variant values is not an executed test. Deduplicate canonical input/oracle hashes,
perform the same BASE/HEAD repetitions, and retain every result. Count generated,
executed and reproduced variants separately. No additional paid model calls.

Reduction and expansion are optional enrichment after a valid contradiction;
budget exhaustion is explicitly recorded and does not erase its original proof.
They never convert candidate text into approval or hide a required incomplete run.

## 12. Evidence DAG, immutability and verification

Retain canonical SHA-256 indexing and the bundle verifier. Add schema-checked DAG
nodes with explicit relative artifact paths, sizes, content hashes, trust class,
UTC capture time, run/context ID and sorted unique parents. Forbid absolute paths,
`..`, symlink/hardlink resolutions and out-of-root reads. Every required node must
resolve to actual bytes. A structure-only validation result must say
`STRUCTURE_ONLY`; it must never be displayed as verified evidence.

Required graph edges (optional stage omissions use explicit disposition nodes):

| Node | Required parents |
|---|---|
| `RUN_CONTEXT` / `PATCH` | context roots include policy/profile/registry/environment refs |
| `BASELINE_RUN` | context + patch |
| `PROCUREMENT_DECISION` | context + baseline |
| `DISCOVERY` / `SELECTION` | procurement decision / discovery |
| `TELEGRAPH_REQUEST` | selection + context |
| `X402_CHALLENGE` | request |
| `PAYMENT_AUTHORIZATION` | validated challenge + durable reservation/event |
| `PAYMENT_RECEIPT` | authorization + paid-attempt event + raw receipt/RPC observations |
| `PURCHASED_RESPONSE` | request + paid-attempt event; receipt link only when actually known |
| `NORMALIZED_CLAIM` | response + extraction artifact |
| `REPRODUCTION` | claim or derived input + context + trusted oracle + all six execution artifacts |
| `MINIMIZED_WITNESS` | original reproduction + reduction trials + final reproduction |
| `DERIVED_TEST` | original/minimized witness + seed/transform artifact |
| `DECISION` | baseline + procurement summary + all dispositions and applicable reproductions |

Metadata flags such as `admissible_contradiction=true` are presentation caches,
never proof. Recompute them from verified content and property/policy bindings.
Exactly one disposition per candidate and one terminal/explicit pending record
per planned purchase/trial are required; equality of counts without identity/set
equality is insufficient. A duplicate candidate cannot cover a missing one.
Local-check REJECT is also a valid decision parent; a decision need not invent a
purchased contradiction when the repository's own trusted check finds one.

Avoid hash cycles with this exact sealing order:

1. Write content-addressed stage artifacts and ledger-event snapshot; reject
   attempts to overwrite an existing hash/path with different bytes.
2. Compute pure verdict inputs and `decision-core.json` (decision, reasons,
   inputs digest, no index/DAG hash). Add it as the DAG DECISION content.
3. Seal `EVIDENCE_DAG.json` over nodes including decision core; no node references
   the DAG file or final verdict wrapper. Record its run-root digest.
4. Build `EVIDENCE_INDEX.json` over all stage artifacts, decision core and DAG;
   exclude index and final verdict wrappers as in v1.
5. Write `VERDICT.json` referencing index hash and DAG root; its core must equal
   recomputed decision core. Generate `VERDICT.md` and the spend HTML from these
   records. Store the bundle hash/root in an independently retained CI/judge
   artifact. Reconciliation creates a new revision, not an overwritten bundle.

Offline verification checks archive paths, schemas, canonical bytes, all hashes,
node resolution/edges/context equality, candidate accounting, oracle bindings,
reproduction classifications, policy and decision recomputation. It validates
receipt *record consistency* offline; proving current chain canonicality requires
read-only online reconciliation, explicitly labelled separately. A supplied RPC
JSON response is not an offline chain proof. Re-running sandbox reproductions is
another explicit verification mode, not something an integrity check claims to
have done.

Hashes are immutable content identifiers, not immutable storage. Re-sealing all
artifacts and a fabricated consistent transcript can defeat internal consistency
checks. Do not repeat the older docs' absolute claim that verdict recomputation
catches every fully resealed forgery. Compare an external root or independently
rerun. No blockchain anchoring contract is needed for v1.

## 13. Judge-visible spend report and commercial measures

Generate `SPEND.json` plus escaped static `SPEND.html`, with one row per logical
purchase across persisted runs. The panel is read-only, requires no wallet, and
shows request ID/intent, route and observed miner ID, request hash, quote/reserved/
settled atomic and display amounts, token/network label, state, tx hash/explorer
link, UTC time, settlement/finality verification status, delivery status, candidate
count and local reproduction disposition. Null means unknown, never a fabricated
zero or provider ID. Pending/failed requests remain visible. Group totals by
chain/token; never sum testnet and mainnet as one revenue figure.

Above the table display "Base Sepolia testnet — test tokens; no production
revenue demonstrated" for that profile. Show purchased hypotheses alongside
locally reproduced results and the evidence-root/bundle link. Display confirmed
spend, reserved exposure, remaining budget, and undefined metrics as null. Link
the exact block explorer transaction, not a generic explorer homepage. Never
mark "paid" solely because an authorization was created or a response arrived.

Target buyer: teams deploying coding agents who need reproducible regression
evidence per patch. Record local-only versus augmented detection on the same
specimens, provider cost per unique verified contradiction, purchase latency and
local compute time. Charge once per purchase even if it produces multiple claims;
deduplicate contradictions by oracle/input/patch identity. Denominator zero
means undefined. Separate synthetic benchmark results from live provider yield;
the existing four curated specimens do not establish general effectiveness,
customer adoption, willingness to pay or production economics.

## 14. Ordered implementation and release gates

Each step is a focused change with tests of its own boundary. No broad refactor.
Do not enable broadcast simply because the next module compiles.

1. **V2 contracts and profiles:** add explicit config and schema dispatch;
   freeze context, lifecycle records, safe export fields and typed failures.
   Retain v1 readers/fixture labels. Test both network profiles with fake RPCs,
   domain mismatch, wrong token/recipient, zero budgets and unknown schemas.
2. **Durable ledger/state machine:** replace JSON as payment authority; implement
   legal transitions, logical-key/nonce uniqueness, reservation accounting and
   legacy quarantine. Test concurrent workers, restart at every transition,
   attempted-state reset, run-ID/path changes, disk failure and corrupt storage.
3. **Strict transport/challenge/signer:** complete origin/SSRF/size/type/version/
   TTL/request-binding validation, token-domain preflight and secret-safe signing.
   Test every invariant in section 7, including nested mutation and echoed headers.
4. **One-shot paid transport and reconciliation:** wire ledger before HTTP send;
   implement receipt parsing, token-event matching, finality and nonce lookup.
   Use fake transports/RPCs only. Test ambiguous outcomes, partial 200, 402/500,
   reverted transaction with reusable nonce, duplicate receipts, reorgs and
   recovered settlement without sending again.
5. **Need/discovery/intent/provider integration:** wire effective policy/VoI and
   exact mapper selection, bounded request context, provider attribution and
   durable purchase slots. Validate against fresh unpaid catalogue/API contracts;
   unknown paid schemas remain explicitly unresolved, not guessed.
6. **Candidate/property/reproduction integration:** add trusted oracle binding,
   V2 normalized candidates, same-context six-run results, full raw logs and
   complete dispositions through `ReproductionEngine`. Retire the paid path's
   stdout-only result shortcut; test forged property claims, skipped/no-test
   passes, mismatched repeats, infra failures and gate modifications.
7. **Minimization and expansion:** wire bounded input reducers, materialized
   seeded variants and six-run confirmation. Test preservation of the original
   witness, deterministic enumeration, deduplication and budget-stop accounting.
8. **DAG, offline verifier and live verdict adapter:** require artifact resolution,
   recompute semantics and slot completeness, seal without cycles, preserve v1
   behavior. Test missing/resealed evidence, forged receipt flags, path traversal,
   omitted candidates and provider SAFE/MERGE injection. Only here remove the
   blanket live-unsupported HOLD for V2 runs satisfying all gates.
9. **Spend report and end-to-end acceptance:** render history and test buyer-visible
   pending/settled/failed states, correct explorer links, escaped content and
   mock/live labels. Existing whole suite plus new offline full-flow tests must
   pass; required sandbox skips do not qualify as passing release tests.
10. **Authorized live acceptance:** after steps 1–9, use a separately authorized
    funded testnet wallet/budget; autonomously execute bounded Telegraph purchase
    slots, reconcile settlement and reproduce returned candidates. Capture a
    failure case and a fresh-input demo. Obtain event-period evidence for H2.
    Mainnet remains disabled until its independent profile and upstream service
    support are verified. This architecture run authorizes no payment or funding.

## 15. Non-goals and STOP conditions

Non-goals: autonomous patch authoring/repair, automatic merging, general language
support, a miner/evaluator service, custom payment smart contracts, escrow,
Permit2/ERC-7710, multi-chain fallback, wallet custody UI, provider voting,
proof of universal safety, public deployment, or statistical claims from the
curated benchmark. No replacement of functioning verifier components for style.

Fable must STOP the affected action and record the reason when:

* Network/token/payee/domain/price/resource/intent/schema differs from its approved
  contract; it must not guess fields, adopt a new payee from the challenge, or
  silently select another payment method/provider.
* Payment history is missing/corrupt, another writer owns the wallet, a purchase
  key collides with different bytes, budget cannot be reserved, or any prior
  release is uncertain. Only read-only reconciliation may continue.
* A usable authorization may have left memory. Never retry, create a replacement
  nonce, switch output folders or label a timeout "unpaid" to continue.
* No permitted signer/budget/profile is supplied, or mainnet support is unproven.
  Do not search unrelated projects for keys or interpret this spec as spending
  authority. Provisioning/funding/production use needs a separate instruction.
* Property semantics or exact repository/environment identity is unknown,
  mandatory artifacts are absent, sandbox containment is insufficient, or the
  required tests skip/fail. Record HOLD/unsupported; never lower the stability
  threshold or treat a provider's verdict as a substitute.
* The response schema cannot be established from official docs or captured
  evidence. Preserve the delivery and mark extraction unsupported; never invent
  a receipt, transaction, provider identity, counterexample, or successful test.
* Work would change the contract's authority boundaries or broaden supported
  execution/payment scope. Document the concrete discrepancy for the architect;
  do not improvise a protocol or rewrite unrelated components.
