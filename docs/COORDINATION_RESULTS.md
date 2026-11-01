# Coordination experiment — results

Six real, bounded, **Ethereum Sepolia testnet** autonomous coordination runs of the
full lifecycle, with independent observation, reconciliation and sealed evidence.
A seventh — the qualifying in-window run — is recorded in `H2_QUALIFYING_RUN.md`.

Testnet only. No mainnet, no real money, no production wallets.

- Machine clock at run time: 2026-10-31T16:59Z (event window opens 2026-11-01T00:00Z)
- Purpose of the run: `VALIDATION` (real purchase, deliberately *before* the window
  so the qualifying run is de-risked)
- Result labels: see [AGENT_COORDINATION_FAILURE_TAXONOMY.md](AGENT_COORDINATION_FAILURE_TAXONOMY.md)

---

## 0. Totals (measured)

| Metric | Value |
|---|---|
| real testnet payments | **6** PRE_EVENT (0.06 test USDC total, all `eth`-facilitator settled); the 7th is the qualifying run |
| duplicate payments | **0** |
| sponsor gas spent provisioning the token | **254 052 gas / 8 468 400 wei** across 6 bounded mint txs (recomputed from the receipts; the per-run *estimate* basis was 70 000 gas × 20 wei × 1.5 = 2 100 000 wei/run) |
| buyer wallet end state | 0.002 test USDC, **0 ETH** (never needed any) |
| coordination transitions (sealed runs) | 79 total / 79 autonomous / **0 human-required** |
| transition autonomy ratio (sealed runs) | **1.0** |

> Two notes on the numbers, so a reader can reproduce or falsify them.
>
> **"Sealed runs" counts one row per *distinct coordination id*** (5 runs). Two extra
> sealed directories exist for the same ids — a gate-closed boundary run (3 transitions,
> 1 recorded human requirement) and a rerun — so the aggregate across all seven sealed
> bundles is 96 transitions / 95 autonomous / **1 human-required**. Neither figure is a
> measure of intelligence; the metric carries its own `ratio_definition` string.
>
> **Gas** is quoted as `gasUsed × effectiveGasPrice` summed over the receipts. An earlier
> revision of this document stated 12 605 076 wei, which is not reproducible from the
> receipts.

## 1. Runs attempted

| # | Epoch | Outcome | Why |
|---|---|---|---|
| 1 | `validation-1` | `BROADCAST_ATTEMPTED` → response read timed out | 30 s paid-request timeout was too tight; the settlement later proved to have happened |
| 2 | `validation-2` | delivered, crashed before sealing | a delivered answer with *no* executable block skipped a state edge |
| 3 | `validation-3` | **complete sealed bundle** | all fixes in; result `INCONCLUSIVE` with a recorded semantic gap |
| — | late revision on #3 | `PARTIAL_AUTONOMY` | re-observation confirmed settlement ~13 min later |
| 4 | `validation-4` | sealed, payment `INCLUDED` | observer accepted "included" too early — fixed |
| 5 | `validation-5` | sealed, payment `INCLUDED` | depth-wait still missing in the outer retry — fixed |
| 6 | `validation-6` | **`PARTIAL_AUTONOMY` in-run** | settlement `SETTLED` **inside the run** (depth 2, matching logs), 18/18 autonomous transitions |

Every code change in this list came from a *real* failure that the harness recorded
rather than hid.

## 2. What was autonomous in the successful-sealing run

17 state transitions, **17 autonomous, 0 human-required**:

```
JOB_CREATED → RESOURCE_REQUIREMENTS_CALCULATED → WALLET_DISCOVERED → BALANCE_CHECKED
→ FUNDING_REQUIRED → FUNDING_ROUTE_DISCOVERED → FUNDING_REQUESTED → FUNDING_OBSERVED
→ FUNDING_CONFIRMED → PROVIDER_DISCOVERY → QUOTE_OBTAINED → AUTHORIZATION_CREATED
→ PAYMENT_SUBMITTED → PAYMENT_OBSERVED → INTELLIGENCE_RECEIVED → RECONCILIATION
→ EVIDENCE_FINALIZED
```

* **Funding**: the agent found a funded sponsor, rehearsed `mint(address,uint256)`
  with `eth_call`, minted exactly the calculated shortfall (10 000 base units),
  observed its own funding tx, and confirmed the buyer balance. Route 0 was
  skipped only because the balance genuinely was short.
  Funding tx: `0xce0457d5ad5c130b3d1bb278fd79dc8666e43193edabd54c24f638abb5c1a2a4`
  (gas used 42 342, status 1).
* **Payment**: one EIP-3009 authorization, locally recovered, one submission, HTTP
  200, 937 bytes.
  Settlement tx: `0x7d0a1279619f0b125279f8cf248ce170a60ba1699e9bc8067a99826d811c9457`.
* **Observation**: a separate observer (not the submitter) established inclusion,
  depth and the token's `AuthorizationUsed`/`Transfer` logs — from a different code
  path than the one that released the signature.

## 2b. The final pre-event run (validation-6) — end state

