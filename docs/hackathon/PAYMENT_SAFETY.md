# Counterproof payment and evidence safety contract

Contract ID: `cp-payment-safety-v1`. Frozen: 2026-10-26 UTC.
Source inspected: `a96eff5a56d7641c00237fb8a9bd387ee523f14e` plus the existing
three hackathon specification documents. This document refines the payment
boundary in [ARCHITECTURE_SPEC.md](ARCHITECTURE_SPEC.md), without implementing
it or enabling payments. Threats and required tests are in
[THREAT_MODEL.md](THREAT_MODEL.md). No tests or live requests were run in this
design pass; the earlier 502-test result remains historical evidence.

## 1. Non-negotiable rules

For each logical purchase: at most one reserved nonce, at most one locally
created authorization, and at most one payment-bearing application-layer HTTP
submission. Zero submissions is an acceptable result of a crash. A second
submission is forbidden after ambiguity, including when it would reuse the
identical authorization. The implementation deliberately offers no automatic
"provably safe replay" exception. Read-only reconciliation is permitted.

Submitting `PAYMENT-SIGNATURE` is the authorization-release boundary. Telegraph's
facilitator may later submit the token transaction. Counterproof must not also
call `transferWithAuthorization` or send a direct transfer. TCP packet
retransmission within the original connection is not a second HTTP submission;
SDK, authentication, connection-recovery, proxy, redirect and job retries are.

The payment ledger, never provider JSON, controls payment state. Local
deterministic reproduction, never payment or provider confidence, controls the
patch verdict. Payment state, delivery state and evidence-verification state are
separate fields; none may be inferred from another's success.

## 2. Canonical representations and identifiers

These are **local records**, not additions to the x402 wire protocol. No
Telegraph idempotency-header support or authenticated response binding is assumed.

### 2.1 Encoding

`J(x)` is RFC 8785 canonical UTF-8 JSON with no trailing newline. Define
`H(kind,x) = "sha256:" + lowercase_hex(SHA256(J({"kind":kind,
"contract":"cp-payment-safety-v1","value":x})))`.
`B(bytes)` is `sha256:` plus the lowercase SHA-256 of the exact bytes. Never hash
Python reprs, platform-dependent paths, unordered concatenations, or reserialized
HTTP bodies in place of captured bytes. Fingerprints omit their own field.

All schemas are strict and versioned. Duplicate JSON keys, non-finite values,
invalid Unicode, excessive nesting, and unsupported fields affecting payment
semantics are rejected. External numeric strings must match ASCII decimal rules;
no `str()`/`int()` coercion of booleans, objects, floats or Unicode digits.
Atomic amount is `[1-9][0-9]*`, at most 78 digits and <= `2^256-1`.
Chain IDs and authorization times use canonical nonnegative decimal strings in
local records. Convert to the protocol-required numeric type only at a validated
wire/ABI boundary. No binary floating-point money.
External JSON numbers entering `J` must be exactly representable safe integers;
otherwise reject rather than round. In particular `maxTimeoutSeconds` must be
an integer in `[1, 2147483647]`, not a boolean or numeric string. This does not
restrict uint256 amounts, which remain validated decimal strings.

Addresses normalize to `0x` plus 40 lowercase hex characters for hashing after
20-byte validation; reject invalid mixed-case checksums and zero token/payee/
authorizer. Display uses checksum form. Nonces/transaction hashes are `0x` plus
64 lowercase hex characters. Identifiers controlled by us use bounded ASCII;
external opaque IDs remain bounded exact strings with no Unicode normalization.

URLs are constructed once from a validated profile origin and pinned route
mapper. The resulting ASCII URL is the exact URL hashed and sent. Reject
userinfo, fragments, ambiguous authority/ports, backslashes, dot segments and
encoded separators in provider-controlled route fragments. Do not decode/reorder
paths or queries after approval. Semantic header names are lowercase, unique and
sorted in local records; values are exact validated bytes represented as strings.
Only `accept`, `content-type` and a pinned `user-agent` are used in v1. Transport
derives Host and framing from this URL/body; caller-supplied Host, cookies,
Authorization and framing headers are forbidden.

### 2.2 Identity hierarchy

