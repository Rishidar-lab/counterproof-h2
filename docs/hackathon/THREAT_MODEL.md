# Counterproof payment/evidence adversarial threat model

Contract: `cp-payment-safety-v1`. Date: 2026-10-26 UTC.
Implementation inspected at `a96eff5a56d7641c00237fb8a9bd387ee523f14e`.
Normative mechanics: [PAYMENT_SAFETY.md](PAYMENT_SAFETY.md).
Parent contract: [ARCHITECTURE_SPEC.md](ARCHITECTURE_SPEC.md).
Submission boundary: [TELEGRAPH_REQUIREMENTS.md](TELEGRAPH_REQUIREMENTS.md).

This is a pre-implementation attack/test design, not a claim that these attacks
were executed or their mitigations already pass. No implementation changes,
tests, signing, paid calls or live protocol probes were performed in this pass.

## Scope and evidence of present gaps

Only the three specified hackathon documents, payment/discovery/signing/receipt
source, the CLI payment handler and payment unit tests were read. Source
inspection supports these observations (interpretation, not live exploitation):

| Source | Observed gap addressed by this contract |
|---|---|
| `src/counterproof/procurement/telegraph/discovery.py`, `routing.py` | Catalogue ID coercion and route construction are not a strict origin/schema/freshness boundary |
| `src/counterproof/procurement/telegraph/challenge.py` | Coercive field parsing, any integer version, optional resource, mutable nested dictionaries |
| `src/counterproof/procurement/telegraph/spend_policy.py` | Per-call quote check without durable aggregate reservations; actual resource argument not directly pinned; precision rounded down |
| `src/counterproof/procurement/telegraph/payer/eip3009.py` | Nonce generated per call, not durably allocated; timeout zero falls back to a default; negative timeout is not explicitly rejected |
| `src/counterproof/procurement/telegraph/payer/exact_evm.py` | Challenge digest omits timeout, token domain not checked on-chain, explicit transfer method overwritten, exported nonce only hashed, signed-object repr not redacted |
| `src/counterproof/procurement/telegraph/payment_machine.py` | Nontransactional JSON file and unrestricted backward setters; no request-bound concurrency control |
| `src/counterproof/procurement/telegraph/adapter.py` | `_paid` is per object and not composed with persistent state; gate fields remain mutable; injected payer path has no chain proof |
| `src/counterproof/procurement/telegraph/http.py` | Redirect refusal exists; oversized bodies are silently truncated; ambient urllib proxy/origin constraints are not explicitly controlled |
| `src/counterproof/procurement/telegraph/binding.py` | Unvalidated receipt strings and duplicate headers collapsed to dict; body hashes check bytes but not receipt truth/context completeness |
| `src/counterproof/cli.py::cmd_telegraph_probe` | Broadcast refused; state path is inside a per-run folder; exception strings printed; any displayed signer labelled throwaway/unfunded |

Inspected tests: `tests/unit/test_telegraph_payment_machine.py`,
`test_telegraph_spend_policy.py`, `test_telegraph_signer.py`, and
`test_telegraph_adapter.py`. They contain useful existing guards and synthetic
receipts, not a test of durable integrated live settlement. In particular, the
current nonce test expects repeated prepare calls to allocate different nonces;
the future low-level nonce generator may still be tested that way, but the
purchase coordinator must refuse a second authorization for the same slot.

## Threat assumptions and test conventions

Catalogue entries, 402s, paid bodies, receipt headers, RPC results and all remote
failure messages may be stale, malicious or inconsistent. Candidate outputs can
contain executable code and signing-material echoes. Workers can race, pause,
crash and restart at any point. A malicious response can be valid JSON with a
correctly shaped but false transaction hash.

Trusted prerequisites are the local control process/OS, operator-issued policy
and acquisition identities, durable ledger and an explicitly accepted chain
observer/token implementation. Structural checks cannot defeat a coherently
lying trusted RPC, malicious token upgrade or a compromised signer host. Such a
trust loss freezes use; do not claim Byzantine consensus verification. An
untrusted provider cannot select or replace these trust anchors. Root hashes
need an independently retained copy to expose wholesale resealing/rollback.