```
finality   : CONFIRMED_UNDER_POLICY   (policy DEPTH_2, 2 confirmations, not "irreversible")
settlement : SETTLED                  authorization log index 33, matching Transfer log
tx         : 0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c
transitions: 18 total, 18 autonomous, 0 human-required   (ratio 1.0)
payments   : 1 attempt, 1 actual, 0 duplicates
result     : PARTIAL_AUTONOMY         settlement confirmed, delivered answer not executable
```

`PARTIAL_AUTONOMY` is the honest label: every *coordination* step succeeded
autonomously, while the *semantic* step (a runnable counterexample) did not, because
the selected provider's handler answers with a static heuristic scan.

## 3. Findings (all with evidence in the bundle)

### F1 — A zero-balance, codeless recipient costs ~10× the gas of a funded one

`eth_estimateGas` for a value transfer to such an address returned **207 391** gas
(21 000 to a funded account), on two independent RPCs. A "sensible" 30 000 gas cap
therefore produced an **out-of-gas revert**, not an error message. Fix: use the
estimate times a multiplier, and bound by *affordability*, never by clamping down.
Classification: `RESOURCE` / `IMPLEMENTATION`.

### F2 — A lost response is not a lost payment (the ambiguity case)

Run 1 released the authorization and the HTTP read timed out. The durable attempt
marker was already committed, so the agent did **not** re-send. Later, two
*independent* signals proved the payment:
`authorizationState(payer, nonce) = true`, and a bounded `eth_getLogs` search for
`AuthorizationUsed(authorizer, nonce)` recovered the settlement transaction
(`0xe0f60cc0…`) **without any response bytes**.
Classification: `OBSERVATION` → recovered. This is the single most NexEscrow-relevant
finding: *reconcile, then never re-pay.*

### F3 — Confirmation is not inclusion, and Sepolia finality lags ~13 minutes

The sealed run could only say `PENDING`: the receipt was at block 12035189 while the
RPC's `finalized` tag sat at 12035121 (≈68 blocks ≈ 13.6 min behind). Fix: an
explicit depth policy (`DEPTH_2`) that is *named in the record*, plus a
`--reobserve` path that later confirmed the settlement (5 confirmations, matching
logs) and produced a **late revision** rather than rewriting the sealed bundle.
Classification: `FINALITY`.

### F4 — Intent/provenance metadata can diverge from the response envelope

The delivered envelope says `miner_id: 5530`, `intent: SECURITY_REVIEW`; the
`X-TELEGRAPH-RECEIPT` in the same response says `miner: 4831`, `intent: FACT_CHECK`,
and the stored Telegraph signal routes the same call as `intent: FACT_CHECK`.
`5530` and `4831` are modelled as two identifier namespaces over one provider
(API/YAML routing id vs registration id), not as an automatic identity conflict.
The intents stay in separate layers and are never normalised into each other.
A non-fatal `TELEGRAPH_INTENT_METADATA_DIVERGENCE` warning records the difference;
settlement, provider output and the verdict are untouched.
Classification: `IDENTITY` / `RECONCILIATION`.

### F5 — Paid intelligence can be semantically unusable

The purchased answer was a bounded static heuristic scan
(`scope: static-security-heuristics`, `findings: []`, `verdict: uncertain`) with **no
executable block**. Counterproof therefore ran nothing locally, and the verdict is
`INCONCLUSIVE` — not "the patch is fine". Result: settlement confirmed, delivery
received, *verification impossible* → the late revision is `PARTIAL_AUTONOMY`.
Classification: `SEMANTIC`.

### F6 — The public faucet path is a hard autonomy boundary

Two legitimate no-login faucets were probed: `pk910` requires a browser-fingerprint
captcha token; QuickNode's API surface answered `403` and its own docs state bot
requests are reCAPTCHA-blocked. The agent therefore provisioned via route 1 (a
locally configured sponsor) and recorded the faucet as a boundary instead of
circumventing it. Classification: `HUMAN_DEPENDENCY` (documented, not worked around).

## 4. Autonomy boundary — exactly where a human would be needed

| Stage | Autonomous here? | Needs a human for |
|---|---|---|
| Buyer identity / key | yes (`~/.secrets` file) | creating the key once |
| Test ETH + test token | yes, via configured sponsor | the *first* funding of the sponsor (any faucet) |
| Faucet-only funding | **no** | a browser (captcha/fingerprint) |
| Counterparty discovery + selection | yes | — |
| Bounded authorization | yes | — |
| Submission (one shot) | yes | — |
| Observation / finality | yes | — |
| Recovery from a lost response | yes (log recovery) | — |
| Local verification | yes | — |
| Reconciliation | yes | — |

The boundary is **onboarding/credentialing**, not settlement.

## 5. What is *not* proven here

* One purchase leg, one provider, one chain, one asset. Small N.
* The test-USDC mint is a public `mint(address,uint256)`; other testnets differ.
* No real reorg occurred; reorg handling is fixture-tested only.
* Session keys / smart accounts were deferred (plain key file used).
* `PARTIAL_AUTONOMY` on the delivered intelligence says nothing about provider
  quality — one sample.
* The sponsor is a shared workspace test key; its bounded authority is enforced by
  the code, not by the key's nature.
