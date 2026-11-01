# Counterproof Phase 3 — competitive hardening

Date: 2026-10-25 (UTC). Governing boundary preserved everywhere:
**Intelligence is purchased. Truth is reproduced.** *Status at that phase:* no real
payment, no wallet funding, no broadcast, no USDC spend. Not pushed to any remote.
Since superseded: the wallet is funded and seven real testnet purchases have run.

---

## COUNTERPROOF PHASE 3

- **architecture:** audited (3A). Target flow realised across new modules without
  touching the Phase-1 deterministic verifier. 901-coupling confined to the
  documented `mapping.py` isolation layer + overridable defaults; no "mock" on a
  live path; the one real duplication (`reproduce_locally` ↔ `engine._run_side`)
  is acknowledged and both now share the same classifier/sandbox primitives.
- **differential verifier:** 3B `verification/differential.py` — first-class
  base/head primitive with the exact 4 classes + `REPRODUCTION_ERROR`, N-run
  stability (`deterministic`/`flaky`/`unreproduced`), and an EXPLICIT policy
  threshold (`DifferentialPolicy.min_consistent_fraction`), not a hardcoded one.
- **reproduction stability:** repeated paired runs; only a stable base-PASS /
  head-FAIL meets admissibility; infra error never becomes evidence. Tested.
- **counterexample minimizer:** 3C `verification/minimize.py` — deterministic
  ddmin over lines; keeps only parseable, still-reproducing subsets (oracle owns
  execution); reports original/minimal size, reduction_ratio, reproduction_count,
  hashes.
- **local expansion:** 3D `verification/expand.py` — seeded, deterministic variant
  generator (boundary/off-by-one/empty/whitespace/Unicode/long/dup/reorder); no
  external model; records the seed; `INTELLIGENCE_AMPLIFICATION` defined.
- **verification-need engine:** 3E `verification/voi.py` — transparent weighted
  sum of explicit signals → `verification_need_score` + procurement decision;
  every factor in JSON; no hidden LLM scoring; trivial change → no purchase, auth
  change → purchase. Tested.
- **direct Telegraph mode:** 3F preserved (explicit miner + exact route).
- **Engine routing mode:** 3F `routing.py` + `run_engine_until_gate` — live
  zero-payment dry run against `/engine/v1/ask` reached the real 402 and stopped at
  the ceiling. Same downstream path as DIRECT; provider metadata not fabricated.
- **multi-claim evidence aggregation:** 3G `verification/aggregate.py` — N claims,
  each reproduced independently; aggregates reproduced facts, not votes;
  `COUNTEREXAMPLE_YIELD`, `COST_PER_VERIFIED_CONTRADICTION` (null when undefined),
  witness de-duplication. Tested.
- **mutation benchmark:** 3H `benchmark/` — 4 specimens (3 baseline-evading
  mutations + 1 clean control); computed results: BASELINE 0/3, COUNTERPROOF 3/3,
  INCREMENTAL 1.0, FALSE_POSITIVE 0/1, UNRESOLVED 0 — with an explicit small-N
  no-significance caveat. `benchmark.json` + `BENCHMARK.md`.
- **evidence DAG:** 3I `evidence/dag.py` — typed provenance graph, deterministic
  run-root digest, safe metadata only.
- **evidence verification:** 3I `counterproof verify-evidence` — detects altered
  content (resolver), altered reproduction/receipt, missing parent, cycle, changed
  decision, reorder/corruption, digest/run-root mismatch. Honest limitation
  documented (a re-sealed tamper is caught by the bundle verifier's recomputation,
  not the DAG alone). Tested.
- **provider economics:** 3J `verification/economics.py` — empirical yield beside
  sample counts; `low_sample` guard; ranking only over meaningful samples; no
  one-observation trust score.
- **dashboard data:** 3K `verification/dashboard.py` — one status object that
  visibly separates purchased intelligence from locally verified evidence.
