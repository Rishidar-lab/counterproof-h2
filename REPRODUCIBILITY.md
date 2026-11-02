# REPRODUCIBILITY.md

Everything below was **measured on this machine on 2026-11-02**, not projected.
Where a number differs from an earlier document, the earlier document was measured
in a different environment; §7 records both and says which condition produces which.

The one-line version: **everything that matters reproduces offline.** Exactly one
check needs the network, and it is the one that re-establishes the payment claim
against a public chain (§5).

---

## 1. Supported OS / runtime

| | Measured here | Requirement |
|---|---|---|
| OS | Ubuntu 24.04.5 LTS, Linux 7.0.0-38-generic x86_64 | Linux; macOS untested |
| Python | 3.12.3 | `>=3.12` (`pyproject.toml`) |
| uv | 0.13.5 | any recent uv (CI pins 0.5.29) |
| git | 2.43.0 | any |
| Docker | 29.8.2 | optional — primary sandbox backend |
| bubblewrap | 0.9.0 | optional — fallback sandbox backend |

At least **one** sandbox backend is required for any run that executes a
counterexample. Docker is primary because cgroup v2 hard-enforces memory and pid
limits; bubblewrap cannot (see `SECURITY.md`), so fork-bomb containment is claimed
for the Docker backend only.

## 2. Install

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh      # one-time, needs network
```

`provision.sh` builds `counterproof-sandbox:py3.12-pytest8.3.4` (131 MB measured)
and `.venv-sandbox` (python3.12 + pytest 8.3.4). It skips the Docker image if no
daemon is reachable and the bubblewrap backend is used instead.

Dependency versions are pinned exactly in `pyproject.toml`: `rfc8785==0.1.4`,
`jsonschema==4.23.0`, `PyYAML==6.0.2`; dev adds `pytest==8.3.4`, `mypy==1.14.1`,
`ruff==0.9.2`, `eth-account==0.13.4`. The EIP-3009 signer is isolated behind the
`payer` extra; the core, the offline demo and the whole verification path do not
need it.

## 3. Environment variables

All optional. `.env.example` holds placeholders only; no secret is tracked.

| Variable | Needed for | Default |
|---|---|---|
| `COUNTERPROOF_ENABLE_REAL_PURCHASE` | **must be `true`** before `--live` will submit | `false` |
| `COUNTERPROOF_KEY_FILE` / `COUNTERPROOF_PAYER_KEY` | signing a payment | profile's `signer_file` |
| `COUNTERPROOF_LEDGER` | ledger location | `evidence/ledger/payments.sqlite3` |
| `COUNTERPROOF_ACQUISITION_EPOCH` | a deliberate repurchase | run-derived |
| `COUNTERPROOF_PROFILE` | protocol pin | `config/telegraph/sepolia.yaml` |
| `COUNTERPROOF_RPC` | the on-chain re-check and chain reads | profile `rpc_url` |
| `COUNTERPROOF_JUDGE_WORK` | where `judge_demo.sh` writes | `.counterproof-tmp/judge-demo` |

**Nothing in §4 reads any of these.** No variable is required to reproduce any
result in this document.

## 4. Reproduce the primary result — offline, no key, no money

```bash
./scripts/judge_demo.sh          # or: make judge-demo
```

Measured 2026-11-02T12:51:33Z → 12:51:46Z, **13 s**, exit 0, ending
`JUDGE DEMO: PASS`. It performs no payment, no signing, needs no secret and
reaches no network. In order it:

1. re-verifies the sealed qualifying bundle (28 artifacts, `findings: none`, verdict recomputed);
2. checks the provenance overlay for drift;
3. prints the ledger and the consumed epoch sentinel;
4. replays both gate outcomes and re-verifies both replay bundles;
5. prints the gate on the live purchase — **HOLD, rule G3**;
6. tampers a **copy** and shows the gate fail closed — **HOLD, rule G0**.

Four gate words are exercised: `REJECT (G1)`, `ACCEPT (G2)`, `HOLD (G3)`,
`HOLD (G0)`.

### Expected artifacts

| Path | What |
|---|---|
| `.counterproof-tmp/judge-demo/` | work dir (gitignored); replay bundles + rendered pages |
| `evidence/coordination/coord-cf847643ea71044b/` | the sealed live purchase, 28 artifacts |
| `docs/hackathon/EVIDENCE_MANIFEST.sha256` | 90 SHA-256 entries over the immutable roots |

### Verify the artifacts yourself

```bash
.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b
scripts/evidence_manifest.sh --check
./scripts/demo.sh /tmp/cp-demo        # pass a directory; see §7.2
```

Measured 2026-11-02:

| Check | Result |
|---|---|
| `pytest -ra` | **840 passed / 0 failed / 0 skipped** in 251.01 s (13:05:13Z→13:09:24Z) |
| `ruff check .` | clean |
| `ruff format --check .` | clean (181 files) |
| `mypy` (strict) | success, 115 source files |
| `verify-job` over every sealed bundle | **12 / 12**, `findings: none`, 0 failures |
| `scripts/evidence_manifest.sh --check` | 90 entries, all `OK` |
| `./scripts/demo.sh <dir>` | exit 0 — `CONFIRMED/REJECT` and `REJECTED/NO_EFFECT`, 30 artifacts each |
| `./scripts/judge_demo.sh` | `JUDGE DEMO: PASS` |
| `make review` | exit 0, gate `HOLD` (rule `G3`) |

Two coordination directories (`coord-c80bd5b3d6bffaa6`, `coord-fa2cca711a395409`)
have no `manifest.json`: they are partial recovery runs that never reached sealing.
`verify-job` correctly reports `no manifest.json` for them. They are not failures
and are not counted in the 12.

## 5. The one check that needs the network

`verify-job` is complete but **offline**: it proves a bundle is internally
consistent and that its verdict re-derives from its own bytes. It cannot
distinguish a real settlement from a self-consistent fabrication — both are only
bytes in the bundle. The project's own standard is that a claim is not evidence
until it is reproduced against something the claimant does not control, so that
standard is now applied to Counterproof's *own* payment claim:

```bash
make verify-onchain
# or, explicitly:
.venv/bin/python -m counterproof.evidence.onchain \
  evidence/coordination/coord-cf847643ea71044b [--rpc <url>] [--json] [--out report.json]
