# H2 run — 2026-11-08T01:42:29Z

- **Event window**: IN_EVENT_WINDOW (window 2026-11-01T00:00:00+00:00 .. 2026-12-01T23:59:59+00:00)
- **Network**: eip155:11155111 — Ethereum Sepolia **testnet**; test USDC; no production revenue is demonstrated.
- **Counterproof commit**: `03c1b954c61f396bdf7a8a8bc98d3dae83248ad9` (dirty: True)
- **Profile hash**: sha256:bf12e514ed3099e39ad624419c6b9e7a200560804e36ae9082ed06522d331470
- **Purchase id (logical slot)**: `sha256:d315dcf3f0673aeb7647006d5f1077cfe28bc01279412df01d7405adb882514c`

## What was asked

The target change `0de56795dd38..3397dbdd7ad3` (patch sha256:30da083a4155cf5bbd35c022e3d95ddba33dcabdd6c4586e9742e8250f98aa90) was sent to a Telegraph provider as a bounded brief asking for ONE executable counterexample. Only that brief crossed the network; the repository itself was never uploaded.

## What was purchased

- Intent: `SECURITY_REVIEW_GENERAL` (target property `AUTH_NO_ANONYMOUS_WRITE`; see `telegraph/selection.json` for the provider id and why it was chosen)
- Paid HTTP status: None
- Budget movement: {"cap_atomic": 100000, "consumed_atomic": "0", "per_call_cap_atomic": 10000, "remaining_atomic": "80000", "reserved_atomic": "20000", "wallet_epoch": "epoch-1"}
- Receipt claims: `telegraph/receipts.json` (PRESENT/NOT_PROVIDED recorded, never assumed)
- Settlement: `telegraph/settlement.json` (read-only chain reconciliation)

## How the intelligence was used

The purchased text was parsed into a constrained action and executed inside the sandbox against BASE and HEAD. The provider's own verdict/confidence were recorded and then deliberately ignored by the decision.

## Independent local verification

No local execution was performed.

## Final verdict

**INCONCLUSIVE** — no disposition recorded

Patch effect: **NO_EFFECT** (REJECT requires a reproduced *blocking* counterexample).

## Reproduce this

```bash
counterproof verify-job /home/parzival/counterproof/evidence/h2/20261108T014226Z-job-6796108b77af8bbd
```

`verify-job` recomputes every artifact hash and re-derives the verdict from the recorded verification result. It needs no network and no key.

