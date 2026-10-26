# Telegraph Season II — requirement and submission contract

Project: Counterproof. Track: Apps & Agents. Primary mission: Model Economy.
Frozen on 2026-10-26 UTC against commit
`a96eff5a56d7641c00237fb8a9bd387ee523f14e`.

Positioning: **Telegraph supplies purchased adversarial intelligence; Counterproof
establishes a bounded differential result through deterministic local reproduction.**
Telegraph ranking, verification labels or provider confidence confer no authority
over the patch verdict. A valid transaction proves neither a true hypothesis nor
a safe patch. See [ARCHITECTURE_SPEC.md](ARCHITECTURE_SPEC.md).

## Source authority

Sources: [current official rules](https://hackathon.telegraphprotocol.com/rules),
[Model Economy mission](https://hackathon.telegraphprotocol.com/missions/model-economy),
[x402 V2](https://raw.githubusercontent.com/x402-foundation/x402/main/specs/x402-specification-v2.md),
and [exact-EVM](https://raw.githubusercontent.com/x402-foundation/x402/main/specs/schemes/exact/scheme_exact_evm.md).
Raw rules/mission/protocol captures and hashes are indexed in
[IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md#source-provenance-and-raw-artifacts).

The fetched rules require autonomous Telegraph purchasing and meaningful use;
supported testnet qualifies. H2 evidence must be event-period evidence. The
event runs November 1–December 1, 2026, ending 23:59 UTC. November 14 is a progress
check, not automatic disqualification. Mainnet readiness is scored. These current
rules supersede the stale search snippet claiming a compulsory week-two settled
transaction. [Official rules, sections 1, 3, 5–6](https://hackathon.telegraphprotocol.com/rules).

The user's judge-visible spend panel, config-separated mainnet path, and strict
deterministic-verdict boundary remain mandatory project requirements regardless
of older website wording. No claim is made that all are verbatim current rules.

## Requirement mapping

Statuses use the same meanings as IMPLEMENTATION_STATUS: GREEN implemented and
tested, AMBER partial, RED absent, BLOCKED external acceptance dependency.

| Requirement / origin | Our implementation mechanism | Current status | Evidence needed for submission |
|---|---|---|---|
| Autonomous machine-to-machine purchase — official rules | Agent's local need decision and pre-authorized budget drive selection, 402 validation, signing and one paid request without per-request human intervention | AMBER; helpers exist, integrated send absent | Event-period run trace from patch through autonomous acquisition; finalized transaction and actual consumed response |
| Genuine Telegraph integration — official rules | Discover active compatible miners/intents; use Telegraph dispatcher or supported engine route | AMBER; historical discovery/402 captures, no paid run | Raw discovery/schema snapshot, selection rationale, exact request/delivery, observed provider attribution and transaction linkage |
| Useful result — official rules / Model Economy | Purchased counterexample inputs tested against trusted properties on exact BASE/HEAD; reproducible witness and bounded verdict | AMBER; synthetic fixture mechanism tested | Fresh realistic input, true differential or honest unresolved result, exact environment, replayable bundle and no invented provider success |
| Repeatability and failure handling — official rules | Fail-closed CLI, versioned evidence, offline checks and explicit rerun; payment crash/ambiguity tests | AMBER | Run instructions and recorded adverse case: malformed provider output, wrong-chain quote or uncertain payment; show no unsafe verdict/repayment |
| Spending/privacy controls — official rules | Durable ceilings/reservations; separate signer; public-source egress policy; no key/header leakage | AMBER | Negative tests, secret-safe exports, concurrency/crash tests and visible reserved-versus-settled spend |
| Mainnet readiness — official scoring + user constraint | Separate Base profiles, token/domain/recipient/RPC/price-source configuration and unchanged payment code | RED; live mainnet acceptance BLOCKED | Config-switch tests; verified mainnet contract/config sources and clear absent upstream dependencies; no mainnet spend required by this spec |
| Commercial usefulness — official scoring + Model Economy | Per-patch regression gate for coding-agent teams; per-purchase cost and verified-contradiction yield | AMBER; four curated benchmark specimens, no live yield | Baseline-versus-augmented results on matched inputs; measured latency/spend; honest buyer/adoption evidence, limitations and adoption path |
| Verifiable transaction evidence — user + official evidence requirement | Validate RPC chain, finalized receipt, token Transfer/AuthorizationUsed logs and persisted nonce | RED for verification; raw header capture AMBER | Exact tx hash/block/logs, payer/payee/token/value match, finality observation and explorer link; receipt header alone insufficient |
| Judge-visible transaction history — user constraint | Static HTML/JSON backed by ledger and sealed artifacts; request, miner, amount, chain, hash and delivery/reproduction status | RED | Screenshot/live report with clickable correct-chain transactions and pending/failed rows; no fixture hashes presented as real |
| Explicit testnet boundary — user + accurate-claims rule | Prominent Base Sepolia/test-token label; separate totals by network; no revenue/adoption inference | AMBER in docs; rendered panel RED | On-screen boundary and demo narration; mainnet limitations and unknown fields visibly retained |
| Adversarial purchase versus independent truth — user novelty requirement | External text becomes candidates only; trusted-oracle differential is sole admission route | AMBER; existing boundary tests need stricter semantic/orchestration gates | Side-by-side raw hypothesis and local evidence; provider SAFE/MERGE injection has no approval effect; deterministic contradiction replay |
| Event-period provenance — official rules | Preserve preparatory history; collect new qualifying paid activity during H2 | BLOCKED until event-period activity exists | UTC event-period transaction/request artifacts linked to the submitted revision; disclose reused verifier components |

The rule-derived obligations in this matrix are summarized from
[official sections 5–8](https://hackathon.telegraphprotocol.com/rules). The remaining
implementation mechanisms are this project's contract, not claims about features
Telegraph necessarily exposes today.

## Model Economy fit and measurable differentiation

The mission seeks machine demand tied to verified correctness, including
code-oriented purchasing. Counterproof adapts that to **cost per independently
reproduced contradiction**. Named mission companies are example buyers, not
customers or endorsers. [Model Economy](https://hackathon.telegraphprotocol.com/missions/model-economy).

One purchase may yield zero or several candidate claims. Record actual cost once
per purchase, deduplicate reproduced witnesses, and show null for undefined cost
per contradiction. Also show local compute/latency, generated/executed/reproduced
expansion counts, invalid-response rate and provider sample count. Invalid
responses can still cost money. Provider rankings guide acquisition only; they
never become truth scores. Existing synthetic benchmark detections do not
measure paid-provider value. Multi-provider voting is explicitly excluded.

Proposed commercially useful workflow: a coding agent requests verification of
a patch; low-need patches avoid unnecessary purchases; higher-need patches buy
targeted falsification inputs within a budget; the maintainer receives a precise
regression witness or a bounded HOLD/MERGE decision plus its cost. The customer
benefit is testable, but paid customer demand and willingness to pay are currently
unmeasured. Do not claim savings or adoption without evidence.

## Submission acceptance checklist

The official submission asks for reviewer access, a short demo, runnable
instructions, evidence and a commercial summary. [Official section 8](https://hackathon.telegraphprotocol.com/rules).
Our concrete acceptance package is:

1. One event-period autonomous purchase on the supported network, complete
   request/delivery/transaction evidence, and the purchased intelligence used in
   a meaningful verification run. Wallet/budget setup occurs before the autonomous
   leg. A manual signature approval on every request does not demonstrate that leg.
2. A reproducible exact-commit example with baseline checks, purchased candidate,
   complete BASE/HEAD results, oracle binding, reduction/expansion status, DAG,
   sealed bundle and recomputed verdict. If the provider yields no usable input,
   show HOLD and the actual charge; obtain further evidence only within a newly
   authorized, non-ambiguous purchase plan. Never substitute a fixture silently.
3. One fresh-input walkthrough and one failure walkthrough. Include an uncertain
   settlement test that visibly retains the reservation and sends no second
   payment, plus an untrusted approval claim that cannot produce MERGE.
4. Static spend history showing known provider, request, exact token amount,
   Base Sepolia label, tx link, finality and local reproduction result. Keep
   pending and failed attempts; no invented sample transactions in the live panel.
5. Exact CLI/configuration/environment instructions, known limitations, supported
   property contracts, budget defaults and mainnet configuration gap. Disclose
   the reused deterministic verifier and label synthetic benchmark results.
6. A brief commercial account: coding-agent team buyer, current regression-review
   problem, measured change versus local-only checks, costs/latency, adoption
   evidence if any, and a concrete way to try it. Customer interest remains
   unconfirmed until independently evidenced.

## Protocol acceptance gates

The observed historical devnode challenge uses Base Sepolia and exact USDC; this
run did not re-probe it. Revalidate current catalogue, API mapping, challenge,
token domain and payee before any authorized paid acceptance. `CODE_PATCH_VERIFY`
availability is historically reported, not proof of a compatible paid response.
No field names, provider IDs or tx hashes may be invented to complete the demo.

Exact-EVM uses a signed authorization submitted to the resource server; the
facilitator broadcasts the token transfer. Our client performs one paid HTTP
submission and read-only reconciliation. It must not independently transfer USDC
as well. Unknown settlement is never retried. [Exact-EVM specification](https://raw.githubusercontent.com/x402-foundation/x402/main/specs/schemes/exact/scheme_exact_evm.md).

Final submission is blocked until the integrated purchase, verified transaction,
meaningful use and visible history exist. Passing 502 offline/fixture tests is a
strong reuse foundation, not a substitute for those artifacts. Follow the exact
implementation order and STOP rules in ARCHITECTURE_SPEC; no payment, funding or
mainnet operation was authorized by this architecture-only run.
