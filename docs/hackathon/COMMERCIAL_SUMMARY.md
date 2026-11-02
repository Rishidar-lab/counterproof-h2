# Counterproof — Commercial Summary

*Written for the Season II submission form. Short answers, no hype, no invented numbers. Every
"today" claim is backed by a file in this repository.*

**Mission:** 10 — Model Economy. **Intent purchased:** `SECURITY_REVIEW_GENERAL`.
**Network:** Ethereum Sepolia (testnet). **Track:** Apps & Agents.

**The value in one sentence:** Counterproof stops externally purchased machine intelligence from
automatically becoming trusted truth.

---

## 01 — Who is it for?

**A CI or security pipeline already operating multiple AI/code-intelligence providers**, where a
platform/security team needs one admission layer before any bought claim can block a merge.

Not a quarterly audit. A continuous-integration problem: the patch already passed CI, and the
reviewer's real question — *"is there a failure mode the author's own tests cannot see, and is the
purchased claim about it real?"* — is answered today by a human skimming a diff.

How often: **every merge.** Not per release, not per quarter.

## 02 — What does it improve?

It changes who decides *whether a claim is true*.

| Today | With Counterproof |
|---|---|
| Provider confidence becomes the decision | Confidence is recorded and ignored |
| A prose answer is forwarded as “a finding” | Non-executable prose becomes `INCONCLUSIVE`, explicitly |
| Payment is treated as evidence of quality | Payment and truth are separate verdicts |
| Two providers disagree and a human reconciles prose | Layer values are preserved; disagreement becomes an auditable warning |
| The audit trail is a chat log | A hash-sealed bundle re-verifies offline |

Known difference to be explicit about: **speed** is seconds-to-minutes for the purchase plus six
sandbox runs. **Cost** is one provider call plus local compute. **Quality** is not yet measured — one
provider, seven payments, six captured deliveries, two non-executable semantic samples. It is reported as unmeasured rather
than guessed.

## 03 — What does it do today?

**Works and is proven (testnet):**

* Executed the **qualifying H2 purchase** inside the event window: discovery over 21 providers, a
  bounded EIP-3009 authorization, **one** submission, settlement `CONFIRMED_UNDER_POLICY` at block
  `12037311`, delivery captured, evidence sealed. `coord-cf847643ea71044b`, 2026-11-01T00:07Z.
* Seven one-shot testnet purchases total, **zero duplicates**, 0.07 test USDC. All settlement
  transactions re-fetched from a read-only Sepolia RPC.
* Enforces a spend envelope **before any signature exists**: 0.01 USDC per call, 0.10 per epoch,
  pinned chain / token / payee / EIP-712 domain / resource / amount / TTL.
* Recovers a lost payment from chain state **without re-sending** — twice out of seven.
* Returns **`INCONCLUSIVE`** when the bought answer cannot execute, instead of forcing a verdict.
* Seals a 28-artifact bundle a stranger can re-verify offline: `verify-job` recomputes every hash and
  re-derives the verdict. Findings: **none**.
* Blocks a same-epoch repurchase: the qualifying epoch is consumed, gate exit `3`.

**Observed spending and latency (testnet, measured — not production economics):**

| | |
|---|---|
| Provider quoted price | `10000` atomic = **0.01 test USDC** |
| Buyer gas | **0** — the `exact` rail is facilitated; the buyer only signs |
| Sponsor gas, per funding mint | 42 342 gas |
| Provider latency, qualifying call | `duration_ms: 12642` |
| Sandbox budget per run | ≤60 s wall, 1 CPU, 256 MiB, 6 runs |

## 04 — Why would someone adopt it?

Because it returns something their pipeline already understands and it **fails closed**:

* verdicts are `MERGE` / `HOLD` / `REJECT` with exit codes `0` / `10` / `20`;
* an unusable purchase degrades to `HOLD` — **it can never produce a false `REJECT`**;
* everything that happened is in one sealed directory, re-verifiable with no network and no key.

And because it is cheap in the structural sense that matters: it converts a *per-claim* cost into a
*per-decision* cost, and only pays for claims it actually executes.

**What remains before production — stated first, not last:**

