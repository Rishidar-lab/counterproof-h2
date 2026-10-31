# Counterproof job sha256:2b64e7a3ee7fafcb1

- generated : 2026-10-31T19:56:23Z
- event window: **PRE_EVENT**
- network   : eip155:11155111 (testnet: True)
- commit    : 691c1da242e5801d8f6661826d98740d8bb8d33b (dirty: True)
- base/head : 0de56795dd38..3397dbdd7ad3
- verdict   : **REJECTED** — about the purchased intelligence
- patch effect: NO_EFFECT

## How to read this

1. `telegraph/quote.json` is the decoded 402 as observed.
2. `telegraph/payment.safe.json` is the signed authorization WITHOUT the signature.
3. `telegraph/receipts.json` holds receipt *claims* (never proof of content).
4. `telegraph/settlement.json` is read-only chain reconciliation, if a tx was named.
5. `verification/` holds the local execution: the exact proposed test and its runs.
6. `verdict.json` is recomputable from the above: `counterproof verify-job <dir>`.

## Spend

- HTTP status of the paid call: 200
- purchase id: sha256:2b64e7a3ee7fafcb1caa94261ba4a709a9db8fd29677fab2b45592b19d4b7595

## Local verification

```json
{
  "action_kind": "RUN_PYTEST_FILE",
  "action_sha256": "sha256:d71fc6f4a72c4e1a61fb2871e3dc9ea8e7a50218b9a3769ca5bea35d5c440fd6",
  "blocking_property": true,
  "can_reject_patch": false,
  "candidate_effect": "INADMISSIBLE_NO_EFFECT",
  "classification": "NON_REPRODUCED",
  "differential": {
    "base_all_pass": true,
    "consistent": true,
    "head_all_fail": false,
    "reproduced": false
  },
  "disposition": "UNREPRODUCED_CLAIM",
  "origin": "NONE",
  "property_ref": "AUTH_NO_ANONYMOUS_WRITE",
  "reason": "no differential: the claimed defect did not manifest between base and head",
  "repeats_per_side": 3
}
```

Nothing here is a secret: no private key, and no usable signature.
