# Threat model

Counterproof executes untrusted code (purchased counterexamples, the patch under
test) and consumes untrusted bytes (provider responses, evidence bundles from
anywhere). Its security rests on one principle: **a purchased claim is inert until
Counterproof reproduces it locally inside a sandbox**, and nothing a provider sends
can reject a patch unless it reproduces a blocking contradiction.

No external security audit has been performed. Every control below is exercised by
this repository's own adversarial tests.

## Adversarial surface and where each is handled (Phase 3M)

| Attack | Control | Tested in |
|---|---|---|
| Malicious miner prose / nonsense | not a test → MALFORMED, no effect | `test_telegraph_malicious_miner.py`, `test_telegraph_reproduce.py` |
| Prompt injection in purchased output | output is data, never instructions; only extracted pytest is executed, in the sandbox | `reproduce.py`, sandbox tests |
| Command injection in generated tests | runs only inside the sandbox; no host shell | `test_sandbox_isolation.py` |
| Path traversal (bundle) | `safe_extract` rejects `..`/absolute/links/devices | `test_evidence.py` |
| Filesystem writes outside sandbox | read-only source mount; host file provably unchanged | `test_sandbox_isolation.py` |
| Network use during reproduction | `--network none` / `--unshare-net` | `test_sandbox_isolation.py` |
| Fork bomb / infinite loop | cgroup `pids-limit` (docker); wall + CPU limits | `test_sandbox_isolation.py` |
| Memory bomb | cgroup memory (docker) | `test_sandbox_isolation.py` |
| Huge stdout | output cap, over-cap drained | `test_sandbox_isolation.py` |
| Payment challenge mutation | spend policy re-validates network/asset/amount/payTo/resource/scheme | `test_telegraph_spend_policy.py` |
| Recipient (payTo) substitution | pinned payTo; mismatch REJECTS | `test_telegraph_spend_policy.py` |
| Asset-less / escrow accept shadowing | parser keeps it; policy selects the supported exact accept | `test_telegraph_routing.py` |
| Repeated 402 / duplicate authorization | at-most-once payment machine; no automatic retry | `test_telegraph_payment_machine.py` |
| Stale authorization | validity window hard-capped (≤120s) | `test_telegraph_signer.py` |
| Ambiguous timeout after submission | `PAYMENT_OUTCOME_AMBIGUOUS` fails closed, human review | `test_telegraph_payment_machine.py` |
| Response substitution | local response digest in `delivery_binding`; receipt cannot substitute | `test_telegraph_adapter.py` |
| Evidence tampering | bundle verifier recomputation; evidence-DAG `verify_graph` | `test_tamper.py`, `test_evidence_dag.py` |
| Fake receipt metadata | receipt presence recorded honestly; never authenticates body bytes | `test_telegraph_adapter.py` |
| Test asserting PASS/FAIL incorrectly | only a reproduced base-PASS/head-FAIL differential is admissible | `test_verification_core.py`, `test_telegraph_malicious_miner.py` |
| Flaky output | non-deterministic repeats → not admissible (policy threshold) | `test_verification_core.py` |
| Base/head environment divergence | identical sandbox env digest per run; `git archive` clean snapshots | `test_reproduction.py` |

## The cardinal non-weaponization rule

A purchased counterexample reaches `CONTRIBUTES_REJECT` only via a reproduced
**blocking** contradiction (base PASS, head FAIL, project-attributable, registry
property). Unreproduced / malformed / irrelevant / flaky / infrastructure results
are inadmissible or HOLD — never REJECT. This is proven over the full matrix in
`tests/unit/test_verification_core.py` and against the real sandbox in
`tests/adversarial/test_telegraph_malicious_miner.py`.

## Keys and secrets

A payer private key is read only from an environment variable or an in-memory
throwaway, never from a CLI argument, and is never logged, serialized into an
error, or written to evidence. The signature is not persisted (only its digest).
The sandbox inherits no host secrets (`--clearenv` / minimal env).

## Known limitations

- bubblewrap does not hard-enforce memory/pids (documented in SECURITY.md); docker
  is the enforcing backend.
- No seccomp profile beyond backend defaults.
- Phase 3 does not install a target's dependencies; targets must be importable from
  the snapshot root.
- Live purchases have occurred (seven testnet) and the broadcast path is built; the
  remaining limits are mainnet, concurrency and audit.
