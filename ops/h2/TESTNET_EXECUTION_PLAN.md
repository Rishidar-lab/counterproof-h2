# H2 TESTNET EXECUTION PLAN — authorized sequence, not yet executed

**Prepared:** 2026-11-08T19:40Z by Jennifer (agent session) · **Machine:** CYPHERDOME
**Repo:** `/home/parzival/counterproof` · **Branch:** `agent/jen-faucet-live-recon-20261103`
**Status:** **NOTHING SIGNED FOR BROADCAST. NOTHING SENT. NO GAS REQUESTED. NO SPEND.**

> This document is the plan the owner approves or rejects. It does not execute anything.
> Every number in it was **measured**, not estimated by analogy.

---

## 0. Preserved state (the thing not to lose)

| item | value |
|---|---|
| `make check` | **exit 0** · `ruff` clean · `ruff format` 185 files · `mypy` clean 115 files |
| test count | **858 passed · 0 failed · 0 skipped** (255.35 s) |
| `judge_demo.sh` | **exit 0**, `JUDGE DEMO: PASS` — G0 tamper / G1 reject / G2 accept / G3 hold |
| frozen refs **untouched** | `main` = `1d252b7` · tag `h2-submission` = `6e9e830` |
| qualifying epoch **untouched** | `h2-qualifying-1` (the Nov-1 settled purchase) |
| Nov-14 milestone package | `/home/parzival/counterproof/TELEGRAPH_H2_MILESTONE.md` — **ready** |

This state is committed locally (see §7) so the 858-test gate cannot be lost to a stray edit.

---

## 1. The single prerequisite — Sepolia gas

Everything else is scripted and verified. The chain of need, measured:

```
second purchase  needs 10000 atomic test-USDC   -> buyer holds 2000  (short 8000)
top-up           needs mint(address,uint256)     -> PERMISSIONLESS, verified callable
mint tx          needs Sepolia ETH for gas       -> buyer holds 0 ETH, nonce 0
gas              needs a faucet                  -> pk910, captcha requiredForStart
                                                 -> *** HUMAN STEP, NO BYPASS ***
```

### 1.1 Exact gas requirement — measured, not guessed

| quantity | measured value |
|---|---|
| `eth_estimateGas` for `mint(buyer, 20000)` | **42,717** |
| Sepolia `baseFeePerGas` at measurement | **15–20 wei** (effectively zero) |
| script's `maxFeePerGas` | **1.000 gwei** (its own cap path; abort cap `--max-fee-gwei 50`) |
| **worst-case cost of the one mint tx** | **0.000042717 ETH** (42,717,001,281,510 wei) |
| at 2 gwei priority (pessimistic) | 0.000085434 ETH |
| pk910 faucet `minClaim` | **0.05 ETH** — ≈ **1,170×** the requirement |
| pk910 faucet `maxClaim` | 2.5 ETH |

**A single faucet session over-funds this by three orders of magnitude.** No second faucet visit
will be needed, and no mainnet value is involved at any point.

### 1.2 Faucet facts (so nobody re-litigates this)
`https://sepolia-faucet.pk910.de` · `/api/getFaucetConfig` declares
`modules: ["captcha","ensname","passport","pow"]` and
`captcha: {provider:"custom", requiredForStart:true, requiredForClaim:false}`.
**A human must solve one captcha to start the mining session.** `ops/h2/FINAL_TESTNET_READINESS_20261108.md`
§2's claim of "no captcha" is **wrong** — it read the faucet's prose, not its config.
**No bypass is to be attempted.** Paste address → solve captcha → mine → claim.

**Alternative needing no faucet:** any already-funded Sepolia key may send the identical mint tx,
because the buyer is only the **recipient** (`mint` takes an arbitrary `to`). No operator-controlled
key qualifies — all hold 0 ETH. The two project-referenced addresses that *do* hold ETH
(`0xa5600c2b…` 0.0038, `0x5e437bee…` 0.0634) are **third parties**: provider 5530's `fee_address`
and the x402 facilitator respectively. **They are not ours. Do not plan around them.**

