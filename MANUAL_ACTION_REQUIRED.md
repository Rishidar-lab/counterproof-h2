# MANUAL ACTION REQUIRED

Everything that can be finished without you **has been**. A human is needed for
exactly two things, each **once**, and both are onboarding rather than settlement:

1. **Creating the buyer key file** (`~/.secrets/counterproof-h2.sepolia.key`).
2. **Getting the first test ETH + test USDC onto a sponsor key**, because the only
   Sepolia ETH faucets require a browser.

Everything downstream of that — calculating the funding gap, minting the token from
the sponsor, discovering a provider, authorizing a bounded payment, submitting once,
observing settlement, recovering from a lost response, verifying locally and sealing
evidence — has run without a human in the loop (six real testnet runs on 2026-10-31).

**The outstanding item is now done: one qualifying purchase ran inside the event
window** (`2026-11-01T00:07:01Z`…`00:07:54Z`, epoch `h2-qualifying-1`, settlement
`CONFIRMED_UNDER_POLICY`, purchased intelligence `INCONCLUSIVE`). Six earlier runs
on 2026-10-31 are `VALIDATION`, labelled `PRE_EVENT`. The sentinel now blocks a
second qualifying purchase in the same epoch, so **nothing further is required for
this submission** — a fresh purchase is optional, and would need either a new
epoch or a fresh wallet.

---

## Why the *faucet* step could not be automated (checked, not assumed)

Two faucet attempts were probed on 2026-10-31:

* `sepolia-faucet.pk910.de` (PoW, no login): `POST /api/startSession` returns
  `{"status":"failed","failedCode":"INVALID_CAPTCHA"}` — a custom captcha token is
  required, produced by an in-browser script (`faucets.pk910.de/captcha/...`).
* `faucet.quicknode.com`: the documented API path `api.faucet.quicknode.com/v1/faucet/*`
  answered `403 Invalid Request`; the site's own `llms-full.txt` states
  "Automated/bot requests (will be blocked by reCAPTCHA)".

So the *faucet route* is unavailable without a browser; the sponsor route is not.
The buyer wallet is funded and has already paid: it ends at 0.002 test USDC and
**0 ETH** (the `exact` rail is facilitated, so the buyer never submits a
transaction). Everything downstream of funding is automated.

---

## The one action (done; re-do only for a fresh wallet)

Fund the dedicated H2 testnet wallet with a little Sepolia ETH and 0.01+ test USDC.
It was funded and used on 2026-10-31; it currently holds 0.002 test USDC and needs
one further mint, which the funding ladder performs autonomously.

```bash
cd ~/counterproof
scripts/h2_wallet.sh --fund-cmd     # prints address + the exact funding commands
```

The wallet exists (created 2026-10-31, six purchases made with it):

| | |
|---|---|
| key file | `~/.secrets/counterproof-h2.sepolia.key` (outside git, `chmod 600`) |
| address | **`0xeA426bDBfA2f10f95E56199C0360eBF254285254`** |
| needs | ≈0.01 Sepolia ETH (only to mint — the facilitator pays transfer gas) and 10 test USDC |

Two steps in a browser/terminal:

1. **Sepolia ETH** — any faucet, e.g.
   <https://www.alchemy.com/faucets/ethereum-sepolia> or
   <https://cloud.google.com/application/web3/faucet/ethereum/sepolia>
   → paste the address above.

2. **Mint the test USDC to yourself** (free, one transaction):

   ```bash
   cast send 0xcc194e1a843B658526D0D5C431f670028582Ae17 \
     "mint(address,uint256)" 0xeA426bDBfA2f10f95E56199C0360eBF254285254 10000000 \
     --rpc-url https://ethereum-sepolia-rpc.publicnode.com \
     --private-key "$(cat ~/.secrets/counterproof-h2.sepolia.key)"
   ```

   (10 USDC = 10000000 base units. 0.01 is enough for one call; the rest is slack.)

Confirm with `scripts/h2_wallet.sh` — it prints the balances. **The key is never
printed unless you ask for it; it never enters git.**

---

## Then: one command, once the window is open

```bash
cd ~/counterproof
scripts/h2_run.sh --live
```

It performs exactly ONE purchase (≈0.01 test USDC, real cost ≈ $0), uses the
purchased intelligence for a real local verification, and seals an evidence bundle.
Note that only a run **on or after 2026-11-01T00:00Z** is event-window evidence.

> **Still armed, and worth a conscious decision (2026-11-02).** The timer below is
> *not* spent: `Type=oneshot` describes the service, while
> `OnUnitInactiveSec=2h` re-fires it every two hours indefinitely, with
> `COUNTERPROOF_ENABLE_REAL_PURCHASE=true` baked into the unit. It has fired **18
> times unattended and spent nothing** — the epoch sentinel blocked every one before
> signing — which is now the strongest at-most-once evidence in the repository
> ([`docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md`](docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md)).
> It stays safe only while `state/h2_coordination_complete.json` exists and the
> unit's epoch is unchanged. To stop it:
> `systemctl --user disable --now counterproof-h2-qualifying.timer`.

There is also an armed one-shot systemd timer
(`counterproof-h2-qualifying.timer`, `00:07 UTC`) which performs a *coordination*
qualifying purchase once the window is open. It writes the qualifying sentinel; a
later qualifying coordination invocation for the same epoch is then blocked with
**zero** additional spend. (The manual `scripts/h2_run.sh` above is the separate
`procure` path and does not consult that sentinel.) The pre-event validation
marker is archived to `state/history/` and can never consume the slot — see
[state/README.md](state/README.md).

| | |
|---|---|
| ceiling per call | `per_call_cap_usdc: "0.01"` in `config/telegraph/sepolia.yaml` |
| session ceiling | `wallet_epoch_cap_usdc: "0.10"` |
| at-most-once | a second `--live` run with the same `--epoch` does **not** re-spend |
| deliberate repurchase | `COUNTERPROOF_ACQUISITION_EPOCH=h2-2 scripts/h2_run.sh --live` |

---

## Event window note (important, and honest)

The machine clock reads **2026-10-31T12:38Z**, i.e. ~11 hours before the stated
window opens (2026-11-01T00:00Z). Therefore:

* a purchase made *today* would be labelled `PRE_EVENT` in `run_context.json`
  (the label is written at capture time and never rewritten);
* a purchase made **on/after 2026-11-01** gets `IN_EVENT_WINDOW` and is the
  H2/event-period evidence the rules ask for.

Practical consequence: if you want event-period evidence, run
`scripts/h2_run.sh --live` **after 2026-11-01T00:00Z** (from 2026-11-01 05:30 IST).
`counterproof doctor` prints the current window label at the top of its output.

---

## Optional manual choices (not blockers)

| Choice | Default | How to change |
|---|---|---|
| Which provider | pinned `5530`, chosen deterministically | `--provider <id>` on `counterproof procure` |
| Which intent | `SECURITY_REVIEW_GENERAL` (narrowest honest live match) | `--intent` / edit `intent_preference` |
| Ledger location | `evidence/ledger/payments.sqlite3` | `--ledger` / `COUNTERPROOF_LEDGER` |
| Sandbox backend | `auto` (docker, else bubblewrap) | `--sandbox bubblewrap` |
| Real-purchase gate | must be `true` for `--live` | `COUNTERPROOF_ENABLE_REAL_PURCHASE=true` |
