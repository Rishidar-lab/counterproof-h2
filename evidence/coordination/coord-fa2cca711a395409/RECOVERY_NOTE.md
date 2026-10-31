# Partial bundle (`validation-2`) — recovered later

**This directory has no `manifest.json`**: the run ended before the evidence was
sealed. Everything below is what survived, plus a *late revision*.

* what happened: the paid call succeeded (HTTP 200, 937 bytes) but the run crashed on a missing state edge before sealing.
* what was NOT done: no second submission (the durable attempt marker was already
  committed, so re-sending was forbidden)
* what recovered it, from chain state alone:
  1. `authorizationState(payer, nonce)` on the pinned token returned `true`
  2. a bounded `eth_getLogs` search for `AuthorizationUsed(authorizer, nonce)`
     found the settlement transaction **0xcc3793669d241109c3ccfdb8b588c60743f7a18e52ec7d7d22396471cba1ba42**
  3. `counterproof coordinate --reobserve <dir>` verified the receipt, the
     matching `Transfer` log and confirmation depth

The late revision is written to `finality_observation.late.json` and
`RECONCILIATION.late.json`. **The sealed revision of a bundle is never rewritten**
— a later observation is always a new revision.

Reproduce: `counterproof coordinate --reobserve evidence/coordination/coord-fa2cca711a395409`
