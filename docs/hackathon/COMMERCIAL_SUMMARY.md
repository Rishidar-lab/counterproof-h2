# Counterproof — Commercial Summary

*Written for the Season II submission form. Short answers, no hype, no invented numbers. Every
"today" claim is backed by a file in this repository.*

**Mission:** 10 — Model Economy. **Intent purchased:** `SECURITY_REVIEW_GENERAL`.
**Network:** Ethereum Sepolia (testnet). **Track:** Apps & Agents.

---

## 01 — Who is it for?

**A platform or product team whose coding agents open more pull requests per day than a human
reviewer can meaningfully read.**

Not a security team doing quarterly audits. A continuous-integration problem: the patch already passed
CI, and the reviewer's real question — *"is there a failure mode the author's own tests cannot see?"* —
is answered today by a human skimming a diff.

How often: **every merge.** Not per release, not per quarter.

## 02 — What does it improve?

It changes who pays attention to *whether a claim is true*.

| Today | With Counterproof |
|---|---|
| The author's own tests — same blind spots as the patch | A counterexample proposed by **another party** |
| An LLM reviewer's comment stream — more claims, all of equal apparent authority | A purchased claim turned into a **reproduced fact** that can move a verdict |
| SAST/SCA output — a queue nobody drains, with unmeasured precision | An admissibility rule: a scanner's claim cannot reject a patch until it reproduces |
| A senior engineer's attention — slow, expensive, correct | The same decision, bounded, capped, seeded with evidence |

Known difference to be explicit about: **speed** is on the order of seconds-to-minutes of wall clock
for the purchase, plus six sandbox runs. **Cost** is one provider call plus local compute. **Quality**
is not yet measured — one provider, three deliveries, no provider-quality statistic. We report it as
unmeasured rather than guess.

## 03 — What does it do today?

**Works and is proven (testnet):**

* Buys a real answer from a real Telegraph provider over x402 with a real EIP-3009 authorization:
  **6 one-shot purchases, 0 duplicates, 0.06 test USDC total**, all settlement transactions
  independently re-fetched from a read-only Sepolia RPC during the audit.
* Enforces a spend envelope **before any signature exists**: 0.01 USDC per call, 0.10 USDC per epoch,
  pinned chain / token / payee / EIP-712 domain / resource / amount / TTL.
* Recovers a lost payment from chain state **without re-sending** — happened twice out of six.
* Reproduces or rejects the purchased claim in a sandbox, and seals a bundle a stranger can re-verify
  offline (`verify-job` recomputes hashes *and* re-derives the verdict).
* Rejects a non-reproducing purchase rather than forwarding it (the demo's `negative` case: provider
  said "Secure", confidence 0.9, verdict came back `REJECTED`).

**Observed spending and latency (testnet, measured — do not read as production economics):**

| | |
|---|---|
| Provider quoted price | `10000` atomic = **0.01 test USDC** (the observed market floor for this intent) |
| Buyer gas | **0** — the `exact` rail is facilitated, so the buyer only signs |
| Sponsor gas, per funding mint | 42 342 gas |
| Provider latency | `duration_ms: 332` in the sealed delivery |
| Sandbox budget per run | ≤60 s wall, 1 CPU, 256 MiB, 6 runs |

## 04 — Why would someone adopt it?

Because it returns something their pipeline already understands and it **fails closed**:

* verdicts are `MERGE` / `HOLD` / `REJECT` with exit codes `0` / `10` / `20`;
* an unusable purchase degrades to `HOLD` — **it can never produce a false `REJECT`**;
* everything that happened is in one sealed directory, re-verifiable with no network and no key.

And because it is cheap in the structural sense that matters: it converts a *per-claim* cost into a
*per-decision* cost, and only pays for claims it actually executes.

**What remains before production — stated first, not last:**

1. **No purchase has been made inside the event window yet** (it is scheduled; the sentinel path is
   empty). All six purchases are labelled `PRE_EVENT`.
2. Testnet only. **Zero production revenue**; no real money has moved.
3. **No external users, no retention, no independently funded customer activity.** All evidence is
   first-party.
4. One provider, one chain, one asset, one action type. No multi-provider agreement.
5. No external security audit; no production SLA; no monitoring. `LICENSE.PENDING` is unresolved.
6. Mainnet is a *configuration* change for the money path, but the operational envelope around it
   (concurrency, secrets, RPC redundancy, alerting) is not finished.

## 05 — How can someone try it?

**No secret, no network, no money required:**

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh          # one-time; needs network
./scripts/demo.sh                         # CONFIRMED/REJECT and REJECTED/NO_EFFECT
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*   # exit 0 = intact
.venv/bin/python -m pytest -ra            # 751 passed
```

**Re-verify a real testnet bundle offline (needs nothing but the repository):**

```bash
.venv/bin/counterproof verify-job evidence/h2/20261031T130231Z-job-9e3df0319f89b75e
```

**Optional live paths:** `./scripts/h2_run.sh` (unpaid dry run against the live node — real 402, real
signature, no money) and `COUNTERPROOF_ENABLE_REAL_PURCHASE=true ./scripts/h2_run.sh --live`
(one bounded purchase; needs a funded testnet key).

**Maintainer:** a single independent developer (solo entry). Repository is local-only at commit
`691c1da242e5801d8f6661826d98740d8bb8d33b`; a public remote is not yet configured.

---

## The five-question demo flow (for the submission form)

1. **Problem** — a refactor silently drops an anonymous-write guard; the repository's own suite passes
   4/4 on base *and* head, so a local-only gate sees nothing.
2. **Telegraph request** — a bounded brief (diff + declared property) goes to `SECURITY_REVIEW_GENERAL`;
   the 402 is decoded and validated against a pinned profile.
3. **Intelligence and provider evidence** — the delivered answer, its digest, the provider id, the
   intent, the receipt claims, the settlement observation.
4. **Observed cost** — the spend panel: floor price, ceiling, what was actually reserved and consumed.
5. **Completed result** — the reproduced counterexample, the verdict about the intelligence, and the
   conservative patch effect.
6. **How to try it** — the three commands above.

---

## What we will *not* claim on the form

* "production ready", "mainnet ready", "audited", "fully autonomous", "guaranteed", "trustless";
* "independent providers" — the repository's word is **provider diversity** (distinct labels);
* a customer, a user count, a revenue figure, or a market size we have not measured.

`[Repo: CLAIMS.md] [Repo: docs/LIMITATIONS.md]`
