# Coordination experiment report

**Goal:** can autonomous software agents coordinate this transaction lifecycle
without human intervention — and exactly where does that autonomy break?

- coordination_id: `coord-cf847643ea71044b`
- generated: 2026-11-01T00:07:54Z
- journal events: 45
- journal chain findings: none

This report is generated from the journal. It is chronological and makes no claim
beyond what the recorded events show. Testnet only.

## 1. Intent formation

- `2026-11-01T00:07:01Z` **ORCHESTRATOR** COORDINATION_CREATED
  - coordination coord-cf847643ea71044b created

## 2. Resource provisioning

- `2026-11-01T00:07:02Z` **ORCHESTRATOR** STATE_RESOURCE_REQUIREMENTS_CALCULATED
  - requirements calculated from the pinned ceiling +20% margin
- `2026-11-01T00:07:02Z` **ORCHESTRATOR** STATE_WALLET_DISCOVERED
  - buyer wallet 0xeA426bDBfA2f10f95E56199C0360eBF254285254
- `2026-11-01T00:07:04Z` **ORCHESTRATOR** STATE_BALANCE_CHECKED
  - balances observed read-only
- `2026-11-01T00:07:04Z` **FUNDING_AGENT** STATE_FUNDING_SUFFICIENT
  - existing balance already covers the requirement (ROUTE 0)

## 3. Counterparty discovery

- `2026-11-01T00:07:08Z` **ORCHESTRATOR** STATE_PROVIDER_DISCOVERY
  - provider 5530 discovered and bound

## 4. Economic negotiation

- `2026-11-01T00:07:09Z` **ORCHESTRATOR** STATE_QUOTE_OBTAINED
  - quote 10000 atomic

## 5. Authorization

- `2026-11-01T00:07:11Z` **ORCHESTRATOR** STATE_AUTHORIZATION_CREATED
  - authorized 10000 atomic to 0x3624EB01…

## 6. Payment execution

- `2026-11-01T00:07:42Z` **BUYER_AGENT** STATE_PAYMENT_SUBMITTED
  - one submission, HTTP 200

## 7. Blockchain observation

- `2026-11-01T00:07:53Z` **CHAIN_OBSERVER** STATE_PAYMENT_OBSERVED
  - observer state CONFIRMED

## 8. Confirmation / finality

- `2026-11-01T00:07:54Z` **CHAIN_OBSERVER** STATE_SETTLEMENT_CONFIRMED
  - confirmed under policy at block 12037311

## 9. Intelligence delivery

- `2026-11-01T00:07:54Z` **ORCHESTRATOR** STATE_INTELLIGENCE_RECEIVED
  - 939 bytes captured

## 10. Independent verification

_no events_

## 11. Reconciliation

- `2026-11-01T00:07:54Z` **RECONCILER** STATE_RECONCILIATION
  - auditor recomputes from evidence

## 12. Recovery attempts

- `2026-11-01T00:07:01Z` **ORCHESTRATOR** INTENT_FORMED
  - purpose=QUALIFYING intent=SECURITY_REVIEW_GENERAL max_payment=10000 window=IN_EVENT_WINDOW
- `2026-11-01T00:07:02Z` **BUYER_AGENT** WALLET_DISCOVERED
  - buyer signer from file:/home/parzival/.secrets/counterproof-h2.sepolia.key -> 0xeA426bDBfA2f10f95E56199C0360eBF254285254
- `2026-11-01T00:07:04Z` **BUYER_AGENT** BALANCE_CHECKED
  - buyer eth=0 wei token=12000 atomic (required token=12000, gas=0)
- `2026-11-01T00:07:04Z` **FUNDING_AGENT** FUNDING_ROUTE_SELECTED
  - PREEXISTING_TESTNET_BALANCE: nothing to provision
- `2026-11-01T00:07:06Z` **BUYER_AGENT** DISCOVERY_STARTED
  - GET https://devnode.telegraphprotocol.com/api/miners for intent SECURITY_REVIEW_GENERAL
- `2026-11-01T00:07:08Z` **BUYER_AGENT** PROVIDER_SELECTED
  - provider 5530 (Telegraph Verity Intelligence) mapper=verity_intent_v1 candidates=21
- `2026-11-01T00:07:08Z` **BUYER_AGENT** INTENT_FROZEN
  - provider 5530 bound; intent hash sha256:0e335d02f06e8905…
- `2026-11-01T00:07:09Z` **BUYER_AGENT** QUOTE_ACCEPTED
  - 10000 atomic USDC to 0x3624EB01… on eip155:11155111, 60.0s of local TTL left
- `2026-11-01T00:07:11Z` **BUYER_AGENT** ECONOMIC_CHECK_PASSED
  - quote 10000 <= max 10000 and covered by balance
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_coordination_id
  - self-bound
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_intent_hash
  - intent hash is the binding root
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_provider
  - intent provider 5530 vs selected 5530
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_intent
  - intent SECURITY_REVIEW_GENERAL vs quoted SECURITY_REVIEW_GENERAL
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_chain
  - chain 11155111
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_asset
  - asset pinned in profile, intent and quote
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_recipient
  - payee pinned in profile, intent and quote
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_amount
  - 10000 <= 10000
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_balance
  - balance 12000 covers 10000
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_authorization_not_expired
  - now 1793491631 < valid_before 1793495221
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_quote_fresh
  - 58.1s of local TTL remains
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_event_window
  - purpose=QUALIFYING in_event_window=True
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_not_already_paid
  - no prior released authorization on this slot
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PREFLIGHT_PASSED
  - all bindings hold
- `2026-11-01T00:07:11Z` **BUYER_AGENT** BUDGET_RESERVED
  - reserved 10000 atomic in the durable ledger
- `2026-11-01T00:07:11Z` **BUYER_AGENT** AUTHORIZATION_CREATED
  - EIP-3009 authorization signed by 0xeA426bDBfA2f10f95E56199C0360eBF254285254 (signature recovered locally, nonce allocated in the ledger)
- `2026-11-01T00:07:11Z` **BUYER_AGENT** PAYMENT_SUBMITTING
  - attempt commit happens before the socket write; exactly one submission
- `2026-11-01T00:07:42Z` **BUYER_AGENT** PAYMENT_SUBMITTED
  - HTTP 200 in one submission (939 bytes)
- `2026-11-01T00:07:52Z` **CHAIN_OBSERVER** OBSERVATION_ATTEMPT_OK
  - attempt 1/3 succeeded
- `2026-11-01T00:07:53Z` **CHAIN_OBSERVER** AUTHORIZATION_STATE_OBSERVED
  - token authorizationState(authorizer, nonce) = True
- `2026-11-01T00:07:54Z` **RECONCILER** RECONCILIATION_COMPUTED
  - result=PARTIAL_AUTONOMY mismatches=0
- `2026-11-01T00:07:54Z` **ORCHESTRATOR** SENTINEL_WRITTEN
  - state/h2_coordination_complete.json

## 13. Human intervention

_no events_

## 14. Result

- `2026-11-01T00:07:54Z` **ORCHESTRATOR** STATE_EVIDENCE_FINALIZED
  - sealing evidence bundle

## 15. NexEscrow implications

_no events_

## Result

- coordination_result: **PARTIAL_AUTONOMY**
- reason: delivered but not locally verified
- mismatches: none
- payment status (observed): CONFIRMED
- verdict about purchased intelligence: **INCONCLUSIVE**

## NexEscrow implications

See `docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md`; the journal above is the
primary evidence for every claim made there.