Tests below are required future acceptance cases. Use a fake resource server,
signer-call counter, actual local test signing only when needed, fake RPC chain
view, injected clock, durable test SQLite and a counted payment-header transport.
`sign_count`, `paid_send_count` and `consumed/reserved` are observed counters,
not values returned by the malicious provider. Read-only RPC calls do not count
as paid submissions. Baseline positive fixtures must also complete, so blanket
refusal cannot masquerade as successful implementation.

## T01 — challenge substitution

- **Attack/failure:** Swap a valid 402 from another request, alter selected offer,
  resource, nested `extra`, timeout or body after validation; use duplicate keys
  or multiple headers to make components parse different quotes.
- **Invariant:** The signer and dispatcher consume exactly the approved
  request/challenge/intent fingerprints; no mutable projection is authoritative.
- **Prevention:** Strict V2 parsing, one challenge header, one unambiguous supported
  offer, exact raw+semantic fingerprints, immutable bytes and pre-send recheck.
- **Detection:** Fingerprint/resource/selection mismatch yields
  `CHALLENGE_BINDING_MISMATCH`; malformed/ambiguous inputs yield `PROTOCOL_INVALID`.
- **Recovery behavior:** Before release, fail the slot with zero sends; after a
  durable attempt, freeze UNKNOWN and reconcile, never acquire a replacement quote.
- **Test required:** `test_ps_t01_challenge_binding` mutates every bound field,
  including timeout and nested objects, swaps two requests' challenges and adds
  duplicate JSON keys/headers. Each is rejected before release; late mutations
  yield `paid_send_count=0` even if signing already completed.

## T02 — recipient substitution

- **Attack/failure:** Put an attacker payee in discovery/402, substitute one after
  signing approval, or return a genuine transfer to another recipient as proof.
- **Invariant:** Profile, approved intent, signed message and settled transfer
  contain the same validated recipient bytes.
- **Prevention:** Recipient is independently pinned by profile/route; discovery
  and challenge cannot update it. Signer rechecks against immutable approval.
- **Detection:** Payee mismatch at validation/recovery/log decoding; incorrect
  address size, zero address or mixed-case checksum fails parsing.
- **Recovery behavior:** Pre-release refusal; post-release claimed mismatching
  receipt stays UNKNOWN, retaining the original reservation.
- **Test required:** `test_ps_t02_recipient_binding` substitutes the payee at
  each boundary. Assert zero sends on pre-release substitutions and no SETTLED
  from a valid unrelated recipient transfer. Valid normalized addresses pass.

## T03 — token substitution

- **Attack/failure:** Supply a lookalike USDC address, bridged asset, fake decimals,
  different domain, explicit Permit2 method, or receipt logs from a fake token.
- **Invariant:** Only the pinned chain/token/domain/method may be authorized or
  used as settlement evidence.
- **Prevention:** Exact address comparison, code/decimals/domain preflight,
  EIP-3009-only method validation and log emitter checks. Never overwrite an
  incompatible transfer method to make a quote appear supported.
- **Detection:** `TOKEN_MISMATCH`, `DOMAIN_MISMATCH` or `METHOD_UNSUPPORTED`;
  token upgrade/changed semantics suspends the profile for review.
- **Recovery behavior:** Zero release on mismatch; unrelated token receipts
  never close an uncertain original payment.
- **Test required:** `test_ps_t03_token_binding` crosses token/decimal/domain/
  transfer-method variants and wrong-emitter matching logs. All fail the
  relevant gate; a pinned EIP-3009 positive fixture remains usable.

## T04 — chain substitution

- **Attack/failure:** Present another CAIP-2 network, leading-zero chain alias,
  wrong RPC chain, or the same tx hash on another network.
- **Invariant:** Profile network, canonical chain ID, EIP-712 domain, ledger
  namespace, RPC observations and transaction identity agree exactly.
- **Prevention:** Explicit chain selection; strict canonical parsing; no automatic
  network fallback; chain-qualified transaction/event identifiers.
- **Detection:** Any chain contradiction fails preflight or receipt matching.
  A server's human-readable "Base" label has no authority.
- **Recovery behavior:** Abort before release; UNKNOWN/frozen wallet afterward
  until the configured chain can be observed correctly.
- **Test required:** `test_ps_t04_chain_binding` exercises 84532/8453 mismatches
  at each boundary and a same-hash wrong-chain receipt. Assert no cross-chain
  signature release or settlement acceptance.

## T05 — amount manipulation

