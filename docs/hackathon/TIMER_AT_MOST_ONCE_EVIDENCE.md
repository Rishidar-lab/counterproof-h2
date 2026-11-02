# At-most-once, demonstrated unattended — 18 firings, zero spend

**Captured:** 2026-11-02T13:12Z · **Raw artifact:** [`TIMER_JOURNAL_20261102.log`](TIMER_JOURNAL_20261102.log) (162 lines, verbatim `journalctl` output)

The "at-most-once purchase" claim was previously supported by unit tests and by
`one_submission_only` inside the sealed bundle. This document records something
stronger that had already happened on its own and was not yet written down: a
systemd timer with **real purchasing enabled** has fired **18 times unattended**
since the qualifying run, and the epoch sentinel blocked every one of them before
any signing, with zero additional spend and zero failures.

This is not a test harness. It is the installed unit, on the operator's machine,
with `COUNTERPROOF_ENABLE_REAL_PURCHASE=true`.

---

## 1. What is armed

`~/.config/systemd/user/counterproof-h2-qualifying.service` (installed by
`scripts/h2_install_timer.sh` from `systemd/*.template`):

```
[Service]
Type=oneshot
Environment=COUNTERPROOF_ENABLE_REAL_PURCHASE=true
Environment=COUNTERPROOF_ACQUISITION_EPOCH=h2-qualifying-1
WorkingDirectory=/home/parzival/counterproof
ExecStart=/home/parzival/counterproof/scripts/h2_autonomous_coordination.sh --live
```

`counterproof-h2-qualifying.timer`:

```
OnCalendar=*-*-* 00:07:00 UTC
OnUnitInactiveSec=2h
Persistent=true
```

**The timer is still live and still re-arming.** `Type=oneshot` describes the
*service*, not the firing pattern: `OnUnitInactiveSec=2h` re-fires it every two
hours indefinitely, and `OnCalendar` adds a daily 00:07 UTC run. Measured:
last fired `2026-11-02 17:37:44 IST`, next `2026-11-02 19:37:44 IST`. Documents
that call it "an armed one-shot timer" are describing `Type=oneshot` and should be
read that way.

## 2. What happened, 18 times

| | |
|---|---|
| First firing | `2026-11-01T07:37:59+05:30` |
| Last firing | `2026-11-02T17:37:44+05:30` |
| Invocations (`Starting …service`) | **18** |
| Ended `BLOCKED — nothing signed, nothing spent` | **18** |
| Failures or non-zero exits | **0** |
| New evidence bundles written | **0** (11 coordination directories before and after) |
| New ledger rows | **0** (one `SETTLED` row; epoch `reserved=10000 consumed=10000`) |
| Additional spend | **0** |

Verbatim, from one firing (every one of the 18 is identical in shape):

```
2026-11-02T17:37:44+05:30 CYPHERDOME systemd[2049]: Starting counterproof-h2-qualifying.service - Counterproof H2 qualifying coordination run (one-shot, testnet only)...
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075434]: sentinel     : QUALIFYING (state/h2_coordination_complete.json)
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075434]: event window : IN_EVENT_WINDOW
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075434]: qualifying   : PRESENT
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075437]: sentinel   : QUALIFYING (state/h2_coordination_complete.json)
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075437]: gate       : BLOCK — qualifying sentinel already present for epoch h2-qualifying-1: settlement CONFIRMED; no signing, no spending (force does not bypass the same epoch)
2026-11-02T17:37:44+05:30 CYPHERDOME h2_autonomous_coordination.sh[1075429]: gate       : BLOCKED — nothing signed, nothing spent.
2026-11-02T17:37:44+05:30 CYPHERDOME systemd[2049]: Finished counterproof-h2-qualifying.service - Counterproof H2 qualifying coordination run (one-shot, testnet only).
```

Reproduce the counts yourself:

```bash
journalctl --user -u counterproof-h2-qualifying.service --no-pager -o short-iso \
  | grep -c "Starting counterproof-h2-qualifying.service"      # 18
journalctl --user -u counterproof-h2-qualifying.service --no-pager \
  | grep -c "BLOCKED — nothing signed, nothing spent"          # 18
./scripts/h2_autonomous_coordination.sh --status                # slot CONSUMED
.venv/bin/counterproof ledger                                  # one SETTLED row
```

## 3. What this does and does not prove

**Proves.** The epoch sentinel is a real spend guard, not a code path that only
unit tests reach. With real purchasing enabled and no human present, it refused 18
consecutive attempts, before signing, and said so each time. `force does not bypass
the same epoch` is also exercised: the guard is not conditional on the absence of a
force flag.

**Does not prove.** Nothing about concurrency. These 18 firings were sequential and
two hours apart, so they say nothing about security item **F1**, the
overlapping-run double-send window (two processes racing between `authorize` and
`release_purchase`). F1 remains open; see
[`SECURITY_FAILURE_REVIEW_H2.md`](SECURITY_FAILURE_REVIEW_H2.md).

It also does not prove the guard would hold if its inputs changed. The block
depends on `state/h2_coordination_complete.json` existing and naming epoch
`h2-qualifying-1`. That file is **tracked in git and listed in
`EVIDENCE_MANIFEST.sha256`**, so it will not disappear by accident — but deleting
it, or changing `COUNTERPROOF_ACQUISITION_EPOCH` in the unit, would re-arm a real
(testnet) purchase on the next firing. The wallet currently holds 2 000 base units
(0.002 test USDC) against a 10 000 requirement, and the funding ladder is designed
to top itself up from the sponsor key, so the balance is not the backstop — the
sentinel is.

## 4. Operator decision (not taken here)

The timer was left exactly as found; disabling a unit the operator installed is
their call, not a cleanup task. To stop it:

```bash
systemctl --user disable --now counterproof-h2-qualifying.timer
systemctl --user list-timers --all | grep counterproof     # expect no row
```

Leaving it armed is also defensible: it costs nothing while the sentinel stands,
and every firing adds another line of evidence that the guard holds.
