# Claim / evidence matrix

Every material claim in the dossier, with the artifact that supports it, whether a stranger can
reproduce it, and how confident we are. Anything not supported is marked **NOT YET DEMONSTRATED**.

**Confidence legend.** `A` = re-verified during this audit against chain/code/files · `B` = supported
by a sealed artifact produced by a real run · `C` = supported by tests only · `D` = argued, not
measured (an inference) · `E` = not demonstrated.

**Reproducible?** `local` = no network, no key needed · `chain` = needs a read-only Sepolia RPC ·
`manual` = needs a funded key and a deliberate run · `no` = the specific historical event cannot be
re-run, only its artifacts checked.

---

## 0. Strict outcome matrix (H2)

| Claim | Status |
|---|---|
| Counterproof can discover Telegraph providers | **VERIFIED** — 21 considered, every rejection recorded |
| Counterproof can autonomously purchase Telegraph intelligence | **VERIFIED** — one qualifying submission |
| H2 purchase occurred inside event window | **VERIFIED** — `IN_EVENT_WINDOW`, gate preflight |
| Payment settled | **VERIFIED** — `CONFIRMED_UNDER_POLICY`, block 12037311, depth 2 |
| Duplicate same-epoch qualifying purchase blocked | **VERIFIED** — sentinel `purchase_count: 1`; gate `BLOCK` |
| Provider response delivered | **VERIFIED** — 939 bytes, HTTP 200, signal hash |
| Evidence bundle integrity checks pass | **VERIFIED** — 28 artifacts, findings: none |
| Verdict independently recomputes | **VERIFIED** — stored = recomputed `INCONCLUSIVE` |
| Provider security claim was proven | **NOT DEMONSTRATED** — no executable block |
| Provider security claim was disproven | **NOT DEMONSTRATED** — no local differential |
| Intent metadata is perfectly consistent across all Telegraph layers | **FALSE FOR OBSERVED RUN** — `SECURITY_REVIEW` vs `FACT_CHECK` |
| Counterproof is mainnet-production-ready | **NOT DEMONSTRATED** — see `MAINNET_READINESS.md` |
| Independent external adoption exists | **NOT YET DEMONSTRATED** — zero third-party use |

---

## 1. Deterministic core (Phase-1 spine)

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 1.1 | Patch identity is a fixed command over two commits, raw stdout hashed; unchanged by a dirty tree | test | `tests/unit/test_patch_identity.py` | local | A |
| 1.2 | Candidate payloads execute in a real isolation boundary (Docker or bubblewrap) | integration test + observed environment record | `tests/integration/test_sandbox_backends.py`; `evidence/demo/…/verification/environment.json` | local | A |
| 1.3 | The sandbox denies network, host env, host FS writes; caps output and wall clock | adversarial tests | `tests/adversarial/test_sandbox_isolation.py` | local | A |
| 1.4 | Docker additionally enforces cgroup v2 memory and PID caps; **bubblewrap does not** (disclosed) | test + `SECURITY.md` | same | local | A |
| 1.5 | A candidate's `claimed_property` is separate from what execution showed; unregistered refs are downgraded and cannot block | tests | `tests/unit/test_policy_and_properties.py` | local | A |
| 1.6 | FAIL-CLOSED: no usable backend ⇒ raise, never run unsandboxed | test | `tests/unit/test_classification.py`, `tests/unit/test_verdict.py` | local | A |

