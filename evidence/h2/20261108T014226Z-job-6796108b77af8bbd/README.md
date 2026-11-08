# Counterproof job sha256:d315dcf3f0673aeb7

- generated : 2026-11-08T01:42:29Z
- event window: **IN_EVENT_WINDOW**
- network   : eip155:11155111 (testnet: True)
- commit    : 03c1b954c61f396bdf7a8a8bc98d3dae83248ad9 (dirty: True)
- base/head : 0de56795dd38..3397dbdd7ad3
- verdict   : **INCONCLUSIVE** — about the purchased intelligence
- patch effect: NO_EFFECT

## How to read this

1. `telegraph/quote.json` is the decoded 402 as observed.
2. `telegraph/payment.safe.json` is the signed authorization WITHOUT the signature.
3. `telegraph/receipts.json` holds receipt *claims* (never proof of content).
4. `telegraph/settlement.json` is read-only chain reconciliation, if a tx was named.
5. `verification/` holds the local execution: the exact proposed test and its runs.
6. `verdict.json` is recomputable from the above: `counterproof verify-job <dir>`.

## Spend

- HTTP status of the paid call: None
- purchase id: sha256:d315dcf3f0673aeb7647006d5f1077cfe28bc01279412df01d7405adb882514c

## Local verification

No local execution was performed (see verdict reason).

Nothing here is a secret: no private key, and no usable signature.