| Identifier | Definition | Meaning / exclusions |
|---|---|---|
| `logical_purchase_id` | `H("purchase-slot", {acquisition_epoch, chain_id, authorizer, repository_id, base_sha, head_sha, slot_id})` | Stable across process/run/output-directory, quote, provider, intent-fallback and policy/profile-version changes |
| `request_fingerprint` | `H("request", {logical_purchase_id, method, url, semantic_headers, body_sha256, body_size})` | Binds exact unsigned request; signed request differs only by the payment header and derived framing |
| `challenge_fingerprint` | Defined in 2.4 | Binds the captured challenge to this request/profile and freshness observation |
| `payment_intent_fingerprint` | `H("payment-intent", PaymentIntentV1)` | Full frozen approval including selected quote, ceilings and verification context |
| `authorization_fingerprint` | Defined in 2.5 | Safe authorization identity including actual EIP-712 digest |
| `attempt_id` | `H("submission", {logical_purchase_id, authorization_fingerprint, ordinal:"1"})` | Unique and never regenerated; no ordinal 2 |
| `transaction_id` | `H("transaction", {chain_id, transaction_hash})` | Network-qualified; nullable until observed, not payment proof |
| `settlement_binding_id` | `H("settlement-binding", {transaction_id, token, authorization_log_index, transfer_log_index, authorizer, nonce})` | Prevent claiming the same authorization/transfer logs for two purchases |
| `delivery_id` | `H("delivery", {attempt_id, capture_ordinal:"1", status, headers_artifact_hash, body_artifact_hash, completeness})` | Local capture only; redacted/missing body has null original artifact hash |
| `artifact_id` | `B(exact stored bytes)` | Content address, distinct from a semantic fingerprint |
| `event_id` | `H("payment-event", {ledger_id, sequence, purchase_id, previous_event_hash, from_state, to_state, reason_code, artifact_refs, recorded_at})` | Append-only ledger event; first predecessor is null |
| `evidence_revision_id` | `H("evidence-revision", {purchase_id, previous_revision_id, event_high_watermark, artifact_manifest_hash})` | Later reconciliation adds a revision; never edits the original |

`acquisition_epoch`, `repository_id` and `slot_id` are issued by the trusted
coordinator/operator, not a provider or worker. Repository IDs are registered
aliases for the same project across checkouts; copying a checkout cannot change
identity. Epochs persist across restarts. Intent fallback/provider selection may
occur before the request is frozen, not as a new slot after failure. A run ID is
audit metadata only. Changing policy/profile/body on an occupied slot yields
`INTENT_CONFLICT`, not a fresh authorization. A deliberate later repurchase needs
an explicit new acquisition epoch, a budget and resolution of prior uncertainty.

### 2.3 PaymentIntentV1: exact required fields

Schema filename: `schemas/v2/payment-intent.schema.json`; record carries
`schema_version="2"`, `schema_id="cp-payment-intent-v1"` and these fields:
The groups below are explanatory: every named field is a top-level key, with
no extra group objects. All listed keys are required; only explicitly nullable
fields accept null. `semantic_headers` is an ordered array of `[name,value]`
pairs using the rules in 2.1; times ending in `_at` are UTC RFC 3339 strings with
exactly millisecond precision. Hash fields carry the algorithm prefixes above.

| Field/group | Required contents and source |
|---|---|
| Identity | `logical_purchase_id`, `acquisition_epoch`, `repository_id`, `base_sha`, `head_sha`, `slot_id` from trusted run/ledger registration |
| Context | `patch_hash`, `run_context_hash`, `policy_hash`, `profile_hash`, `verifier_hash` from frozen local artifacts |
| Selection | `selection_hash`, `discovery_artifact_hash`, `api_schema_hash`, `mapper_version`, `mode`, `intent_id`, nullable advertised `intent_version`, nullable `selected_provider_id` |
| Request | `request_fingerprint`, exact `method`, `url`, `semantic_headers`, `body_sha256`, decimal-string `body_size` |
| Challenge | `challenge_fingerprint`, `selected_offer_hash`, decimal-string `selected_offer_index`, `resource_hash` as defined in 2.4 |
| Payment | `network`, `chain_id`, `scheme="exact"`, `transfer_method="eip3009"`, `asset`, `authorizer`, `pay_to`, `amount_atomic`, `token_decimals="6"`, `domain_name`, `domain_version` |
| Bounds | `challenge_observed_at`, decimal-string `challenge_deadline_unix`, positive decimal-string `max_timeout_seconds`, `per_call_cap_atomic`, `run_cap_atomic`, `wallet_epoch_cap_atomic`, `budget_epoch_id` |
| Chain preflight | `preflight_observation_hash`, network-qualified `pre_release_block_hash` and `pre_release_block_number` from an accepted chain observation before signing |

