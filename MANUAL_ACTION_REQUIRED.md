# MANUAL ACTION REQUIRED

Everything that can be finished without you **has been**. One thing cannot be
done from this machine: funding the testnet wallet, because the only Sepolia ETH
faucets require a browser.

---

## Why the funding step could not be automated (checked, not assumed)

Two faucet attempts were probed on 2026-10-31:

* `sepolia-faucet.pk910.de` (PoW, no login): `POST /api/startSession` returns
  `{"status":"failed","failedCode":"INVALID_CAPTCHA"}` — a custom captcha token is
  required, produced by an in-browser script (`faucets.pk910.de/captcha/...`).
* `faucet.quicknode.com`: the documented API path `api.faucet.quicknode.com/v1/faucet/*`
  answered `403 Invalid Request`; the site's own `llms-full.txt` states
  "Automated/bot requests (will be blocked by reCAPTCHA)".

So the wallet stays unfunded until a browser is used once. Everything downstream of
funding is automated.

---

## The one action

Fund the dedicated H2 testnet wallet with a little Sepolia ETH and 0.01+ test USDC.

```bash
cd ~/counterproof
scripts/h2_wallet.sh --fund-cmd     # prints address + the exact funding commands
```

The wallet already exists (created 2026-10-31, never used):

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

## Then: one command

```bash
cd ~/counterproof
scripts/h2_run.sh --live
```

That is the whole remaining procedure. It performs exactly ONE purchase
(≈0.01 test USDC, real money cost ≈ $0), uses the purchased intelligence for a
real local verification, and seals an evidence bundle.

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