```

Read-only: it issues `eth_chainId`, `eth_getTransactionReceipt` and
`eth_getBlockByNumber` only. Nothing is signed, sent or spent.

Measured 2026-11-02T13:04Z — **`INDEPENDENTLY_CONFIRMED`, exit 0**:

| Claimed by the bundle | Reproduced from the chain |
|---|---|
| block `12037311` | `12037311` |
| block hash `0xd7471b85…4bc0ec1` | identical |
| log indexes `25` / `26` | `25` / `26` |
| amount `10000` atomic | `10000` |
| authorizer `0xeA426bDB…85254` | identical |
| payee `0x3624EB01…eb99b` | identical |
| token `0xcc194e1a…82Ae17` | identical |

Finality: the capture-time observation used `depth_2_confirmations`. The re-check
satisfied the **stricter** `finalized_head` rule, at 10 940 confirmations. That is
a stronger finality statement than the run recorded — and it is still
`CONFIRMED_UNDER_POLICY`, **not** "irreversible".

The transaction was submitted by the facilitator
(`0x5e437bee4321db862ac57085ea5eb97199c0ccc5`), not by the buyer: the `exact` rail
is facilitated, so the buyer signs an EIP-3009 authorization and never sends a
transaction. The buyer address appears as the `AuthorizationUsed` authorizer and
the `Transfer` sender, which is what the check matches on.

### Exit codes — and why "could not learn" is not "false"

| Exit | Result | Meaning |
|---|---|---|
| 0 | `INDEPENDENTLY_CONFIRMED` | an endpoint answered and every compared field matched |
| 1 | `MISMATCH` | an endpoint **answered** and disagrees — a real refutation |
| 3 | `UNVERIFIED_*` | no endpoint could answer. **Not evidence against the claim** |
| 2 | — | the bundle carries no re-checkable settlement claim |

This distinction is load-bearing, because of a measured property of public
endpoints (§7.3): one that does not serve a historical receipt returns
`result: null`, which is shape-identical to a transaction that never existed. A
verifier that called that a mismatch would make a **true** claim look refuted. So
a receipt that is not served is retried, then tried at the next endpoint, and if
no endpoint serves it the result is `UNVERIFIED` — never `MISMATCH`. Conversely a
served receipt that is reverted, or whose token logs do not match the claimed
authorizer/payee/amount/nonce, is a genuine answer and exits 1 at the first
endpoint that says so — the check does not go shopping for a friendlier endpoint.

## 6. Running offline

| Works with no network | Needs network |
|---|---|
| `make check` (lint, types, 840 tests) | `bash sandbox_assets/provision.sh` (once) |
| `./scripts/judge_demo.sh` | `make verify-onchain` (§5) |
| `./scripts/demo.sh <dir>` | `counterproof doctor` (one unpaid discovery GET) |
| `counterproof verify-job` / `verify` / `inspect` / `provenance` / `ledger` | `./scripts/h2_run.sh` (dry or `--live`) |
| `make review` | — |

No test in the suite makes an outbound request from the host: every HTTP and
JSON-RPC client is injected or stubbed, and the on-chain re-check is tested against
a stub (`tests/unit/test_onchain_recheck.py`, 22 cases). The one exception runs in
the opposite direction and is the point of the test:
`tests/adversarial/test_sandbox_isolation.py::test_network_is_denied` *attempts*
connections to `1.1.1.1:53`, `8.8.8.8:53` and `example.com:80` from **inside** the
sandbox and asserts every one is refused (`NET_BLOCKED`, never `NET_REACHED`). It
therefore passes on a machine with no network and fails if the sandbox ever gains
egress.

## 7. Known nondeterminism — measured, with the cause

### 7.1 The judge page carries a generation timestamp

`make review` writes `docs/hackathon/site/` (a tracked path), and the page embeds
`read-only static page generated <UTC>`. Measured: two consecutive renders of the
same bundle differ in **exactly that one line** and are otherwise byte-identical.
So `make review` leaves the working tree dirty by one line. Rendering elsewhere
(`counterproof review --out <dir>`, which is what `judge_demo.sh` does) leaves the
tree clean; the artifact rows additionally carry `--out`-relative link prefixes, so
a page rendered to a different directory differs in those `href`s and in nothing
else. Artifact names, sizes, hashes and order are identical.

### 7.2 Demo bundle directory names and job ids change per run

`deterministic_job_id()` (`src/counterproof/job/schema.py`) is a pure function of
(repository id, base SHA, head SHA, claim, input type, intent preference, profile
hash, acquisition epoch). The demo, however, **rebuilds its fixture repository on
every run**, and `fixtures/make_demo_repo.py::_commit` pins `user.name`/`user.email`
but not `GIT_AUTHOR_DATE`/`GIT_COMMITTER_DATE` — so the base/head SHAs change, and
with them the job id and the bundle directory name.

Measured: committed `positive/…-job-3283bf60c75f42ae` vs a fresh run's
`positive/…-job-c6749b43a9696d4b`. What **is** reproducible is everything the demo
claims: both verdicts (`CONFIRMED`/`REJECT` and `REJECTED`/`NO_EFFECT`), 30
artifacts per bundle, and `verify-job` clean on both. Earlier internal notes called
the job ids deterministic; that is true of the function, not of a demo run, and §7.2
is the corrected statement.

Also note `./scripts/demo.sh` with **no argument** writes into `evidence/demo/`, a
tracked directory, adding a new timestamped bundle each time rather than replacing
one. Pass an explicit directory (`./scripts/demo.sh /tmp/cp-demo`) to leave the
tree clean. The committed demo bundles are regenerable and are deliberately **not**
in `EVIDENCE_MANIFEST.sha256`.

### 7.3 Public RPC endpoints are unreliable for historical receipts

Measured 2026-11-02 for the sealed transaction
`0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`:

| Endpoint | Served the receipt |
|---|---|
| `https://ethereum-sepolia-rpc.publicnode.com` (profile pin) | **1 of 5** attempts; the rest returned `result: null` |
| `https://1rpc.io/sepolia` | 3 of 3 |
| `https://rpc.sepolia.org` | 0 of 3 — connection timed out |
| `https://sepolia.drpc.org` | 0 of 3 — `chain is not available on free plan` |
| `https://ethereum-sepolia.blockpi.network/v1/rpc/public` | 0 of 3 — `Apikey not found` |