## 2. Payment safety

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 2.1 | Spend is bounded before any signature: per-call, epoch, chain, token, payee, domain, resource, amount, TTL | code + live preflight trace (13 checks) | `spend_policy.py`; `evidence/coordination/…/coordination_trace.jsonl` | local | A |
| 2.2 | Attempt marker committed **before** the socket write | code + journal | `ledger.py::transition`; `PAYMENT_SUBMITTING` event | local | A |
| 2.3 | At-most-once: a same-epoch re-run issues no signature and no send | integration test | `tests/integration/test_coordination_offline.py::test_second_live_run_on_same_epoch_does_not_resubmit` | local | A |
| 2.4 | Purchase identity excludes run id, output path, quote and provider | code | `ledger.py::logical_purchase_id` | local | A |
| 2.5 | Nonce uniqueness is a DB constraint spanning epochs | code | `ledger.py::allocate_nonce` | local | B |
| 2.6 | Recovery never re-signs: every post-release stage has `may_spend = False` | code + tests | `recovery.py::POLICIES` | local | A |
| 2.7 | **Seven real testnet payments, zero duplicates** (six pre-event, one qualifying) | 7 txs re-fetched from RPC; ledger reports 0 duplicates | `evidence/coordination/*/settlement_proof.json` | chain | A |
| 2.8 | A second machine sharing the wallet is **out of scope** | doc | `SECURITY_MODEL.md §7` | — | B |
| 2.9 | Not proof against a *malicious token contract* | doc | `CLAIMS.md` addendum | — | B |

## 3. Authorization / EIP-3009

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 3.1 | EIP-3009 typed data is signed and **locally recovered**; signer must match the authorizer | code + live run | `payer/eip3009.py`; `authorization.json` | local | A |
| 3.2 | Validity window hard-capped at 120 s | code | `eip3009.py::MAX_WINDOW_SECONDS` | local | A |
| 3.3 | Domain pin matches the deployed token's on-chain `DOMAIN_SEPARATOR()` | profile note | `config/telegraph/sepolia.yaml` | chain | B |
| 3.4 | The **usable signature is deliberately not persisted** | code + bundle | `jobbundle.py` docstring; `payment.safe.json` | local | A |
| 3.5 | The `escrow` rail is parsed and recorded but **never signed** | code + observed accept | `spend_policy.py`; `quote.json` | local | A |
| 3.6 | Buyer needs **no gas** on the `exact` rail | route ladder note + 0 ETH balance | `funding_route_evaluation.json` | chain | A |

## 4. Verification and verdict

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 4.1 | Provider prose is parsed into a bounded action; only a fenced pytest containing `def test` is executable | code + tests | `intelligence/extract.py` | local | A |
| 4.2 | Provider `verdict`/`confidence` are recorded and then ignored | pure mapping + both demo cases | `jobbundle.py::derive_verdict` | local | A |
| 4.3 | A reproduced blocking contradiction is the *only* route to `REJECT` | pure mapping with stated guarantee | `reproduce.py` | local | A |
| 4.4 | A non-reproducing purchase is **rejected, not forwarded** | sealed demo negative bundle | `evidence/demo/negative/…/verification/result.json` | local | A |
| 4.5 | Reproduction is 3×BASE vs 3×HEAD with project attribution | code + sealed result | `reproduce.py::REPEATS = 3` | local | A |
| 4.6 | Raw streams are **not** byte-stable across runs (pytest embeds elapsed time); only the verdict-relevant result is claimed reproducible | doc | `CLAIMS.md` §4 | — | A |
| 4.7 | One action type only; a prose-only answer yields `INCONCLUSIVE` even if correct | doc + live run | `LIMITATIONS.md §9` | — | B |

## 5. Observation, reconciliation, evidence

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 5.1 | Observation uses a different code path from submission | code + `observer_is_not_the_submitter: true` | `observer.py` | local | A |
| 5.2 | "Included" is not "confirmed": depth is enforced against a named policy | code + sealed proof | `observer.py::FinalityPolicy`, `DEPTH_2` | local | A |
| 5.3 | `CONFIRMED_UNDER_POLICY` never claims irreversibility | policy record terms | `payment_observation.json` | local | A |
| 5.4 | A changed block hash or decreased height demotes to `REORGED` | code + fixtures | `observer.py` | local | A |
| 5.5 | **No real reorg was observed** | doc | `LIMITATIONS.md`, `NEXESCROW…` | — | E→C |
| 5.6 | Reconciliation is recomputed from files and emits explicit mismatches | code + sealed output | `reconciliation.py` | local | A |
| 5.7 | Evidence is write-once and tamper-**evident** (not tamper-proof) | code + adversarial tests | `jobbundle.py`; `tests/adversarial/test_tamper.py` | local | A |
| 5.8 | `verify-job` recomputes every hash **and re-derives the verdict** | code + audit run (`17 artifacts, findings: none, exit 0`) | `verify_job_bundle` | local | A |
| 5.9 | A host that re-seals everything consistently can still lie | doc | `SECURITY_MODEL.md §6` | — | D |

