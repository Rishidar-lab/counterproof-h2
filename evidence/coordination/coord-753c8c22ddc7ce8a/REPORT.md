# Coordination experiment report

**Goal:** can autonomous software agents coordinate this transaction lifecycle
without human intervention — and exactly where does that autonomy break?

- coordination_id: `coord-753c8c22ddc7ce8a`
- generated: 2026-10-31T17:08:07Z
- journal events: 44
- journal chain findings: none

This report is generated from the journal. It is chronological and makes no claim
beyond what the recorded events show. Testnet only.

## 1. Intent formation

- `2026-10-31T17:07:47Z` **ORCHESTRATOR** COORDINATION_CREATED
  - coordination coord-753c8c22ddc7ce8a created

## 2. Resource provisioning

- `2026-10-31T17:07:48Z` **ORCHESTRATOR** STATE_RESOURCE_REQUIREMENTS_CALCULATED
  - requirements calculated from the pinned ceiling +20% margin
- `2026-10-31T17:07:48Z` **ORCHESTRATOR** STATE_WALLET_DISCOVERED
  - buyer wallet 0xeA426bDBfA2f10f95E56199C0360eBF254285254
- `2026-10-31T17:07:50Z` **ORCHESTRATOR** STATE_BALANCE_CHECKED
  - balances observed read-only
- `2026-10-31T17:07:50Z` **FUNDING_AGENT** STATE_FUNDING_SUFFICIENT
  - existing balance already covers the requirement (ROUTE 0)

## 3. Counterparty discovery

- `2026-10-31T17:07:53Z` **ORCHESTRATOR** STATE_PROVIDER_DISCOVERY
  - provider 5530 discovered and bound

## 4. Economic negotiation

- `2026-10-31T17:07:54Z` **ORCHESTRATOR** STATE_QUOTE_OBTAINED
  - quote 10000 atomic

## 5. Authorization

- `2026-10-31T17:07:55Z` **ORCHESTRATOR** STATE_AUTHORIZATION_CREATED
  - authorized 10000 atomic to 0x3624EB01…

## 6. Payment execution

- `2026-10-31T17:08:04Z` **BUYER_AGENT** STATE_PAYMENT_SUBMITTED
  - one submission, HTTP 200

## 7. Blockchain observation

- `2026-10-31T17:08:06Z` **CHAIN_OBSERVER** STATE_PAYMENT_OBSERVED
  - observer state INCLUDED

## 8. Confirmation / finality

_no events_

## 9. Intelligence delivery

- `2026-10-31T17:08:07Z` **ORCHESTRATOR** STATE_INTELLIGENCE_RECEIVED
  - 937 bytes captured

## 10. Independent verification

_no events_

## 11. Reconciliation

- `2026-10-31T17:08:07Z` **RECONCILER** STATE_RECONCILIATION
  - auditor recomputes from evidence

## 12. Recovery attempts

- `2026-10-31T17:07:47Z` **ORCHESTRATOR** INTENT_FORMED
  - purpose=VALIDATION intent=SECURITY_REVIEW_GENERAL max_payment=10000 window=PRE_EVENT
- `2026-10-31T17:07:48Z` **BUYER_AGENT** WALLET_DISCOVERED
  - buyer signer from file:/home/parzival/.secrets/counterproof-h2.sepolia.key -> 0xeA426bDBfA2f10f95E56199C0360eBF254285254
- `2026-10-31T17:07:50Z` **BUYER_AGENT** BALANCE_CHECKED
  - buyer eth=0 wei token=12000 atomic (required token=12000, gas=0)
- `2026-10-31T17:07:50Z` **FUNDING_AGENT** FUNDING_ROUTE_SELECTED
  - PREEXISTING_TESTNET_BALANCE: nothing to provision
- `2026-10-31T17:07:51Z` **BUYER_AGENT** DISCOVERY_STARTED
  - GET https://devnode.telegraphprotocol.com/api/miners for intent SECURITY_REVIEW_GENERAL
- `2026-10-31T17:07:53Z` **BUYER_AGENT** PROVIDER_SELECTED
  - provider 5530 (Telegraph Verity Intelligence) mapper=verity_intent_v1 candidates=21
- `2026-10-31T17:07:53Z` **BUYER_AGENT** INTENT_FROZEN
  - provider 5530 bound; intent hash sha256:ab424fa830dc4839…
- `2026-10-31T17:07:54Z` **BUYER_AGENT** QUOTE_ACCEPTED
  - 10000 atomic USDC to 0x3624EB01… on eip155:11155111, 60.0s of local TTL left
- `2026-10-31T17:07:55Z` **BUYER_AGENT** ECONOMIC_CHECK_PASSED
  - quote 10000 <= max 10000 and covered by balance
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_coordination_id
  - self-bound
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_intent_hash
  - intent hash is the binding root
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_provider
  - intent provider 5530 vs selected 5530
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_intent
  - intent SECURITY_REVIEW_GENERAL vs quoted SECURITY_REVIEW_GENERAL
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_chain
  - chain 11155111
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_asset
  - asset pinned in profile, intent and quote
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_recipient
  - payee pinned in profile, intent and quote
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_amount
  - 10000 <= 10000
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_balance
  - balance 12000 covers 10000
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_authorization_not_expired
  - now 1793466475 < valid_before 1793470067
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_quote_fresh
  - 58.4s of local TTL remains
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_event_window
  - purpose=VALIDATION in_event_window=False
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_not_already_paid
  - no prior released authorization on this slot
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PREFLIGHT_PASSED
  - all bindings hold
- `2026-10-31T17:07:55Z` **BUYER_AGENT** BUDGET_RESERVED
  - reserved 10000 atomic in the durable ledger
- `2026-10-31T17:07:55Z` **BUYER_AGENT** AUTHORIZATION_CREATED
  - EIP-3009 authorization signed by 0xeA426bDBfA2f10f95E56199C0360eBF254285254 (signature recovered locally, nonce allocated in the ledger)
- `2026-10-31T17:07:55Z` **BUYER_AGENT** PAYMENT_SUBMITTING
  - attempt commit happens before the socket write; exactly one submission
- `2026-10-31T17:08:04Z` **BUYER_AGENT** PAYMENT_SUBMITTED
  - HTTP 200 in one submission (937 bytes)
- `2026-10-31T17:08:06Z` **CHAIN_OBSERVER** OBSERVATION_ATTEMPT_OK
  - attempt 1/10 succeeded
- `2026-10-31T17:08:06Z` **CHAIN_OBSERVER** AUTHORIZATION_STATE_OBSERVED
  - token authorizationState(authorizer, nonce) = True
- `2026-10-31T17:08:07Z` **CHAIN_OBSERVER** SETTLEMENT_NOT_CONFIRMED [FINALITY]
  - settlement=UNKNOWN; only 0 confirmation(s) < policy minimum 2
- `2026-10-31T17:08:07Z` **RECONCILER** RECONCILIATION_COMPUTED
  - result=INCONCLUSIVE mismatches=0

## 13. Human intervention

_no events_

## 14. Result

- `2026-10-31T17:08:07Z` **ORCHESTRATOR** STATE_EVIDENCE_FINALIZED
  - sealing evidence bundle

## 15. NexEscrow implications

_no events_

## Result

- coordination_result: **INCONCLUSIVE**
- reason: payment not confirmed under policy (INCLUDED)
- mismatches: none
- payment status (observed): INCLUDED
- verdict about purchased intelligence: **INCONCLUSIVE**

## NexEscrow implications

See `docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md`; the journal above is the
primary evidence for every claim made there.
