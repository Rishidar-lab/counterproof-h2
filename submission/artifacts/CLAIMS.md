# CLAIMS.md — claim boundaries after Phase 1

This file is normative. If a statement about Counterproof is not in the
**Supported** list below, do not make it.

Last updated: 2026-11-01 (after the sealed H2 qualifying run).

---

## Supported claims (demonstrated and tested in this repository)

1. **Counterproof can deterministically identify a patch.**
   A fixed command — `git diff --binary --full-index --no-color --no-ext-diff
   --no-renames <base> <head>` — is run between two commit SHAs and its raw
   stdout is hashed. The hash is reproducible across runs and is **unchanged by a
   dirty working tree**, because the identity is commit-to-commit.
   *Tested:* `tests/unit/test_patch_identity.py`.

2. **Counterproof can execute candidate pytest artifacts in a sandbox.**
   Candidate payloads of type `PYTEST_FILE` are injected into a clean
   `git archive` snapshot and executed inside a real isolation boundary
   (Docker with cgroup v2 limits, or bubblewrap namespaces).
   *Tested:* `tests/integration/test_sandbox_backends.py`.

3. **Counterproof distinguishes a candidate's assertion from reproduced evidence.**
   A candidate's *claim* (`claimed_property`) is recorded separately from what
   execution *showed*. Blocking status is decided by the repository's trusted
   `.counterproof/invariants.yaml`, not by the candidate: an unregistered ref is
   downgraded to `BEHAVIORAL_EXPECTATION` and cannot reject a patch. The registry
   is read from the **head commit** (not the working tree), captured in the
   bundle, and re-resolved by the verifier — so a forged downgrade of a
   registered blocking property, which would quietly turn a REJECT into a HOLD,
   is detected.
   *Tested:* `tests/unit/test_policy_and_properties.py`,
   `tests/integration/test_reproduction.py`, `tests/adversarial/test_tamper.py`.

4. **Counterproof can reproduce blocking fixture counterexamples across base and head.**
   Three runs per side; `REPRODUCED_BLOCKING` requires base 3×PASS, head 3×FAIL
   with the failure attributable to PROJECT behaviour, plus a registry-blocking
   property. Re-running the engine yields the same classification, differential,
   origin, property resolution and per-run outcome/exit-code sequence.
   **Scope limit:** raw captured streams are *not* byte-stable across runs,
   because pytest embeds elapsed time in its own output. Counterproof claims
   reproducibility of the verdict-relevant result, not of raw bytes; stream
   hashes are only ever compared within a single bundle.
   *Tested:* `tests/integration/test_reproduction.py`.

5. **Counterproof can fail closed.**
   If no sandbox backend is usable it raises rather than executing untrusted code
   unsandboxed. Timeouts, infrastructure errors and malformed candidates degrade
   to HOLD or `INVALID_CANDIDATE` and **can never produce a REJECT**. A patch that
   modifies the gate judging it sets `gate_modified` and HOLDs.
   *Tested:* `tests/adversarial/test_sandbox_isolation.py`,
   `tests/unit/test_classification.py`, `tests/unit/test_verdict.py`.

6. **Counterproof generates independently verifiable evidence bundles.**
   `counterproof verify` re-validates archive safety, JSON schemas, canonical
   form, every artifact hash, the evidence index, the policy hash, the patch
   hash, candidate payload hashes and per-run stream hashes — then **ignores the
   stored verdict and recomputes it**, including re-deriving each run's
   outcome/origin from its exit code and report. Every tamper tested is detected,
   including one where the attacker re-seals all hashes.
   *Tested:* `tests/adversarial/test_tamper.py`.

7. **The sandbox denies network, host environment secrets, and host filesystem
   writes**, enforces a wall-clock timeout, and caps captured output — observed on
   both backends. Docker additionally enforces memory and process-count limits via
   cgroup v2. See [SECURITY.md](SECURITY.md) for the precise boundary.
   *Tested:* `tests/adversarial/test_sandbox_isolation.py`.

---

## Forbidden claims (NOT demonstrated; do not assert)

1. ✅ **"Telegraph integration works."** Live procurement exists
   (`procurement/telegraph/*`) and has executed seven real testnet purchases;
   `mock` remains only for offline fixtures.
2. ❌ **"External miners found bugs."** Every candidate in Phase 1 is a fixture
   written by us. No external party has contributed anything.
3. ❌ **"x402 receipts are verified."** Receipt verification is **unimplemented**.
   The call-to-payment binding (U3) is unresolved; the verifier fails closed on
   any bundle carrying a receipt or asserting `live: true`, rather than
   simulating verification.
4. ❌ **"Paid adversarial intelligence improves detection."** Not measured. Phase 1
   produced no benchmark, no baseline, and no comparison.
