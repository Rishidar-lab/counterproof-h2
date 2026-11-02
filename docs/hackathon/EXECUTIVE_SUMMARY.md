# Counterproof — Executive Summary

**One page. If you read nothing else, read this.**

## What happened

During the H2 event window, Counterproof executed the qualifying Telegraph workflow: discovery →
bounded authorization → one paid purchase → independent settlement observation → delivery capture →
local verification → sealed evidence. The payment settled under policy. The provider delivered an
answer. The answer was not executable. Counterproof returned **`INCONCLUSIVE`** and froze the entire
chain anyway.

| | |
|---|---|
| Qualifying run | `coord-cf847643ea71044b`, epoch `h2-qualifying-1`, 2026-11-01T00:07Z |
| Payment | **`CONFIRMED_UNDER_POLICY`** — block `12037311`, 2 confirmations |
| Delivery | 939 bytes, HTTP 200, signal `0x98bf7422…488a92a` |
| Local reproduction | **none** — zero fenced pytest blocks |
| Verdict about the intelligence | **`INCONCLUSIVE`** / patch effect `NO_EFFECT` |
| Evidence | 28 artifacts; `verify-job` findings: **none**; manifest `4bf6d10c…c92725` |
| Second qualifying purchase | **BLOCKED** — the epoch is consumed |

## The problem

Coding agents produce patches faster than humans can review them. The patch already passed CI —
because the author's tests were written by the same process, so they share its blind spots. The
scarce resource is not more claims. It is a way to tell a **reproducible** claim from a **confident**
one.

## What Counterproof is

An autonomous verification agent that buys ranked software/security intelligence through Telegraph,
tries to reproduce the resulting claim in a local sandbox, and emits a tamper-evident record of what
was purchased, what was tested, and what was actually proven.

Purchased intelligence is an **externally supplied hypothesis**, never proof. The provider's own
`verdict` and `confidence` are recorded and then ignored. Only a locally executed differential — BASE
3×pass, HEAD 3×fail, attributable, for a repository-declared blocking property — can produce
`CONFIRMED`. A claim that cannot execute produces `INCONCLUSIVE`; a claim that fails to reproduce
produces `REJECTED`.

## Why Telegraph is necessary

Telegraph supplies what a patch author structurally cannot: **priced, ranked, attributable hypotheses
from other parties.** One HTTP contract, a live provider catalogue, a 402 price, a routed request, a
receipt and a per-call `signal_hash` — no account, no API key. The H2 run selected 1 provider from 21
considered, deterministically, and recorded every rejection.

## Why this is credible rather than a success story

Most agent demos would have stopped at “payment cleared, answer arrived”. Counterproof treats those
as separate facts and refuses to upgrade the second into truth.

> **A successful payment is not a true answer.**

The H2 run is the existence proof: the transaction layer worked end to end, and the semantic layer
still could not establish the provider's assertion. That is the product working, not failing.

## Provenance

The same call reports `SECURITY_REVIEW` from the provider execution path and `FACT_CHECK` from
Telegraph's stored routing and receipt metadata. Counterproof keeps five Intent layers and two
provider identifier namespaces (`5530` routing, `4831` registration) separate, and emits a non-fatal
`TELEGRAPH_INTENT_METADATA_DIVERGENCE` warning. Settlement and verdict are untouched. This is not
fraud, a confirmed vulnerability, or two providers.

## Buyer

A CI/security pipeline already operating multiple AI and code-intelligence providers, which needs one
admission layer before any purchased claim can block a merge. It returns a decision CI understands
(`MERGE` / `HOLD` / `REJECT`, exit 0/10/20) and fails closed: an unusable purchase degrades to
`HOLD`, never a false `REJECT`.

## Current demonstrated status — honest

| | |
|---|---|
| Real testnet purchases | 7 (6 pre-event + **1 qualifying**) — zero duplicates |
| Total spend | 0.07 test USDC; testnet only |
| External users / customers / revenue | none / none / none |
| Provider diversity | 1 provider, 4 deliveries, 2 non-executable semantic samples |
| Mainnet | configuration-shaped; operationally unproven; planned Jan 2027 |
| Test baseline | 840 collected: **840 passed / 0 failed / 0 skipped** with both sandbox backends available; 801 passed / 17 skipped (bubblewrap-backend only) where `bwrap` cannot create unprivileged user namespaces. Lint, format and strict mypy clean |

**Largest weakness: independent adoption.** Zero external users. Everything else is first-party,
re-verified, and reproducible offline — but first-party.

**Reproduce in one command:**
`.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b`
→ 28 artifacts, findings: none, `INCONCLUSIVE` recomputes, exit 0.
