# INTEGRATION_REPAIR_20261108.md — direct probe now sends the provider's native contract

**Author:** DeepSeek V4.1 Flash Uncensored (LIENA pass) · **Date:** 2026-11-08 (UTC)
**Scope:** one bounded, reversible code repair on the working branch. **No frozen ref moved, no tag
moved, no USDC moved, nothing posted, nothing submitted.**

`main` = `1d252b7`, tag `h2-submission` → `9a48382` → `6e9e830` — **untouched** (verified after the
change: `git rev-parse main` / `git rev-parse h2-submission^{}`).

---

## 1. The defect

`counterproof telegraph-probe --mode direct` was the only way to exercise the *live* payment path
for free, and it was not faithful to it in two ways:

1. **Wrong request shape.** `TelegraphProcurement.run_until_gate()` built the body with
   `mapping.build_chat_request()` — the **miner-901** `{"messages": [...]}` chat shape — while the
   paid path builds the provider's *native* contract with
   `service.build_native_request()`. For provider 5530 that means the dry run sent
   `{"messages": …}` to `/v1/intent` instead of `{"intent": …, "input": {"code": …}}`.
2. **A silently ignored flag.** `--intent` was documented as engine-mode-only and had a hardcoded
   `CODE_PATCH_VERIFY` default, so `… --mode direct --intent CODE_PATCH_VERIFY_GENERAL` (the exact
   incantation written in `ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md` §Phase 2) parsed fine and then
   **did nothing**. For a direct route the intent lives in the payload, so there was no way to
   dry-run a different intent without editing the pinned profile.

Consequence: a zero-cost dry run could not demonstrate the request the operator was about to pay
for, and the runbook's own commands were wrong.

## 2. The fix

| File | Change |
|---|---|
| `src/counterproof/procurement/telegraph/adapter.py` | new optional ctor args `native_mapper` / `intent_argument`; new `request_body()` used by `run_until_gate()`. Native contract when a mapper is known, historical chat shape otherwise (backwards compatible) |
| `src/counterproof/cli.py` | `telegraph-probe`: `--intent` default `None`; engine mode falls back to `CODE_PATCH_VERIFY`; **direct mode passes the route mapper + `--intent` into the request body** |
| `tests/unit/test_telegraph_routing.py` | 3 tests: native body honours the intent, defaults to the mapper argument, and the no-route path is byte-shape unchanged |

No frozen module semantics changed for existing callers: with no mapper, the body is the old one.

## 3. Live evidence — captured against the real devnode, zero spend

All three probes ran with `--max-usdc 0`, so they stop at the 402. Nothing signed, nothing
broadcast. Raw evidence: `evidence/h2/probe-20261108T1620Z/…`.

| Probe | Request body actually sent | Gate result |
|---|---|---|
| `--miner 5530` (default) | `{"intent": "SECURITY_REVIEW", "input": {"code": "fn add(a: u64, b: u64) -> u64 { a + b }"}}` | `PAYMENT_AUTHORIZATION_REQUIRED`, HTTP **402**, amount **10000**, exit 0 |
| `--intent CODE_PATCH_VERIFY_GENERAL` | `{"intent": "CODE_PATCH_VERIFY_GENERAL", "input": {…}}` | `PAYMENT_AUTHORIZATION_REQUIRED`, HTTP **402**, 10000, exit 0 |
| `--intent SECURITY_REVIEW_GENERAL` | `{"intent": "SECURITY_REVIEW_GENERAL", "input": {…}}` | `PAYMENT_AUTHORIZATION_REQUIRED`, HTTP **402**, 10000, exit 0 |

Negative control — the *old* behaviour, obtained by forcing the profile off (`--profile ''`), which
also shows why the profile pin exists at all:

```
final status: REJECTED
  - no accept for expected network 'eip155:84532'
body: {"messages": [{"role": "user", "content": "fn add(a: u64, b: u64) -> u64 { a + b }"}], "max_tokens": 256, "stream": false}
```

So before the profile work the probe failed closed on a stale chain id; after it, the probe reaches
the real 402 **with the provider's own contract**. Discovery in the same run: `GET /api/miners` →
200, **2062 miners**, snapshot `sha256:3de3cccb…1ab2`.

**Nothing was fabricated:** the 402, the price, the asset, the `payTo` and the resource URL are all
server-produced, and the request body is printed from the artifact the tool wrote.

## 4. Gate on the repaired branch (bounded, deterministic)

`make check` at 2026-11-08 ~16:20Z, full suite, offline, no money:

```
ruff check .             All checks passed!
ruff format --check .    183 files already formatted
mypy (strict)            Success: no issues found in 115 source files
pytest -ra               838 passed, 0 failed, 17 skipped  (855 collected)   exit 0
```

**Read the 17 skips precisely.** They are all the **bubblewrap** lane, and they skip because this
suite was run *inside the harness sandbox*: `bwrap: No permissions to create new namespace`. The
Docker lane ran. The prior Nov-8 pass reported `852 passed / 0 failed / 0 skipped` when bwrap was
not nested, so this is an **environment difference, not a regression** — 852 + the 3 new tests =
855 collected. On the frozen tag the same effect is what produces the historical `820 / 20 skipped`.

## 5. What this does and does not change

- **Does:** makes the free dry run faithful to the paid path, and makes the runbook's
  `--intent …` command real, so the intended additional purchase can be demonstrated before it is
  funded.
- **Does not:** move `main`, move or retag `h2-submission`, alter the published bundle or the live
  reviewer Space, touch the spend timer, or spend anything. The bundle's sha256
  `468a7337…89a4` still describes the frozen tag and is unaffected by a working-branch commit.

## 6. Reproduce

```bash
cd ~/counterproof
.venv/bin/python -m pytest tests/unit/test_telegraph_routing.py -q          # 9 passed
.venv/bin/counterproof telegraph-probe --mode direct --miner 5530 --max-usdc 0 \
  --intent CODE_PATCH_VERIFY_GENERAL --prompt 'fn add(a: u64, b: u64) -> u64 { a + b }' \
  --out evidence/h2/probe-repro
# expect: PAYMENT_AUTHORIZATION_REQUIRED, http 402, 10000 base units, exit 0
```

Then, and only then, the paid step (needs funding, see §7):

```bash
./scripts/h2_run.sh --live        # ONE purchase, new epoch, ceiling 10000 atomic
```

## 7. Still blocked — unchanged, and now measured again

| Item | Value (read at 2026-11-08T16:13Z, public RPC) |
|---|---|
| Buyer `0xeA426bDBfA2f10f95E56199C0360eBF254285254` native ETH | `0x0` — **irrelevant**: x402 `exact` / EIP-3009 is gasless for the payer |
| Buyer test-token `0xcc194e1a…82Ae17` balance | `0x7d0` = **2000 atomic** (decimals `6`) |
| Cheapest live provider price | **10000 atomic** — 2057 of 2062 entries, floor uniform |
| **Shortfall** | **8000 atomic**, plus one human faucet captcha |

**The only remaining obstacle to a second, runnable purchase is 8000 atomic of a free testnet token
and one captcha.** Everything else — provider, intent, price, request shape, zero-spend dry run —
is now verified live and reproducible.