## 6. Coordination experiment

| # | Claim | Evidence | Location | Repro | Conf |
|---|---|---|---|---|---|
| 6.1 | 8 sealed coordination bundles, 5 distinct coordination ids | bundles with manifests | `evidence/coordination/*/manifest.json` | local | A |
| 6.2 | 79 transitions / 79 autonomous / 0 human-required across the 5 distinct sealed runs | `autonomy_metrics.json` | same | local | A |
| 6.3 | 96 transitions / 95 autonomous / **1 human-required** across all 8 bundled metric files | `autonomy_metrics.json` | same | local | A |
| 6.4 | `transition_autonomy_ratio = 1.0` is experiment-specific, not a measure of intelligence | the metric's own `ratio_definition` string | same | local | A |
| 6.5 | Best run reached `SETTLEMENT_CONFIRMED` **inside the run** at depth 2 with matching logs, 18/18 autonomous | sealed bundle | `coord-d373f8021b658583/settlement_proof.json` | chain | A |
| 6.6 | A **lost HTTP response did not lose the payment**; recovery used two independent chain signals and never re-sent | `RECOVERY_NOTE.md` + `finality_observation.late.json` | `coord-c80bd5b3d6bffaa6`, `coord-fa2cca711a395409` | chain | A |
| 6.7 | The agent funded itself from a configured sponsor, minting exactly the shortfall | `funding_attempts.json`, before/after balances | `coord-d373f8021b658583` | chain | A |
| 6.8 | The public faucet is a captcha boundary — **probed, not assumed** | `MANUAL_ACTION_REQUIRED.md` (403 + `INVALID_CAPTCHA`) | same | no | B |
| 6.9 | Actors are **roles in one process**, not separate services or models | journal `actor` labels + code layout | `journal.py` | — | A |
| 6.10 | Fixture-tested reorg handling meaningfully exercises demotion | tests | `tests/unit/test_coordination.py` | local | C |

## 7. Qualifying state

| # | Claim | Evidence | Repro | Conf |
|---|---|---|---|---|
| 7.1 | **Exactly one purchase has been made inside the event window** and it settled `CONFIRMED` under policy | `coord-cf847643ea71044b/payment_observation.json`, `settlement_proof.json`, sentinel `purchase_count: 1` | chain + local | A |
| 7.2 | A pre-event validation record can never consume the qualifying slot | 19 unit tests (A–G) + integration | local | A |
| 7.3 | A qualifying record is machine-verifiable (9 required properties) | code | local | A |
| 7.4 | Force cannot bypass a valid sentinel for the same epoch | tests | local | A |
| 7.5 | The scheduled run completed the slot at 2026-11-01T00:07Z | journal `SENTINEL_WRITTEN`; sentinel `completed_at` | local | A |
| 7.6 | The accidental pre-event marker is preserved, not deleted | file on disk | local | A |
| 7.7 | A same-epoch retry cannot re-spend the qualifying slot | gate `BLOCK`; `purchase_count == 1`; ledger at-most-once | local | A |
| 7.8 | Routing id `5530` and registration id `4831` model one provider without an identity conflict | provenance model + 14 tests | local | A |
| 7.9 | The intent divergence is a non-fatal warning; payment and verdict are untouched | `provenance.json` `effects.*.modified_by_provenance: false` | local | A |
| 7.10 | The sealed bundle re-verifies byte-identically after a provenance pass | `check_sealed`; immutable test | local | A |

## 8. Tests and tooling

