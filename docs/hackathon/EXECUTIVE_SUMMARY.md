# Counterproof — Executive Summary

**One page. If you read nothing else, read this.**

---

## The problem

Coding agents now produce patches faster than humans can review them. The patch already passed CI —
because the author's own tests were written by the same process that wrote the patch, so they share
its blind spots. The scarce resource is not more claims. It is a way to tell a **reproducible** claim
from a **confident** one.

## What Counterproof is

**An autonomous verification agent that buys ranked software/security intelligence through Telegraph,
independently reproduces the resulting claim in a local sandbox, and emits a tamper-evident record of
what was purchased, what was tested, and what was actually proven.**

It treats purchased intelligence as an **externally supplied hypothesis**, never as proof.

```
CLAIM ─▶ normalise ─▶ TELEGRAPH ─▶ provider ─▶ UNTRUSTED bytes ─▶ bounded parse
                         │                                              │
                         │ 402 + EIP-3009                               ▼
                         │ ONE bounded payment                  SANDBOX  base×3 vs head×3
                         ▼                                              │
                 receipt + settlement ──────────────▶ VERDICT (about the intelligence)
                    (observed separately)                            │
                                                                     ▼
                                                        RECONCILE ─▶ SEALED EVIDENCE
                                                        (offline re-verifiable)
```

## Why Telegraph is necessary

Telegraph supplies the one thing a patch author structurally cannot: **priced, ranked, attributable
hypotheses from other parties.** A per-call USDC price, a live provider catalogue, a routed request, a
receipt and a `signal_hash` per call — with no account, no API key, no billing integration. Remove it
and Counterproof is back to hardcoding one model.

## Why the verification layer is necessary

A receipt proves a transfer. It says nothing about the delivered bytes and nothing about their truth.
So the provider's own `verdict` and `confidence` are **recorded and then ignored**. The only artifact
with authority is a test that ran *here*, on both revisions, and disagreed with itself across them.

## What is actually built — and actually ran

* **751 tests pass** (612 unit / 78 integration / 61 adversarial), 0 failed, 0 skipped. Strict `mypy`,
  clean `ruff`, CI includes an end-to-end gate that must `REJECT`.
* **Six real testnet purchases** on Ethereum Sepolia, one-shot, **zero duplicates**, 0.06 test USDC
  total. All six settlement transactions re-verified from a read-only RPC during the audit: status 1,
  correct token, matching `AuthorizationUsed` + `Transfer` logs.
* **Two of six runs lost the HTTP response after releasing the payment** and recovered it **from chain
  state alone, without re-sending.**
* **At-most-once is durable**, not a flag: purchase identity excludes run ids and paths, the attempt
  marker is committed before the socket write, and every post-release retry has `may_spend = False`.
* **Spend is bounded and enforced before any signature exists**: 0.01 USDC per call, 0.10 per epoch,
  pinned chain/token/payee/EIP-712-domain/resource/amount/TTL. A drift is a `STOP`, never an adoption.
* **Evidence is write-once and re-verifiable offline**: `verify-job` recomputes every SHA-256 *and
  re-derives the verdict* from the recorded result. Verified during the audit: 17 artifacts, no
  findings, exit 0.
* **A repudiation demo**: a provider answered "Secure" with 0.9 confidence and was **`REJECTED`**,
  because the purchased test did not distinguish base from head.

## The finding we did not expect

Settlement confirmed — and **the purchased answer was not executable**. The provider returned a static
heuristic scan with no runnable test block, so Counterproof executed nothing and returned
`INCONCLUSIVE` rather than "looks fine". The run scored `PARTIAL_AUTONOMY`.

> **Transaction autonomy matured faster than semantic actionability.**

That is the most useful result in the repository, and it is the thing a judge cannot get from a demo
that only works.

## Buyer

A platform team whose agents open more PRs per day than a human can meaningfully read. It returns a
decision CI already understands (`MERGE` / `HOLD` / `REJECT`, exit codes 0/10/20) and fails closed:
an unusable purchase degrades to `HOLD`, never to a false `REJECT`.

## Current demonstrated status — honest

| | |
|---|---|
| Real testnet purchases | 6, all `PRE_EVENT` (2026-10-31) |
| **Qualifying purchase inside the event window** | **NOT YET EXECUTED** — timer armed for 2026-11-01T00:07Z |
| External users / customers / revenue | none / none / none |
| Provider diversity | 1 provider, 3 deliveries |
| Mainnet | configuration-only money path; operational envelope incomplete; mainnet is planned Jan 2027 |

## The remaining limitation, stated first

One provider, one chain, one asset, one action type, small N — and **no purchase has yet been made
inside the event window.** Everything else in this summary is implemented and was re-verified during
the audit.
