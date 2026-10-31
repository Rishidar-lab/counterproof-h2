# `state/` — durable local markers

Machine-local, non-secret markers that must survive process restarts.

| File | Meaning |
|---|---|
| `h2_coordination_complete.json` | written **atomically** by a `QUALIFYING` coordination run whose payment was confirmed under policy. Its presence is what stops a second qualifying purchase. Delete it (or set `COUNTERPROOF_FORCE_QUALIFYING=1` with a new `--epoch`) to buy again. |

The sentinel is *not* a lock: it records that the qualifying run finished. All other
guards (window, ceiling, ledger, at-most-once) are enforced by the code, not here.
