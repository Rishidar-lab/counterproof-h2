# Internal technical demo — 12 minutes, engineer to engineer

For a judge who wants the internals, or for a maintainer handing the project over. Assumes the reader
can follow Python and JSON-RPC. Every path is real and repository-relative.

**Setup:** `cd ~/counterproof`, `.venv` active, two panes. Nothing binds a port.

---

## 0. Orientation (0:00–1:00)

```bash
git rev-parse HEAD                                    # a43f54b… (qualifying bundle)
git status --short                                    # provenance/docs working tree
find src -name '*.py' | wc -l                         # 112
find tests -name 'test_*.py' | wc -l                  # 47
.venv/bin/counterproof --version                      # counterproof 0.2.0 (h2-2026; v1 spine phase 1)
```

Say: *"112 source modules, 49 test modules, 806 tests. Nine subpackages matter: `identity`, `policy`,
`job`, `sandbox`, `reproduction`, `evidence`, `procurement/telegraph`, `intelligence`, `coordination`."*

Show the two state machines and the fact that they are separate:
`src/counterproof/coordination/state.py` (procedure) and
`src/counterproof/procurement/telegraph/ledger.py` (money). Point at `LEGAL` in the first and
`NO_SECOND_SEND` in the second.

## 1. Nothing is trusted that did not happen here (1:00–2:30)

Open `src/counterproof/procurement/telegraph/reproduce.py` and read the guarantee aloud:

```
GUARANTEE: EFFECT_REJECT is reachable ONLY from a reproduced BLOCKING
contradiction. No malformed / irrelevant / unreproduced / flaky / infra result
can ever yield EFFECT_REJECT.
```

Then `src/counterproof/evidence/jobbundle.py::derive_verdict` — a pure function. Then show the
provider's words being *dropped*:

```bash
jq '.provider_claims, .reason_codes, .verdict, .patch_effect' \
  evidence/demo/negative/*-job-*/verdict.json
# provider_claims.verdict = "Secure", confidence = 0.9
# verdict = REJECTED, patch_effect = NO_EFFECT
```

Say: *"The provider said the patch was secure. The purchase was still rejected — because the purchased
test passed on both revisions. `REJECTED` is a verdict about the intelligence, not about the patch."*

## 2. The trust boundary, and what the provider cannot do (2:30–4:30)

Open `src/counterproof/intelligence/extract.py`. Walk the bounds: depth ≤ 8, ≤ 256 strings,
≤ 256 KiB per string, ≤ 16 blocks, `def test` required, first qualifying fenced block wins, bytes
hashed. Then:

```bash
jq '.' fixtures/h2/offline_negative.json | head -40   # the provider's raw words
jq '.' evidence/demo/negative/*-job-*/verification/action.json
```

Say: *"The provider cannot name a binary, choose a working directory, pick an interpreter, or select a
policy. It contributes bytes. Everything else is ours."*

Then close the loop with the honesty: `SECURITY.md` — *preflight is not containment*, and the test that
proves obfuscated payloads slip past preflight.

```bash
.venv/bin/python -m pytest tests/unit/test_preflight.py -q
```

## 3. The money path, guard by guard (4:30–7:00)

Show, in order, and pause on the fail-closed exits:

1. `spend_policy.py` — a pure function; `hard` failure list; ceiling comparison in integer base units.
2. `eip3009.py` — the typed-data shape, `MAX_WINDOW_SECONDS = 120`, `os.urandom(32)` nonce, local
   `recover()`.
3. `ledger.py` — `logical_purchase_id` (what is **excluded** from the identity), `reserve()` under
   `BEGIN IMMEDIATE`, `allocate_nonce` UNIQUE, `verify_event_chain()`.
4. `payment_machine.py` — `begin_attempt()` persists before the send.
5. `recovery.py::POLICIES` — every post-release stage with `may_spend=False`.

Say: *"There are five independent places this can stop having spent nothing, and exactly one place it
sends. The strongest property is not cryptographic — it is an ordering: the durable marker is written
before the socket write."*

Show the live artifact of that ordering: `payment_submission.json` and the `PAYMENT_SUBMITTING`
journal line in a sealed trace.

## 4. Observation is not the submitter talking to itself (7:00–8:30)

```bash
jq '.state, .reason, .token_logs_matched, .authorization_used, .observer_is_not_the_submitter' \
  evidence/coordination/coord-cf847643ea71044b/payment_observation.json
```

Point at `RANK` and the demotion rules in `observer.py` — it is a *monotonic-ish ranking* so a
demotion is always visible, never a silent overwrite. Then show the sealed proof:

```bash
jq '.status, .finality, .fields' evidence/coordination/coord-cf847643ea71044b/settlement_proof.json
```