The pinned endpoint is a load balancer whose members mostly do not serve this
historical receipt. The re-check therefore tries each endpoint up to `--attempts`
(default 3) times and falls through the list, recording every attempt verbatim in
its report. Use `--rpc <url>` with your own endpoint for a single authoritative
answer.

### 7.4 Test duration and the test count

`pytest -ra` took 251.01 s here; it is sandbox-bound, so wall time varies with
Docker/bubblewrap throughput **and with host load** — this machine was carrying a
load average of ~44 from unrelated containers during the run, which inflates it.

The **count** also varies by environment. This is the number the earlier freeze
documents published as `801 passed / 17 skipped`, attributing the skips to an
environment limitation that does not hold on this host:

| Environment | Result |
|---|---|
| both sandbox backends available (this host: Docker 29.8.2 + bubblewrap 0.9.0) | **840 passed / 0 skipped** (measured 2026-11-02) |
| `bwrap` present but unable to create unprivileged user namespaces | 17 of them skip instead — 801 / 17 was measured at the earlier 818-case baseline, so the same condition now reads 823 / 17 |

The collected total is the same in both cases; only the pass/skip split moves. The
17 are the bubblewrap-parametrised
cases in `tests/integration/test_sandbox_backends.py` and
`tests/adversarial/test_sandbox_isolation.py`, which skip themselves when the
backend reports unavailable. Neither number is a failure — they are the same suite
in two environments. The freeze documents measured the second; they now carry the
first as well (`docs/hackathon/RELEASE_FREEZE.md`, "Amendment — 2026-11-02"), and
every other judge-facing document states the condition rather than a bare number.