- **Attack/failure:** Negative/zero/float/exponent/Unicode/overflow amount,
  decimal-versus-atomic confusion, lowering precision, or multiple purchases
  independently passing a ceiling while overspending the shared budget.
- **Invariant:** Exact positive uint256 atomic amount is signed; all reservations
  and consumed spend fit every applicable budget without rounding/coercion.
- **Prevention:** Canonical ASCII integer grammar, arbitrary-precision arithmetic,
  validated decimal TEXT storage and atomic multi-bucket reservations.
- **Detection:** `AMOUNT_INVALID`, `PRICE_LIMIT`, `BUDGET_EXHAUSTED`, or mismatch
  between authorization and transfer value.
- **Recovery behavior:** Zero sends on failed reservation/validation. UNKNOWN
  retains its amount; actual payment for useless output remains consumed.
- **Test required:** `test_ps_t05_amount_and_budget` covers -1, 0, true, 1.0,
  `1e4`, `01`, non-ASCII digits, `2^256`, >2^53 exact values and cap+1. Race
  different slots against one remaining quote-sized budget: <=1 succeeds.

## T06 — replay

- **Attack/failure:** Redeliver an HTTP job, repeat CLI invocation, copy an output
  directory, reuse a receipt or resubmit the same signed authorization.
- **Invariant:** One logical slot produces <=1 authorization and <=1 paid send;
  the same chain authorization/transfer is attributed and charged once.
- **Prevention:** Stable slot ID, unique nonce/attempt/log bindings and no signed
  job retry. Token nonce consumption is additional protection, not retry policy.
- **Detection:** Existing slot lookup returns its current state; identical
  evidence is idempotent; conflicting content raises `INTENT_CONFLICT`.
- **Recovery behavior:** Return recorded status and reconcile only; no new nonce,
  provider or epoch is invented to get past the duplicate guard.
- **Test required:** `test_ps_t06_replay` redelivers the job before/after settlement
  and across fresh adapter instances/processes/output paths; count <=1 send and
  one budget consumption. Even supplied proof of nonce use does not enable resend.

## T07 — nonce reuse

- **Attack/failure:** RNG collision, caller-controlled nonce, repeated prepare,
  backup rollback or worker race allocates the same nonce to two purchases.
- **Invariant:** `(chain, token, authorizer, nonce)` is unique across the wallet's
  retained history; a purchase's nonce never changes.
- **Prevention:** Ledger allocation before signing; UNIQUE constraint; production
  callers cannot set nonce; retain raw nonce and permanent allocation history.
  Require an accepted on-chain unused-state observation before signing and
  exclusive custody of this wallet key.
- **Detection:** Collision fails the transaction before the second signature;
  missing history triggers wallet freeze, not initialization.
- **Recovery behavior:** Fail the colliding slot without repeatedly generating
  replacements; owner must investigate RNG/history. Existing exposure stays held.
- **Test required:** `test_ps_t07_nonce_uniqueness` forces identical RNG outputs
  for two slots and repeats one slot; assert no second authorization, no nonce
  replacement and no additional payment. Test registry/backup mismatch refusal;
  a chain-used nonce or unavailable nonce-state observation produces zero signs.

## T08 — stale authorization

- **Attack/failure:** Reuse a cached challenge, resume after expiry, stretch timeout,
  inject zero/negative timeout or move the local wall clock backward.
- **Invariant:** Authorization/release stays inside the original bounded window;
  restarting cannot refresh it; local expiry does not prove no on-chain spend.
- **Prevention:** Original receipt timestamp and monotonic clock; <=60-second
  challenge TTL, >=10 seconds at release, <=120-second signing bound, positive
  timeout and token time checks. Recovered pre-release signatures are not recreated.
- **Detection:** `STALE_CHALLENGE`, `AUTHORIZATION_EXPIRED`, `CLOCK_UNTRUSTED`
  or invalid timeout; immutable fingerprint exposes deadline edits.
- **Recovery behavior:** Pre-release FAILED_FINAL; post-release UNKNOWN until
  accepted finalized chain-time/nonce evidence proves failure or settlement.
- **Test required:** `test_ps_t08_freshness` moves injected clocks across each
  boundary, changes timeout, and restarts. No stale send; local expiry with a
  delayed/unknown chain cannot release the reservation.

## T09 — repeated payment after timeout