5. ❌ **"Provider ranking predicts usefulness."** No provider-quality model exists.
   Invalid candidates are merely preserved for future accounting.
6. ❌ **"Counterproof reduces unsafe merges in real repositories."** Never run
   against a real repository or a real agent's patch. The only target is a
   fixture built for the demo.
7. ❌ **"Counterproof is production-safe."** It is a Phase-1 spine. It has never
   gated a real merge.
8. ❌ **"Counterproof is security-audited."** No external audit has occurred. The
   sandbox boundary is tested by this repository's own adversarial tests only.

---

## Vocabulary constraints

**Provider diversity, never independence.** A distinct provider/miner label is
*observable provider diversity* and nothing more. Counterproof must never claim,
in code, schema, documentation or output:

- organizational independence
- model independence
- training-data independence
- failure independence

The field is `provider_diverse`; the metric is `provider_diversity`. The terms
"independent provider" / "independence" are absent from the source by design, and
a test asserts they are absent from a candidate record.

**Preflight is not containment.** Static forbidden-construct detection
(`candidates/preflight.py`) is *candidate preflight* only. The sandbox is the
security boundary. A test deliberately demonstrates that obfuscated payloads pass
preflight, so this limitation cannot be quietly forgotten.

**A mock bundle is not evidence of live usage.** Any bundle produced from fixtures
is classified `LOCAL_TEST`, carries `telegraph_adapter = mock`, includes
`purchases/README.NOT-LIVE.txt`, and states in its own verdict text that it
establishes nothing about external providers. Live bundles are classified from a
real settlement instead; the verifier still refuses to *trust* a live claim — it
re-derives it.

---

## What would be needed to extend these claims

| Claim to unlock | Required first |
|---|---|
| Telegraph integration works | a live probe establishing the real call-to-payment binding (U3) |
| Receipts are verified | a per-call receipt/nonce identifier that actually exists in the API |
| Paid intelligence improves detection | a measured baseline vs. procured-candidate comparison |
| Reduces unsafe merges | runs against real repositories with recorded outcomes |
| Production-safe / audited | external review of the sandbox and verifier |

---

# CLAIMS.md — Season II addendum (2026-10-31)

Status of the *procurement* path added on top of the Phase-1 spine. Same rule:
anything not listed as Supported is not claimed.

## Supported (implemented and tested, offline or unpaid-live)