## 8. Known limitations

Unchanged, and stated in full in `docs/LIMITATIONS.md` and `CLAIMS.md`:

* one provider, one chain (Ethereum Sepolia **testnet**), one asset (test USDC),
  one action type, small N — provider **diversity**, never independence;
* the live purchase proved the **gap**: payment `CONFIRMED_UNDER_POLICY`, purchased
  intelligence `INCONCLUSIVE` (the paid answer carried no runnable block), gate
  `HOLD` rather than a confident merge;
* hashing is tamper-**evident**, not tamper-proof;
* zero external users, zero production revenue, all evidence first-party;
* mainnet is configuration-only and unexercised on chain;
* no third-party audit, no coverage gate, no mutation-score gate;
* `LICENSE.PENDING` is unresolved — no license is granted and its absence is not an
  implied grant;
* open security items F1, F7, F9, F11, F13, F14, F16–F19, F21–F23 in
  `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md`; F1 is the overlapping-run
  double-send window (single-process at-most-once is safe and tested);
* the `provenance` and on-chain re-check paths read public data only; neither can
  establish *who* ran the inference beyond what the provider's own receipt claims,
  and the sealed bundle records a conflict in that receipt (miner `4831` /
  `FACT_CHECK`) against the response envelope (miner `5530` / `SECURITY_REVIEW`)
  rather than resolving it.

## 9. No secrets

No key, mnemonic or signature is tracked. `.env`, `*.key` and `wallet*.json` are
gitignored; only `.env.example` (placeholders) is tracked. An independent scan of
every tracked file for 64-hex strings and for key-shaped keywords returned only
transaction hashes, manifest digests and code identifiers. `wallet_state_*.json`
inside a bundle holds public chain reads only (`holds_key: false`,
`read_only: true`) and is deliberately **not** excluded, because excluding it made a
clean clone fail `verify-job` with `[TAMPER] missing artifact`.