- **Attack/failure:** Timeout handler, worker queue, user retry button or
  `Retry-After` response creates another payment with a fresh nonce.
- **Invariant:** A timeout after attempt commit cannot cause another sign/send.
- **Prevention:** Commit-before-send, no automatic HTTP/job retries, terminal/
  uncertain states unreachable from signing, durable logical identity.
- **Detection:** `SETTLEMENT_UNKNOWN` and retained reservation; attempted-state
  retry emits a safe refusal instead of calling the signer/transport.
- **Recovery behavior:** Read-only lookup only; operator review is not a force
  reset and does not itself establish no spend.
- **Test required:** `test_ps_t09_timeout_no_retry` times out at connect/write/read
  after attempt commit, then retries from threads/processes/CLI. For each,
  aggregate `paid_send_count<=1`; no additional nonce/signature is created.

## T10 — RPC timeout after successful broadcast

- **Attack/failure:** The transfer succeeded, but receipt lookup times out and
  application code treats lookup failure as transaction failure.
- **Invariant:** RPC availability is not evidence of nonpayment.
- **Prevention:** Separate submission, observation and settlement states; RPC
  errors do not release reservations or create a retry transition.
- **Detection:** UNKNOWN with RPC timeout observation; simulated ledger shows
  an actual transfer despite the unavailable receipt response.
- **Recovery behavior:** Bounded read-only reconciliation later consumes the
  existing reservation exactly once when accepted final evidence arrives.
- **Test required:** `test_ps_t10_rpc_timeout_after_settlement` settles in the
  fake chain, fails initial RPC calls, then returns matching finalized evidence.
  Assert UNKNOWN -> SETTLED with one send, no budget release and one consumption.

## T11 — broadcast accepted but response lost

- **Attack/failure:** The resource server accepted the signature or facilitator
  broadcast, but neither response body nor transaction hash reaches the client.
- **Invariant:** Missing body/hash cannot mean no payment or authorize replacement.
- **Prevention:** Persist raw authorization nonce and pre-release block before
  releasing the header; maintain delivery independently from settlement.
- **Detection:** Missing delivery and UNKNOWN payment; matching token nonce logs
  can identify the transaction without trusting a returned hash.
- **Recovery behavior:** Search bounded canonical logs and nonce state. Keep
  UNKNOWN if history is incomplete. SETTLED can coexist with delivery MISSING.
- **Test required:** `test_ps_t11_lost_response_nonce_lookup` drops the response
  after fake settlement and recovers only by nonce/log lookup; assert one send,
  settled amount counted, no fabricated body, and no satisfied candidate slot.

## T12 — receipt spoofing

- **Attack/failure:** Return `success=true`, an unrelated real tx, fabricated
  PAYMENT-RESPONSE, duplicate receipt headers, fake emitter logs, or canceled
  nonce state as if it proved transfer.
- **Invariant:** SETTLED requires accepted finalized chain evidence binding the
  exact authorization to its exact token transfer; headers alone cannot do it.
- **Prevention:** Strict bounded parsing, chain-qualified identity, receipt status/
  canonicality/finality checks, emitter/authorizer/nonce/payee/value matching,
  unique log attribution and ambiguous-batch refusal.
- **Detection:** Receipt matching predicate fails; even a syntactically valid
  receipt remains an unverified claim. Inconsistent RPC observations fail closed.
- **Recovery behavior:** Retain UNKNOWN and budget; read-only lookup may establish
  the real payment independently. Reverted tx alone is not FAILED_FINAL.
- **Test required:** `test_ps_t12_receipt_spoofing` mutates each matching field,
  uses unfinalized/orphaned blocks and ambiguous batched logs, and returns
  used/canceled nonce without matching transfer. None reaches SETTLED; a complete
  matching finalized fixture does. RPC coherent-lie resistance is not claimed.

## T13 — malicious provider output

- **Attack/failure:** Output demands a new payment, supplies executable code,
  fabricates a verdict/provider ID/receipt, embeds prompt injection or returns
  invalid/truncated content after a legitimate charge.
- **Invariant:** Provider content cannot call payment functions, change policy or
  directly produce SAFE/PASS/MERGE. Settled cost survives delivery failure.
- **Prevention:** Separate parser/candidate-only output type; no signer/ledger
  access; strict bounded schema and trusted-oracle reproduction admission.
