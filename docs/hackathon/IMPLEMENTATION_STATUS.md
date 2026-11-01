# Counterproof — implementation status at architecture freeze

Inspected commit: `a96eff5a56d7641c00237fb8a9bd387ee523f14e`.
Assessment date: 2026-10-26 UTC. Initial worktree clean. Only the three
`docs/hackathon/` specification documents were added in this run; no implementation,
configuration, fixture, or test source was changed. No live signing, funding,
paid network request, deployment, or remote publication was performed. Existing
signer tests exercised offline signatures with test keys.

> **Update 2026-10-26 (F1 run):** the local deterministic verification layer
> (spec §4 verification records, §10–§12) was implemented on top of freeze commit
> `6641eed`. See [F1_DETERMINISTIC_VERIFIER_RESULT](#f1_deterministic_verifier_result)
> at the end of this file. Rows 11–15 and 20 below carry an `F1:` note describing
> what changed; their overall status stays AMBER because the rows also cover
> pipeline/live integration that F1 did not touch. Payment execution remains
> unimplemented and disabled.

Status is against [ARCHITECTURE_SPEC.md](ARCHITECTURE_SPEC.md), not merely whether
a similarly named file exists. `GREEN` = implemented and tested within the stated
scope; `AMBER` = partial; `RED` = absent; `BLOCKED` = an identified external
dependency prevents that acceptance milestone. Missing code is RED/AMBER, not an
external blocker. These are architecture interpretations based on the files and
test observations below, not a claim of an external security audit.

## Observed validation

The existing whole suite was run, without changing it:

```text
2026-10-26T02:39:45Z
COMMAND: .venv/bin/python -m pytest -ra --basetemp=/home/parzival/counterproof-architecture-20261026-0HMPP9/pytest
502 passed in 149.11s (0:02:29)
EXIT_CODE: 0
2026-10-26T02:42:15Z
```

This is an excerpt, not a replacement for raw output. Full stdout/stderr and
timestamps: [pytest.log](/home/parzival/counterproof-architecture-20261026-0HMPP9/pytest.log).
No failures or skips were reported. Lint, format and type checks were not rerun
for this documentation-only change. `docs/PHASE3_REPORT.md` separately reports
502 passing tests and clean static checks at its historical checkpoint; those
are historical claims, not fresh observations of static checks here.

The passing tests cover the implemented fixture/offline behavior. They do not
prove live settlement, the new V2 contract, crash/concurrency safety, or a useful
paid provider response. A synthetic receipt string used by tests is not a
transaction receipt verified on-chain.

## Required components (all 20 requirements)

Paths in this table are relative to the repository root.

| # | Required component | Status | Observed implementation/tests | Missing acceptance evidence or work |
|---|---|---|---|---|
| 1 | Verification-need engine | AMBER | `src/counterproof/verification/voi.py`; `tests/unit/test_verification_core.py` tests transparent score/threshold | `pipeline.py` never calls `assess`; combine with mandatory policy requirements and persist decisions |
| 2 | Telegraph intent selection | AMBER | `procurement/telegraph/routing.py` constructs engine intent requests; `tests/unit/test_telegraph_routing.py` | Deterministic intent fallback, capability/schema filtering, decision integration; no fabricated mapper for code intent |
| 3 | Provider/miner discovery | AMBER | `discovery.py` captures/hashes catalogue bytes and selects explicit active ID; adapter/routing tests; historical discovery artifacts | Current schema/freshness/origin validation, intent-aware selection and provider identity accounting in run flow |
| 4 | x402 challenge handling | AMBER | `challenge.py` parses base64 402; `test_telegraph_spend_policy.py`, `test_telegraph_adapter.py` | Exact V2/types/duplicate keys/header rules, bounded offers, mandatory resource, supported transfer-method checks |
| 5 | Strict network and token validation | AMBER | `spend_policy.py` pins chain/asset/payee; payer separately hardcodes Sepolia; wrong-chain/token/payee tests pass | RPC chain/token/domain checks, configurable independently pinned profiles, origin/SSRF validation, zero/negative/stale edge cases |
| 6 | EIP-3009 authorization | AMBER | `payer/eip3009.py`, `payer/exact_evm.py`; full local signing/recovery and mutation tests in `test_telegraph_signer.py` | On-chain token-domain compatibility, strict approved immutable tuple, restart-safe nonce binding and secret-safe representations |
| 7 | Payment state machine | AMBER | `payment_machine.py` persists seven states; transition/restart tests | Transactional persistence, complete legal transition table, identity validation, journal, concurrency and recovery semantics |
| 8 | Duplicate-payment prevention | AMBER | In-memory `_paid` guard in `adapter.execute_paid`; attempted-state check in `begin_attempt` | Unified durable guard across processes/runs/output directories, nonce uniqueness, budgets; backward setters currently bypass terminality |
| 9 | Ambiguous-broadcast handling | AMBER | ATTEMPTED/AMBIGUOUS states block ordinary `begin_attempt`; restart tests | Actual paid transport integration, nonce/receipt reconciliation and safe no-exposure proof; no reset path |
| 10 | Counterexample extraction | AMBER | `mapping.py` extracts fenced pytest from output/choices; purchased-prose tests | Versioned supported paid response contract, structured oracle inputs and candidate V2; live candidate rejected by current mock-only schema |
| 11 | Deterministic BASE/HEAD differential verification | AMBER | `reproduction/engine.py` executes three times per side; integration/adversarial suite passes; `verification/differential.py` has tested classifier. **F1:** `identity/revision.py` (immutable BASE/HEAD/tree/root-commit identity + binding checks), `verification/execution.py` (strict per-run outcome: no PASS without a non-skipped report of the expected module; fixed argv template), `verification/differential.py::aggregate_strict` (exactly 3+3 paired, no truncation/vote/fraction), `verification/oracles.py` (registry and executable oracle pinned at BASE; pytest candidates are DIAGNOSTIC/never blocking), `verification/reproducer.py`; `tests/unit/test_strict_differential.py`, `tests/integration/test_v2_sandbox.py` | End-to-end paid candidate path; wiring into `pipeline.run_gate`/v1 bundle; exact environment *content* identity (sandbox descriptor is still an image tag / python path) |
| 12 | Counterexample minimization | AMBER | `verification/minimize.py` has tested ddmin with injected pure test oracles. **F1:** `minimize_bounded` with trial/time budgets (≤32/≤120 s), per-trial records, final confirmation, original preserved, `ORACLE_CHANGED`/`CONFIRMATION_FAILED` stop reasons, structured-input reducer for ORACLE_INPUT witnesses; wired to the sandbox through the orchestrator; `tests/unit/test_bounded_minimize.py` | Pipeline integration; no global-minimality claim is made (recorded as bounded reduction) |
| 13 | Adversarial test expansion | AMBER | `verification/expand.py` generates seeded values; unit tests pass. **F1:** `materialize_variants`/`expand_and_verify` produce concrete executable inputs (one call-argument site per variant, assertion constants never mutated; JSON leaf per variant for oracle inputs), deduplicated, ≤16, each independently reproduced with provenance; generated/executed/reproduced counted separately; `tests/unit/test_materialized_expansion.py` | Pipeline integration |
| 14 | Evidence DAG | AMBER | `evidence/dag.py`, `verify-evidence` CLI; `test_evidence_dag.py`. **F1:** `evidence/nodes.py` + `EvidenceGraphV2`/`verify_graph_v2` (`cp-evidence-dag-2`): schema-checked typed nodes, required parent edges per §12, context equality, trust-class rules, one disposition per claim, orphan/conflict/cycle detection, content resolution with explicit `STRUCTURE_ONLY`, sealing immutability; `tests/unit/test_evidence_dag_v2.py` | Pipeline/bundle integration and `verify-evidence` CLI dispatch for V2 graphs; semantic recomputation exists only via `orchestrator.recompute_decision` |
| 15 | Immutable evidence hashes | AMBER | JCS + SHA-256 and index/bundle checks implemented/tested in `evidence/*`, hashing/evidence/tamper tests. **F1:** `evidence/store.py` write-once content-addressed store; normalized-vs-raw stream hashes; evidence hashes stable across equivalent runs (`test_evidence_hashes_are_stable_across_equivalent_runs`) | Independently retained roots; bundle integration; hashes still do not make storage immutable |
| 16 | Transaction receipt recording | AMBER | `binding.py` stores raw receipt headers and local request/response hashes; adapter unit tests | Strict receipt schema, RPC receipt/log/finality validation, real tx capture; no verified settlement record exists in inspected evidence |
| 17 | Judge-visible spend panel | RED | `verification/dashboard.py` only returns a Python dictionary; its data-model test passes | No rendered panel, history ledger, verified spend totals or transaction links |
| 18 | Base Sepolia/mainnet configuration separation | RED | Sepolia constants in `adapter.py` and `payer/exact_evm.py`; payer refuses other chains | Explicit validated profiles, token/domain/RPC/recipient/price-source config, separate wallet namespaces, mainnet disabled by default |
| 19 | Complete auditability | AMBER | v1 manifests, raw streams, canonical index and recomputed verdict tested | One integrated live trace including slots, ledger, settlement, reduction, expansion and DAG; paid-prose helper records stdout only |
| 20 | Fail-closed behavior where safety uncertain | AMBER | Sandbox absence, malformed fixture candidates, core HOLD gates and live-bundle refusal tested. **F1:** `policy/decision.py` consumes only read-back, hash-verified local evidence; provider SAFE/vulnerable statements, unreproduced candidates, corrupted DAGs, repository/worktree mismatches and unsettled required slots all fail closed (`tests/unit/test_decision_v2.py`) | New live boundaries, durable uncertain payment; V2 decision not yet wired to the v1 verdict/bundle |

`procurement/telegraph/*` and `verification/*` references above are under
`src/counterproof/` unless otherwise stated. No required end-to-end live
component is marked GREEN solely on the strength of unit helpers.

## Reusable GREEN foundations (narrow claims)

| Foundation | Status | Evidence and precise scope |
|---|---|---|
| Commit-to-commit patch identity | GREEN | `identity/patch.py`, `tests/unit/test_patch_identity.py`; fixed raw diff hash, dirty-tree separation |
| Existing fixture reproduction mechanism | GREEN | `reproduction/engine.py`, `tests/integration/test_reproduction.py`; three clean snapshots per side and tested fixture classifications |
| Implemented sandbox isolation controls | GREEN | `sandbox/runner.py`, `tests/adversarial/test_sandbox_isolation.py`; scope is the controls in `SECURITY.md`, with memory/PID guarantees for Docker only |
| Canonical artifact hashing | GREEN | `evidence/hashing.py`, `tests/unit/test_hashing.py`; raw and JCS SHA-256 primitives, not proof of historical authenticity |
| v1 bundle integrity/recomputation | GREEN | `verify/bundle.py`, `tests/adversarial/test_tamper.py`; supported LOCAL_TEST bundles and tested tamper cases |
| Offline EIP-3009 signing primitive | GREEN | `test_telegraph_signer.py`; typed-data signing, recovery and field mutation tests; not contract acceptance or settlement |
| Pure VoI/differential/ddmin/variant helpers | GREEN | `tests/unit/test_verification_core.py`; tested inputs only, not integrated operational guarantees |
| **F1** exact revision identity and binding | GREEN | `identity/revision.py`, `tests/unit/test_revision_identity.py`; immutable commit/tree/root-commit identity, dirty/moved-ref/repo/worktree/missing-object findings. Scope: local git repositories; `repository_id` is caller-supplied |
| **F1** canonical candidate (CandidateV2) | GREEN | `candidates/canonical.py`, `schemas/v2/candidate.schema.json`, `tests/unit/test_canonical_candidate.py`; deterministic JCS serialization, no authority fields (schema-enforced), untrusted conversion drops them |
| **F1** strict differential reproducer | GREEN | `verification/{execution,reproducer,differential,oracles}.py`, `schemas/v2/reproduction-record.schema.json`; 3+3 paired strict classification, BASE-pinned oracle binding, normalized evidence hashes; scripted + real-sandbox tests. Scope: local sandbox execution; not a paid-path claim |
| **F1** bounded minimization and expansion | GREEN | `minimize_bounded`, `materialize_variants`/`expand_and_verify`; budgets, provenance, final confirmation, original preserved; unit + one sandbox-backed test |
| **F1** V2 evidence nodes/DAG/store | GREEN | `evidence/{nodes,dag,store}.py`, `schemas/v2/evidence-{node,dag}.schema.json`; typed required edges, sealing, content resolution, `STRUCTURE_ONLY`; tamper tests. Scope: the V2 graph; the v1 graph/bundle verifier is unchanged |
| **F1** V2 decision engine + orchestrator | GREEN | `policy/decision.py`, `verification/orchestrator.py`, `schemas/v2/decision-core.schema.json`; §10 precedence, read-back verified inputs, offline `recompute_decision`. Scope: local evidence only; procurement slots resolve only with settlement supplied by the (absent) payment layer |

Keep these mechanisms. Make targeted correctness changes where the V2 contract
requires them; do not rewrite working components for style or rename phases as
a substitute for implementation.

## Specific gaps that control the implementation order

1. **No integrated live run.** `pipeline.run_gate` instantiates only
   `MockFixtureProcurement`/`NoProcurement`, forces `telegraph_enabled=False` and
   builds LOCAL_TEST bundles. `candidates/validate.py` and
   `schemas/candidate.schema.json` permit only mock candidates. The pure verdict
   and offline verifier intentionally reject claims of live support. Wiring
   requires versioned contracts and verified facts, not changing a boolean.
2. **State can move backward.** `record_not_authorized`,
   `record_authorization_required` and `record_signed_broadcast_disabled` call
   unrestricted `_set`. `_persist` uses `Path.write_text`, without an atomic
   cross-process transaction or durable uniqueness constraints. `load_or_init`
   accepts the stored run ID without binding it to the caller's request. The
   existing tests exercise `begin_attempt` refusal, not all reset/concurrency
   paths. This is a source-inspection finding, not a live double-spend claim.
3. **Separate guards are not composed.** `adapter.execute_paid` uses `_paid` and
   an injected callable, without consulting `PaymentMachine`. CLI signing writes
   the ready state; broadcast is explicitly refused. No transaction lookup/RPC
   reconciliation implementation was found in inspected `src/` and `tests/`.
4. **Challenge parsing is permissive.** It accepts any integer version, coerces
   fields with `str`/`int`, permits absent resource URLs, and has no receipt-age
   check. `SpendPolicy.authorize` does not compare its `resource_url` argument
   directly to the configured URL. `Accept.extra` remains mutable. The normalized
   challenge digest omits `maxTimeoutSeconds`. `http.py` silently slices oversized
   bodies and lacks a target-origin policy. New negative tests must cover these.
5. **Recovery is not token validation.** The signer takes domain name/version
   from the challenge and proves recovery locally. It does not establish that
   the deployed USDC domain matches. The signer overwrites `assetTransferMethod`
   with `eip3009`; explicit incompatible methods must instead be rejected.
   Only a nonce hash is exported, limiting later on-chain lookup. The
   `PreparedPayment` dataclass's default repr can expose a usable header even
   though the key-provider repr is redacted.
6. **Receipt capture is not payment verification.** `extract_receipt` records
   nullable raw strings. The text saying a receipt "proves payment" is too broad
   for an unvalidated header. No observed funded wallet or paid transaction is
   established by this review. Do not repeat old reports' workspace-wide claim
   that no suitable key exists: this run did not search unrelated credentials.
7. **Property naming is weaker than property proof.** `properties.resolve`
   checks registered kind/name, not assertion meaning. Registry bytes currently
   come from HEAD. The V2 contract pins authoritative oracle semantics before
   the patch and makes arbitrary purchased pytest diagnostic until confirmed.
   *F1:* addressed for the V2 path by `verification/oracles.py` (registry and
   oracle bytes read from the BASE commit; `PYTEST_FILE` is DIAGNOSTIC and
   never blocking; `ORACLE_INPUT` runs the same BASE oracle bytes on both sides
   with schema-validated candidate input). The v1 path is unchanged.
8. **Execution completeness needs strengthening.** `differential.aggregate`
   pairs only `min(len(base),len(head))` and permits fractional thresholds.
   `classify_from_report` treats exit 0 as PASS without positive test/report
   evidence and exit 1 without a report as PROJECT failure. Existing tests do
   not establish the stricter V2 admission contract.
   *F1:* `aggregate_strict` and `execution.strict_outcome` implement the V2
   contract; v1 `aggregate`/`classify_from_report` are retained unchanged for
   historical artifacts and are not used by the V2 decision.
9. **DAG checking can be structural only.** `verify_graph` skips missing resolver
   bytes and relies on metadata for contradiction ancestry; the CLI constructs
   file paths from node IDs. Neither validates an integrated run graph. The
   stronger missing-content, safe-path and semantic rules are proposed work.
   *F1:* `verify_graph_v2` reports `STRUCTURE_ONLY` whenever bytes are not
   resolved, validates safe relative paths, required typed edges and
   disposition accounting; `orchestrator.recompute_decision` recomputes the
   decision from resolved records. The `verify-evidence` CLI still targets v1.
10. **Environment identities and augmentation are incomplete.** Sandbox
    descriptors use an image tag or Python executable path, not full contents.
    ddmin has no execution budget; expansion returns values, not executed cases.
    `procurement/telegraph/reproduce.py` preserves only purchased stdout,
    unlike the core reproduction engine's stderr/report records.
    *F1:* budgets and materialized/executed expansion are implemented (rows 12,
    13). Environment content identity and the paid `reproduce.py` shortcut are
    unchanged.

These interpretations supersede overbroad readiness language in historical
phase reports for planning purposes. They do not retroactively change the
historical fixture results or assert that every hypothetical attack was tested.

## External acceptance dependencies

| Milestone/dependency | Status | Resolution/evidence required |
|---|---|---|
| First authorized live settlement | BLOCKED | Complete RED/AMBER payment prerequisites first; then operator-provided dedicated funded testnet signer/budget and separate authority to execute it |
| Exact useful paid provider response | BLOCKED | Official supported schema or captured authorized delivery; missing provider/input mapping must not be invented |
| Verified engine provider attribution | BLOCKED | Actual returned provider metadata/official contract; null cannot count as provider diversity |
| Mainnet live readiness | BLOCKED | Official supported Telegraph endpoint/payee plus independently verified mainnet token/domain/RPC/profile and operator budget |
| Event-period submission evidence | BLOCKED | H2 activity/transaction evidence during the event window; October dry runs are preparatory evidence only |

The first four are unresolved prerequisites, not claims of an upstream outage.
No wallet-funding inspection or present-day live Telegraph endpoint probe was
performed in this architecture run. Historical endpoint observations remain
dated observations in `docs/u3-evidence/` and `docs/TELEGRAPH_INTEGRATION.md`.

## Source provenance and raw artifacts

Repository evidence: `README.md`, `ARCHITECTURE.md`, `SECURITY.md`, `CLAIMS.md`,
`docs/EVIDENCE_MODEL.md`, `docs/TELEGRAPH_INTEGRATION.md`, phase reports,
`pyproject.toml`, `.github/workflows/ci.yml`, the specific source/test files cited
above, and `benchmark/BENCHMARK.md`. Their raw contents remain at the inspected
commit. The initial tree was inspected to depth two; subsequent reads were
restricted to relevant verifier, payment, Telegraph, policy, schema and tests.

Public primary sources were fetched read-only on 2026-10-26 UTC. Full HTTP
headers and response bodies are preserved in the session scratch directory
`/home/parzival/counterproof-architecture-20261026-0HMPP9/`, outside the repo:

| Artifact | URL | Raw body SHA-256 |
|---|---|---|
| `rules.html`, `rules.headers` | `https://hackathon.telegraphprotocol.com/rules` | `3857a670c76f24eda176608cc2cced7b728490aed0dd733bdd5d7dde8903e439` |
| `model-economy.html`, `model-economy.headers` | `https://hackathon.telegraphprotocol.com/missions/model-economy` | `612647c90e9d18efc4653e05d867c58829ad2ca4f5b193c52d7aeeffd3050ea3` |
| `exact-evm.md`, `exact-evm.headers` | `https://raw.githubusercontent.com/x402-foundation/x402/main/specs/schemes/exact/scheme_exact_evm.md` | `186111e25a5bdd5be839635ba1c441885567de09b57bdd93f78e465ca3b8e792` |

The fetched rules supersede a stale search snippet, specifically its claim of a
week-two automatic disqualification. Sources and user-required controls are
separated in [TELEGRAPH_REQUIREMENTS.md](TELEGRAPH_REQUIREMENTS.md). Recheck current
official rules before submission; neither an October snapshot nor a search
snippet fixes future competition policy.

## Downstream first files

In order: add `src/counterproof/procurement/telegraph/config.py` and explicit
profiles under `config/telegraph/`; extend `src/counterproof/schemas/loader.py`
with new V2 schemas; repair `src/counterproof/procurement/telegraph/payment_machine.py`
and add `ledger.py`; then harden `challenge.py`, `spend_policy.py`, `http.py`,
`payer/eip3009.py`, and `payer/exact_evm.py`. Corresponding test files are the
existing `tests/unit/test_telegraph_{payment_machine,spend_policy,signer,adapter}.py`
plus focused ledger/config tests. Do not start by enabling `--allow-broadcast`.

The exact ten-step order and STOP conditions are normative in sections 14–15 of
[ARCHITECTURE_SPEC.md](ARCHITECTURE_SPEC.md). Overall: **AMBER architecture
foundation; not ready to spend or submit as an integrated live product.**

## F1_DETERMINISTIC_VERIFIER_RESULT

Run date: 2026-10-26 UTC. Base commit: `6641eed1ad8a2f380b740558e9d29ac9b69fa511`
(architecture freeze). This run's commit is the one whose message reads
`feat: implement deterministic differential verification core`; its hash is in
`git log`, directly above the freeze commit. Result: **PASS** for the local
deterministic verification layer. No payment, signing, funding or network
interaction was performed; no payment code was enabled or changed.

### Completed components

| Task | Component | Files |
|---|---|---|
| 1 Exact revision identity | immutable BASE/HEAD commit+tree identity, root-commit repository fingerprint, worktree observations, binding re-check (`check_binding`) | `src/counterproof/identity/revision.py` |
| 2 Canonical candidate | CandidateV2 (`cp-candidate-v2`): deterministic JCS record, bounded fields, no authority fields, untrusted-descriptor conversion | `src/counterproof/candidates/canonical.py`, `schemas/v2/candidate.schema.json` |
| 3 Differential verifier | strict 3+3 paired classification (five explicit classes, task labels aliased), BASE-pinned oracle binding, `ReproductionRecordV2` | `src/counterproof/verification/{differential,execution,oracles,reproducer,context}.py`, `schemas/v2/{reproduction-record,run-context}.schema.json` |
| 4 Deterministic execution | raw + normalized stream hashes, evidence hashes exclude durations/temp paths/pids/timestamps; context hash excludes run id/start time | `verification/execution.py`, `verification/context.py` |
| 5 Minimization | `minimize_bounded` (≤32 trials, ≤120 s), per-trial records, final confirmation, original preserved, structured-input reducer | `verification/minimize.py`, `schemas/v2/reduction-record.schema.json` |
| 6 Expansion | materialized one-site variants, seed + generator version, provenance, dedup, ≤16, independent reproduction, generated/executed/reproduced counts | `verification/expand.py`, `schemas/v2/expansion-record.schema.json` |
| 7 Evidence nodes | typed, trust-classed, context-bound nodes with safe relative paths and derived `node_hash` | `src/counterproof/evidence/nodes.py`, `schemas/v2/evidence-node.schema.json` |
| 8 Evidence DAG | `EvidenceGraphV2`/`verify_graph_v2`: required parent edges per §12, cycles, orphans, dispositions, conflicts, content resolution, `STRUCTURE_ONLY`, sealing | `src/counterproof/evidence/dag.py`, `src/counterproof/evidence/store.py`, `schemas/v2/evidence-dag.schema.json` |
| 9 Verdict engine | `compute_decision` over `DecisionInputs` (no field for external statements); §10 precedence; read-back verified inputs; `recompute_decision` | `src/counterproof/policy/decision.py`, `src/counterproof/verification/orchestrator.py`, `schemas/v2/{decision-core,disposition}.schema.json` |
| 10 Resource bounds | timeout/output cap via `SandboxLimits`, fresh snapshot working dir, cleared sandbox env, one execution at a time, fixed argv template, validated filenames, payload/input size bounds | `verification/execution.py`, `candidates/canonical.py` |
| 12 Schema dispatch | explicit `version="2"` dispatch, strict JSON loader (duplicate keys, non-finite, depth) | `src/counterproof/schemas/{loader,validation}.py` |

### Unresolved (not in this run's scope, or deliberately left)

* Not wired into `pipeline.run_gate`, the v1 bundle/index, `VERDICT.json` or the
  `verify-evidence` CLI (spec §14 steps 8–9). The V2 layer is a library with
  its own sealed `EVIDENCE_DAG.json` + write-once artifact tree.
* Procurement slots resolve only with `settled_slots` supplied by the payment
  layer, which does not exist; any `required_slots > 0` therefore HOLDs.
  This is the intended fail-closed behaviour, not a defect.
* Sandbox environment identity is still a descriptor (image tag / python path),
  not a content digest.
* The `ORACLE_INPUT` reducer handles optional top-level keys and top-level list
  items only; the `PYTEST_FILE` reducer is line-based ddmin.
* Node capture times make `run_root_digest` per-run; record evidence hashes and
  the decision inputs digest are the cross-run stable identifiers.
* v1 `differential.aggregate` (fractional threshold) and `classify_from_report`
  are retained unchanged for historical artifacts; they are not consulted by the
  V2 decision.

### Tests

Baseline (before changes, this run, raw log in the session scratchpad):
`502 passed, 0 skipped, 0 failed` (collected 502).

Added: 139 tests in `tests/unit/test_{schemas_v2,revision_identity,canonical_candidate,
strict_differential,bounded_minimize,materialized_expansion,evidence_nodes_v2,
evidence_dag_v2,decision_v2}.py` and `tests/integration/test_v2_sandbox.py`
(3 real-sandbox tests). No existing test was deleted, weakened or skipped; no
new skip was introduced.

Full suite after changes (excerpt of the raw log, kept in the session scratchpad
outside the repository):

```text
2026-10-26T05:03:26Z
COMMAND: .venv/bin/python -m pytest -ra --basetemp=<scratchpad>/final/pytest -p no:cacheprovider
641 passed in 174.79s (0:02:54)
EXIT_CODE: 0
2026-10-26T05:06:21Z
```

Totals: baseline 502 · added 139 · final 641 passed · 0 failed · 0 skipped.
Both sandbox backends (docker, bubblewrap) were available on the test host, so
no sandbox-marked test was skipped.

Static gates: `ruff check .`, `ruff format --check .`, `mypy` (strict) all clean.


---

## Addendum 2026-10-31 — H2 procurement + verification path implemented

Written after the event window was defined but before it opened. No payment has
been made. Base commit: the one whose message reads *"feat: implement deterministic
differential verification core"*, plus the uncommitted-then-committed work of this
run (see git log).

Implemented on top of the F1 layer, following ARCHITECTURE_SPEC §14 steps 1-9
(step 10, the authorized live acceptance, is now `DONE` — see the table):

| Step | Status | Where |
|---|---|---|
| 1 V2 contracts and profiles | PARTIAL | `procurement/telegraph/config.py`, `config/telegraph/*.yaml` (profiles, pins, redaction). Payment record schemas are implemented as strict dataclasses rather than new JSON schemas. |
| 2 Durable ledger/state machine | DONE | `procurement/telegraph/ledger.py` (SQLite, `synchronous=FULL`, `BEGIN IMMEDIATE`, legal-transition table, reservations, nonce uniqueness, hash-linked event log, export) |
| 3 Strict transport/challenge/signer | DONE (this path) | `service.validate_quote` (profile pinning, resource/domain/freshness/ceiling), payer gains profile-driven chain/asset/domain and a public nonce |
| 4 One-shot paid transport + reconciliation | DONE | `paid.py` (single submission, receipt claims with PRESENT/NOT_PROVIDED/UNPARSEABLE), `settlement.py` (chain id, receipt status, finalized head, AuthorizationUsed + Transfer log matching) |
| 5 Need/discovery/intent/provider integration | PARTIAL | deterministic intent/provider selection, engine direct-route request builder, selection evidence. The VoI/risk tier is not yet wired to the purchase decision. |
| 6 Candidate/property/reproduction integration | PARTIAL | provider text -> constrained action -> `reproduce_locally` against BASE/HEAD with the BASE-pinned registry; the V2 `oracles.py`/`orchestrator.py` are still not the path used by `procure` |
| 7 Minimization and expansion | NOT WIRED | libraries exist and are tested; `procure` does not call them |
| 8 DAG, offline verifier, live verdict adapter | PARTIAL | a v1-style job bundle with manifest + recomputed verdict exists (`evidence/jobbundle.py`, `counterproof verify-job`); the V2 evidence DAG is not used by the new path |
| 9 Spend report and E2E acceptance | DONE | `counterproof ledger` (text/JSON) **and a rendered read-only page**: `counterproof review` / `make review` writes `docs/hackathon/site/` from the sealed bundle, including a spend-boundary panel; offline E2E tests exist |
| 10 Authorized live acceptance | DONE | seven real testnet purchases: six `PRE_EVENT` validation runs (2026-10-31) and one `QUALIFYING` in-window run (2026-11-01T00:07Z, `CONFIRMED_UNDER_POLICY`); the qualifying slot is now `CONSUMED` |

Live-vs-doc drift found and recorded: the devnode moved from Base Sepolia
(`eip155:84532`, USDC `0x036CbD…`, payee `0x5a2324…`) to **Ethereum Sepolia**
(`eip155:11155111`, test USDC `0xcc194e…`, payee `0x3624EB…`), and the catalogue's
intent labels are now suffixed (`SECURITY_REVIEW_GENERAL`,
`CODE_PATCH_VERIFY_GENERAL`). Both are captured in
`config/telegraph/sepolia.yaml` with the observation date, and the older contract
is preserved as `config/telegraph/base-sepolia-historical.yaml` (typo: see the
file). A challenge that disagrees with the pin is a STOP, never an automatic
adoption.

New commands: `counterproof doctor`, `procure` (dry run by default, `--live`
requires `COUNTERPROOF_ENABLE_REAL_PURCHASE=true`), `verify-job`, `ledger`,
`demo`; `scripts/demo.sh`, `scripts/h2_run.sh`, `scripts/h2_wallet.sh`.
