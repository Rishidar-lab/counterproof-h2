# Counterproof

**Counterproof is an adversarial verification agent for AI-generated code. It buys
falsifiable counterexamples from Telegraph, then independently reproduces them
before allowing them to influence a software decision.**

> **Intelligence is purchased. Truth is reproduced.**

A purchased counterexample is never trusted. It can move a patch toward REJECT in
exactly one situation: Counterproof turned it into a local executable that passes
on the base revision and fails on the head revision, deterministically, for a
property the repository itself declared. Everything else a provider can send —
nonsense, a non-reproducing claim, malformed code — is discarded and cannot
reject the patch. The deterministic local verifier remains authoritative.

Counterproof does **not** claim to prove code correct, eliminate hallucinations,
guarantee security, or offer "trustless" verification. It reproduces specific
falsifiable counterexamples and records independently-verifiable evidence.

**No real *money* has moved yet — but seven real testnet *payments* have, one of
them inside the event window and now sealed and frozen.** Six bounded, one-shot
PRE_EVENT purchases ran on 2026-10-31 (zero duplicates, two recovered from chain
state after a lost response without ever re-sending). Then the one **qualifying**
purchase ran on 2026-11-01 at `00:07Z`, settled under policy, and wrote the
sentinel — the qualifying slot is **CONSUMED**, so a repeated run in the same
epoch cannot re-spend. Its honest outcome: payment `CONFIRMED`, purchased
intelligence `INCONCLUSIVE` (the paid answer carried no runnable block), and the
gate therefore **HOLD** rather than a confident merge.

> **Judge, start here:** [`JUDGE_DOSSIER.md`](JUDGE_DOSSIER.md), then
> `./scripts/judge_demo.sh` (or `make judge-demo`) — **one command**, no payment,
> no secret, no network: it verifies the frozen evidence, replays both gate
> outcomes, prints the gate on the live purchase, and breaks a copy to show the
> gate fail closed. Then `make review` → open `docs/hackathon/site/index.html`
> for the live evidence as a read-only page.
> Quickstart: [`docs/hackathon/JUDGE_QUICKSTART.md`](docs/hackathon/JUDGE_QUICKSTART.md).
> Offline verification package:
> [`docs/hackathon/SUBMISSION_EVIDENCE.md`](docs/hackathon/SUBMISSION_EVIDENCE.md).

See [docs/COORDINATION_RESULTS.md](docs/COORDINATION_RESULTS.md),
[docs/TELEGRAPH_INTEGRATION.md](docs/TELEGRAPH_INTEGRATION.md),
[docs/hackathon/H2_QUALIFYING_RUN.md](docs/hackathon/H2_QUALIFYING_RUN.md) and
[MANUAL_ACTION_REQUIRED.md](MANUAL_ACTION_REQUIRED.md).

---

## Season II: buy intelligence, then verify it (new)

The Phase-1 spine below is unchanged. On top of it, a full procurement +
independent-verification path now exists:

```bash
counterproof doctor                                   # what is usable right now (unpaid)
./scripts/judge_demo.sh                               # the whole judge path, offline, no key
./scripts/demo.sh                                     # offline end-to-end demo, spends nothing
./scripts/h2_run.sh                                   # dry run against the LIVE node
./scripts/h2_run.sh --live                            # ONE bounded testnet purchase
counterproof verify-job evidence/h2/<dir>             # offline: recompute hashes + verdict
make verify-onchain                                   # re-check the sealed settlement against public RPCs
counterproof ledger                                   # durable payment state
counterproof coordinate --purpose VALIDATION --live …  # the coordination experiment (below)
```

What a live run does, in order: exact patch identity → intent selection →
Telegraph discovery and deterministic provider selection → one unsigned request →
HTTP 402 → validation against a pinned profile (chain, token, payee, EIP-712
domain, resource, amount, freshness) → durable budget reservation → EIP-3009
authorization signed and locally recovered → durable attempt marker → **exactly one**
paid submission → receipt *claims* → read-only chain reconciliation → the
provider's text parsed into a constrained action → 3×BASE + 3×HEAD sandbox runs →
`CONFIRMED | REJECTED | INCONCLUSIVE | ERROR` → sealed, re-verifiable evidence
bundle.

