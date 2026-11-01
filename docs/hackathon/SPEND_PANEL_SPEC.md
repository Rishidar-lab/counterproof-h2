# Spend panel — exact truthful content

The current judging material values a **visible spend boundary**. This file is the literal content a
UI panel or a README section should show. The panel below is the **actual post-qualifying state**, with the
completed fields shown. The pre-event dry-run values are noted only where they changed.

> Design rule: the panel must show **ceiling**, **actual**, and **what is real vs what stands in for
> mainnet** as three visually distinct things. A judge must be able to see the boundary *without*
> reading prose.

---

## State A — qualifying run (2026-11-01T00:07Z, IN_EVENT_WINDOW)

```
┌─ COUNTERPROOF SPEND ───────────────────────────────────────────────────────────────────┐
│                                                                                        │
│  Network            Ethereum Sepolia · eip155:11155111 · TESTNET                       │
│  Asset              test USDC  0xcc194e1a843B658526D0D5C431f670028582Ae17  (6 decimals)│
│  Buyer             0xeA426bDBfA2f10f95E56199C0360eBF254285254                          │
│  Signer            ~/.secrets/counterproof-h2.sepolia.key  (address only, never shown)  │
│                                                                                        │
│  Intent            SECURITY_REVIEW_GENERAL                                             │
│  Provider          5530 · Telegraph Verity Intelligence   (21 providers serve this)    │
│  Route             POST /engine/v1/ask/5530  →  HTTP 402  →  ONE paid retry             │
│  Quoted cost       10000 atomic  =  0.01 test USDC   (the observed market floor)        │
│                                                                                        │
│  ── BOUNDARY (enforced before any signature exists) ────────────────────────────────── │
│  Per-call ceiling  0.01 test USDC          [config/telegraph/sepolia.yaml]             │
│  Epoch ceiling     0.10 test USDC          [config/telegraph/sepolia.yaml]             │
│  Requests per run  exactly ONE             [no redirect, no library retry]             │
│                                                                                        │
│  ── LEDGER (durable; reserved is still spent) ──────────────────────────────────────── │
│  Epoch             h2-qualifying-1                                                     │
│  Reserved          10000 atomic                                                       │
│  Consumed          10000 atomic   (SETTLED · duplicate_payments = 0)                   │
│  Remaining         90000 atomic                                                        │
│                                                                                        │
│  ── REAL ───────────────────────────────────────────────────────────────────────────── │
│  Live node reached · 402 decoded · EIP-3009 signed and locally recovered · pin matched  │
│  · ONE submission · HTTP 200 · CONFIRMED_UNDER_POLICY · block 12037311 · depth 2       │
│                                                                                        │
│  ── STANDING IN FOR MAINNET ────────────────────────────────────────────────────────── │
│  • Sepolia instead of Ethereum mainnet        →  chain id + token + RPC are pins only    │
│  • test USDC is mintable for free             →  0.01 is a NETWORK number, not a price   │
│  • a browser-funded sponsor key pays the mint →  not an operator step per run            │
│  • buyer holds 0 ETH and never submits        →  same on mainnet for the `exact` rail    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

## State B — the sealed bundle fields behind the panel

Every field is observable in the sealed bundle:

```
  Purpose            QUALIFYING
  Event window       IN_EVENT_WINDOW
  Paid HTTP status   200
  Response bytes     939   sha256:ac60eac8af3b7df9ef237beb9b54b2b0ee41ecd0e6b19b4f7321187036e044e5
  Booking            ledger: BROADCAST_ATTEMPTED → SETTLED, purchase_count = 1, duplicates = 0
  Settlement         CONFIRMED_UNDER_POLICY · DEPTH_2 · block 12037311 · 2 confirmations
  Tx                 0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd
  Receipt claims     receipt_hash · miner · amount_uusdc · epoch_id  (PRESENT or NOT_PROVIDED)
  Verdict            INCONCLUSIVE  (about the INTELLIGENCE; no executable block)
  Patch effect       NO_EFFECT  (conservative)
  Evidence           evidence/coordination/coord-cf847643ea71044b/  · manifest_sha256 4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725
  Verification       counterproof verify-job <dir>  → exit 0, findings: none
```

---

## Actual values, ready to paste

Every value below was read from files or chain during the audit. Nothing is rounded up.

| Field | Value | Source |
|---|---|---|
| Network | `eip155:11155111` | `config/telegraph/sepolia.yaml` |
| Asset | `0xcc194e1a843B658526D0D5C431f670028582Ae17` | same; confirmed in the live 402 |
| Buyer / authorizer | `0xeA426bDBfA2f10f95E56199C0360eBF254285254` | ledger + `run_context.json` |
| Payee | `0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b` | pinned; matched in every challenge |
| Intent | `SECURITY_REVIEW_GENERAL` | intent + selection records |
| Provider | `5530` "Telegraph Verity Intelligence" | `provider_selection.json` |
| Quoted amount | `10000` atomic | `quote.json` |
| Per-call / epoch ceiling | `0.01` / `0.10` test USDC | profile |
| EIP-712 domain | `USD Coin` / `2` | challenge `extra`; matched to on-chain `DOMAIN_SEPARATOR()` |
| Authorization window | `validAfter 0`, `validBefore now+60` (hard cap 120 s) | `authorization.json` |
| Buyer end balance | `2000` atomic, `0` wei ETH | chain read |
| Explorer prefix | `https://sepolia.etherscan.io/tx` | profile |

### All seven transactions (six PRE_EVENT + one QUALIFYING)

| Epoch | Tx | Block |
|---|---|---|
| **h2-qualifying-1** | **`0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`** | **12037311** |

All `status = 1`, 0.06 test USDC total, none qualifying. The qualifying purchase is **0.01 more, 0.07 total**.

| Epoch | Tx | Block |
|---|---|---|
| validation-1 | `0xe0f60cc07811f49464d0003f15c35c238dbf6bb2d0d006d385a4ea2b6b9ac2d2` | 12035165 |
| validation-2 | `0xcc3793669d241109c3ccfdb8b588c60743f7a18e52ec7d7d22396471cba1ba42` | 12035180 |
| validation-3 | `0x7d0a1279619f0b125279f8cf248ce170a60ba1699e9bc8067a99826d811c9457` | 12035189 |
| validation-4 | `0x743e6794bb78b006caffbb483d284fef96e5714429131f95d8b7afb8afd53faa` | 12035229 |
| validation-5 | `0xf189384d9ee91a170849c7d44ba9e356b611b7baf66dfe205ae53997d2af0b17` | 12035238 |
| validation-6 | `0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c` | 12035248 |

---

## Three things the panel must never do

1. **Never show the private key.** Show the address only.
2. **Never show a usable signature.** The bundle deliberately stores only digests; a signature is a
   bearer spend capability.
3. **Never present `RESERVED` as "unspent".** Unsettled money is spent money; the panel labels it
   `reserved` and keeps it in the boundary arithmetic.