No signature, private key, mutable status, verdict, receipt claim or output
directory appears in this record. `reservation_id` is a separately derived
`H("reservation",{logical_purchase_id,budget_epoch_id})`, avoiding a circular
intent/reservation hash. The reservation row references the intent fingerprint.
The record is written once after validation and bound to the purchase row before
signing. The signer independently validates its fields, not a caller-provided
`authorized=true` flag. Unknown provider identity cannot be filled with `ENGINE`.

### 2.4 Challenge fingerprint

Capture the sole PAYMENT-REQUIRED header as received by the HTTP parser, and its
strictly decoded JSON bytes separately. The capture is application-layer bytes,
not a claim to retain encrypted packets. Preserve header multiplicity before any
dictionary conversion; duplicate challenge/receipt headers are errors.

`challenge_fingerprint = H("challenge", {request_fingerprint, profile_hash,
status:402, encoded_header_sha256, decoded_bytes_sha256, selected_offer_index,
selected_offer_hash, resource_hash, observed_at, challenge_deadline_unix})`.
`selected_offer_hash = H("selected-offer", exact parsed selected accept object)`;
`resource_hash = H("resource", exact parsed resource object)`.

The selected accept includes `maxTimeoutSeconds` and the complete `extra`
object. No projection may drop signing, extension or timeout fields. Raw hashes
also bind unsupported siblings without granting them authority. Optional absence
of `assetTransferMethod` maps explicitly to supported EIP-3009 semantics; an
explicit incompatible value is rejected, never overwritten. The wire accept is
preserved; any allowed wire default insertion is pinned in the mapper version.
Unsupported mandatory extensions or flow changes stop the purchase.

Order/whitespace changes in raw challenge JSON change its raw fingerprint even
if the selected semantic offer is unchanged. This is intentional. Reusing a
cached challenge and assigning a new `observed_at` is forbidden. Freshness is
local receipt age, not a server timestamp claim. Identical static terms returned
fresh by the same server are not detectable as a malicious server's old quote;
the pinned tuple, local expiry and unique purchase/nonce bound the exposure.

### 2.5 Authorization fingerprint

Persist the complete non-secret authorization message: `from`, `to`, `value`,
`validAfter`, `validBefore`, and raw nonce, plus the approved domain and fixed
`TransferWithAuthorization` type. A nonce hash alone is insufficient for lookup.

`eip712_digest` is the actual 32-byte Keccak-256 signing digest of
`0x1901 || domainSeparator || hashStruct(message)`. It is not SHA-256 of a JSON
projection. Store it with an explicit `keccak256:` prefix.
`authorization_fingerprint = H("authorization", {payment_intent_fingerprint,
domain, primary_type, message, eip712_digest})`.
Addresses and integer strings follow 2.1. Local recovery must match the approved
authorizer and message, not just recover some address.

Record `B(exact outgoing PAYMENT-SIGNATURE header bytes)` as a separate
`payment_header_sha256`. Header/signature bytes are ephemeral and cannot be
reconstructed from evidence. A signature is a usable spend capability even when
it contains no private key. Changing ECDSA signature encoding cannot change
logical purchase identity or bypass authorization/nonce uniqueness.

## 3. Validation order and irreversible boundary

Required order, with no external text interpreted as instructions:

1. Load explicit registered wallet/profile/budget/ledger; acquire payment-owner
   lock. Validate the trusted run context and existing slot before any signing.
2. Capture bounded discovery; validate active provider/schema/intent and allowed
   origin/route. Never call a provider-supplied base URL directly. Freeze request.
3. Make one unsigned POST; require 402 with one valid V2 challenge. Reject wrong
   resource, ambiguous matching offers, unsupported method/extension, invalid
   addresses, zero/overflow/noncanonical amounts or invalid timeout types.
4. Compare chain/token/payee/domain against independent profile pins, not values
   newly learned from the same challenge. Check RPC chain, token code, decimals,
   DOMAIN_SEPARATOR and available funds at recorded blocks. No domain auto-fix.