Say: *"Depth is enforced unconditionally. `INCLUDED` is not `CONFIRMED`. The record says
`CONFIRMED_UNDER_POLICY` and never `irreversible`."*

Then the recovery case: `coord-c80bd5b3d6bffaa6/RECOVERY_NOTE.md`. Two independent signals, no re-send,
a **late revision** rather than a rewrite.

## 5. Reconciliation and evidence (8:30–10:00)

```bash
counterproof --reconcile evidence/coordination/coord-cf847643ea71044b
```

Show the `findings` list and, importantly, the intent-vs-receipt metadata divergence it refuses to
resolve silently (`FACT_CHECK` vs `SECURITY_REVIEW`, miner `4831` vs `5530`). Then run
`counterproof provenance … --signal … --check`: two identifier namespaces, five intent layers, one
non-fatal `TELEGRAPH_INTENT_METADATA_DIVERGENCE` warning, payment and verdict unchanged.

Then the sealer: `manifest.json` carries `manifest_sha256` computed **with that field removed**;
`add()` refuses to overwrite a path with different bytes.

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
# 28 artifacts, findings: none, exit 0, verdict INCONCLUSIVE recomputes
```

Prove it re-derives rather than trusts: copy a bundle, flip one character in
`verification/result.json`, re-run `verify-job` → non-zero and a named finding.

## 6. The pre-event sentinel bug — the best story here (10:00–11:15)

```bash
git log --oneline -5
git show e408a57 --stat
cat state/history/pre_event_validation-20261031T172356Z.json
./scripts/h2_autonomous_coordination.sh --status   # slot CONSUMED, not pending
```

Say: *"A pytest run wrote a schema-v1 validation record onto the production sentinel path, pointing
into a pytest temp tree. The runner blocked on any file at that path. The armed timer would have
aborted without spending and without ever qualifying — a silent, permanent failure of the entire H2
week."*

Then the fix, which is the interesting part: two concepts, two files; qualification is machine-
verifiable (nine properties); force can never bypass a same-epoch sentinel; non-qualifying records are
**moved, never deleted**; gate ordering is window-first.

```bash
.venv/bin/python -m pytest tests/unit/test_h2_sentinel.py tests/integration/test_h2_sentinel_script.py -q
```

## 7. Reproduce it (11:15–12:00)

```bash
./scripts/demo.sh
.venv/bin/python -m pytest -ra
counterproof doctor
```

Close with the boundary, stated by us before anyone else can: *one provider, one chain, one asset,
one action type, small N, no external users. The qualifying run happened and is frozen; its verdict
is `INCONCLUSIVE` because the bought answer had no runnable block.*

---

## Likely questions and short answers

| Question | Answer |
|---|---|
| "Isn't this an LLM wrapper?" | Remove the model: patch identity, policy, ledger, EIP-3009, observer, sandbox, verdict mapping and evidence all remain. No model decides a verdict. |
| "Isn't this a payment demo?" | The payment buys an input that changes the job. Same patch: without it, suite passes both sides; with it, `REJECT`. And the negative case shows a purchase that changed nothing. |
| "What if the provider lies?" | Doesn't matter. A lie that does not reproduce is `REJECTED`; a lie that reproduces anyway is indistinguishable *for this property* — which is the correct scope. |
| "Why not just run the test the provider sends?" | That *is* the design. The question is where it runs and who decides the verdict. |
| "What is your false-negative rate?" | `BENCHMARK.md`, N=4, 3 mutated caught, 1 clean control not falsely rejected. Explicitly not significant. |
| "Two payments were 'recovered' — did you pay twice?" | No. Duplicate payments = 0 in every metric file. The attempt marker made a re-send forbidden; recovery used `authorizationState` + bounded log search. |
| "The H2 answer was useless — did it fail?" | Only semantically. Payment settled, delivery arrived, evidence sealed, verdict `INCONCLUSIVE`. That is correct behavior, not a failed transaction. |
| "Are `5530` and `4831` different providers?" | No. Two identifier namespaces over one provider; shared tx, payer, amount and Telegraph intent. |
| "Why is `maxTimeoutSeconds` capped at 120?" | So a released signature cannot linger valid on mainnet after the run that created it decided something. |
| "Can a provider's test escape the sandbox?" | Only via a kernel boundary failure. No network, read-only host, cleared env, tmpfs, caps, cgroup limits, wall-clock kill. **No external audit.** |
| "What stops a re-run from buying twice?" | Purchase identity excludes run ids and paths, plus a machine-verifiable sentinel for the qualifying slot. A same-epoch re-run spends zero. |
| "Is the evidence forged-proof?" | Tamper-**evident**. Internal consistency is provable and edits are detected, including a full re-seal — because the verdict is re-derived from the facts, not read from the file. |
