# Partial bundle (`validation-1`) — recovered later

**This directory has no `manifest.json`**: the run ended before the evidence was
sealed. Everything below is what survived, plus a *late revision*.

* what happened: response read timed out AFTER the signature was released (30s paid timeout). Ledger state BROADCAST_ATTEMPTED; no bundle was sealed.
* what was NOT done: no second submission (the durable attempt marker was already
  committed, so re-sending was forbidden)
* what recovered it, from chain state alone:
  1. `authorizationState(payer, nonce)` on the pinned token returned `true`
  2. a bounded `eth_getLogs` search for `AuthorizationUsed(authorizer, nonce)`
     found the settlement transaction **0xe0f60cc07811f49464d0003f15c35c238dbf6bb2d0d006d385a4ea2b6b9ac2d2**
  3. `counterproof coordinate --reobserve <dir>` verified the receipt, the
     matching `Transfer` log and confirmation depth

The late revision is written to `finality_observation.late.json` and
`RECONCILIATION.late.json`. **The sealed revision of a bundle is never rewritten**
— a later observation is always a new revision.

Reproduce: `counterproof coordinate --reobserve evidence/coordination/coord-c80bd5b3d6bffaa6`
