# Counterproof — First Integration Milestone update (Apps & Agents)

*Post-ready text for the Nov-14 progress check. It is a progress update, not a formal submission
(the rules make the Nov-14 milestone a progress check, not a deadline). Disclose hackathon
participation where the platform/law requires; on X, tag @Telegraphprotoc and link the Telegraph
docs + the evidence. Pick the short or long form to fit the channel.*

---

## Short form (Discord / X thread)

Building **Counterproof** for Telegraph H2 (Apps & Agents): a gate that treats *purchased
intelligence as a claim, not proof*. It buys a falsifiable counterexample over Telegraph x402,
then **independently reproduces it locally** before any irreversible action.

First working integration is done, on **Ethereum Sepolia**:
- Autonomous machine-to-machine purchase, Intent `SECURITY_REVIEW_GENERAL`, provider 5530
  "Telegraph Verity Intelligence", via x402 `exact` (EIP-3009, buyer gas 0).
- **Settled on-chain:** tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`
  (block 12037311), 10000 atomic test USDC ($0.01). Independently re-checked from a public RPC.
- **Honest result:** the paid answer carried no runnable counterexample, so local reproduction
  could not run → the deterministic gate returned **INCONCLUSIVE / HOLD**. It correctly *refused*
  to promote unverified paid intelligence into an accepted decision. That refusal is the product.

Reproducible offline in one command (no key, no payment): `./scripts/judge_demo.sh`.
Full evidence bundle is sealed and `verify-job`-clean. #TelegraphH2 (hackathon entry)

---

## Long form (blog / forum / GitHub-style write-up)

**The problem.** Agents increasingly *buy* intelligence (answers, tests, verdicts) from other
agents. A paid answer that merely *sounds* authoritative is dangerous the moment software acts on it
— auto-merges a patch, settles a market, moves funds. Payment proves money moved; it does not prove
the answer is true.

**What Counterproof does.** It separates four things that are usually conflated:
1. the **paid network response** (a claim),
2. the **settlement proof** (money moved on-chain),
3. **independent reproduction** (does the claim hold when we re-run it ourselves?), and
4. the **final gate** (ACCEPT / HOLD / REJECT), which only a *locally reproduced* contradiction can
   drive toward REJECT.

**The first live run (testnet, honest).** Counterproof autonomously discovered a provider for
`SECURITY_REVIEW_GENERAL`, hit the HTTP 402 challenge, signed an EIP-3009 authorization, and the
facilitator settled it on Sepolia (tx above, receipt status 1, 2 confirmations). The purchased
answer, however, contained **no executable counterexample**. So reproduction had nothing to run, and
the gate returned **INCONCLUSIVE → HOLD**. Counterproof reported the gap instead of dressing it as a
win. Payment confirmed ≠ intelligence verified.

**Evidence & reproduction.**
- Sealed bundle `evidence/coordination/coord-cf847643ea71044b` (28 artifacts, `verify-job` clean).
- On-chain re-check: `make verify-onchain` → INDEPENDENTLY_CONFIRMED.
- One-command offline replay of both a CONFIRMED→REJECT and an INCONCLUSIVE→HOLD path:
  `./scripts/judge_demo.sh`. Full gate: 852 tests pass, 0 skipped.

**Current limitations (stated plainly).** One provider, one chain (Sepolia testnet), one asset, one
action type, small N — provider *diversity*, not independence. Zero external users; all evidence
first-party. x402 receipts are treated as claims and are not themselves cryptographically verified.
Mainnet is configuration-only.

**Network status.** Telegraph devnode live; 136 on-chain Intents, 1907 miners as of 2026-11-03;
provider 5530 and Intent `SECURITY_REVIEW_GENERAL` currently active.

---

### Provenance note (keep if a reader asks about the receipt)
The provider receipt labels the miner by its registration id (4831) and an intent tag `FACT_CHECK`,
while the request bound routing id 5530 / `SECURITY_REVIEW_GENERAL`. Same provider, two ids; the
divergence is recorded in the bundle and classified non-fatal
(`TELEGRAPH_INTENT_METADATA_DIVERGENCE`). It is, if anything, a live illustration of why purchased
provenance should not be trusted without independent checks.