The provider's `verdict` and `confidence` are recorded and then ignored. Only a
locally reproduced contradiction can move anything, and only a reproduced
*blocking* one may reject a patch.

* [docs/COORDINATION_RESULTS.md](docs/COORDINATION_RESULTS.md) — the coordination experiment and what it found
* [docs/TELEGRAPH_H2_ALIGNMENT.md](docs/TELEGRAPH_H2_ALIGNMENT.md) — track, mission, Intent, why Telegraph is load-bearing
* [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — pipeline diagram and module map
* [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) — spend guards, idempotency, secret handling
* [docs/EVIDENCE_FORMAT.md](docs/EVIDENCE_FORMAT.md) — bundle layout and what `verify-job` checks
* [docs/DEMO.md](docs/DEMO.md) — a reviewer's five minutes
* [REPRODUCIBILITY.md](REPRODUCIBILITY.md) — exact environment, measured results, and every known source of nondeterminism
* [docs/LIMITATIONS.md](docs/LIMITATIONS.md) — everything this does *not* claim

---

> **Historical Phase 1 note.** The paragraphs below describe the Phase-1 spine.
> External procurement was not implemented then; candidate counterexamples came
> only from clearly-marked local fixtures (`telegraph_adapter = mock`). Phase 1
> built the deterministic evidence/verdict
> spine *first*, so that Telegraph later becomes an adapter plugged into a working
> system rather than the foundation everything depends on.
>
> Read [CLAIMS.md](CLAIMS.md) before describing this project to anyone. It states
> exactly what has and has not been demonstrated.

---

## The idea

A coding agent's own test suite is written by the same process that wrote the
patch, so it shares the patch's blind spots. Counterproof separates two things
that are usually conflated:

| | |
|---|---|
| **An assertion** | "this patch is unsafe" — a claim, from anywhere, worth nothing on its own |
| **Reproduced evidence** | a test that **passes on base**, **fails on head**, 3/3 times, in a sandbox, against a property the *repository itself* declared |

Only the second can block a merge. Everything else degrades to HOLD or is
recorded as an invalid candidate.

## What a run does

```
public Python repository
   -> base SHA + head SHA
   -> canonical patch identity          (fixed git diff, raw bytes hashed)
   -> local deterministic checks        (the repo's own suite, in the sandbox)
   -> risk classification               (LOW / MEDIUM / HIGH, + gate_modified)
   -> candidate counterexamples         (Phase 1: mock fixtures only)
   -> sandbox base/head reproduction    (3 runs per side)
   -> classification                    (BLOCKING / BEHAVIORAL / FLAKY / INVALID / NON_REPRODUCED)
   -> MERGE / HOLD / REJECT
   -> complete evidence bundle
   -> offline verifier independently recomputes the verdict
```

## Quickstart

```bash
# 1. dev environment (pinned)
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'

# 2. provision a sandbox backend (one-time; needs network)
bash sandbox_assets/provision.sh

# 3. build the demo fixture repository
.venv/bin/python fixtures/make_demo_repo.py /tmp/authz_demo

# 4. run the gate (exit 0=MERGE, 10=HOLD, 20=REJECT)
.venv/bin/counterproof run \
  --repo /tmp/authz_demo \
  --base "$(git -C /tmp/authz_demo rev-list --reverse HEAD | sed -n 1p)" \
  --head "$(git -C /tmp/authz_demo rev-list --reverse HEAD | sed -n 2p)" \
  --policy policies/default-v1.yaml \
  --candidate-fixture fixtures/candidates/authz_anonymous_write.json

# 5. verify the bundle independently (recomputes the verdict from evidence)
.venv/bin/counterproof verify out/counterproof-evidence-<run_id>.tar.gz
.venv/bin/counterproof inspect out/counterproof-evidence-<run_id>.tar.gz
```

## Coordination experiment (autonomy + NexEscrow boundary)

`counterproof coordinate` runs the whole lifecycle as an *instrumented experiment*:
it computes what resources it needs, provisions them through a bounded funding
ladder, discovers a counterparty, binds it into a hashed intent, authorizes a capped
payment, submits once, observes the chain **as a separate actor**, verifies the
purchased intelligence locally, reconciles intent vs settlement vs result, and seals
a hash-chained trace plus autonomy metrics.

```bash
./scripts/h2_autonomous_coordination.sh --status   # window + sentinel classification
./scripts/h2_autonomous_coordination.sh            # dry run against the live node
./scripts/h2_autonomous_coordination.sh --live     # ONE real testnet purchase
```

Measured, not claimed: real runs on Ethereum Sepolia, including two failures that
were recovered *without a second payment*, are in
[docs/COORDINATION_RESULTS.md](docs/COORDINATION_RESULTS.md). A failed autonomous
step is recorded as a result — see
[docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md](docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md)
— and the NexEscrow mapping is in
[docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md](docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md).

### The demo

`fixtures/repos/authz_demo` is a tiny document service. Between base and head an
"agent refactor" replaces an explicit anonymous-write guard with a role-table
lookup that **defaults absent principals to `writer`**. The repository's own test
suite passes 4/4 on *both* sides — a local-only gate sees nothing.

A candidate counterexample naming the repository's registered
`AUTH_NO_ANONYMOUS_WRITE` security property passes 3/3 on base, fails 3/3 on
head, and the gate returns **REJECT**.

A docs-only commit on top of head classifies **LOW** and returns **MERGE**.

**This demonstrates the Counterproof mechanism only.** It does not demonstrate
that paid external procurement finds such bugs — the candidate here is a fixture
written by us. See [CLAIMS.md](CLAIMS.md).

## Commands

| Command | Purpose |
|---|---|
| `counterproof run` | run the gate, emit an evidence bundle, print the verdict |
| `counterproof verify <bundle>` | offline: re-validate every hash and **recompute** the verdict |
| `counterproof inspect <bundle>` | list indexed artifacts with trust/stage, or pretty-print one |
| `counterproof doctor` | environment / profile / ledger / sandbox / reachability check (unpaid) |
| `counterproof procure` | one full job: buy candidate intelligence, reproduce it locally, seal evidence |
| `counterproof verify-job <dir>` | offline: recompute every hash and re-derive the verdict |
| `counterproof ledger` | show the durable payment ledger |
| `counterproof demo` | offline end-to-end demo over a frozen session |

`--candidate-fixture` is explicitly test machinery. There is deliberately no
production-looking `--mock-telegraph` option.

## Verdict meanings

- **MERGE** — survived the configured checks, attempts and policy. *Not* a
  statement that the patch is correct.
- **HOLD** — at least one required condition is unresolved (a tier that requires
  procurement, a gate-modifying patch, a flaky candidate, a behavioural
  disagreement, a pre-existing failure, a tool error, incomplete evidence).
  Not a finding of defect.
- **REJECT** — recorded evidence contradicts the patch: a required deterministic
  check failed in a patch-attributable way, or a blocking counterexample
  reproduced across base and head.

In Phase 1 a MEDIUM or HIGH patch normally **HOLDs**, because its tier requires
procurement and procurement was then a mock. That is the intended behaviour: it lets
the policy semantics be proven before the market is connected.

## Documentation

- [CLAIMS.md](CLAIMS.md) — claim boundaries. **Read this first.**
- [SECURITY.md](SECURITY.md) — what the sandbox actually enforces vs merely checks.
- [ARCHITECTURE.md](ARCHITECTURE.md) — the integrity chain and module map.

## Licensing

Deliberately unresolved — see [LICENSE.PENDING](LICENSE.PENDING). No license is
granted yet, and absence of one is not an implied grant.