5. Derive the canonical intent; atomically reserve budgets and bind its hash.
6. Allocate nonce once in the ledger; refuse a collision, with zero signatures
   produced for the colliding slot. Check token authorization state at a recorded
   accepted block: the nonce must be unused; used or unavailable state prevents
   signing, without allocating a replacement. Sign once, recover and validate,
   then persist safe authorization and header digest. Never persist the spend
   capability. Exclusive wallet-key custody remains a prerequisite: this check
   cannot fence an unrelated external signer holding the same key.
7. Recompute request/challenge/intent/authorization bindings from frozen bytes;
   check clocks, wallet/profile, live owner, reservation and release lock.
8. Commit `BROADCAST_ATTEMPTED`, its event and unique `attempt_id` durably. Only
   the process that receives a definite successful commit result may proceed.
   An ambiguous commit result produces **no send** and requires recovery.
9. The winning local dispatcher invokes HTTP transport once with the bound bytes.
   No redirect, HTTP replay, TLS early-data replay or upstream automatic retry.
10. Capture safe delivery/receipt observations; reconcile read-only. A failed
    capture or state write after release cannot authorize another submission.

Defaults/limits from the architecture are binding: catalogue age <=300 seconds;
challenge lifetime <=60 seconds and <=advertised timeout; signing lifetime
<=120 seconds and never beyond the original challenge deadline; >=10 seconds
remaining before release. Record monotonic receipt time plus UTC. Expiry,
wall-clock rollback or a >2-second divergence between wall elapsed time and
monotonic elapsed time before release aborts. Do not trust HTTP Date for clocks.
Monotonic freshness does not survive process restart: pre-release recovery closes
the slot rather than re-signing. Token-chain time bounds are checked as well;
local wall expiry alone never proves an already released authorization unspent.

Bounds: discovery 32 MiB, unsigned request 256 KiB, paid response 1 MiB, encoded
challenge/receipt header 32 KiB each, decoded header 24 KiB, offers 16, total
response headers 64 KiB, JSON depth 32. Overflow/truncation is explicit failure,
not a valid prefix. Reject compressed bodies in this v1 path. Connect timeout
5 seconds, total per-HTTP-request timeout 30 seconds. Only unpaid GET discovery
may retry twice; the unsigned challenge POST is not automatically repeated.

## 4. Persistence and concurrency

Use the architecture's local SQLite authority with foreign keys,
`synchronous=FULL`, `BEGIN IMMEDIATE` and schema-version checks. Verify settings
on every connection; store on a supported local durable filesystem, not shared
network storage. Do not hold a DB transaction open during network I/O.

Minimum relations and constraints:

| Relation | Required keys/constraints |
|---|---|
| wallet registry | unique `(chain_id, authorizer)`, immutable ledger ID/path registration, enabled/frozen flag, registered acquisition/budget epochs |
| purchases | primary `logical_purchase_id`; immutable context/request/intent hashes after binding; state, monotonically increasing row version; zero-or-one attempt |
| reservations | unique purchase; amount and budget references; RESERVED/CONSUMED/RELEASED state; each disposition once |
| authorizations | unique purchase; UNIQUE `(chain_id,token,authorizer,nonce)` across all epochs/runs; safe full fields/digests; no secret columns |
| attempts | UNIQUE purchase and attempt ID; authorization fingerprint, header digest, dispatch owner and commit event |
| settlement bindings | UNIQUE `(chain_id,tx_hash,authorization_log_index)` and corresponding transfer-log allocation; immutable purchase ownership |
| observations/artifacts | content hash, type, size, safe path, capture time, completeness/redaction and provenance; no overwrite |
| events | unique sequence within ledger; previous hash, state/event references; append-only; event/state/budget changes committed together |

SQLite INTEGER is signed 64-bit: do not store general uint256 amounts there or
sum TEXT using SQL numeric coercion. Persist validated canonical decimal TEXT
and perform arbitrary-precision arithmetic under the transaction. Numeric IDs
used as SQLite counters are separately bounded and fail before overflow.

