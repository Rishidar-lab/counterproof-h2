# ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md

**Status: PLAN ONLY — NOT AUTHORIZED, NOT EXECUTED.**
**Author:** Jennifer · **Date:** 2026-11-07 (UTC)
Operator decision 2026-11-07: *"Not yet — plan it, don't run it."* No spend authorization exists.
The spend timer `counterproof-h2-qualifying.timer` is `disabled` + `inactive`.

---

## 1. Why a second purchase would be worth doing

Two rule clauses are not strictly satisfied by the HOLD run:

| Clause (verbatim) | Gap |
|---|---|
| Track requirement: *"…make at least one genuinely autonomous machine-to-machine purchase … **then use the intelligence to perform a meaningful task**"* | The intelligence was unusable; nothing downstream consumed it |
| Mission acceptance #1 / §9: *"Run your app with a **new, realistic input**"* · *"an independent reviewer **reproduced the qualifying app workflow**"* | Epoch slot consumed, wallet empty — a reviewer cannot run it |

A second purchase that reaches **ACCEPT or REJECT** instead of HOLD would make "use the
intelligence" demonstrable rather than argued, and would give a reviewer a live path.

**It is not required for eligibility.** The existing purchase satisfies the *purchase* conjunct and
is chain-confirmed. This is an upside play, not a rescue.

---

## 2. The honest obstacle — it is not the intent name

A different intent alone will probably **not** produce ACCEPT/REJECT. Reaching a non-HOLD verdict on
paid input needs **both**:

1. a provider that returns a **concrete, checkable finding** (not `findings: []`), **and**
2. Counterproof's `procurement/telegraph/mapping.py` prose→pytest extraction to turn that finding
   into a runnable test.

Requirement 2 is engineering work in `mapping.py`, not a configuration change. **Any plan that
claims a new intent alone fixes this is wrong.** Budget for (2) before spending on (1).

### 2.1 Catalogue facts — live read 2026-11-07, read-only

Fetched `devnode.telegraphprotocol.com/api/miners`, **2055 entries**:

| Intent | Providers (live) | Cheapest tier |
|---|---|---|
| `SECURITY_REVIEW_GENERAL` | **30** | 10000 — `190045 secrev-depsdev-cargo`, `190046 secrev-depsdev-maven`, `190047 secrev-depsdev-pypi` |
| `CODE_REVIEW_GENERAL` | **16** | 10000 — `1900999004 codewire-code-review`, `20260828 a1-preflight`, `302 chainsight-oracle` |
| `CVE_LOOKUP_CVSS` | **21** | 10000 — `20260828 a1-preflight`, `205 sentinelvault-cve`, `302 chainsight-oracle` |
| `FACT_CHECK_GENERAL` | **18** | 10000 — `1188 assay-miner`, `20260828 a1-preflight`, `302 chainsight-oracle` |
| **`CODE_PATCH_VERIFY`** | **0** | — |
| **`FACT_CHECK`** | **0** | — |

**Two corrections this establishes:**

- **`CODE_PATCH_VERIFY` has zero providers** — live *and* in the 2026-11-03 snapshot (where all 1907
  entries are `active`, so it is a real absence, not a status filter). The stored note
  *"CODE_PATCH_VERIFY intent exists (16 miners; cheapest 5530 @ 0.01)"* is **wrong**; the "16" is
  almost certainly `CODE_REVIEW_GENERAL`. **Do not plan around `CODE_PATCH_VERIFY`.**
- **Bare `FACT_CHECK` has zero providers** — yet `FACT_CHECK` is exactly what Telegraph's signal
  record and x402 receipt claim our purchase was. So the receipt's `intent` value is not even a
  catalogue intent. Only `FACT_CHECK_GENERAL` exists.
- **`4831` is still not an `id`** anywhere in the 2055-entry live catalogue. F2 now holds against
  **live** data, not just a snapshot.

### 2.2 The best-grounded provider choice comes from the paid answer itself

The provider we already paid told us what to use next, in its own `uncertainty` block:

> `dependency_scan_not_performed` — *"Dependency vulnerability feeds were not queried by this
> handler. **Use CVE_LOOKUP for known CVE identifiers and a dedicated dependency scanner for package
> manifests.**"*

That is a first-party, evidence-backed recommendation. So:

