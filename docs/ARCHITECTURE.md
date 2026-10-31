# Architecture (Season II purchase + verification path)

This document covers the **new** procurement/verification path. The Phase-1
deterministic gate (patch identity → local checks → candidate reproduction →
verdict → sealed v1 bundle → offline verifier) is unchanged and documented in
[../ARCHITECTURE.md](../ARCHITECTURE.md); its modules are reused, not replaced.

One sentence: **Telegraph may propose intelligence; Counterproof must reproduce it.**

## Flow

```mermaid
flowchart TD
    U["User / coding agent<br/>claim + repo + BASE..HEAD"] --> RUN["counterproof procure"]

    RUN -->|"NORMALIZED"| ID["Exact patch identity<br/>BASE/HEAD + raw diff hash<br/>+ BASE-pinned property registry"]

    ID -->|"INTENT_SELECTED"| INT["Intent resolver<br/>profile.intent_preference<br/>narrowest live match"]

    INT -->|"DISCOVERY_STARTED<br/>PROVIDER_SELECTED"| DISC["Telegraph discovery /api/miners<br/>catalogue bytes hashed<br/>deterministic provider selection"]

    DISC --> REQ["Request envelope<br/>engine direct ask /engine/v1/ask/:id<br/>native provider payload"]

    REQ -->|"PAYMENT_REQUIRED"| C402["HTTP 402 x402 v2 challenge<br/>decoded + raw bytes kept"]

    C402 --> VAL{"Strict profile validation<br/>chain, token, payee, domain,<br/>resource, cadence, ceiling"}
    VAL -->|"mismatch: STOP"| STOP["FAILED_FINAL<br/>no signature"]
    VAL -->|"ok"| RES["LEDGER reservation<br/>per-call + wallet-epoch caps<br/>SQLite BEGIN IMMEDIATE"]

    RES --> SIGN["EIP-3009 transferWithAuthorization<br/>sign + local recovery<br/>nonce UNIQUE + persisted"]
    SIGN -->|"PAYMENT_AUTHORIZED"| GATE{"Broadcast gate<br/>--live AND enable flag<br/>AND signer AND caps"}

    GATE -->|"dry run"| DRY["INCONCLUSIVE (dry-run)<br/>nothing sent"]
    GATE -->|"live"| ATT["LEDGER: BROADCAST_ATTEMPTED<br/>durable BEFORE the socket write"]

    ATT --> SEND["ONE paid HTTP submission<br/>PAYMENT-SIGNATURE header<br/>no redirect, no retry"]
    SEND -->|"PAYMENT_SUBMITTED"| CAPT["Capture bytes + headers<br/>response digest"]

    CAPT -->|"INTELLIGENCE_RECEIVED"| REC["Receipt CLAIMS<br/>PAYMENT-RESPONSE / X-TELEGRAPH-RECEIPT<br/>PRESENT or NOT_PROVIDED"]
    REC --> SETTLE["Read-only chain reconciliation<br/>chainId, receipt status 1,<br/>finalized head, AuthorizationUsed + Transfer"]

    CAPT --> EXT["Constrained action<br/>bounded walk -> fenced pytest<br/>RUN_PYTEST_FILE or NO_TEST"]
    EXT -->|"LOCAL_VERIFICATION_STARTED"| SBX["Sandbox BASE x3 / HEAD x3<br/>clean git archive snapshots<br/>no network, capped, timed"]

    SBX --> DISP{"Disposition"}
    DISP -->|"reproduced, blocking"| CON["CONFIRMED<br/>patch effect REJECT"]
    DISP -->|"reproduced, behavioural"| HOLD["CONFIRMED<br/>patch effect HOLD"]
    DISP -->|"does not reproduce"| REJ["REJECTED<br/>patch effect NO_EFFECT"]
    DISP -->|"not executable"| INC["INCONCLUSIVE"]
    DISP -->|"infra failed"| ERR["ERROR"]

    CON --> EV
    HOLD --> EV
    REJ --> EV
    INC --> EV
    ERR --> EV["Evidence engine<br/>manifest + per-artifact sha256<br/>ledger export + state log"]

    SETTLE --> EV
    EV -->|"EVIDENCE_FINALIZED"| BUNDLE["Sealed bundle evidence/job-id/<br/>README + H2_RUN + hashes"]
    BUNDLE --> VER["counterproof verify-job<br/>recompute hashes + RE-DERIVE verdict"]
```

## Payment / accounting evidence

Captured from the supported flow, and labelled honestly:

| Field | Source | Status vocabulary |
|---|---|---|
| network / chain | profile pin + challenge | always present |
| token, payee, amount | validated 402 challenge | always present |
| provider id | discovery + selection record | always present |
| intent | profile preference, matched live | always present |
| request/response digests | local capture | always present |
| `receipt_hash`, `epoch_id`, `tx_hash`, `miner`, `amount_uusdc` | `X-TELEGRAPH-RECEIPT` claim | `PRESENT | NOT_PROVIDED | UNPARSEABLE` |
| settlement (tx, block, logs, finality) | pinned RPC observation | `SETTLED | UNKNOWN` (+ reason) |
| budget reserved/consumed | durable ledger | always present |
| explorer link | profile prefix + validated tx hash | present only with a tx hash |

**Distinction that matters:** a *claim* is what the protocol said; an
*observation* is what Counterproof independently checked. Only observations can
move a ledger state, and no settlement claim can move a patch verdict.

## State machines

Two exist, deliberately separate:

* **job state machine** (`job/state.py`) — the procedural pipeline above; illegal
  skips raise, and `VERIFIED_*` requires verification evidence.
* **payment state machine** (`procurement/telegraph/ledger.py`) — the money:
  `UNINITIALIZED → DISCOVERED → CHALLENGE_RECEIVED → CHALLENGE_VALIDATED →
  AUTHORIZATION_CREATED → BROADCAST_ATTEMPTED → {SETTLEMENT_UNKNOWN, SETTLED} | FAILED_FINAL`,
  terminal states have no successor, and an attempt may not precede its
  authorization.

## Module map (new)

| Concern | Module |
|---|---|
| protocol profile pins, redaction, hash | `procurement/telegraph/config.py` |
| durable ledger, legal transitions, budgets, nonces, event chain | `procurement/telegraph/ledger.py` |
| discovery + deterministic selection + validation + signing flow | `procurement/telegraph/service.py` |
| one-shot paid transport + receipt claims | `procurement/telegraph/paid.py` |
| read-only chain reconciliation | `procurement/telegraph/settlement.py` |
| offline replay transport (demo) | `procurement/telegraph/offline.py` |
| job record + explicit state machine | `job/schema.py`, `job/state.py` |
| provider response → constrained action | `intelligence/extract.py`, `procurement/telegraph/mapping.py` |
| local reproduction + disposition (reused) | `procurement/telegraph/reproduce.py` |
| job orchestration | `procure.py` |
| evidence sealing + offline re-verification | `evidence/jobbundle.py` |
| environment checks | `doctor.py` |
