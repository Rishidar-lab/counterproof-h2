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

**No real payment has ever been made.** Through Phase 2.5 the full x402 / EIP-3009
payer is built and a real payment authorization is constructed and locally
verified, but broadcast is disabled and no wallet is funded. See
[docs/TELEGRAPH_INTEGRATION.md](docs/TELEGRAPH_INTEGRATION.md).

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
procurement and no procurement is live. That is the intended behaviour: it lets
the policy semantics be proven before the market is connected.

## Documentation

- [CLAIMS.md](CLAIMS.md) — claim boundaries. **Read this first.**
- [SECURITY.md](SECURITY.md) — what the sandbox actually enforces vs merely checks.
- [ARCHITECTURE.md](ARCHITECTURE.md) — the integrity chain and module map.

## Licensing

Deliberately unresolved — see [LICENSE.PENDING](LICENSE.PENDING). No license is
granted yet, and absence of one is not an implied grant.