---

## 2. The payment path is already proven valid — only the balance is missing

`bash scripts/h2_purchase.sh` (**preflight, default, spends nothing**) → **exit 0**, 2026-11-08T19:37Z:

```
price           : 10000 atomic of test USDC = 0.01
payer           : 0xeA426bDBfA2f10f95E56199C0360eBF254285254  (key read from file, never printed)
payTo           : 0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b
epoch           : h2-followup-1        (h2-qualifying-1 is NOT reused)
real money      : $0.00 — testnet token

[challenge, live]   x-request-id 20261108193734.379
                    scheme/network  exact / eip155:11155111
                    amount/asset    10000 / 0xcc194e1a843B658526D0D5C431f670028582Ae17
                    validity window 60s
[signature]         signer 0xeA426bDB…5254
                    domain sep vs on-chain   MATCH
                    nonce (fresh)            0xf9fef2ed…50ca2a7
                    authorizationState       0 (unused)
[simulation]        against real balance 2000 -> revert: ERC20: transfer amount exceeds balance
                    with balance overridden to 10000 -> eth_call returns 0x  (SUCCESS)

VERDICT: the signature, domain, nonce and arguments are all VALID.
         The ONLY thing standing between here and a settled payment is
         the buyer's balance (2000 < 10000 atomic).
```

**This is the strongest possible pre-spend evidence.** A live 402 challenge was obtained, a real
EIP-3009 authorization was signed **in memory**, its domain separator was checked **against the
deployed contract**, and the transfer was simulated both ways. Nothing was broadcast.

---

## 3. The authorized sequence — three steps, each individually gated

### STEP 1 — HUMAN: obtain Sepolia gas  *(no agent action possible)*
```
open   https://sepolia-faucet.pk910.de
paste  0xeA426bDBfA2f10f95E56199C0360eBF254285254
solve  the captcha (requiredForStart) -> mine a few minutes -> claim
```
**Approval:** none needed beyond the owner's own decision to do it. No cost, no mainnet value.
**Verify before continuing:**
```bash
cd /home/parzival/counterproof && .venv/bin/python scripts/h2_mint.py
# expect: 'can pay gas  YES'   (today it prints NO)
```

### STEP 2 — OWNER-APPROVED: one mint transaction
```bash
cd /home/parzival/counterproof
.venv/bin/python scripts/h2_mint.py                 # simulate again, confirm 'can pay gas YES'
.venv/bin/python scripts/h2_mint.py --send          # <-- THE APPROVAL. ONE tx.
```
| | |
|---|---|
| sends | `mint(0xeA426bDB…5254, 20000)` → token `0xcc194e1a…Ae17`, chain 11155111 |
| cost | **≤ 0.0001 ETH** (worst case 0.000042717) |
| result | buyer balance **2000 → 22000 atomic** (clears the 10000 floor twice over) |
| expected stdout | `BROADCAST: 0x…` then the tx hash; `--max-fee-gwei 50` aborts if fees spike |
| **`--send` IS the approval gate** | without it the script refuses and prints `NOT SIGNED, NOT SENT.` |

**Required human approval: explicit, for this exact command.** Do not wrap it in a loop or a timer.

### STEP 3 — OWNER-APPROVED: one purchase
```bash
cd /home/parzival/counterproof
bash scripts/h2_purchase.sh                                      # preflight again (free)
bash scripts/h2_purchase.sh --live --epoch h2-followup-1         # <-- THE APPROVAL. ONE payment.
```
| | |
|---|---|
| spends | **10,000 atomic test-USDC = 0.01** (ceiling `MAX_USDC=0.01`, tool-enforced) |
| provider / intent | **5530** / `CODE_PATCH_VERIFY_GENERAL` (fixed constants, asserted live) |
| gas for the payment | **none from us** — EIP-3009 is relayed; the buyer's nonce stays 0 |
| single-execution guard | sentinel `state/h2_purchase_h2-followup-1.json` prevents a re-run |
| epoch | `h2-followup-1` — **`h2-qualifying-1` is never reused or overwritten** |
| irreversibility | a settled testnet transfer **cannot be recalled** |