- **adversarial hardening:** 3M — mapped in `THREAT_MODEL.md`; a real-sandbox
  malicious-miner suite proves no attack (nonsense / non-existent test / invalid
  code / false failure / unrelated pass-both) can force REJECT, with a control
  that a legitimate counterexample still does.
- **public-repo readiness:** 3L — README reframed (<20s + boundary + explicit
  non-claims); THREAT_MODEL / EVIDENCE_MODEL / TELEGRAPH_INTEGRATION / ECONOMICS
  docs added; readiness scan removed leaked run bundles (absolute paths) and 15 MB
  of raw API dumps; `.gitignore` covers them; author identity consistent;
  secrets scan clean.
- **current Telegraph compatibility:** 3N — verified live. Discovery, direct and
  Engine 402s, `CODE_PATCH_VERIFY` + related intents, and one real mismatch fixed
  (an asset-less `escrow` accept that previously broke parsing). Live-vs-doc
  differences recorded in `TELEGRAPH_INTEGRATION.md`, not silently rewritten.
- **tests:** **502 passed** (387 unit, 54 integration, 61 adversarial) in one
  whole-suite run; `ruff`, `ruff format --check`, `mypy --strict` (68 files) clean.
- **benchmark specimens:** 4 (3 mutated, 1 clean control).
- **secrets:** clean (no private key / mnemonic / reused credential; signer key
  never persisted; `POC004_PK` untouched).
- **git status:** clean after this commit; local-only, not pushed.
- **commit:** recorded with this report (see git log).

## COMPETITIVE METRICS AVAILABLE

Only metrics actually measured:

- Mutation benchmark (small N=4): BASELINE_DETECTION_RATE 0.0,
  COUNTERPROOF_DETECTION_RATE 1.0, INCREMENTAL_DETECTION 1.0,
  FALSE_POSITIVE_RATE 0.0, UNRESOLVED_RATE 0.0 — illustrative of methodology,
  NOT statistically significant.
- Differential/stability classification and the purchased-claim disposition matrix
  are exhaustively unit-tested.

NOT yet measurable (no live purchase has occurred): provider empirical yield,
`COUNTEREXAMPLE_YIELD`, `COST_PER_VERIFIED_CONTRADICTION`, and
`VERIFIED_AMPLIFICATION` on real data. The infrastructure exists and is unit-tested
with synthetic inputs; it will record real numbers from the first paid run.

## REMAINING BLOCKERS TO FIRST PAID RUN

1. A dedicated, faucet-funded **Base Sepolia** key provided via `--signer-env`
   (never a CLI arg; never a reused project key). None exists in the workspace.
2. The **broadcast step** is deliberately unimplemented (Phase 2.5 stops at
   SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED). It must: persist `PAYMENT_ATTEMPTED`
   before sending (machine already enforces this), send the `PAYMENT-SIGNATURE`
   retry once, capture the paid response + bind it locally, and on an ambiguous
   outcome fail closed.
3. Explicit human authorization for that single paid call (≈ $0 on testnet).

No blocker is a protocol mismatch: the live contract matches our implementation
after the Phase-3 escrow-accept fix.

## VERDICT

**PHASE_3_INCOMPLETE**

Rationale (honest): the gating subsystems for a first paid run are built and
verified — differential verifier, evidence DAG + offline verification, both
routing modes with a live Engine dry run, VoI, multi-claim aggregation, economics,
dashboard, a working (small) benchmark, and the adversarial/claim guards. But
Phase 3 as specified was not fully complete at that point: the broadcast path was
unbuilt by design (it is now built), provider-economics/amplification have no live samples, and the benchmark
is deliberately small (methodology, not scale). I will not label this
READY_FOR_SINGLE_PAID_END_TO_END_RUN while the broadcast step — the literal thing
a paid end-to-end run exercises — does not exist. The honest next step is to build
and test that broadcast step (still unpaid, against the state machine) and only
then move to funding.
