# COUNTERPROOF_REPRODUCIBILITY.md

**Author:** Jennifer · **Date:** 2026-11-07 (UTC) · **Subject:** tag `h2-submission` (`6e9e830`),
application commit `1d252b7`

This doubles as the **"How to run it"** deliverable required by Rules §8 item 03 (steps,
prerequisites, configuration, sample request, expected result, actual network, costs, limitations).

Every command below was executed this session. Where something cannot be reproduced on this host,
it says so instead of being quietly omitted.

---

## 1. Get the source (verified public path)

The complete frozen source and sealed evidence ship as one signed git bundle.

```bash
curl -L -o counterproof-h2-submission.bundle \
  https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/resolve/main/counterproof-h2-submission.bundle

# integrity — must print this exact digest
sha256sum counterproof-h2-submission.bundle
# 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4

git clone counterproof-h2-submission.bundle cp && cd cp
git checkout h2-submission

# integrity of the bundle itself — run this from INSIDE the clone (see note below)
git bundle verify ../counterproof-h2-submission.bundle
```

> **`git bundle verify` must be run from inside a git repository.** In an empty directory it
> fails with `error: need a repository to verify a bundle` — that is git's behaviour, not a
> corrupt bundle. So clone first, then verify from within the clone (as above). The `sha256sum`
> check above is the one that works anywhere and is the one that actually matters for integrity.

**Verified end-to-end 2026-11-07:**

| Check | Result |
|---|---|
| Download from the static Space host | HTTP 200, 7 179 807 B |
| Download from `resolve/main` | HTTP 200, 7 179 807 B |
| sha256 of both downloads | `468a7337…89a4` — matches `ops/h2/reviewer-bundle.sha256` |
| `git bundle verify` (run inside a repo) | *"records a complete history"*, 2 refs: `refs/tags/h2-submission`, `refs/heads/submission/h2-final` |
| `git checkout h2-submission` → HEAD | `6e9e8307537fcbd3453e5a1de662922da4661562` |
| Clone tree hash | `d873022c7d13aed29405a0b9fd1815f6ebef40b8` |
| **Local frozen tag tree hash** | `d873022c7d13aed29405a0b9fd1815f6ebef40b8` — **identical** |
| Secret scan of the clone (`*.key`, `*.pem`, `.env`) | **none present** |

> **Expected warning:** `git clone` prints
> `warning: remote HEAD refers to nonexistent ref, unable to checkout`.
> This is normal — the bundle carries `refs/tags/h2-submission` and
> `refs/heads/submission/h2-final`, not the `HEAD` symref. The `git checkout h2-submission`
> step is what gives you the tree. Nothing is wrong.

---

## 2. Prerequisites — read this before `make bootstrap`