For each budget bucket: `consumed_atomic + reserved_atomic <= cap_atomic`.
Reserve atomically across run and wallet-epoch buckets; all checks pass or none
change. UNKNOWN retains the full reservation, including across calendar/epoch
rollovers. An unresolved authorization cannot be escaped by opening another
budget epoch; the wallet is frozen for new signing until uncertainty is resolved.
SETTLED moves reserved to consumed exactly once, including paid-but-useless or
lost delivery. FAILED_FINAL releases reserved only after its no-exposure proof.
Refunds/balance changes do not automatically restore an acquisition budget.

Many workers may submit proposals, but **one payment coordinator per wallet**
owns signing/release under an OS lifetime lock and a non-reused process/session
identity. Workers cannot access signatures. A second coordinator fails closed.
No time-expiring lease may hand signing to a new process while the old one can
resume. Recovery requires confirmed termination of the old owner; mere timeout
or a PID without process identity is not proof. Same-process tasks additionally
serialize dispatcher use; only the CAS winner can invoke the one-shot transport.
No durable job queue may redeliver signed requests.

Store artifacts with create-if-absent, verify existing identical bytes, flush file
and directory, then commit DB references. Interrupted orphan files have no
authority. Missing referenced artifacts freeze affected payments; do not infer
state from the remaining files. Keep DB files, journal/WAL, snapshots and event
history owner-only. The registered ledger path cannot be redirected using `--out`.

Missing/corrupt history, unsupported migrations, inability to confirm durability,
or lock failure blocks signing. First-use ledger provisioning is explicit;
runtime code cannot silently create a replacement. Restoring an older backup is
not normal restart: freeze the wallet and reconcile against an independently
retained high-watermark/checkpoint. If rollback cannot be excluded, keep it
frozen. Hash chains cannot detect a consistently rolled-back database without
an external checkpoint. Restored machines may not reuse a wallet automatically.

## 5. State transition contract

Only listed transitions exist. Each uses expected state AND row version, records
a reason code, and atomically updates its event/budget references. A repeated
identical terminal reconciliation is a no-op, not a new spend/accounting event.

| State | Legal successor | Additional guard |
|---|---|---|
| UNINITIALIZED | DISCOVERED / FAILED_FINAL | Unique registered slot and valid selection, or pre-release refusal |
| DISCOVERED | CHALLENGE_RECEIVED / FAILED_FINAL | Bound immutable unsigned request and one captured 402 |
| CHALLENGE_RECEIVED | CHALLENGE_VALIDATED / FAILED_FINAL | Complete validation, canonical intent, atomic reservation |
| CHALLENGE_VALIDATED | AUTHORIZATION_CREATED / FAILED_FINAL | Reserved nonce and valid recovered signature, or unreleased abort |
| AUTHORIZATION_CREATED | BROADCAST_ATTEMPTED / FAILED_FINAL | Fresh bounds; all hashes and ownership match; durable attempt commit |
| BROADCAST_ATTEMPTED | SETTLEMENT_UNKNOWN / SETTLED / FAILED_FINAL | No second send; terminal successors require evidence in section 6 |
| SETTLEMENT_UNKNOWN | SETTLED / FAILED_FINAL | Read-only evidence; unresolved polling appends observations without changing state |
| SETTLED | none | Matching finalized token transfer; receipt delivery may still be absent |
| FAILED_FINAL | none | Proven absence of remaining exposure for this slot; never implicit retry |

An UNINITIALIZED row is real durable state, not permission to reinitialize a
missing row after payment. Unknown enum/missing required fields is corruption.
Generic state setters, terminal-to-ready transitions, force flags and "reset
payment" commands are forbidden. DRY_RUN is an immutable mode, not a state
transition shortcut; it cannot issue a dispatch permit or share a test signature
with live execution. Existing legacy JSON is import-only and never authorizes
release. Legacy ATTEMPTED/AMBIGUOUS/claimed-SETTLED is quarantined for evidence
reconciliation; missing nonce/request bindings freeze that wallet.

Terminal means the same purchase cannot perform another payment. It does not
mean records can be removed. Later conflicting evidence appends an INCIDENT,
freezes the wallet and flags the old result disputed; it never rewrites history
or frees the budget silently. SETTLEMENT_UNKNOWN is explicitly nonterminal.

## 6. What proves settlement or final failure

### 6.1 SETTLED

Require accepted observations on the pinned chain establishing all of:

* Receipt transaction/hash belongs to this network and canonical block; receipt
  status is 1; receipt block is at/below the accepted finalized head. Verify hash
  identity/ancestry, not just numeric height. Pending/included alone is unknown.