**Recommended target:** `SECURITY_REVIEW_GENERAL` against one of
`190045 secrev-depsdev-cargo` / `190046 secrev-depsdev-maven` / `190047 secrev-depsdev-pypi`
(all at the 10000 floor), with a **real package manifest** as input instead of a raw diff.

**Why this is the strongest candidate:** a dependency-vulnerability finding is *concrete and
mechanically checkable* — "package X at version Y is affected by CVE-Z" reduces to an assertion
about an installed version, which is exactly the shape `mapping.py` can turn into a test. A prose
security opinion is not.

**Input to use:** this repo's own `pyproject.toml` (pinned, public, and we can verify the answer
independently against deps.dev / OSV ourselves). Using our own manifest also keeps the demo honest —
no third-party code is sent anywhere.

**Secondary candidate:** `CVE_LOOKUP_CVSS` via `205 sentinelvault-cve` — a CVSS lookup is checkable
against a public source, but it verifies a *fact*, not a *code property*, so it exercises less of
Counterproof's thesis.

---

## 3. Exact cost — measured read-only 2026-11-07

| Item | Value |
|---|---|
| Buyer | `0xeA426bDBfA2f10f95E56199C0360eBF254285254` |
| Buyer native ETH | **0 wei** |
| Buyer test-token balance | **2000 atomic** (= 0.002 at 6 dp) |
| Token | `0xcc194e1a843B658526D0D5C431f670028582Ae17` (Telegraph test token, **not Circle USDC**) |
| Price per purchase | **10000 atomic** (= 0.01) |
| **Shortfall** | **8000 atomic** (= 0.008) |
| **Real money cost** | **$0.00** — testnet token from a faucet |
| Buyer gas | 0 under EIP-3009 facilitator settlement |
| **Human cost** | **one faucet captcha.** pk910 = Cloudflare Turnstile, QuickNode = 403, Triangle = 503 — all human-only |
| Engineering cost | the `mapping.py` extraction path for dependency findings (§2) — the real cost |

**Recommended top-up: 20000–30000 atomic**, not 8000. One purchase at exactly 10000 leaves no room
for a retry after an ambiguous settlement, and the at-most-once state machine refuses to auto-retry
— you would be back at the faucet. Headroom is free.

---

## 4. Execution runbook — do not run any of this without explicit approval

### Phase 0 — pre-flight (no spend)

```bash
cd ~/counterproof
make doctor                                   # environment / profile / ledger / sandbox / reachability
counterproof ledger                           # confirm durable payment state is clean
systemctl --user is-enabled counterproof-h2-qualifying.timer   # MUST print: disabled
df -h /                                       # need headroom; host is at 100%
```

Confirm a **new epoch label** — the existing `h2-qualifying-1` slot is CONSUMED and must not be
reused or reopened. Use e.g. `h2-followup-1`. **Never clear the existing sentinel.**

### Phase 1 — fund (human, no agent involvement)

1. Solve the faucet captcha in a real browser and send **20000–30000 atomic** of
   `0xcc194e1a…82Ae17` to `0xeA426bDBfA2f10f95E56199C0360eBF254285254`.
2. Send a small amount of Sepolia ETH too — the buyer has **0**, and although EIP-3009 settlement is
   facilitator-paid, any buyer-side transaction (approval, recovery) would strand without gas.
3. Confirm receipt read-only before proceeding:

```bash
make verify-onchain          # unrelated but confirms RPC health
counterproof doctor          # re-reads balances
```

### Phase 2 — dry run (signs, does NOT broadcast)

> **2026-11-08 correction (LIENA pass).** Three things changed since this runbook was written.
> (a) The flag is `--miner`, not `--provider` — corrected below. (b) `--intent` used to be
> *silently ignored* in direct mode; it now lands in the provider's native payload
> (`ops/h2/INTEGRATION_REPAIR_20261108.md`). (c) A second, evidence-backed target now exists and
> needs **no provider switch and no `mapping.py` work**: provider `5530` already supports
> `CODE_PATCH_VERIFY_GENERAL` (live catalogue read 2026-11-08: that intent has 24 providers, 5530
> among them, at the same 10000 floor), and a patch-verify answer is the shape the existing
> fenced-pytest extractor already turns into a runnable test. Raw catalogue reads:
> `~/.cache/tg-recon-20261108/REPORT.md`.