**Expected output on success:** live 402 → signed authorization → settlement tx hash → receipt
captured under `evidence/h2/` → sealed bundle **independently re-verified** → a gate verdict.

### 3.1 What the purchase may legitimately return — set expectations now
The Nov-1 purchase returned `kind=NO_TEST` (no runnable counterexample), so the gate correctly said
`INCONCLUSIVE → HOLD`. **A second purchase may do the same.** That would be an honest outcome, not a
failure of the system, and **must not be relabelled**. The win condition is a paid answer carrying a
*runnable* counterexample that the gate then reproduces (G1 REJECT) or fails to reproduce (G2
ACCEPT). Either is a real result. `HOLD` is also a real result.

---

## 4. Required human approvals — the complete list

| # | approval | who | irreversible? |
|---|---|---|---|
| 1 | Solve the faucet captcha and claim gas | owner (browser) | no |
| 2 | Run `h2_mint.py --send` — **one** mint tx | owner | yes (on-chain) |
| 3 | Run `h2_purchase.sh --live` — **one** payment of 0.01 test-USDC | owner | **yes, cannot be recalled** |
| 4 | Resolve GitHub Rules §5-06 with organizers (account suspended) | organizers only | — |
| 5 | Confirm H2 registration (status **UNVERIFIED**) | owner | — |

**Not authorized and not requested by this plan:** any mainnet transaction, any real-value spend,
any additional purchase beyond one, any publication, any submission, any gas request to a third
party, and any attempt to work around the faucet captcha or the GitHub suspension.

---

## 5. Abort conditions

Stop and do not proceed if any of these is true at execution time:
* `h2_mint.py` prints anything other than chain `11155111` / token `0xcc194e1a…Ae17` / signer `0xeA426bDB…5254`
* fees exceed the `--max-fee-gwei 50` cap (the script aborts by itself)
* `h2_purchase.sh` preflight reports `domain sep vs on-chain` ≠ `MATCH`, or `authorizationState` ≠ 0
* the sentinel `state/h2_purchase_h2-followup-1.json` already exists (a purchase already ran)
* the live 402 price is anything other than `10000` atomic

---

## 6. Still-open eligibility items (independent of all of the above)

| item | state |
|---|---|
| H2 submission form | **404 on 9 URLs across both hosts** (last probe 2026-11-08T18:15:53Z) → cannot submit; **no duplicate risk** |
| GitHub Rules §5-06 "star the bounties repo" | **MANDATORY, UNVERIFIABLE** (stargazers 404 logged out, API needs auth) **and the account is suspended**; inquiry drafted at `ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md`, **unsent** |
| H2 registration | **UNVERIFIED** — blocking eligibility risk |
| deadline | **2026-12-01T23:59:00Z** · checkpoint **2026-11-14** |

**The integration can be perfect and still be ruled ineligible on §5-06.** That is an organizer
decision, not an engineering one.

---

## 7. Provenance of this plan

Every figure above came from a command run on this machine between 2026-11-08T18:54Z and 19:40Z:
`make check` (858/0/0, exit 0) · `judge_demo.sh` (PASS, exit 0) · `h2_mint.py` simulation
(gas 42,717; `can pay gas NO`) · `h2_purchase.sh` preflight (exit 0, domain MATCH, override→`0x`) ·
`eth_estimateGas` / `eth_getBalance` / `eth_call` read-only on Sepolia ·
`getFaucetConfig` on pk910 · 9-URL form probe.

Session logs: `…/scratchpad/cp_check3.log`, `judge_demo.log`, `h2_preflight.log`
(root `/home/parzival/.cache/opencode-tmp/claude-1000/-home-parzival/10c93621-8132-4572-a2e5-b2845d7ccf0c/scratchpad/`).