1. **Counterproof validates a live Telegraph quote against a pinned protocol
   profile and signs it without spending.** The real devnode was reached, the real
   402 was parsed, chain/token/payee/domain/resource/amount/freshness all matched
   the pin, and an EIP-3009 authorization was produced and locally recovered.
   *Observed 2026-10-31 (UT`, unpaid).* Tests: `tests/unit/test_job_profile_extract.py`.
2. **A provider's words cannot decide a verdict.** The response is parsed into a
   bounded action; only a sandbox BASE-vs-HEAD reproduction produces a
   `CONFIRMED`/`REJECTED`, and the provider's own `verdict`/`confidence` are
   recorded and not consulted.
   Tests: `tests/integration/test_procure_offline.py`.
3. **A non-reproducing purchase is rejected, not forwarded.** The demo `negative`
   case yields `REJECTED` with patch effect `NO_EFFECT`.
   Tests: same file; pure mapping in `tests/unit/test_paid_settlement_bundle.py`.
4. **At-most-once spend is durable.** Purchase identity excludes run ids and paths;
   the attempt is committed before the send; a re-run with the same epoch does not
   submit again; a new epoch is a new slot.
   Tests: `tests/unit/test_payment_ledger.py`,
   `tests/integration/test_procure_offline.py`.
5. **Evidence is re-verifiable offline and tamper-evident.** `verify-job`
   recomputes every artifact hash and re-derives the verdict from the recorded
   verification result.
   Tests: `tests/unit/test_paid_settlement_bundle.py`,
   `tests/integration/test_procure_offline.py`.
6. **Settlement is only claimed from chain observation** (pinned chain id, receipt
   status 1, finalized head, matching `AuthorizationUsed` **and** `Transfer` logs);
   anything else stays `UNKNOWN`.
   Tests: `tests/unit/test_paid_settlement_bundle.py`.

## Not (yet) claimed

1. ❌ **"A real payment has been made."** ~~The wallet exists and is unfunded; no
   send has happened.~~ **SUPERSEDED 2026-10-31 / 2026-11-01:** seven real one-shot
   testnet purchases have been executed — six `PRE_EVENT` validation runs
   (2026-10-31) and **one `QUALIFYING` in-window run** at `2026-11-01T00:07Z`
   (epoch `h2-qualifying-1`, settlement `CONFIRMED_UNDER_POLICY`). Any statement
   about a real transaction is still *testnet*: no production money has moved, and
   the qualifying slot is now `CONSUMED`.
2. ❌ **"The purchased intelligence found a real bug."** The offline demo's
   provider response is synthetic; the one live qualifying answer carried no
   runnable block, so its verdict is `INCONCLUSIVE` (patch effect `NO_EFFECT`).
   A live run that *does* deliver executable code has not happened yet.
3. ❌ **"Mainnet works."** A mainnet profile exists; nothing has been signed or
   settled there.
4. ❌ **"Provider quality is measured."** Seven live purchases are still a tiny
   sample, from one provider.
5. ❌ **"Receipts prove the response."** A receipt proves a transfer; the response
   bytes are bound only by Counterproof's own capture digest.
6. ❌ **"Guaranteed no double-spend."** It is at-most-once *submission* under a
   durable ledger, not proof against a malicious token or a second machine sharing
   the same wallet.
7. ❌ **"The demo's positive case proves Telegraph beats a local model."** The
   fixture proves the mechanism.

## Vocabulary

`provider diversity` remains the only independence-shaped word. The new path adds
`CONFIRMED | REJECTED | INCONCLUSIVE | ERROR` as the vocabulary for the verdict
about *purchased intelligence*, and keeps `MERGE | HOLD | REJECT` strictly for the
underlying v1 gate.


---

# CLAIMS.md — coordination experiment addendum (2026-10-31)

## Supported (observed on Ethereum Sepolia, testnet only)

0. **A real paid purchase works, six times, one-shot.** Six bounded testnet purchases
   were executed across six epochs on 2026-10-31 (0.06 test USDC total, zero
   duplicate payments). All six settlement transactions were re-fetched from a
   read-only RPC and carry matching `AuthorizationUsed` + `Transfer` logs.
   *All six are `VALIDATION` runs labelled `PRE_EVENT`.* Sealed bundles:
   `evidence/coordination/`.
1. **An agent can provision its own testnet resources from a configured sponsor.**
   The agent calculated the requirement, rehearsed the call, minted exactly the
   shortfall, observed its own funding transaction and confirmed the resulting
   balance. Funding tx recorded in the bundle. *One sponsor, one asset, small N.*
2. **A lost HTTP response does not lose the payment.** After a real timeout, the
   agent recovered the settlement transaction from chain state alone
   (`authorizationState` + bounded `eth_getLogs` on `(authorizer, nonce)`) and never
   re-sent. Two of three live runs were recovered this way.
3. **Submission is once per slot.** A retry with the same epoch issues no new
   signature and no new submission; the ledger refuses at preflight.
4. **Observation is independent of submission** — a separate observer establishes
   inclusion, depth and token logs, and demotes on a changed block hash.
5. **Everything is instrumented**: hash-chained journal, autonomy metrics,
   intervention categories, and a sealed bundle that a third party re-verifies and
   re-reconciles offline.
6. **A pre-window run is refused, and it is not relabelled.** `QUALIFYING` before
   2026-11-01T00:00:00Z fails preflight with the reason recorded.

## Not claimed

1. ✅ **"The qualifying (event-window) purchase has happened."** It completed at
   `2026-11-01T00:07:54Z` as `coord-cf847643ea71044b` (purpose `QUALIFYING`,
   `in_event_window: true`, settlement `CONFIRMED_UNDER_POLICY`); the other six
   remain `VALIDATION`/`PRE_EVENT`, and the epoch is consumed.
2. ❌ **"Fully autonomous from nothing."** Provisioning needs a *human-created*
   sponsor key funded once; the public faucet path is captcha-gated (recorded as an
   autonomy boundary, not circumvented).
3. ❌ **"Settlement is final."** The verdict is `CONFIRMED_UNDER_POLICY` under an
   explicit depth policy; Sepolia's `finalized` tag lags inclusion by ~13 minutes,
   so an immediate check is `PENDING`.
4. ❌ **"The provider produced executable intelligence."** In the sealed live run the
   purchased answer was a static heuristic scan with no runnable block =>
   `INCONCLUSIVE` (sealed) / `PARTIAL_AUTONOMY` (late revision).
5. ❌ **"Provider quality is measured."** Six captured deliveries, one provider —
   still not a quality measure.
6. ❌ **"Reorg handling is proven live."** Fixture-tested only.
7. ❌ **"Session keys / smart accounts work."** `SESSION_KEY_EXPERIMENT = DEFERRED`.

## Vocabulary

`CONFIRMED_UNDER_POLICY` (never "irreversible"); observation states are
`SUBMITTED/OBSERVED/INCLUDED/CONFIRMED/FAILED/REORGED/UNKNOWN`; the coordination
result is one of `AUTONOMOUS_SUCCESS`, `AUTONOMOUS_SUCCESS_WITH_RECOVERY`,
`PARTIAL_AUTONOMY`, `HUMAN_INTERVENTION_REQUIRED`, `COORDINATION_FAILED`,
`INCONCLUSIVE`.
