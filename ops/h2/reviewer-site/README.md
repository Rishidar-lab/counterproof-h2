---
title: Counterproof — Telegraph H2 reviewer bundle
emoji: 🧾
colorFrom: gray
colorTo: red
sdk: static
pinned: false
---

# Counterproof — Telegraph H2 (Apps & Agents) reviewer access

Public, zero-compute reviewer entry point for the sealed Counterproof submission bundle. Mirrors
`ops/h2/reviewer-site/` and `out/counterproof-h2-submission.bundle` from the (GitHub-suspended)
local repository, so a judge can reach both without a GitHub remote.

* `index.html` — a **static evidence page** for one frozen, on-chain-settled result. **There is no
  video recording**; this is not a live deployment. Settled Sepolia x402 purchase → independent
  reproduction had nothing to run → deterministic gate returns **HOLD**.
* `counterproof-h2-submission.bundle` — a **git bundle** of the frozen submission revision,
  sanitized (no keys, no `.env`, `holds_key:false`). 749 tracked files, 114 source modules,
  51 test files, plus the sealed evidence for the qualifying purchase.

## Get the source

```bash
sha256sum counterproof-h2-submission.bundle
# expect 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4

git clone counterproof-h2-submission.bundle counterproof
cd counterproof && git checkout h2-submission
git rev-parse HEAD          # expect 6e9e8307537fcbd3453e5a1de662922da4661562
git rev-parse HEAD^{tree}   # expect d873022c7d13aed29405a0b9fd1815f6ebef40b8

git bundle verify ../counterproof-h2-submission.bundle   # from INSIDE the clone
```

Two expected, harmless messages:

* `git clone` prints `warning: remote HEAD refers to nonexistent ref, unable to checkout`. The
  bundle carries `refs/tags/h2-submission` and `refs/heads/submission/h2-final`, not a `HEAD`
  symref — the explicit `git checkout h2-submission` is what materialises the tree.
* `git bundle verify` **must be run from inside a git repository**. In an empty directory it fails
  with `error: need a repository to verify a bundle`; that is git's behaviour, not a corrupt
  bundle. The `sha256sum` above works anywhere and is the check that matters.

## Reproduce the offline demonstration (no key, no payment, $0)

```bash
make bootstrap
./scripts/judge_demo.sh     # ~9 s → "JUDGE DEMO: PASS", exit 0
```

`judge_demo.sh` exercises **all four** gate outcomes: **REJECT** (G1, reproduced contradiction),
**ACCEPT** (G2, claim failed to reproduce so it was discarded — a bad paid answer can never force a
reject), **HOLD** (G3, the real purchase: nothing runnable) and **HOLD** (G0, tampered evidence).
Step 6 damages a *copy*; the canonical evidence is untouched.

### A sandbox backend is required, not optional

The verifier executes untrusted purchased code and **fails closed** — it will never run code
unsandboxed. `make bootstrap` provisions both backends: a Docker image
(`counterproof-sandbox:py3.12-pytest8.3.4`) and `.venv-sandbox` for `bubblewrap`.

**Without a sandbox backend, 5 integration tests in `tests/integration/test_coordination_offline.py`
FAIL rather than skip** — they assert the fully-autonomous label, and a missing sandbox makes the
verifier return `REPRODUCTION_ERROR` / `ran: false`, which correctly downgrades the label to
`PARTIAL_AUTONOMY`. Their sibling tests carry `docker`/`bwrap` markers and skip cleanly; these five
lack that guard. **If you see exactly those five failures, provision a sandbox backend — the
assertions are correct and should not be relaxed.**

## Measured gate on the frozen tag

Measured 2026-11-07 on tag `h2-submission`, with the bubblewrap backend provisioned:

| | |
|---|---|
| `ruff check` / `ruff format --check` | clean (181 files) |
| `mypy --strict` | clean (115 source files) |
| **`pytest -ra`** | **820 passed · 0 failed · 20 skipped** of **840 collected** · **exit 0** |

The 20 skips are the Docker lane; they run once `make bootstrap` has built the sandbox image. With
both backends provisioned the documented figure is 840 passed / 0 / 0.

**Do not expect 852.** That is the collection count of a development branch carrying 12 extra tests
for a faucet fix that is deliberately **not** part of this submission (`852 − 840 = 12`).

## Honest status (2026-11-07)

* Payment evidence is real and chain-anchored: Sepolia tx
  `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`, block 12037311, chain
  timestamp `2026-11-01T00:07:24Z`. Re-verified read-only the same day →
  `INDEPENDENTLY_CONFIRMED`, every field reproduced, finality `finalized_head`.
* **The purchased answer was never verified.** It returned `findings: []`, confidence 0.55, the
  provider's own verdict `"uncertain"`. Reproduction **never ran** (`ran: false`,
  `"no executable intelligence"`) — so the answer is **unverified, not refuted**, and the gate
  returned HOLD. `ACCEPT`/`REJECT` are demonstrated on a synthetic planted-regression fixture,
  never yet on paid input.
* **Telegraph intent/provider metadata diverges across four layers** and is deliberately
  unresolved: bound `SECURITY_REVIEW_GENERAL`, transmitted `SECURITY_REVIEW`, and Telegraph's own
  signal record plus the `x-telegraph-receipt` header both say `FACT_CHECK` (receipt miner `4831`).
  `4831` appears nowhere in the live 2055-entry provider catalogue. A reviewer looking up the signal
  hash will see `FACT_CHECK`.
* The on-chain payee is the x402 `payTo`, **not** provider 5530's registered `fee_address` — the
  chain proves money moved on the facilitator route, not that it reached the provider.
* Testnet only (Ethereum Sepolia, `eip155:11155111`); the asset is a Telegraph **test token**, not
  Circle USDC. One provider, one chain, small N — **provider diversity, not independence**.
* **Zero external users, no revenue.** All evidence is first-party.
* The sealed run executed from a worktree recorded `git_dirty: true` at run commit `a43f54bb`
  (a verified ancestor of the frozen `1d252b7`), so the exact bytes run that night are not
  recoverable from a commit hash alone.
* **Licensing is `LICENSE.PENDING`** — no open-source license is granted yet. Reviewing the
  submission is covered by the hackathon rules; redistribution is not.
* **Not submitted.** The official H2 submission form was still 404/closed when last checked
  (2026-11-07T14:52Z, 9 candidate URLs on both `hackathon.telegraphprotocol.com` and `anjoman.ai`).
  Registration is confirmed. Deadline 2026-12-01 23:59 UTC.

### Corrections to earlier versions of this page

Both are recorded rather than quietly edited, because the project's whole thesis is that claims get
checked:

1. An earlier version said *"Full gate: 852 tests pass, 0 skipped"* for `1d252b7`. Wrong on both
   numbers — see **Measured gate** above.
2. An earlier version said *"routing 5530 / registration 4831 — same provider"*. **Withdrawn**:
   `4831` is absent from the provider catalogue, so the reconciliation was unevidenced.
3. An earlier version of this README said sandboxed replay *"is optional and skips cleanly when
   unavailable"*, and reported `5 failed / 727 passed / 120 skipped` as a property of the code.
   Both wrong — see **A sandbox backend is required** above.