1. **No external user, retention, or independently funded customer activity.** All evidence is
   first-party. This is the largest weakness.
2. Testnet only. **Zero production revenue.**
3. One provider, one chain, one asset, one action type. No multi-provider agreement.
4. No external security audit; no production SLA; no monitoring. `LICENSE.PENDING` unresolved.
5. Mainnet is a *configuration* change for the money path; the operational envelope around it
   (concurrency, secrets, RPC redundancy, alerting) is not finished.
6. The H2 purchase proved the lifecycle; it did **not** prove the provider's security claim.

## 05 — How can someone try it?

**No secret, no network, no money required:**

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh          # one-time; needs network
./scripts/demo.sh                         # CONFIRMED/REJECT and REJECTED/NO_EFFECT
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*   # exit 0 = intact
.venv/bin/python -m pytest -ra            # 840 passed, 0 failed (17 skip only where bwrap is unusable)
```

**Re-verify the real qualifying bundle offline:**

```bash
.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b
# 28 artifacts, findings: none, INCONCLUSIVE recomputes, exit 0
```

**Read-only provenance inspection:**

```bash
.venv/bin/counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json --check
```

**Optional unpaid live path:** `./scripts/h2_run.sh` — real 402, real signature, no money. A new paid
purchase would need an explicit new epoch; the H2 epoch is consumed.

**Maintainer:** a single independent developer (solo entry). Repository is local-only at the
qualifying-bundle commit `a43f54bb57b426dfedb10cd781e45a4ee67edf88`; no public remote is configured.

---

## Commercial architecture, stated as fields

| Field | Answer |
|---|---|
| **Buyer** | Platform / developer-productivity or security engineering team that already runs coding agents in CI. |
| **User** | The reviewing engineer (or the agent acting for them) who must decide whether an externally bought claim may block a change. |
| **High-value workflow** | Merge gating and security triage on agent-authored patches — high frequency (every merge), low tolerance for a confident wrong answer. |
| **Failure cost** | Two-sided: acting on an unreproduced claim blocks good work and burns reviewer trust; ignoring a real one ships a regression. Both are worse than an explicit HOLD. |
| **Integration point** | One CLI step in CI, before merge: `counterproof procure` / `counterproof review`; verdicts are ordinary exit codes (`0`/`10`/`20`) plus a sealed directory. |
| **Pricing surface** | Per-decision, bounded by a per-call ceiling (`0.01 USDC`) and an epoch cap (`0.10`) enforced *before* a signature exists; unpriced local compute is sandboxed and budgeted. |
| **Why Telegraph is structural, not cosmetic** | The gate needs an *external, falsifiable* signal with a verifiable provenance trail. Telegraph supplies discovery + routing + a machine-priced 402 challenge + on-chain settlement for that signal, so Counterproof can treat a purchase as an auditable artifact instead of an API call with a log line. Removing Telegraph removes the thing the gate is gating. |

This is an argument, not measured demand. There is still **no external user**,
and that is the largest single weakness — retention is unproven.

---

## The five-question demo flow (for the submission form)

1. **Problem** — a refactor silently drops an anonymous-write guard; the repository's own suite passes
   4/4 on base *and* head, so a local-only gate sees nothing.
2. **Telegraph request** — a bounded brief (diff + declared property) goes to `SECURITY_REVIEW_GENERAL`;
   the 402 is decoded and validated against a pinned profile.
3. **Intelligence and provider evidence** — the delivered answer (939 bytes), signal hash, provider
   ids, intent layers, receipt claims, settlement observation.
4. **Observed cost** — floor price, ceiling, what was reserved and consumed.
5. **Completed result** — **`INCONCLUSIVE`**: no executable block; the payment still settled and the
   evidence is sealed.
6. **How to try it** — the four read-only commands above.

---

## What we will *not* claim on the form

* “production ready”, “mainnet ready”, “audited”, “fully autonomous”, “guaranteed”, “trustless”;
* “independent providers” — the repository's word is **provider diversity** (distinct labels);
* a customer, a user count, a revenue figure, or a market size we have not measured;
* that the H2 provider's claim was proven or disproven.

`[Repo: CLAIMS.md] [Repo: docs/LIMITATIONS.md]`
