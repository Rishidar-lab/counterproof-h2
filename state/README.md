# `state/` — durable local markers

Machine-local, non-secret markers that must survive process restarts.

## Two separate concepts

| File | Meaning |
|---|---|
| `h2_coordination_complete.json` | Reserved for a **qualifying H2 completion**. Written atomically by a `QUALIFYING` coordination run that ran inside the event window and whose payment was confirmed under policy. A valid record is what stops another qualifying purchase for the same acquisition epoch. |
| `history/*.json` | Preserved **non-qualifying** records (pre-event validation, validation, legacy). Informational only — they never block a qualifying run. |

A validation run must never consume the real H2 purchase slot. A genuine
qualifying result must permanently block another qualifying purchase for the
same acquisition epoch.

The sentinel is *not* a lock: the event window, spend ceilings, ledger and
at-most-once are enforced by the code. The sentinel records that the qualifying
slot finished.

## What makes a record qualifying (schema `cp-h2-coordination-complete-v2`)

All of the following must hold (`counterproof.coordination.sentinel.is_qualifying`):

* schema is understood and is v2;
* `run_class == "QUALIFYING"`;
* `acquisition_epoch` matches the expected H2 epoch (`h2-qualifying-1`);
* `completed_at >= 2026-11-01T00:00:00Z` (the event window);
* `event_window_validated == true`;
* `settlement == "CONFIRMED"` (observed in-run, or a durable ledger row already SETTLED/CONSUMED);
* `coordination_id` and `purchase_id` exist;
* `purchase_count == 1`;
* `evidence_dir` exists, is persistent, and contains a sealed `manifest.json`
  (the recorded `manifest_sha256` must agree when both are present).

Anything else at the production path is archived to
`state/history/<state>-<timestamp>.json` before a qualifying run starts — moved,
never deleted. `AUTONOMOUS_SUCCESS` on its own is **not** qualification.

## Migration note (2026-11-01)

`state/h2_coordination_complete.json` originally held a pre-event **validation**
result (schema v1, completed `2026-10-31T17:23:56Z`, evidence inside a pytest
temporary tree) written by a test run before `_finalize` honoured the configured
sentinel path. It is preserved at:

    state/history/pre_event_validation-20261031T172356Z.json

The production path is now reserved exclusively for a genuinely qualifying
completion.

## Force (exceptional only)

The systemd service does **not** set `COUNTERPROOF_FORCE_QUALIFYING`.

`COUNTERPROOF_FORCE_QUALIFYING=1` is a manual recovery mechanism. It requires an
explicit `COUNTERPROOF_ACQUISITION_EPOCH` and only unlocks a *different* epoch:
it can never ignore a valid qualifying sentinel for the same epoch. A forced run
still obeys the event window, spend ceilings, ledger and duplicate-purchase
protection (a same-epoch rerun spends zero).

`COUNTERPROOF_NOW=<ISO>` may pin "now" for manual checks/tests; it affects the
gate and status only, never the chain clock.

## Status

```bash
./scripts/h2_autonomous_coordination.sh --status
```

prints the event window, whether a preserved pre-event validation exists, whether
a qualifying sentinel exists, the qualifying slot state and the scheduled run.