```bash
counterproof telegraph-probe --max-usdc 0 --miner 190047 --intent SECURITY_REVIEW_GENERAL
#   expect: PAYMENT_AUTHORIZATION_REQUIRED  (exit 0) — proves the zero ceiling alone stops it

counterproof telegraph-probe --max-usdc 0.01 --miner 190047 --intent SECURITY_REVIEW_GENERAL \
  --signer-env COUNTERPROOF_H2_KEY
#   expect: SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED, payment_made=false
```

**Pass the key only via `--signer-env`, never as a CLI argument.** `~/.secrets/counterproof-h2.sepolia.key`
is the buyer key; **`POC004_PK` is off-limits.**

### Phase 3 — the live purchase (ONE call, requires a second explicit approval)

```bash
./scripts/h2_run.sh --live        # or: make live
```

Hard invariants that must hold — verify each in the journal afterwards:

- `payment_attempts == 1`, `actual_payments == 1`, `duplicate_payments == 0`
- `ATTEMPTED` persisted **before** send; a restart in `ATTEMPTED`/`AMBIGUOUS` refuses to retry
- amount exactly `10000`; chain `eip155:11155111`; asset and `payTo` match the challenge
- response captured and hashed **client-side** (receipt never substitutes for the response digest)
- new epoch sentinel written; `h2-qualifying-1` untouched

### Phase 4 — verify and seal (no spend)

```bash
counterproof verify-job <new-coord-dir>
counterproof coordinate --reconcile <new-coord-dir>
make verify-onchain                            # point it at the NEW bundle
./scripts/judge_demo.sh
```

Then record **whatever actually happened**, including a second HOLD.

---

## 5. Decision rule — agreed in advance, so the result cannot be rationalised

| Outcome | What it means | What to publish |
|---|---|---|
| **REJECT (G1)** | paid finding reproduced as a real contradiction | The strongest possible result. "Use the intelligence to perform a meaningful task" becomes **demonstrated** |
| **ACCEPT (G2)** | paid claim did not reproduce, patch proceeds | Also a genuine use of the intelligence — the gate consumed it and acted. Publish as such |
| **HOLD (G3) again** | the second answer also carried nothing runnable | **Publish it as a second HOLD.** Two independent HOLDs are a *finding about the provider market*, not a failure of the gate — and it is evidence the thesis matters |
| **HOLD (G0)** | evidence integrity failure | Stop. Investigate before publishing anything |

**Write this down before spending.** The failure mode to avoid is spending $0.00 and then
reinterpreting a second HOLD as a success, or quietly not mentioning it. A second HOLD gets
published with the same prominence as a REJECT would.

---

## 6. What must NOT happen

- No reuse or reopening of epoch `h2-qualifying-1`; no clearing of
  `state/h2_coordination_complete.json`.
- No re-arming of `counterproof-h2-qualifying.timer`. The purchase is a one-shot manual act.
- No mainnet. No ceiling above `10000` atomic per call.
- No key on a command line, in an env dump, in a log, in the cast, or in any committed file.
- No retag and no move of `main` or `h2-submission`. A new purchase lands on a **new branch** with
  **new evidence**; the frozen submission is only updated if you decide to re-freeze, which means
  regenerating the bundle, its sha256, `ops/h2/reviewer-bundle.sha256` and the published HF file.
- No publication of a second result until `verify-job` is clean.

---

## 7. Recommendation

**Do the engineering before the spending.** Order:

1. Extend `mapping.py` to extract a runnable assertion from a dependency-vulnerability finding, and
   prove it offline against a **fixture** shaped like a `secrev-depsdev-pypi` response. Costs
   nothing, risks nothing, and is the actual blocker.
2. Only once that passes, fund the wallet and run **one** live purchase against
   `190047 secrev-depsdev-pypi` with this repo's `pyproject.toml` as input.
3. Publish whatever comes back, under the §5 decision rule.

If step 1 is not done, step 2 most likely buys a **third HOLD** — honest, publishable, but it does
not close the rules gap it was meant to close.

**Timing:** the deadline is 2026-12-01 23:59 UTC and judging runs Dec 2–8. There is no advantage to
rushing this. The higher-value, zero-cost items are the ones already listed in `CONTINUE.md`:
publish the corrected reviewer page, and post the first of the ≥3 public updates that the 20 growth
points require.
