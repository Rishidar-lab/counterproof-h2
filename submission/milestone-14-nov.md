# First Integration Milestone — Counterproof (Apps & Agents)

**Prepared:** 2026-11-03 · **Milestone date:** 2026-11-14 · **Author:** Jennifer (Claude Opus 4.8)

> Per the H2 rules and timeline, the 14 Nov "First Integration Milestone" is a **progress check,
> not a submission deadline or a disqualification rule.** This is a factual snapshot; every figure
> was re-measured on this machine on 2026-11-03.

## What Counterproof is

Counterproof buys a falsifiable counterexample from Telegraph over HTTP 402 / x402, then
**independently reproduces it locally** (pass on BASE, fail on HEAD, 3/3) before it is allowed to
influence an irreversible merge decision. Positioning: *purchased intelligence is a claim, not
proof.* Track: **Apps & Agents**.

## Integration status — the eligibility bar is met

The rules require **at least one genuinely autonomous machine-to-machine purchase via the supported
Telegraph flow**, then use of that intelligence for a meaningful task. The purchase half is done and
on chain:

| Item | Value |
|---|---|
| Intent | `SECURITY_REVIEW_GENERAL` |
| Provider | 5530 "Telegraph Verity Intelligence" (routing id 5530 / registration id 4831) — live & active today |
| Flow | discovery → HTTP 402 → EIP-3009 authorization (buyer gas 0, facilitator settles) → paid retry (200) → on-chain settle |
| Network | Ethereum Sepolia `eip155:11155111` (testnet; testnet implementations qualify) |
| Cost | 10000 atomic test USDC ($0.01) |
| Settlement | tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`, block 12037311, receipt status 1 |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| On-chain re-check | `make verify-onchain` → INDEPENDENTLY_CONFIRMED (2026-11-02) |

## The honest result

The "use the intelligence for a task" half is where Counterproof reports a **gap, not a win**: the
paid answer carried **no runnable counterexample** (`kind=NO_TEST`), so independent reproduction
could not run, and the deterministic gate returned **INCONCLUSIVE / HOLD (G3)** — it refused to
treat an unverified paid claim as truth. That refusal is the product thesis working as designed.

## Verification, test & safety posture (re-measured 2026-11-03)

- `make check`: **852 passed / 0 failed / 0 skipped**; ruff, ruff-format, mypy --strict all clean; exit 0.
- Evidence bundle `coord-cf847643ea71044b`: 28 artifacts, sealed, `verify-job` recomputes the verdict with zero findings.
- At-most-once, unattended: 18 timer firings with real-purchase enabled, all 18 blocked before signing, 0 spend. Timer now disabled; no standing spend authorization.
- Reproduction in one command, offline, no key, no payment: `./scripts/judge_demo.sh`.

## Current limitations (stated, not hidden)

One provider, one chain (Sepolia testnet), one asset, one action type, small N — provider
*diversity*, never independence. Zero external users; all evidence first-party. x402 receipts are
treated as *claims* and are not themselves cryptographically verified. Mainnet is config-only. No
third-party audit, no coverage/mutation gate. `LICENSE.PENDING` unresolved.

## Not yet done toward final submission (Dec 1 23:59 UTC)

- Final submission form **opens later** on the H2 website; cannot be filed yet.
- No reviewer URL: no git remote + operator GitHub suspended → a portable `git bundle` is the
  non-GitHub fallback.
- Developer-activation collateral (article / tutorial / reusable example) not yet written.