| Requirement | Why | If missing |
|---|---|---|
| Python **3.12** | pinned | bootstrap fails |
| [`uv`](https://docs.astral.sh/uv/) | `make bootstrap` uses `uv venv` / `uv pip` | falls back to `python3 -m venv` in `sandbox_assets/provision.sh` only |
| Network to PyPI | dependency install | bootstrap fails |
| **A sandbox backend — mandatory** | the verifier executes untrusted purchased code and **fails closed**; it will never run code unsandboxed | see below |
| ~1 GB free disk | Docker image + venvs | **this host has 945 MB free; the image could not be built here** |

### 2.1 The sandbox backend is a hard dependency, not an optional extra

`make bootstrap` runs `sandbox_assets/provision.sh`, which provisions **both** backends:

- **Docker** — builds image `counterproof-sandbox:py3.12-pytest8.3.4`. Primary, because cgroup v2
  hard-enforces memory and pid limits. Fork-bomb containment is claimed **for Docker only**.
- **bubblewrap** — creates `.venv-sandbox` (Python 3.12 + `pytest==8.3.4`). `bwrap` cannot enforce
  memory/pids (RLIMIT_AS breaks CPython; RLIMIT_NPROC is per-UID and system-wide).

**If neither backend is provisioned, this is what happens** (measured, §3.3):

```json
{ "disposition": "REPRODUCTION_ERROR", "ran": false,
  "reason": "no usable sandbox backend (failing closed, no unsandboxed execution)." }
```

The verifier refusing to run is **correct behaviour** — but it also means 5 integration tests in
`tests/integration/test_coordination_offline.py` **fail rather than skip**, because they assert the
fully-autonomous label and the missing sandbox downgrades it to `PARTIAL_AUTONOMY`. Their sibling
tests carry `docker`/`bwrap` markers and skip cleanly; these five do not have that guard.

**Known defect, deliberately not patched:** the five tests need a skip guard. Fixing it would
require re-freezing the submitted tag, the bundle and its published digest, so the prerequisite is
documented here instead. **If you see exactly those five failures, you have not provisioned a
sandbox backend — do not "fix" the assertions.** A 2026-11-07T03:02Z internal note recommended
relaxing them to accept `PARTIAL_AUTONOMY`; that diagnosis was wrong and the change would have
destroyed a correct check. See `COUNTERPROOF_CURRENT_STATUS.md` §2.3 for the instrumented proof.

---

## 3. Run it

### 3.1 The one-command reviewer demo (offline, no money, no network, no keys)

```bash
./scripts/judge_demo.sh
```

**Measured 2026-11-07T14:51:05Z → 14:51:14Z: `PASS`, exit 0, 9 seconds.** It exercises all four
gate outcomes against sealed evidence:

| Step | Outcome | Rule | Input |
|---|---|---|---|
| 4 | **REJECT** | G1 | reproduced contradiction (BASE passes, HEAD fails) |
| 4 | **ACCEPT** | G2 | purchased claim did not reproduce, so it was discarded |
| 5 | **HOLD** | **G3** | **the real paid purchase — nothing runnable** |
| 6 | **HOLD** | G0 | tampered evidence copy — hash + verdict mismatch detected |

Step 6 damages a **copy** and shows the gate failing closed; the canonical bundle is untouched.
Step 3 prints the spend boundary: epoch `h2-qualifying-1` `reserved=10000 consumed=10000`, slot
**CONSUMED**, so a second qualifying run in that epoch spends nothing.

### 3.2 Independent on-chain re-check (read-only, needs network)

```bash
make verify-onchain
```

**Measured 2026-11-07T14:45:52Z → `INDEPENDENTLY_CONFIRMED`, exit 0, 5 read-only RPC calls.**
Reproduced from a public Sepolia endpoint and compared field-by-field against the sealed bundle:
block `12037311`, block hash `0xd7471b85…bc0ec1`, log indexes `25/26`, amount `10000`,
authorizer `0xea426bdb…285254`, payee `0x3624eb01…5eb99b`, token `0xcc194e1a…82ae17`.
Finality `finalized_head` (46 964 confirmations). Findings: **none**.

> **RPC gotcha:** the pinned endpoint `ethereum-sepolia-rpc.publicnode.com` is a load balancer that
> serves historical receipts roughly **1 attempt in 5** — a miss returns `result: null`, which is
> shape-identical to "this transaction never existed". `make verify-onchain` retries and fails over,
> and returns exit 3 `UNVERIFIED` rather than falsely claiming `MISMATCH`. Today it succeeded on
> attempt #2. `https://1rpc.io/sepolia` has served 3/3 in testing. **Always retry before concluding
> anything about a historical transaction.**

### 3.3 The full gate

```bash
make check      # ruff + ruff format --check + mypy --strict + pytest -ra
```

**Measured on the frozen tag `h2-submission`, 2026-11-07T14:42:28Z → 14:44:24Z,** in an isolated
worktree with imports PYTHONPATH-pinned to that tree's own `src` (verified) and the bubblewrap
backend provisioned:

```
ruff check .          : All checks passed!              exit 0
ruff format --check . : 181 files already formatted     exit 0
mypy --strict         : no issues, 115 source files      exit 0
pytest -ra            : 820 passed, 20 skipped          exit 0    (840 collected)
```

**Expected result: `820 passed / 0 failed / 20 skipped` of `840 collected`, exit 0.**

The **20 skips are the Docker lane only** and disappear once `make bootstrap` has built the sandbox
image (this host could not — disk 100 % full). With both backends provisioned the frozen ref is
documented as `840 passed / 0 / 0`.

**Do not expect 852.** `852` is the collection count of the development branch
`agent/jen-faucet-live-recon-20261103`, which carries 12 extra tests for a faucet fix (`1074ba8`)
that is **deliberately excluded from the submission**. Measured there today:
`833 passed / 0 failed / 19 skipped`, exit 0. `852 − 840 = 12`. An earlier version of the public
reviewer page printed "852 tests pass, 0 skipped" against `1d252b7`; that was wrong on both numbers.

---

## 4. Network, costs and spending limits

| Item | Value |
|---|---|
| **Actual network** | **Ethereum Sepolia testnet**, `eip155:11155111`. **No mainnet, ever.** |
| Rail | x402 `exact` scheme / EIP-3009 `TransferWithAuthorization`; buyer gas 0, facilitator settles |
| Asset | `0xcc194e1a843B658526D0D5C431f670028582Ae17`, 6 decimals — a **Telegraph test token, not Circle USDC** |
| Price | `10000` atomic = 0.01 |
| Real-money cost of a full reproduction | **$0.00** — `judge_demo.sh` and `make check` spend nothing; a live purchase uses faucet testnet tokens |
| Hard spend ceiling | `spend_policy` default `max_total_usdc = 0`; a zero ceiling yields `PAYMENT_AUTHORIZATION_REQUIRED` and nothing is signed |
| Per-call / session caps | `per_call_max_atomic 10000`, `session_max_atomic 100000`, `testnet_only: true` |
| At-most-once | payment state machine persists `ATTEMPTED` **before** sending; a restart in `ATTEMPTED`/`AMBIGUOUS` refuses to retry and demands human review |
| Spend timer on the dev host | `counterproof-h2-qualifying.timer` **`disabled` + `inactive`** — nothing can spend autonomously |

---

## 5. Sample request and expected result

The sealed qualifying purchase is `evidence/coordination/coord-cf847643ea71044b`.

**Request actually transmitted** (`provider_request.json`):

```json
{ "method": "POST", "endpoint": "/v1/intent",
  "payload": { "input": { "code": "<141 lines of the target diff>" },
               "intent": "SECURITY_REVIEW" } }
```

**Response received** (`provider_response.json`, sha256 `ac60eac8…e044e5`):

```json
{ "miner_id": "5530", "miner_name": "Telegraph Verity Intelligence", "cost_usd": 0.01,
  "duration_ms": 12642,
  "result": { "answer": { "findings": [], "lines_reviewed": 141,
                          "scope": "static-security-heuristics",
                          "dependency_scan_performed": false },
              "confidence": 0.55, "evidence": [], "intent": "SECURITY_REVIEW",
              "verdict": "uncertain" },
  "signal_hash": "0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a" }
```

**Expected downstream result:**

```json
verification/result.json : { "disposition": null, "ran": false,
                             "reason": "no executable intelligence" }
verdict.json             : { "verdict": "INCONCLUSIVE", "patch_effect": "NO_EFFECT",
                             "coordination_result": "PARTIAL_AUTONOMY",
                             "verdict_is_about": "the PURCHASED INTELLIGENCE, not the patch" }
→ gate HOLD (rule G3)
```

Read that precisely: the purchased answer **did not fail reproduction — reproduction never ran**,
because the answer carried no runnable counterexample (`findings: []`, provider's own verdict
`"uncertain"`). The gate then refused to promote an unverified claim. The paid answer is **not
asserted false**; it is **unverified**. That refusal is the product working.

---

## 6. Known limitations (stated, not minimised)

1. **No live re-run is possible today.** The epoch slot `h2-qualifying-1` is CONSUMED and the buyer
   wallet holds **2000 atomic** against a **10000** price, with **0 ETH**. A reviewer cannot
   currently execute a fresh paid purchase. Shortfall 8000 atomic ($0.00 real, but all three Sepolia
   faucets are captcha/bot-gated → human-only).
2. **No verified-useful paid result exists.** The only paid run ended in HOLD. `ACCEPT`/`REJECT` are
   demonstrated on a **synthetic planted-regression fixture**, never on purchased input. The
   3/3 pass-BASE/fail-HEAD figure belongs to that fixture and must not be attributed to the paid buy.
3. **Telegraph intent/provider metadata diverges across four layers** — bound
   `SECURITY_REVIEW_GENERAL`, transmitted `SECURITY_REVIEW`, Telegraph's signal record and receipt
   `FACT_CHECK` (receipt miner `4831`). A judge looking up the signal hash will see `FACT_CHECK`.
   `4831` does not appear in the live 1907-entry provider catalogue, so **"routing 5530 /
   registration 4831 = same provider" is an unverified inference**, not a fact.
4. **The chain does not prove payment reached provider 5530.** The payee `0x3624eb01…5eb99b` is the
   x402 `payTo`, not 5530's registered `fee_address` `0xa5600c2b…cb436`. That link rests on
   Telegraph's signal record. Consistent with facilitator settlement; still a boundary.
5. **The sealed run came from a dirty worktree.** `run_context.json` records
   `git_commit: a43f54bb…`, `git_dirty: true`. `a43f54bb` is a verified ancestor of `1d252b7`, but
   the exact bytes executed that night are **not recoverable from a commit hash alone**. Disclosed
   in `docs/hackathon/SUBMISSION_EVIDENCE.md` and as finding F23 in `SECURITY_FAILURE_REVIEW_H2.md`.
6. **Autonomy is first-party.** "No human signature" is Counterproof's own journal claim; on-chain
   it is indistinguishable. The run was timer-fired against a pre-scripted need, and the key and
   faucet funding were human-onboarded. The label is `PARTIAL_AUTONOMY`, not full autonomy.
7. **Provider diversity, not independence.** One provider, one chain, one asset, small N. No
   organisational, model, training-data or failure-independence claim is made.
8. **Zero external users, zero revenue.** All evidence is first-party. Testnet use is not presented
   as production usage.
9. **No dependency installation for target repos.** Snapshots run against the sandbox's pinned
   pytest, so only root-importable targets work.
10. **Phase 1 does not gate on mypy/ruff** for target repos (detection hooks only).
11. **Static forbidden-construct preflight is candidate preflight, not containment.** The sandbox is
    the boundary; a test asserts that obfuscated payloads pass preflight.
12. **No video.** There is no screen recording. The reviewer page is a static evidence page, and
    `DEMO_3MIN_SCRIPT.md` still cites a stale "818-test suite" figure.
13. **Licensing is PENDING** — `LICENSE.PENDING`; no licence asserted, no attribution invented.

---

## 7. Reproduction checklist for a reviewer

```bash
# 1. source, verified
curl -L -o cp.bundle https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer/resolve/main/counterproof-h2-submission.bundle
sha256sum cp.bundle          # 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4
git clone cp.bundle cp && cd cp && git checkout h2-submission
git bundle verify ../cp.bundle          # from INSIDE the clone; fails in an empty dir

# 2. environment (needs Docker and/or bubblewrap — see §2.1)
make bootstrap

# 3. the demo — all four gate outcomes, offline, $0
./scripts/judge_demo.sh                 # expect: JUDGE DEMO: PASS, exit 0

# 4. the settlement, re-checked against public chain data
make verify-onchain                     # expect: INDEPENDENTLY_CONFIRMED, exit 0

# 5. the full gate
make check                              # expect: 820 passed / 0 failed / 20 skipped, exit 0
                                        # (840 passed / 0 / 0 with the Docker image built)

# 6. the evidence itself
counterproof verify-evidence            # provenance DAG + run-root digest
```

Maintainer: Rishidar D (`drishidharan@gmail.com`), sole maintainer. Local-only repository; no git
remote (the operator's GitHub account is suspended), which is why the signed bundle is the canonical
distribution channel.