- **Detection:** Reject authority-bearing fields from trusted projections;
  record malformed/unsupported candidate disposition and delivery completeness.
- **Recovery behavior:** Preserve safe candidate evidence only; unresolved
  required verification HOLDs. No automatic repurchase or phantom refund.
- **Test required:** `test_ps_t13_provider_output_authority` injects approval,
  retry and wallet instructions plus malformed/oversize bodies. Assert no added
  sign/send, no approval evidence, correct settled cost and explicit disposition.

## T14 — evidence tampering

- **Attack/failure:** Edit/delete/swap receipt or request bytes, forge `paid=true`,
  attach another run's authorization, traverse artifact paths, truncate a ledger
  or replace every artifact with a consistently resealed forgery.
- **Invariant:** Every admitted record resolves to exact bytes, consistent
  identities and legal events; structure-only integrity is not authenticity.
- **Prevention:** Write-once content artifacts, safe path resolution, fingerprint
  links, event chain, ID-set completeness and external root/high-watermark.
- **Detection:** Missing/hash/context/transition/path/root mismatch fails evidence
  verification. Whole-history resealing is caught against an external retained
  root; without one, do not claim the rewrite can be detected.
- **Recovery behavior:** Freeze affected wallet/evidence admission, recover from
  authenticated retained records and chain observations; never reconstruct a
  favorable transcript or reissue payment to "repair evidence".
- **Test required:** `test_ps_t14_evidence_integrity` performs each mutation and
  verifies failure. A resealed forgery compared with the original external root
  fails; without external authenticity it cannot receive an authenticity label.

## T15 — race conditions

- **Attack/failure:** Budget checks race, a config/quote mutates between check and
  use, or a stalled signing owner resumes after a lease-based takeover.
- **Invariant:** Only a fresh owner with a committed unique attempt may send;
  immutable bindings and shared budget checks hold at the release boundary.
- **Prevention:** SQLite CAS transactions, atomic budgets, deep frozen bytes,
  lifetime owner lock, serialized local dispatcher and no timed signing takeover.
- **Detection:** Losers receive lock/version/conflict errors; changed fingerprints
  stop dispatch; a merely paused owner does not qualify as dead.
- **Recovery behavior:** Reconcile after confirmed owner death. Do not allocate
  another signature to cure contention; retain ambiguous reservations.
- **Test required:** `test_ps_t15_release_races` pauses at each pre-send boundary,
  changes inputs and runs competing budget writers. Resume a stale owner after
  a failed takeover: <=1 send and no budget overshoot, with mutation sending zero.

## T16 — concurrent workers purchasing the same request

- **Attack/failure:** Multiple workers/adapters process the same patch slot under
  different run IDs, output folders, provider choices or profile versions.
- **Invariant:** Slot identity is stable; concurrency cannot produce additional
  authorizations, reservations or paid submissions.
- **Prevention:** Registered slot identity excludes those bypass fields; unique
  purchase/nonce/attempt rows; single wallet dispatcher, immutable intent binding.
- **Detection:** Same intent attaches to existing status; different bytes produce
  INTENT_CONFLICT, never a new nonce or slot.
- **Recovery behavior:** Workers observe existing state; no waiting-worker takeover
  can recreate a spent/uncertain authorization.
- **Test required:** `test_ps_t16_concurrent_same_slot` starts 64 proposals against
  one ledger with a barrier, including fresh adapter instances and output paths.
  Successful no-fault case has exactly one sign/send/reservation/consumption;
  conflicting variants have <=1 send and deterministic conflict outcomes.

## T17 — process crash during payment

- **Attack/failure:** Kill the coordinator before/after nonce allocation, signing,
  attempt commit, socket write, response persistence or settlement commit; simulate
  disk-full/fsync failure, uncertain commit acknowledgement and old backup restore.
- **Invariant:** No crash produces a path that both forgets release and permits
  another payment; state/events/budget transitions remain atomic.
- **Prevention:** Durability before side effect, no persisted signature, unique
  attempt, confirmed owner death and explicit restore/rollback freeze.
- **Detection:** Recovery examines durable events and artifact references, never
  assumes that absence of a response proves absence of send.
- **Recovery behavior:** Before durable attempt: unreleased abort, nonce retained.
  After attempt: UNKNOWN with reservation; all restart paths send zero additional
  requests. Ambiguous commit never invokes transport in the original process.