| # | Claim | Evidence | Repro | Conf |
|---|---|---|---|---|
| 8.1 | **840 collected / 840 passed / 0 failed / 0 skipped** where both sandbox backends are available; 801 passed / 17 skipped (bubblewrap-backend only) where `bwrap` cannot create unprivileged user namespaces — `REPRODUCIBILITY.md` §7.4 | `pytest -ra`, measured 2026-11-02T13:05:13Z→13:09:24Z, 251.01 s | local | A |
| 8.2 | Split: 649 unit, 78 integration, 91 adversarial | `--collect-only` per suite | local | A |
| 8.3 | `ruff check` clean; `ruff format --check` 177 files; `mypy --strict` clean (113 files) | commands run in this audit | local | A |
| 8.4 | CI runs lint, format, typecheck, three suites, and an e2e gate that must `REJECT` | workflow file | local | A |
| 8.5 | **No coverage gate and no mutation testing** — the test count is not coverage | absence of config | — | A |
| 8.6 | Offline demo reproduces both cases and re-verifies offline | `scripts/demo.sh` run in this audit | local | A |
| 8.7 | Benchmark is N=4 and explicitly not statistically significant | `BENCHMARK.md` | local | A |

## 9. Commercial

| # | Claim | Evidence | Repro | Conf |
|---|---|---|---|---|
| 9.1 | Zero external users, zero customers, zero revenue | nothing claims otherwise; no third-party evidence exists | — | A |
| 9.2 | Zero production money has moved | testnet only | — | A |
| 9.3 | Buyer = teams deploying coding agents faster than human review | argument | `TELEGRAPH_H2_ALIGNMENT.md §6` | — | D |
| 9.4 | Returns CI-native decisions (0/10/20) and fails closed to `HOLD` | code | `cli.py` | local | A |
| 9.5 | Cost/latency numbers are testnet numbers, not price points | docs say so repeatedly | — | A |
| 9.6 | Unit-economics model | framework, no production data | `dossier §22.1` | — | D |
| 9.7 | Business-model options | proposed | `dossier §22.2` | — | E |
| 9.8 | Market size | **not measured**; no figure asserted | — | E |

## 10. Mainnet

| # | Claim | Evidence | Repro | Conf |
|---|---|---|---|---|
| 10.1 | The money path migrates by configuration (chain, token, payee, domain, RPC) | pins are data, not code | local | A |
| 10.2 | The **operational envelope does not** (concurrency, secrets, RPC redundancy, observability) | gap table | — | D |
| 10.3 | Price ceiling is coupled to a hardcoded constant; demand multipliers can exceed it | profile + `resource_requirements.json` | local | B |
| 10.4 | Mainnet has **never been exercised on chain** | doc | — | A |
| 10.5 | Telegraph mainnet is planned Jan 2027 | official site | `[Ref 3]` | B |

## 11. Explicitly NOT YET DEMONSTRATED

| Claim | Status |
|---|---|
| "A qualifying event-window purchase has happened" | **YES — payment `CONFIRMED`.** The semantic result is `INCONCLUSIVE`; the bought answer had no runnable block |
| "Counterproof is production ready / mainnet ready / audited" | **NO** (no audit; mainnet never touched) |
| "Fully autonomous" | **NO** — a human created two key files; the funnel to a faucet is a browser |
| "Provider quality is measured" | **NO** — one provider, three deliveries |
| "Provider diversity" beyond one label | **NO** — the policy wants two; one was used |
| "Multi-provider agreement / quorum / voting" | **NO** — explicitly not implemented |
| "Paid intelligence improves detection" (vs baseline) | **NOT MEASURED** — the positive demo is a fixture |
| "Receipts prove the delivered bytes" | **NO** — only our own capture digest binds them |
| "Cryptographically proven / trustless" | **NO** — tamper-evident, not tamper-proof |
| "Generated revenue / has customers / adopts retention" | **NO** |
| "Session keys / smart accounts / EIP-7702 work" | **DEFERRED, untested** |
| "Real reorg handling" | fixtures only |
| "Escrow rail works" | parsed, never signed |
| "Multi-language target support" | Python/`pytest` only |
| "Saves money / reduces unsafe merges in real repositories" | not measured |
| "First ever X" | use "distinctive combination" — Season I `ProofPact` is prior art |

`[Repo: CLAIMS.md] [Repo: docs/LIMITATIONS.md]`