* Logs emitted by the pinned token contain our exact
  `AuthorizationUsed(authorizer,nonce)` and exact `Transfer(from,to,value)` in
  the same transaction. Bind one authorization to its actual transfer; ambiguous
  batched events require decoded call/trace evidence or remain UNKNOWN.
* Authorizer, payee, token and atomic value equal the authorization/intent;
  event indexes are not already allocated to another purchase. Facilitator's
  transaction `from` is not substituted for the token authorizer.
* Raw safe RPC observations, block references, log decoding version and
  matching predicates are persisted before the SETTLED transition commits.

Raw PAYMENT-RESPONSE/X-TELEGRAPH-RECEIPT, success booleans, tx hashes, balance
changes, provider prose, explorer screenshots and `authorizationState=true`
alone prove none of these. Contradictory headers are recorded as claims; a valid
independent chain observation may still establish payment. Never use a provider
URL to obtain a supposedly authoritative receipt or explorer link.

### 6.2 FAILED_FINAL

Before release: there is no durable attempt, the coordinator remains exclusively
owned or is confirmed dead, and the trusted send path cannot have released a
signature. Close with a specific refusal/abort reason. If evidence of leakage or
possible release contradicts that premise, freeze for incident reconciliation;
do not claim an unspent failure.

After a durable attempt: accepted finalized chain evidence must establish either
(a) chain timestamp at/after validBefore and unused authorization state, or
(b) a matching finalized cancellation plus checks excluding an earlier transfer.
Include the scan range starting at the captured pre-release block. Incomplete
logs/state, used-but-unexplained nonce, pruned RPC, inconsistent heads or local
expiry alone leaves UNKNOWN. A reverted tx does not invalidate an authorization
that could still settle in a different tx. This client never submits cancellation.

### 6.3 Lost tx hash / hostile RPC / reorg

With no hash, search bounded token logs for the persisted authorizer/nonce from
pre-release block through accepted finalized head. Query nonce state at an
explicit recorded block; record scanned ranges, pagination and completeness.
An empty result after timeout or an incompletely scanned range is not absence.
Each reconciliation invocation permits at most 20 read-only RPC calls, 5 seconds
per call, 60 seconds total and 1,000 blocks per log query; persist a cursor, and
stop UNKNOWN on exhaustion. A new invocation continues the cursor without any
payment action. A provider's request to "retry payment" has no authority.

Validate RPC ID, result/error exclusivity, types, chain identity, block/hash
relationships and log inclusion consistently. A malformed or disagreeing RPC
observation never changes monetary state. Keep the architecture's explicit
trusted-chain-observer assumption: this client is not a consensus/light client.
A coherent lie from every configured chain observer cannot be disproved from
their JSON alone. With no accepted trusted chain observation, the state remains
UNKNOWN; schema validation or agreement between untrusted endpoints is not a
cryptographic proof. Tests use controllable chain fixtures, not a claim of
Byzantine-RPC tolerance. Upgraded/malicious token semantics and host compromise
are likewise outside the at-most-once token guarantee and must freeze live use
when detected. Finality contradictions/reorgs after a terminal record create an
incident and wallet freeze; no replacement transaction is issued.

## 7. Crash cut points and retry table

| Failure injection point | Recovery result | Paid submissions after recovery |
|---|---|---|
| Before/after discovery or challenge persistence | Close unreleased slot FAILED_FINAL | 0 |
| Reservation committed; nonce not yet committed | FAILED_FINAL, release reservation once | 0 |
| Nonce committed, signing incomplete or returned only in memory | Keep nonce permanently allocated; confirmed owner death permits unreleased FAILED_FINAL | 0 |
| Authorization safe record committed; attempt not committed | Same unreleased-abort rule; never recreate signature | 0 |
| Attempt commit failed with uncertain acknowledgement | Read durable DB under recovery lock; attempted -> UNKNOWN, otherwise unreleased abort | 0 |
| Attempt committed, before socket write | UNKNOWN; reservation retained until chain no-exposure proof | 0 |
| Header partially/fully sent; disconnect/timeout | UNKNOWN; may already have settled | 0 |
| Server settled, response lost | UNKNOWN -> SETTLED only through lookup | 0 |
| Body received, evidence persistence fails | Delivery incomplete; payment UNKNOWN until reconciliation | 0 |
| Settlement observation persisted, terminal DB commit fails | Reapply the evidence idempotently under CAS; account once | 0 |
| SETTLED committed, report/export fails | Regenerate only derived exports from immutable records | 0 |

