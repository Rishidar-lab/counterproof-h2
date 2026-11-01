# SUBMISSION_COPY.md — proposed submission text

Copy-paste-ready text for the submission form. Every number here was measured in
this repository; nothing is projected, no adoption or revenue is claimed.

---

## Project name

**Counterproof**

## Tagline (one line)

Purchased intelligence is a claim. Counterproof reproduces it before an
irreversible action is allowed to happen.

## Project description (short)

Counterproof is a verification agent for AI-driven software decisions. It buys a
falsifiable counterexample from a Telegraph provider over HTTP 402 / x402, then
independently reproduces that counterexample in a sandbox — **passes on BASE,
fails on HEAD, 3/3, against a property the repository itself declared**. Only a
locally reproduced contradiction may block the change. The paid answer is used
as a *hypothesis*, never as an authority.

When the purchased intelligence is about to trigger an irreversible action,
Counterproof emits one word — **ACCEPT / HOLD / REJECT** — with the exact
deterministic rule and the sealed artifact it read.

## Problem

An agent's test suite is written by the same process that wrote the patch, so it
shares the patch's blind spots. Buying a second opinion is cheap — but a bought
opinion is only a claim, and acting on it is the irreversible part. Existing
tooling conflates "a model said so" with "it is true", and has no failure-open
discipline: an unusable paid answer often becomes a confident merge.

## Solution

A deterministic gate with a fail-closed rule table:

* `G0` the sealed bundle does not re-verify → HOLD (overrides everything)
* `G1` blocking counterexample reproduced 3/3 BASE-pass/HEAD-fail → REJECT
* `G2` the claim ran and did **not** distinguish BASE from HEAD → ACCEPT
* `G3` the paid answer carried no runnable action → HOLD
* `G4` local verification errored → HOLD
* `G5` unknown shape → HOLD

An unknown shape degrades to HOLD, never to ACCEPT. The provider's own verdict
and confidence are recorded and then ignored.

## Telegraph usage

* discovery and deterministic provider selection over the live devnode;
* HTTP 402 priced challenge validated against a pinned profile (chain, token,
  payee, EIP-712 domain, resource, amount, freshness);
* EIP-3009 authorization signed and locally recovered, then **exactly one** paid
  submission; durable ledger reservation before any socket write;
* settlement observed read-only on chain by a process that is **not** the
  submitter, at a fixed depth policy;
* one qualifying purchase executed in-window at `2026-11-01T00:07Z` on Ethereum
  Sepolia (tx `0xbb1920…5cb6dfd`, block `12037311`, `CONFIRMED_UNDER_POLICY`);
  the epoch slot is consumed, so no further spend is needed for the demo.

## Technical differentiation

1. **Purchase is not trust.** The paid answer must become an executable that
   distinguishes BASE from HEAD, or it changes nothing.
2. **Deterministic and auditable gate.** Stable rule ids, pure function of sealed
   evidence, unit-tested for fail-closed behaviour.
3. **Reproducible evidence.** Every run seals a hash-listed bundle that an offline
   verifier re-walks, re-hashes and re-derives the verdict from.
4. **At-most-once payment.** Attempt marker committed before the socket write;
   an epoch sentinel blocks a duplicate; recovery reads chain state instead of
   re-sending.
5. **Honest live outcome.** The qualifying purchase settled while the purchased
   intelligence was `INCONCLUSIVE` — and the gate correctly returned HOLD.

## Commercial relevance

"Purchase is cheap, trust is not" is the missing layer for agent economies:
every paid signal that fronts an irreversible action needs a reproducible accept
gate. The same mechanism generalises beyond patches to any action behind any
purchased signal. No revenue is claimed; costs here are testnet-only.

## Reproducibility

Offline, no key, no network, no spend:

```bash
make check                                       # ruff + strict mypy + the full suite
make review                                      # renders the read-only judge page
./scripts/judge_demo.sh                           # ONE command: verify, replay, gate, tamper
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
scripts/evidence_manifest.sh --check             # 90 SHA-256 entries
./scripts/demo.sh                                 # both gate outcomes, verified offline
```

## Live proof

`JUDGE_DOSSIER.md §6`, `docs/hackathon/H2_QUALIFYING_RUN.md`,
`docs/hackathon/H2_EVIDENCE_INDEX.md`. Immutable identifiers: purchase
`sha256:d754754d…`, intent root `sha256:0e335d02…`, manifest self-hash
`4bf6d10c…`.

## Demo instructions

0. `./scripts/judge_demo.sh` → the whole judge path in one command (verify frozen
   evidence, replay both gate outcomes, gate the live purchase, tamper a copy and
   watch it fail closed). No payment, no key, no network.
1. `make review` → open `docs/hackathon/site/index.html`. The page opens on the
   live sealed run and prints the gate word, its rule, and the artifact.
2. `counterproof verify-job evidence/coordination/coord-cf847643ea71044b` → 28
   artifacts, findings none.
3. `./scripts/demo.sh` → the mechanism on both outcomes (REJECT and ACCEPT).
4. `./scripts/h2_autonomous_coordination.sh --status` → window OPEN, slot
   CONSUMED, so **no new payment is required**.

## Boundaries (state these, do not hide them)

Testnet only; test USDC; no production revenue. One provider, one chain, one
asset, one action type, small N — provider *diversity*, not independence.
`CONFIRMED_UNDER_POLICY`, not irreversible. Hashes are tamper-*evident*, not
tamper-proof. Zero external users; all evidence is first-party.
