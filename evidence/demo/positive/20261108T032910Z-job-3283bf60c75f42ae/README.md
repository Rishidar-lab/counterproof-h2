# Counterproof job sha256:bbe4887aca4265e90

- generated : 2026-11-08T03:29:16Z
- event window: **IN_EVENT_WINDOW**
- network   : eip155:11155111 (testnet: True)
- commit    : 03c1b954c61f396bdf7a8a8bc98d3dae83248ad9 (dirty: True)
- base/head : 0de56795dd38..3397dbdd7ad3
- verdict   : **CONFIRMED** — about the purchased intelligence
- patch effect: REJECT

## How to read this

1. `telegraph/quote.json` is the decoded 402 as observed.
2. `telegraph/payment.safe.json` is the signed authorization WITHOUT the signature.
3. `telegraph/receipts.json` holds receipt *claims* (never proof of content).
4. `telegraph/settlement.json` is read-only chain reconciliation, if a tx was named.
5. `verification/` holds the local execution: the exact proposed test and its runs.
6. `verdict.json` is recomputable from the above: `counterproof verify-job <dir>`.

## Spend

- HTTP status of the paid call: 200
- purchase id: sha256:bbe4887aca4265e90fde733948694179a901d9f2c900ad54a98dfe8519b5ad20

## Local verification

```json
{
  "action_kind": "RUN_PYTEST_FILE",
  "action_sha256": "sha256:ca0ce58e1c6ef05712f1a7a314d60a56d8cf1404b8c51c00fb5edd109dafe4fe",
  "blocking_property": true,
  "can_reject_patch": true,
  "candidate_effect": "CONTRIBUTES_REJECT",
  "classification": "REPRODUCED_BLOCKING",
  "differential": {
    "base_all_pass": true,
    "consistent": true,
    "head_all_fail": true,
    "reproduced": true
  },
  "disposition": "REPRODUCED_CONTRADICTION",
  "origin": "PROJECT",
  "property_ref": "AUTH_NO_ANONYMOUS_WRITE",
  "reason": "reproduced a blocking contradiction: passes base, fails head, registered property",
  "repeats_per_side": 3
}
```

Nothing here is a secret: no private key, and no usable signature.
