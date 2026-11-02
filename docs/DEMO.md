# Demo — a reviewer's five minutes

Two paths: an **offline** demo that spends nothing and needs no network, and the
**live** path that makes one bounded testnet purchase.

## 0. Bootstrap (once)

```bash
cd counterproof
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'

# one-time sandbox provisioning (needs network); bubblewrap is enough, docker optional
bash sandbox_assets/provision.sh
```

Check the environment — this performs one unpaid discovery GET and nothing else:

```bash
.venv/bin/counterproof doctor
```

## 1. Offline demo — `./scripts/demo.sh`

No network, no key, no money. The transport is a frozen session; everything
downstream (state machine, ledger, EIP-3009 signing with a throwaway key, sandbox
execution, evidence sealing, verdict recomputation) is real.

```bash
./scripts/demo.sh /tmp/cp-demo    # writes the bundles under the directory you name
./scripts/demo.sh                 # no argument -> writes into evidence/demo/
```

With no argument it writes into `evidence/demo/`, which is **tracked**, and it adds
a new timestamped bundle per run rather than replacing one — so pass a directory if
you want the working tree to stay clean. The bundle directory name and job id
change every run; the verdicts do not. `REPRODUCIBILITY.md` §7.2 gives the exact
cause (the fixture repository is rebuilt with unpinned commit dates).

It runs two cases against the same planted regression:

| case | provider says | local reproduction | verdict | patch effect |
|---|---|---|---|---|
| `positive` | "anonymous writes are allowed now" + a pytest | passes BASE 3/3, fails HEAD 3/3 | **CONFIRMED** | `REJECT` |
| `negative` | "this test proves the change" | passes BASE **and** HEAD | **REJECTED** | `NO_EFFECT` |

The negative case is the point: a paid answer that does not reproduce is thrown
away instead of being forwarded.

Both bundles are then re-verified offline:

```bash
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*
.venv/bin/counterproof verify-job evidence/demo/negative/*-job-*
```

## 2. Dry run against the LIVE node

Real discovery, real selection, real HTTP 402, real EIP-3009 signature, **no
money**. About two seconds:

```bash
./scripts/h2_run.sh          # dry
```

Expected: state `PAYMENT_AUTHORIZED` → bundle at `evidence/h2/…`, `verdict:
INCONCLUSIVE (dry run)`.

## 3. Live purchase (one call, 0.01 test USDC)

```bash
scripts/h2_wallet.sh                 # creates ~/.secrets/counterproof-h2.sepolia.key, prints the address
scripts/h2_wallet.sh --fund-cmd      # exact funding commands
# ...fund it (faucet + one mint transaction)...
scripts/h2_wallet.sh                 # confirm the balance

./scripts/h2_run.sh --live           # performs ONE purchase and verifies it
```

The run is autonomous: nothing is approved interactively once it starts. What it
does, in order: discovery → deterministic provider selection → one unsigned request
→ 402 → strict profile validation → ledger reservation → EIP-3009 signing with
local recovery → durable attempt commit → one paid submission → receipt claims →
read-only chain reconciliation → provider text → constrained action → 6 sandbox
runs → verdict → sealed bundle.

## 4. Reading the result

```bash
.venv/bin/counterproof ledger                       # durable payment state, no wallet needed
.venv/bin/counterproof verify-job evidence/h2/<dir> # independent offline verification
cat evidence/h2/<dir>/H2_RUN.md                     # the narrative
cat evidence/h2/<dir>/verdict.json                  # what was concluded, and about what
```

## 5. Failure cases you can drive yourself

| Case | How |
|---|---|
| no providers | point `--profile` at a profile whose `provider_priority` names a provider that does not support the intent |
| quote above ceiling | `--max-usdc 0.001` → validation refuses (`amount … exceeds per-call cap`) |
| wrong chain/token | edit the profile's `network`/`token_address` before running |
| wrong payee | edit `pay_to` → STOP, drift is never adopted |
| duplicate purchase | run `--live` twice with the same `--epoch`; the second run reports `SLOT_ALREADY_ATTEMPTED` and does not submit |
| deliberate repurchase | run again with a new `--epoch` |
| malformed provider output | the `negative` fixture, or any response without a fenced pytest → `INCONCLUSIVE` |
| verifier timeout / infra | `tests/adversarial/` sandbox suites, plus the `SandboxUnavailable` path → `INCONCLUSIVE`, never `REJECTED` |
| tampered evidence | edit any file in a bundle, then `verify-job` → hash finding; also change `verification/result.json` only → verdict finding |

## 6. What the demo does not prove

The offline demo's provider response is **synthetic** (labelled so in the fixture
and in the bundle). It proves the *mechanism*; only the live run proves that a real
Telegraph provider's response can be reproduced. See
[LIMITATIONS.md](LIMITATIONS.md).