After release, 200/402/429/500, Retry-After, missing receipt, provider error and
`settlement_pending` all permit only read-only lookup. HTTP failure never means
unpaid. Even if replay of a fixed nonce could not double-spend under a trusted
token's semantics, this version still does not resend: no retained signature and
no retry transition exist. A future exception requires a separately reviewed
contract, not a library retry option or a human "try again" click.

## 8. Evidence, secrets and output boundary

Preserve typed artifacts and fingerprints from request through attempt, receipt
observation, chain reconciliation and delivery; link each to purchase/context.
Header lists preserve order/multiplicity for inspection, while display fields
come from strict validated projections. Safe receipt text is a claim until
verified. Validate header values, not just header names: an allowed header can
contain a signature, private URL, HTML or attacker-controlled instructions.

Payment keys never cross into request builders, test workers or provider-output
parsers. The signature exists only in the signer/dispatcher; object repr, str,
serialization, exception handling, debug HTTP tracing and CLI output exclude it.
Do not expose a recursive dataclass serializer for signed objects. Disable core
dumps for the signer and enforce the architecture's secret-free child environment.
Managed-runtime memory cannot promise perfect zeroization; losing the host/key
process is outside this software-only guarantee.

Before any persistence/export, detect echoes of known signatures/header values
(plain, JSON-escaped, hex and base64 encodings). Reject such a delivery and keep
only a safe incident record. Do not save the secret-bearing original to an
"evidence" file. A redacted derivative has its own hash and
`capture_status=REDACTED_SECRET`, with no claim that original bytes are available
for verification. This is a deliberate completeness failure, never patched by
invented bytes. The nonce, addresses and transaction IDs remain public metadata.
Unrecognized arbitrary encodings cannot be guaranteed detectable; narrow strict
export schemas and exclusion of raw provider text from routine logs are primary
controls. Public raw response export is disabled unless its bounded content has
passed the explicit capture/export policy; no blanket secret-safety claim.

Public event logs contain enumerated reason codes, safe IDs, times and numeric
facts, not raw `str(exception)`, headers, environment dumps or provider text.
Provider text is data in a separate bounded artifact, never a log format string
or runnable markup. Escape HTML/ANSI/control characters in reports. Explorer
URLs come only from profile+validated tx hash. Record signer provenance honestly;
an env-selected wallet must not be labelled throwaway/unfunded without evidence.

Require every payment-node artifact to resolve, hash-match and share the same
purchase/request/authorization context. Check graph structure and semantics;
ignore metadata such as `paid=true` unless derived from validated records.
Deleted/swapped/truncated/cross-run evidence fails validation. Counts alone cannot
replace ID-set equality. Content addressing is append-only and not authenticity:
compare an independently retained root/high-watermark to detect complete resealing
or rollback. Offline status is RECORDS_CONSISTENT, never live chain finality.
Mark current settlement observation, recorded execution and independent rerun as
distinct evidence capabilities. No receipt authenticates the response body.

Provider SAFE/PASS/MERGE, refund/receipt claims, or a valid payment cannot enter
the verdict input type. Only candidate records leave this boundary; the frozen
trusted-oracle BASE/HEAD contract remains required for admissibility. Receipt
loss does not erase an independently reproduced defect; useless output does not
erase a real charge. Display both facts separately.

## 9. Required acceptance suite and stop rule

Implement the 20 `test_ps_tXX_*` threat cases in THREAT_MODEL plus the shared
canonical-vector, exhaustive-transition, race and crash assertions specified
there. Use fake transports and RPCs with counted signature/header release;
fault-inject DB commits/fsync and every tabled crash point. Real funded tests are
not needed to establish these guards. A test skip is not a passing acceptance.

No live switch may be enabled until every item in
`FABLE_PAYMENT_IMPLEMENTATION_CONTRACT` passes. Any identity, durability,
budget, clock, protocol or trusted-observation uncertainty fails closed. It
never permits filling missing fields, reducing finality, resetting state,
searching unrelated wallets, or interpreting this specification as spending
authority. The present task ends with these documents; implementation is a
separate task.