- **Test required:** `test_ps_t17_crash_matrix` injects every cut point in
  PAYMENT_SAFETY section 7 with subprocess kills and storage failures. Verify
  atomic accounting and zero recovery sends; a missing/rolled-back DB freezes.

## T18 — secret leakage

- **Attack/failure:** Leak private key, mnemonic or live authorization through
  signed-object repr/serialization, child environment, HTTP debug, exception,
  core dump or provider echo under an allowed receipt header.
- **Invariant:** Secrets/spend capabilities are never logged, exported, stored
  as evidence or passed into untrusted execution.
- **Prevention:** Signer/dispatcher-only capability, explicit safe projections,
  redacted signed types, disabled core dumps/tracing, scrubbed environment and
  rejection of recognized secret-bearing response bytes before persistence.
- **Detection:** Sentinel scan across stdout/stderr/logs/DB/WAL/artifacts/reports,
  including decoded base64/JSON/hex variants and signed-object repr/str paths.
- **Recovery behavior:** Freeze wallet on a suspected released capability; retain
  no plaintext leak in an incident report. Do not call a leaked-but-unsent
  signature FAILED_FINAL solely because the attempt row is absent.
- **Test required:** `test_ps_t18_secret_noninterference` uses test sentinel keys/
  signatures, forces all exception paths and response echoes, and verifies zero
  sentinel material in persisted/exported data. Raw nonce/address stays available.

## T19 — log leakage and log injection

- **Attack/failure:** Put credentials in RPC URLs/exception strings or control
  characters, fake success rows, HTML/JS and phishing explorer URLs in provider
  metadata, then persist/render them as trusted logs/history.
- **Invariant:** Audit logs use typed safe fields; rendering cannot execute remote
  markup or turn remote text into a payment/verification claim.
- **Prevention:** Enumerated reason codes, bounded validated metadata, secret-free
  endpoint IDs, HTML/ANSI/control escaping, profile-derived explorer links;
  raw provider text never enters routine log lines.
- **Detection:** Schema validation and sentinel/control-character tests; report
  values re-derived from ledger evidence rather than remote labels.
- **Recovery behavior:** Reject/quarantine display data with an explicit record;
  regenerate derived report only, without rewriting original settled facts.
- **Test required:** `test_ps_t19_log_and_display_boundary` injects newlines,
  terminal escapes, script tags and URL credentials on every error/metadata path.
  Assert no secret, executable markup, forged log row or attacker explorer link.

## T20 — testnet/mainnet configuration confusion

- **Attack/failure:** Default or environment overlay silently mixes Sepolia node,
  mainnet token/key, wrong payee/explorer, or old approval after a profile switch.
- **Invariant:** One explicit immutable profile binds all chain/wallet/payment
  fields; defaults cannot enable spending and partial profiles never sign.
- **Prevention:** Separate registered wallets/profiles/ledger namespaces, zero
  default budgets, disabled default broadcast, hashed config and signer-address
  pin; no inherited environment-based chain fallback.
- **Detection:** Cross-profile validation and pre-release fingerprint recheck;
  runtime signer-address mismatch and absent mainnet support are errors.
- **Recovery behavior:** Abort before release; preserve old-chain reservation
  after release and reconcile there. Never migrate an unknown payment to a new
  network or relabel testnet activity as production.
- **Test required:** `test_ps_t20_profile_isolation` crosses each node/token/
  key/payee/RPC/explorer field between profiles and switches profile mid-run.
  Zero invalid sends; valid isolated fake profiles pass; default config signs
  zero times and testnet/mainnet totals remain separate.

## Shared test obligations

For all T01–T20 tests, inspect both monetary state and evidence, not just an
exception message. No trusted observation means no SETTLED label; no complete
local reproduction means no external approval evidence. Include valid controls.

* `test_ps_canonical_vectors`: fixed independent fixtures for request, full
  intent, challenge and authorization fingerprints; JSON key order does not
  change canonical hashes. Every bound semantic-field mutation changes the
  appropriate hash; exact raw whitespace/body mutation changes raw hashes.
  Verify EIP-712 Keccak digest separately from SHA-256 evidence fingerprints.
