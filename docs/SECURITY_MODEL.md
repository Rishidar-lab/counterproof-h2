# Security model — Counterproof Season II purchase path

Scope: the *new* procurement path (`counterproof procure`, `ledger.py`,
`paid.py`, `settlement.py`, `service.py`, `procure.py`) and its evidence bundle.
The pre-existing sandbox/verifier boundary is documented in
[../SECURITY.md](../SECURITY.md) and is unchanged.

Nothing below is claimed to be audited. Each row states what is *enforced in code
and covered by a test*, what is merely *checked*, and what is explicitly unknown.

---

## 1. Spend protection (who can lose money, and how)

| Control | Enforced by | Failure behaviour |
|---|---|---|
| Default is "no spend" | `counterproof procure` is a dry run unless `--live` is passed | nothing is sent |
| Second independent opt-in | `--live` additionally requires `COUNTERPROOF_ENABLE_REAL_PURCHASE=true` | run ends `INCONCLUSIVE`, exit 10, no send |
| Per-call ceiling | `profile.per_call_cap_usdc` → validated against the *challenged* amount | `ValidationError`, no signature |
| Wallet-epoch ceiling | SQLite reservation under `BEGIN IMMEDIATE`, `consumed + reserved + new <= cap` | `BudgetExceeded`, no signature |
| Unsettled money is still spent money | reservations are `RESERVED` until chain evidence moves them to `CONSUMED`; `RELEASED` only on a proven pre-release abort | a lost settlement cannot silently free budget |
| Payee pinning | `pay_to` is pinned in the profile; a drift is a STOP, never adopted | `ValidationError` naming both addresses |
| Token/chain pinning | same, plus `chain_id == CAIP-2 id` consistency at load | profile load fails |
| Domain pinning | challenge `extra.name/version` must equal the pin | refused before signing |
| Amount is exact | the challenged amount is signed verbatim; no recomputation, no rounding | payer re-checks against the decision |
| Quote freshness | local monotonic TTL (≤60 s, ≤advertised), ≥10 s must remain before release | `CHALLENGE_STALE`, `FAILED_FINAL` |
| No automatic retry | exactly one HTTP submission in `send_paid_once`; no redirect, no library retry | a failure is recorded, never re-sent |

The chain is: *profile pin → validated quote → reserved budget → signed
authorization → durable attempt → one send.*

## 2. Idempotency / at-most-once

- **Logical purchase identity** is a hash of
  `(acquisition_epoch, chain_id, authorizer, repository_id, base_sha, head_sha, slot_id)`.
  It excludes run ids, output directories, quote bytes, provider and policy
  version — so "rerun the same task" hits the same durable row.
- **Re-entry rule**: while no attempt is committed, a new *cycle*
  (re-discovery → re-quote → re-sign) is allowed and recorded
  (`CYCLE_RESTART:`). Once an attempt is committed, a later run with the same
  epoch performs the cycle for evidence but does **not** submit again; a
  deliberate repurchase uses a **new `--epoch`**, which is a new slot.
- **Nonce uniqueness** is a SQLite `UNIQUE(chain, token, authorizer, nonce)`
  constraint across all epochs, allocated before the signature is released.
- **Attempt marker** is committed (`BROADCAST_ATTEMPTED` + `attempt_id`) before the
  socket write, so a crash between commit and send is recoverable as
  `SETTLEMENT_UNKNOWN` rather than "unpaid".
- **Event log** is append-only and hash-linked; `ledger.verify_event_chain()`
  detects a rewritten row, and `doctor` reports it.

Honest limit: this is *at-most-once submission*, not exactly-once delivery, and it
does not attempt to prove the token's semantics against a malicious token.

## 3. Secret handling

* A key never enters git, logs, exceptions, evidence or this documentation.
* Key sources: `--signer-env <VAR>` (default `COUNTERPROOF_PAYER_KEY`) or
  `--signer-file <path outside the repo>`; `~/.secrets/counterproof-h2.sepolia.key`
  is the documented location for the H2 wallet.
* `KeyProvider.__repr__` is redacted; the *derived address* is printed, never the key.
* The **usable signature is deliberately not persisted** — it is a spend
  capability. Stored instead: the non-secret authorization fields, the signed
  payload digest and the `PAYMENT-SIGNATURE` header digest.
* `doctor` prints only the variable *name* / file path plus the derived address.

## 4. Untrusted input isolation

* Provider responses are parsed into a **bounded structure**
  (`intelligence/extract.py`): depth ≤8, ≤256 strings, ≤256 KiB per string,
  at most 16 candidate blocks. Only *fenced python blocks containing `def test`*
  become executable.
* The provider's payload **is arbitrary Python** executed by pytest inside the
  sandbox: it may import stdlib, create files in the snapshot, and spawn
  subprocesses *inside* the sandbox. It cannot choose the interpreter, the argv,
  the working directory, the module path or the policy — those are fixed.
* Execution happens in the existing sandbox: no network, cleared environment,
  read-only host, tmpfs work dir, wall-clock and output caps, and (docker)
  cgroup memory/PID limits.
* Static preflight (`candidates/preflight.py`) is a cheap *pre*-check only; the
  sandbox is the boundary. Obfuscated payloads are demonstrated to pass preflight.
* The provider's `verdict`/`confidence` are recorded and then ignored by the
  decision function (`evidence/jobbundle.derive_verdict` consults only the
  locally produced disposition).

## 5. Chain claims vs chain observation

`settlement.py` distinguishes *claims* from *observations*:

* `PAYMENT-RESPONSE` and `X-TELEGRAPH-RECEIPT` are decoded as claims and recorded
  as `PRESENT | NOT_PROVIDED | UNPARSEABLE | TRUNCATED` — absence is never invented
  into a value.
* Settlement requires a pinned RPC, correct chain id, receipt `status == 1`, a
  block at/below the RPC `finalized` head, and **both** matching token logs
  (`AuthorizationUsed(authorizer,nonce)` *and* `Transfer(from,to,value)`) in the
  same transaction.
* Anything else — pending, reverted, unfinalized, missing logs, no tx hash, RPC
  down — stays `SETTLEMENT_UNKNOWN`. HTTP success never means settled.

## 6. Evidence integrity

`evidence/<job>/` is sealed with `manifest.json` + `hashes.sha256`;
`counterproof verify-job` recomputes every artifact hash **and re-derives the
verdict from the recorded verification result**. Tamper tests exist for both a
hash mismatch and a verdict that disagrees with its own evidence.

Honest limit: content addressing proves internal consistency, not that execution
happened. A host that re-seals everything consistently can still lie; an
independently retained root or an independent rerun is the stronger check.

## 7. Known unknowns (stated, not hidden)

1. The provider's response authenticity is **not** cryptographically bound to the
   payment: the settlement receipt proves a transfer, not the delivered bytes.
   Counterproof therefore binds the response with its own capture digest.
2. A receipt/host that lies consistently is not detectable from JSON alone.
3. The `escrow` accept is parsed and recorded but not signed.
4. `BASE`/`HEAD` must be local git objects; submodules/LFS are not handled.
5. Only one coordinator per wallet/ledger is assumed (no cross-process lock file
   beyond SQLite locking).
6. Testnet only; mainnet profile is configured but never exercised.
