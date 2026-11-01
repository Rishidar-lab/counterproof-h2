# Counterproof Phase 2 — live Telegraph adapter (dry-run gated)

Date: 2026-10-24 (UTC). **Status at that phase:** no payment was made and no wallet or
key existed in this workspace. (Superseded 2026-11-01: the wallet exists and seven
real testnet purchases have run.) The acceptance condition is met: Counterproof itself reaches the real
live x402 402 through the new adapter and stops solely because
`max_total_usdc = 0`.

---

## COUNTERPROOF PHASE 2

- **branch:** `main`
- **commit:** see below (this report is committed with the adapter)
- **tests:** **426 passed** (319 unit, 52 integration, 55 adversarial). Phase-1's
  377 are unchanged; **+49 new** Telegraph tests (57 match `-k telegraph`,
  including reused shared fixtures). `ruff check`, `ruff format --check`, and
  `mypy --strict` (54 source files) all clean.
- **live adapter:** `src/counterproof/procurement/telegraph/` (9 files, ~1,080
  lines), fully isolated from the core claim/candidate schema. The Phase-1
  `procurement/base.py` + `mock.py` path is untouched; the verdict engine and its
  schemas are unchanged.
- **discovery:** `GET /api/miners` → HTTP 200, **1918 miners**, snapshot pinned
  by sha256 `4d58a58a…` (same as the U3 capture). Miner selected by **explicit
  id**; absent/inactive/ambiguous id is an error — never a silent substitution.
- **live unpaid 402:** `POST /miner-dispatcher/v1/901/chat` with no payment header
  → **HTTP 402**, x402-V2 `payment-required` parsed.
- **challenge validation:** against the pinned policy — network `eip155:84532`,
  asset Base-Sepolia USDC `0x036CbD…CF7e`, `payTo 0x5a2324aA…87ff8`, scheme
  `exact`, resource URL, miner id. On the live run all of these passed; the only
  unmet condition at ceiling 0 was the spend authorization itself.
- **response-binding implementation:** `binding.py` builds
  `delivery_binding.json` = purchase intent + request sha256 + response sha256 +
  safe response headers + honest receipt metadata. `verify_delivery_binding`
  recomputes both digests from raw bytes. **A settlement receipt is never treated
  as proof of delivered content** — the binding statement says so explicitly, and
  a test proves a receipt cannot substitute for a correct response digest.
- **at-most-once payment guard:** `execute_paid` requires an `AUTHORIZED` decision,
  sets a one-shot `_paid` flag, calls an injected payer exactly once, and does
  **no automatic retry**. A second call raises `PaymentAlreadyMade` and never
  invokes the payer. (There is no signer in Phase 2; tests inject a fake payer so
  no money moves.)
- **reproduction boundary:** `reproduce.py` — purchased prose → extracted pytest →
  local sandbox reproduction → disposition. The disposition is **REJECT or HOLD
  only, never MERGE** (enforced by the return type and a test over the full rule
  matrix). An e2e sandbox test shows synthetic blocking prose reproduces 3×/3× to
  REJECT against the demo repo, and prose that passes both sides does **not** clear
  the patch. The core deterministic verifier is not touched.
- **evidence path:** `docs/u3-evidence/phase2c-dryrun/` (DRYRUN.json,
  challenge.decoded.json, unpaid-request.json, response-402.headers.json). Live
  dry-run packages are also written under `out/telegraph-dryrun-<run_id>/`.
- **secrets scan:** clean — no PEM private keys, no 64-hex secrets, no mnemonic,
  no `POC004_PK`, no `private_key=`. Public 40-hex addresses (payTo, USDC) are not
  secrets. No signer, wallet, or key code exists in the adapter.
- **git status:** clean after this commit; the only Phase-1 file modified is
  `cli.py` (added the `telegraph-probe` subcommand); everything else is new.

### Live dry-run result (verbatim, `max_total_usdc = 0`)

```
gate_status            : PAYMENT_AUTHORIZATION_REQUIRED
http_status            : 402
resource_url           : https://devnode.telegraphprotocol.com/miner-dispatcher/v1/901/chat
amount_base_units      : 10000       (0.01 USDC)
ceiling_base_units     : 0
payment_made           : false
signer_present         : false
reasons                : ["no spend authorized (max_total_usdc=0); 10000 base units would be required"]
exit code              : 0
```

Confirmation run with `--max-usdc 0.01` (still no signer, still no payment):
`gate_status = AUTHORIZED_NO_SIGNER`, `reasons = []`, `payment_made = false`.
This proves every challenge field validated and the **only** remaining obstacle
to a paid call is the signer/wallet — exactly the state to stop at.

## CURRENT STATE

**READY_FOR_CONTROLLED_PAID_PROBE**

Counterproof reaches the real live 402 through the new adapter and stops solely
because `max_total_usdc = 0`. No wallet, key, signing, transaction, or USDC
movement had occurred at that point.

### What a controlled paid probe still needs (unchanged from the U3 gate)

1. A **dedicated, funded Base Sepolia key**, provisioned by you. None exists here;
   `POC004_PK` (Venice FINDING-004) will not be used.
2. **Explicit authorization** with a ceiling. One call = **0.01 testnet USDC**
   (10000 base units) + a little Base Sepolia gas ≈ **$0 real** (faucet).
3. The signer itself: `execute_paid` takes an injected payer (an x402 `exact`-EVM
   EIP-3009 `transferWithAuthorization` signer). That signer is **not implemented**
   — building it is the first step of the paid phase, and it must respect the
   at-most-once guard and the client-side response binding.

Holding here. I will not introduce a wallet or sign anything until you provide a
key and explicit authorization.