* `test_ps_transition_matrix`: enumerate every ordered pair of the nine states.
  Only the documented edges with their guards succeed. No-op observation events
  must not become signing transitions. Unknown enum/missing field fails closed.
* `test_ps_failure_finality`: a reverted transaction, local expiry, missing tx,
  HTTP error, used nonce or partial scan alone cannot release the reservation.
  Accepted finalized unused-after-expiry/cancellation evidence can close it once.
* `test_ps_rpc_bounds`: malformed response IDs/types, inconsistent block hashes,
  partial ranges, timeout and exhausted lookup budget leave UNKNOWN without a
  send. Only configured accepted chain observation permits terminal classification.
* `test_ps_evidence_atomicity`: crash between artifact flush, directory flush and
  DB commit; orphan bytes confer no authority and missing referenced bytes fail.
  Reports can be regenerated without payment; completed bundles are never edited.
* `test_ps_unknown_wallet_freeze`: unresolved reservations survive restart and
  budget epoch/calendar changes; new signing on that wallet remains blocked.
* `test_ps_reconciliation_idempotence`: repeated concurrent receipt observations
  consume/release once; a later contradictory finalized observation creates a
  wallet-freezing incident without rewriting terminal payment history.

Tests are additions to the relevant existing payment test modules, with new
focused ledger/reconciliation suites as needed. Do not run the real paid adapter
to emulate failure cases or reuse a funded production key. Missing tests,
skipped mandatory cases or unresolved assumptions keep broadcast disabled.

## FABLE_PAYMENT_IMPLEMENTATION_CONTRACT

Every checklist item is an acceptance requirement, not a claim of completion.
Pass requires the named threat test and applicable shared tests, without skips.

- [ ] C01 / T01: Cross-request, duplicate-header/key and post-validation challenge mutations produce zero paid sends.
- [ ] C02 / T02: Profile, authorization and transfer payees match byte-for-byte; substituted recipients cannot settle the slot.
- [ ] C03 / T03: Wrong token/decimals/domain/transfer-method or log emitter is rejected; no incompatible method is overwritten.
- [ ] C04 / T04: Profile, signature, ledger, RPC and receipt chain identities match; cross-chain hashes cannot satisfy payment.
- [ ] C05 / T05: Invalid/overflow amounts fail; exact integer reservations never exceed per-call/run/wallet budgets under contention.
- [ ] C06 / T06: Duplicate jobs, new processes and output paths cannot create a second paid submission or duplicate spend accounting.
- [ ] C07 / T07: Nonce collisions fail before a second signature; chain-used/unknown nonce state cannot sign; each purchase retains one raw nonce across restarts.
- [ ] C08 / T08: Expired/cached/restarted authorizations and clock anomalies cause zero sends; local expiry cannot release post-attempt exposure.
- [ ] C09 / T09: Timeout, Retry-After and HTTP recovery paths create no replacement nonce/signature or paid retry.
- [ ] C10 / T10: RPC timeout after fake successful settlement retains UNKNOWN/reservation, then reconciles with no additional send.
- [ ] C11 / T11: Lost response/hash is recovered by nonce lookup or stays UNKNOWN; no delivered body is fabricated.
- [ ] C12 / T12: SETTLED requires exact accepted finalized token/authorization/transfer evidence; spoofed/partial receipts cannot satisfy it.
- [ ] C13 / T13: Malicious output cannot invoke payments or create approval evidence; paid-but-invalid output remains charged.
- [ ] C14 / T14: Missing/swapped/resealed-against-external-root artifacts fail verification; offline consistency is never labelled live chain proof.
- [ ] C15 / T15: CAS, atomic budgets and exclusive ownership prevent race/stale-owner release; no timed signing takeover exists.
- [ ] C16 / T16: 64 concurrent same-slot proposals produce exactly one sign/send in the valid no-fault case and never more than one under faults.
- [ ] C17 / T17: Every crash/storage cut point preserves atomic state/accounting and permits zero recovery sends; missing/rollback history freezes.
- [ ] C18 / T18: Test keys/signatures/payment headers and supported encoded echoes are absent from all persisted/exported/logged surfaces.
- [ ] C19 / T19: Logs/rendered history cannot leak credential URLs, execute provider markup, inject rows or use attacker-controlled explorer links.
- [ ] C20 / T20: Mixed/incomplete network profiles never sign; defaults disable spending and network totals/labels remain separate.
