# Economics and spending discipline

Counterproof treats purchased intelligence as a cost to be spent only when it buys
information, and tracks what that spend actually yields — with honest denominators.

## Value of information (Phase 3E)

`verification/voi.py` produces a transparent `verification_need_score` in [0,1] and
a `procurement_decision` (`NO_PURCHASE_NEEDED` / `PURCHASE_COUNTEREVIDENCE`). The
score is a clamped weighted sum of explicit, inspectable signals — risk tier,
security-sensitive paths, parser/serializer changes, retry/timeout changes, change
size, baseline failure, coverage gap, dependency/migration touches. Every factor
and weight is emitted in JSON. **There is no hidden LLM scoring**, and it is not
claimed to be mathematically optimal. A trivial docs change does not spend; an
auth change does.

## Multi-claim aggregation (Phase 3G)

Counterproof can buy N independent falsification claims. This is **not** "model
voting": each claim is reproduced locally and independently, and only
locally-established facts are aggregated (`verification/aggregate.py`). Metrics:

- `claims_purchased`, `claims_reproduced`, `claims_discarded`
- `unique_contradictions` (admissible, de-duplicated by witness digest)
- `supportive_reproductions`
- `COUNTEREXAMPLE_YIELD = unique_admissible_contradictions / paid_claims`
- `COST_PER_VERIFIED_CONTRADICTION = total_usdc / unique_admissible_contradictions`
  (reported as **null** when the denominator is zero — never zero or infinity)

## Provider economics (Phase 3J)

`verification/economics.py` tracks, per provider / routing path: calls, USDC spent,
claims returned, usable/reproducible claims, unique reproduced contradictions,
latency, malformed and irrelevant responses. It derives `empirical_yield =
reproduced_useful_claims / paid_claims` and reports it **beside its sample count**.
No "trust score" is derived from a single observation; any rate below
`MIN_MEANINGFUL_SAMPLE` is flagged `low_sample`, and ranking is offered only over
providers with a statistically meaningful sample.

## Amplification (Phase 3D)

- `INTELLIGENCE_AMPLIFICATION = derived_local_cases / paid_claims`
- `VERIFIED_AMPLIFICATION = unique_reproduced_failures / paid_claims`

These are judge-facing: one paid claim can seed many free local probes, but only
the ones that reproduce count toward verified amplification.

## Status: measured vs not

> **Updated 2026-11-01 after the qualifying run.** Seven real testnet purchases have
> now occurred — six `VALIDATION`/`PRE_EVENT` plus one `QUALIFYING` run — so the counters below have a real —
> but very small — sample. Do not read a rate off three deliveries.

Provider economics and amplification are therefore **populated but not
statistically meaningful yet**: one provider, one chain, one asset, six sealed
deliveries. `empirical_yield` is still reported beside its sample count and
flagged `low_sample` below `MIN_MEANINGFUL_SAMPLE`.

The mutation benchmark (BENCHMARK.md) remains the only end-to-end *measurement of
the local reproduction mechanism*, and it did not change. What is still **not**
measured: whether paid external intelligence detects more than the fixture
demonstrates, and whether it beats a cheap local baseline.
