# Evidence model

Counterproof produces two kinds of independently-verifiable evidence.

## 1. The evidence bundle (Phase 1/2)

A tar.gz with canonical-JSON artifacts, a hashed `EVIDENCE_INDEX`, and a verdict
that the offline verifier **recomputes** rather than trusts. See `ARCHITECTURE.md`.
`counterproof verify <bundle>` revalidates every hash and recomputes the verdict.

## 2. The evidence DAG (Phase 3I)

An explicit provenance graph (`evidence/dag.py`). Node types: `PATCH`,
`BASELINE_RUN`, `PROCUREMENT_DECISION`, `TELEGRAPH_REQUEST`, `X402_CHALLENGE`,
`PAYMENT_AUTHORIZATION`, `PAYMENT_RECEIPT`, `PURCHASED_RESPONSE`, `NORMALIZED_CLAIM`,
`REPRODUCTION`, `MINIMIZED_WITNESS`, `DERIVED_TEST`, `DECISION`.

Every node carries: `node_id`, `type`, `content_sha256`, `timestamp`, `parents`,
and `safe_metadata` (never a secret). A deterministic `run_root_digest` is computed
over the canonicalized (id-sorted) node set.

`counterproof verify-evidence <EVIDENCE_DAG.json>` detects:

- altered node content (via a content resolver against the real artifacts),
- altered reproduction / receipt metadata (same),
- a missing parent,
- a cycle,
- an unknown node type or malformed digest,
- a changed decision that no longer descends from an admissible reproduced
  contradiction,
- a run-root mismatch (any un-re-sealed field edit, or a tampered root).

### Honest limitation

The DAG is **our** provenance structure. It does **not** claim that a Telegraph
payment receipt cryptographically authenticates the returned body bytes; the
response body is bound solely by Counterproof's local capture digest
(`delivery_binding.json`, Phase 2). A fully re-sealed tamper of both an artifact
and its node digest is caught not by the DAG alone but by the decision
recomputation in the bundle verifier, which re-derives the verdict from the
reproduced facts.

## Minimized witnesses (Phase 3C)

A reproduced counterexample can be reduced by deterministic ddmin to the smallest
line-subset that still parses and still reproduces BASE=PASS / HEAD=FAIL (confirmed
by an oracle that owns all execution). Recorded: `original_size`, `minimal_size`,
`reduction_ratio`, `reproduction_count`, and the minimal witness with its hash.

## Derived tests (Phase 3D)

From one reproduced witness, a deterministic, **seeded** generator derives many
free local adversarial variants (boundary, off-by-one, empty, whitespace, Unicode,
very-long, duplicated, reordered). The seed is recorded so the set is reproducible.
No external/paid model is used. A derived variant is admissible only if it
reproduces locally — exactly like a purchased claim.
