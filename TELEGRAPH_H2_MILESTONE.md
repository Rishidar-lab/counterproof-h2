# TELEGRAPH H2 — 14 NOVEMBER INTEGRATION MILESTONE

**Author:** Jennifer (adversarial verification session)
**Session:** 2026-11-08T18:54Z → 19:15Z · **Machine:** CYPHERDOME · user `parzival`
**Repo:** `/home/parzival/counterproof`
**Working branch:** `agent/jen-faucet-live-recon-20261103` @ **`6ad7e2251e8b89ac7e8b9fa50cce4bc52f2e1e1e`**
**Frozen submission refs (untouched):** `main` = `1d252b7a2ec212e910084531fc235cbc0e9c307c` · tag `h2-submission` = `6e9e830`
**H2 final deadline:** 2026-12-01T23:59:00Z · **checkpoint:** 2026-11-14

> ## MILESTONE POSITION: `REAL WORKING INTEGRATION — demonstrated, with ONE human-gated blocker on repetition`
>
> This is **not** a readiness claim. A qualifying x402 purchase **already settled on Sepolia** and I
> re-verified it live this session, field by field, from the chain. What is blocked is **making a
> second purchase**, and the blocker terminates in a **human-solved captcha**, which I did not and
> will not attempt to bypass.
>
> **Nothing was signed, sent, funded, purchased, posted or submitted in this session.**

---

## 1. The distinction the handoff got wrong

The order I was given states: *"Buyer testnet wallet reportedly has no ETH gas balance … Actual useful
purchased intelligence and accepted submission receipt remain unproven."* Two of those three are
right; the framing around the first is not. Precisely:

| claim | my verdict | basis |
|---|---|---|
| A live x402 purchase occurred | **VERIFIED — it did** | re-reproduced from chain this session, §2 |
| The purchase yielded *useful* intelligence | **CORRECT — it did not** | paid answer was `kind=NO_TEST` → INCONCLUSIVE → HOLD, §4 |
| An accepted submission receipt exists | **CORRECT — none exists** | form never opened, §6 |
| "No ETH gas balance" blocks paying | **FALSE as stated** | the settled payment was **gasless**; buyer nonce is still **0**, §3 |

**Do not confuse readiness with purchase — and do not confuse the purchase with a *repeatable*
purchase.** The first happened. The second is blocked. Those are different sentences.

---

## 2. The qualifying purchase — INDEPENDENTLY RE-VERIFIED LIVE THIS SESSION

Tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` on Ethereum Sepolia
(`eip155:11155111`). I did not trust the sealed bundle; I re-read the chain.

| field | bundle claim | reproduced from chain, 2026-11-08T19:0xZ | match |
|---|---|---|---|
| block number | 12037311 | 12037311 (`0xb7acbf`) | ✅ |
| block hash | `0xd7471b85…4bc0ec1` | `0xd7471b858ccd62cd94f840cb00069fc15617213668e54cdf727fe64b24bc0ec1` | ✅ |
| block timestamp | 2026-11-01T00:07:24Z | 2026-11-01T00:07:24Z | ✅ |
| tx in that block | yes | **yes** (enumerated the block's 162 tx) | ✅ |
| selector | EIP-3009 | `0xe3ee160e` `transferWithAuthorization` | ✅ |
| authorizer | `0xea426bdb…85254` | `0xea426bdbfa2f10f95e56199c0360ebf254285254` | ✅ |
| payee | `0x3624eb01…eb99b` | `0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b` | ✅ |
| amount (atomic) | 10000 | **10000** | ✅ |
| token | `0xcc194e1a…82ae17` | `0xcc194e1a843b658526d0d5c431f670028582ae17` | ✅ |
| log 25 | AuthorizationUsed | `AuthorizationUsed` authorizer `0xea426bdb…85254` | ✅ |
| log 26 | Transfer | `Transfer` `0xea426bdb…` → `0x3624eb01…` value **10000** | ✅ |

Two **independent** derivations agree: the event logs *and* a decode of the mined transaction's own
signed calldata (`arg0 from`, `arg1 to`, `arg2 value`). The calldata is the stronger artifact — it is
the signed payment authorization itself, not an emitted summary of it.

### 2.1 Why earlier receipt lookups returned nothing — explained, not hand-waved

`eth_getTransactionReceipt` returned `null` on several attempts, and an address-filtered `eth_getLogs`
returned `0`. **Cause established:** `https://ethereum-sepolia-rpc.publicnode.com` is a load-balanced
pool in which some backends answer `{"code":4444,"message":"pruned history unavailable"}`. On the
third attempt a full-history backend served all 147 logs of the block, including 25/26.

This **vindicates** `verify-onchain`'s retry design, which recorded exactly this pattern
("RECEIPT_NOT_SERVED_BY_THIS_ENDPOINT" ×2, then SETTLEMENT_ESTABLISHED). The retry loop is load-bearing,
not defensive clutter. **Do not "simplify" it.**

> ⚠️ **Trap for the next agent.** A single `eth_getTransactionReceipt` returning `null` on Sepolia
> does **not** mean the settlement is gone. Query ≥3 times and treat `code 4444` as "ask again",
> never as "absent". I briefly mis-derived a block-hash mismatch from a bad hex conversion
> (`12037311` is `0xb7acbf`, **not** `0xb7c03f`) — verify the hex before alleging a reorg.

---

## 3. Why the ETH story is not what the handoff says

The settlement tx was sent by **`0x5e437bee4321db862ac57085ea5eb97199c0ccc5`** (the x402 facilitator),
`tx.value = 0`. The buyer `0xeA426bDB…5254` signed an **off-chain EIP-3009 authorization** and paid no
gas. Confirmed decisively: **the buyer's nonce is still `0`** — that address has never broadcast a
transaction in its life.

**Consequence: ETH is NOT on the critical path for paying.** x402 payment here is gasless by design.
ETH is needed for exactly one thing: the **mint** that tops the buyer's token balance up to the price
floor, which is a direct on-chain call.

### 3.1 Balances, measured live (read-only)

| address | role | ETH | test-USDC |
|---|---|---|---|
| `0xeA426bDBfA2f10f95E56199C0360eBF254285254` | **our buyer/signer** | **0** | **2000 atomic** |
| `0x3624eb01…eb99b` | x402 payTo | 0 | — |
| `0x5a2324aA…87ff8` | project-referenced | 0 | — |
| `0x98bf7422…e6323` | project-referenced | 0 | — |
| `0xa5600c2b…cb436` | **provider 5530 fee_address — THIRD PARTY** | 0.003815 | — |
| `0x5e437bee…0ccc5` | **x402 facilitator — THIRD PARTY** | 0.063389 | — |

> ⚠️ **Trap.** Two addresses in this project *do* hold Sepolia ETH, and **neither is ours.**
> `0xa5600c2b…` is provider 5530's registered `fee_address` (per `ops/h2/submission-payload.json:55`)
> and `0x5e437bee…` is the facilitator. **Every operator-controlled key holds exactly 0 ETH.**
> Do not mistake those balances for available funds.

### 3.2 The exact shortfall

* price floor **10000 atomic** · buyer holds **2000 atomic** → **shortfall 8000 atomic** (0.008 token units)
* `scripts/h2_mint.py` default is now **20000 atomic** (0.02, the authorized cap) → clears the floor twice over

---

## 4. The blocker chain, terminating in a human

```
 (1) second purchase   needs token balance ≥ 10000 atomic   → have 2000, short 8000
 (2) top-up            needs mint(address,uint256)          → PERMISSIONLESS — verified, §4.1
 (3) mint tx           needs Sepolia ETH for gas            → 0.000042717 ETH measured, §4.2
 (4) gas               needs a faucet                       → all operator keys hold 0 ETH
 (5) faucet (pk910)    needs a CAPTCHA, requiredForStart    → ***HUMAN ACTION — TERMINAL***
```

**Step 5 is the whole blocker.** Everything above it is scripted, simulated and ready.
**No bypass was attempted and none should be.**

### 4.1 The mint really is permissionless — verified three ways (two of them mine)

* **mine:** `eth_getCode` → `40c10f19` `mint(address,uint256)` **PRESENT** in the 4210-byte runtime
  (alongside `e3ee160e`, `70a08231`).
* **mine:** `eth_call` from the buyer returns `0x` (**no revert**) and `eth_estimateGas` returns
  **42717** — it would execute.
* **prior session, corroborated:** bytecode disassembly shows the mint body at offsets 1575–1702 with
  **no `CALLER` opcode anywhere inside it** (no `onlyMinter`, no role SLOAD), identical gas for three
  mutually-distinct senders including the zero address, and the official docs state verbatim
  *"anyone can mint it"*. (`ops/h2/FINAL_TESTNET_READINESS_20261108.md` §1.)

The contract is **not source-verified** on Etherscan/Blockscout/Sourcify, which is why the selector
alone was correctly refused as proof. The three lines above are what carry it.

### 4.2 Exactly how much ETH a human must obtain

Measured this session, and reproduced by the project's own simulator:

| quantity | value |
|---|---|
| gas estimate, `mint(buyer, 20000)` | **42,717** |
| Sepolia `baseFeePerGas` at measurement | 15–20 **wei** (effectively zero) |
| worst case @ 1 gwei maxFee (script's own cap path) | **0.000042717 ETH** |
| @ 2 gwei priority | 0.000085434 ETH |
| pk910 faucet `minClaim` | **0.05 ETH** — ≈ **1,170×** more than needed |
| pk910 faucet `maxClaim` | 2.5 ETH |

**A single faucet session over-funds this by three orders of magnitude.**

### 4.3 CORRECTION — the faucet IS captcha-gated

`ops/h2/FINAL_TESTNET_READINESS_20261108.md` §2 states the pk910 faucet has *"No account, **no
captcha**, no mainnet balance — only a few minutes of browser proof-of-work."* **That is wrong.** It
was read off the faucet's human-facing `faucetHtml` prose, which does not mention the gate.

Fetched live this session, `https://sepolia-faucet.pk910.de/api/getFaucetConfig` declares:

```json
"modules": ["captcha", "ensname", "passport", "pow"],
"captcha": { "provider": "custom",
             "siteKey": "https://faucets.pk910.de/captcha/captchaScript.php?faucet=sepolia&cb={callback}",
             "requiredForStart": true, "requiredForClaim": false }
```

`requiredForStart: true` — **a captcha must be solved before a mining session can even begin.**

Reconciling the two conflicting project records:
* the **older** `ops/h2/submission-state.json` note ("all three Sepolia faucets are bot-gated") is
  **substantively correct**, but mislabels the provider as *Turnstile* — it is `provider: "custom"`;
* the **newer** readiness doc is **more recent and less correct**. Recency is not authority.

**Net effect on the milestone: unchanged.** The blocker was always a human captcha. One document
briefly made it look softer than it is.

---

## 5. What the integration actually demonstrates — reproduced offline this session

`bash scripts/judge_demo.sh` → **exit 0**, `================ JUDGE DEMO: PASS ================`

| # | case | input | gate rule | verdict |
|---|---|---|---|---|
| 1 | sealed live bundle re-verifies | 28 artifacts | — | findings **none**, verdict recomputed from evidence |
| 2 | reproduced contradiction | positive replay | **G1** | purchased intelligence **CONFIRMED** → patch **REJECT** |
| 3 | unreproduced claim | negative replay | **G2** | purchased intelligence **REJECTED** → patch **NO_EFFECT** → **ACCEPT** |
| 4 | live qualifying purchase | the paid answer | **G3** | nothing runnable → **HOLD** |
| 5 | **tampered copy** | damaged evidence | **G0** | hash mismatch + stored `CONFIRMED` ≠ recomputed `INCONCLUSIVE` → **HOLD** (fails closed) |

Case 5 is the one that matters adversarially: the gate **fails closed** when its own evidence is
broken, and it recomputes the verdict rather than trusting the stored one.

### 5.1 The honest limit, stated plainly
The one **paid** answer carried **no runnable counterexample** (`kind=NO_TEST`), so the live verdict is
`INCONCLUSIVE → HOLD`, and the 3/3 pass-on-BASE/fail-on-HEAD reproduction runs on a **curated planted-
regression fixture**, not on purchased content. The project labels this correctly in
`ops/h2/submission-payload.json` and in `CLAIMS.md`. **Do not let anyone round this up to "it
reproduced a real bug it bought."** It did not, yet. That is precisely what step (1) of §4 would buy.

---

## 6. Submission record — checked against the actual platform, not assumed

`ops/h2/submission-state.json`: `state = READY`, `blocker = EXTERNAL_BLOCKER:FORM_NOT_OPEN`,
`submitted.done = **false**`, `confirmation_id = null`.

Last probe **2026-11-08T18:15:53Z** across **9 URLs on both hosts** — the authoritative H2 host and
the partner site:

| host | path | result |
|---|---|---|
| `hackathon.telegraphprotocol.com` | `/submit` `/register` `/entry` `/apply` | **404 ×4** |
| `hackathon.telegraphprotocol.com` | `/build` | 200 (not a submission route) |
| `anjoman.ai` | `/submit` `/submit-app` `/dashboard/submit` `/hackathon/submit` | **404 ×4** |

**No duplicate-entry risk: there is no open form to have submitted to, on either host.** The form is
genuinely not open on the authoritative host — not merely missing from the partner site.
Idempotency key `counterproof-h2-apps-1d252b7` is recorded for the eventual filing.

### 6.1 Registration status
**UNVERIFIED** and recorded by the project as a blocking eligibility risk. Not resolvable from this
machine.

---

## 7. GitHub-star eligibility — documented, no bypass sought

Rules **§5-06** make starring `telegraphprotocol/bounties` **mandatory**. Measured state:

* repo `telegraphprotocol/bounties` → **HTTP 200**, public, **6 stars**
* `…/bounties/stargazers` → **404 logged out**; the stargazers API **requires auth**
* ⇒ the star is **unverifiable from outside and unattributable to a named user**
* the operator's **GitHub account is suspended** (see `ops/h2/FINAL_CLOSEOUT_20261107.md`), so the
  action may not be performable at all by this entrant

**Posture:** an organizer inquiry is drafted at `ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md` and
**not sent**. No star, identity or compliance result has been invented, and **no attempt was made to
circumvent the suspension** — doing so is out of bounds and would itself be an eligibility problem.

**This is a genuine, unresolved eligibility risk that only the organizers can clear.** It is
independent of every technical item above: the integration can be perfect and still be ruled
ineligible here.

---

## 8. Work performed this session

### 8.1 I found and fixed a broken quality gate

**`make check` was FAILING at HEAD — exit 2.** Three `ruff` errors, all in code added by HEAD itself:

```
scripts/h2_mint.py:117:5             E731  lambda assignment
scripts/h2_mint.py:153:55            B009  getattr with constant attribute
scripts/h2_simulate_payment.py:139:5 E731  lambda assignment
```

**Root cause, established by timestamp — not guessed:**

| event | time (UTC) |
|---|---|
| last green `make check` (`.counterproof-tmp/CHECK-20261108.log`) | 2026-11-08 **16:10:01** |
| commit `6ad7e22` that **added both scripts** (`--diff-filter=A`) | 2026-11-08 **16:59:33** |

The green run **predates the commit that broke it by 49 minutes**. Those scripts were never linted.
So the "`make check` 852/0/0 exit 0" state carried in the handoff was **stale and false at HEAD**, and
that log never even reached the end of pytest.

**Fixes applied** (behavior-preserving):
* both `w = lambda k, v: print(...)` → `def w(k, v): print(...)`
* `getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")`
  → `… or signed.rawTransaction`
  — the **3-arg** `getattr` compat shim is deliberately **kept**; only the bare 2-arg call (the one
  B009 flagged) changed. Cross-version web3.py behavior is identical.
* `ruff format` then reflowed both files (227 insertions / 79 deletions) because they had **never**
  been formatted — the gate had never run on them.

### 8.2 Gate result after the fix — measured, exit 0

```
ruff check     : All checks passed!
ruff format    : 185 files already formatted
mypy           : Success: no issues found in 115 source files
pytest         : 858 passed in 255.35s
EXIT=0
```

**858 passed · 0 failed · 0 skipped.** The handoff's `852` is superseded: HEAD added 6 tests.

### 8.3 Behavioral re-verification of the reformatted payment script
A 227-line reformat of a transaction-signing script is not something to take on faith, so I ran it:
`.venv/bin/python scripts/h2_mint.py` (simulation, default, **no `--send`**) → exit 0, and it printed
`can pay gas NO`, `signer ETH 0 wei`, `nonce 0`, `estimated gas 42717`,
`worst-case 0.000042717 ETH`, ending `NOT SIGNED, NOT SENT.` Identity, chain, token, cap and refusal
semantics all intact.

### 8.4 Repository state left behind
```
 M ops/h2/form-checks.log        (prior session: appended 18:15:53Z probe)
 M ops/h2/submission-state.json  (prior session: last_checked_utc bump)
 M scripts/h2_mint.py            (prior session: --amount default 30000000 -> 20000 cap; + MY lint fix + format)
 M scripts/h2_simulate_payment.py(MY lint fix + format)
?? TELEGRAPH_H2_MILESTONE.md     (this file)
```
**Uncommitted, deliberately.** `main` and tag `h2-submission` are untouched. Committing is the
owner's call; I did not commit on their behalf. **Recommended commit message:**
`fix(h2): restore make check at HEAD — lint+format the scripts 6ad7e22 added (858 passed, exit 0)`

---

## 9. The smallest reproducible evidence package

Hand a reviewer these five commands, in this order. Four need no funds, no keys and no network writes.

```bash
cd /home/parzival/counterproof
make check                                  # 1. exit 0 · 858 passed · mypy clean
bash scripts/judge_demo.sh                  # 2. exit 0 · JUDGE DEMO: PASS · G0/G1/G2/G3
make verify-onchain                         # 3. INDEPENDENTLY_CONFIRMED (read-only RPC; retry is load-bearing)
.venv/bin/python scripts/h2_mint.py         # 4. simulation · 'can pay gas NO' · NOT SIGNED, NOT SENT
bash ops/h2/check_form.sh                   # 5. 9 URLs · all CLOSED · proves no duplicate submission
```

| artifact | absolute path |
|---|---|
| sealed live settlement bundle (28 artifacts) | `/home/parzival/counterproof/evidence/coordination/coord-cf847643ea71044b/` |
| on-chain re-verification capture | `/home/parzival/counterproof/submission/artifacts/verify-onchain.out` |
| submission state machine | `/home/parzival/counterproof/ops/h2/submission-state.json` |
| form-probe trail (both hosts, 9 URLs) | `/home/parzival/counterproof/ops/h2/form-checks.log` |
| testnet funding/mint analysis | `/home/parzival/counterproof/ops/h2/FINAL_TESTNET_READINESS_20261108.md` (see §4.3 correction) |
| GitHub inquiry, **unsent** | `/home/parzival/counterproof/ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md` |
| submission payload (validated) | `/home/parzival/counterproof/ops/h2/submission-payload.json` |
| gate logs from this session | `…/scratchpad/cp_check3.log`, `…/scratchpad/judge_demo.log` |
| prior milestone draft | `/home/parzival/counterproof/H2_MILESTONE_20261114.md` |

(Scratchpad root: `/home/parzival/.cache/opencode-tmp/claude-1000/-home-parzival/10c93621-8132-4572-a2e5-b2845d7ccf0c/scratchpad/`)

---

## 10. Human decisions required — nothing else moves without these

| # | decision | why it needs a human | cost |
|---|---|---|---|
| 1 | **Solve the pk910 faucet captcha** and claim to `0xeA426bDBfA2f10f95E56199C0360eBF254285254` | `requiredForStart: true`; bypass is out of bounds | ~5 min browser |
| 2 | Then authorize `scripts/h2_mint.py --send` (one tx, ≤0.0001 ETH) | `--send` **is** the approval gate | one tx |
| 3 | Then authorize **one** paid purchase attempt | real spend of test-USDC, 10000 atomic | 10000 atomic |
| 4 | **Resolve GitHub §5-06** with organizers (account suspended) | only organizers can grant an accommodation | send §7 inquiry |
| 5 | Confirm H2 **registration** | status UNVERIFIED, blocking eligibility risk | owner check |
| 6 | Commit §8.4, or discard | repo hygiene; frozen refs unaffected | one commit |

**Alternative to #1 that needs no faucet:** any already-funded Sepolia key may send the identical mint
tx, because the buyer is only the *recipient* — `mint(address,uint256)` takes an arbitrary `to`.
No operator key currently qualifies (§3.1), so this remains a human decision, not an automation path.

---

## 11. Verdict for the 14 November checkpoint

```
TELEGRAPH H2  ·  INTEGRATION DEMONSTRATED, REPETITION HUMAN-BLOCKED
  purchase (one)   : VERIFIED on-chain — re-reproduced live this session, 11/11 fields
  payment model    : VERIFIED gasless (EIP-3009 relayed; buyer nonce 0)
  gate / demos     : VERIFIED exit 0 — G0 tamper, G1 reject, G2 accept, G3 hold
  test gate        : VERIFIED exit 0 — 858 passed / 0 failed / 0 skipped (WAS BROKEN; I FIXED IT)
  useful intel     : NOT OBTAINED — paid answer kind=NO_TEST -> INCONCLUSIVE (honestly labelled)
  2nd purchase     : BLOCKED — 8000 atomic short; needs ~0.000043 ETH; needs a HUMAN CAPTCHA
  submission       : NOT SUBMITTED — form 404 on 9 URLs, both hosts, 2026-11-08T18:15:53Z
  registration     : UNVERIFIED — eligibility risk
  GitHub §5-06     : BLOCKED — mandatory, unverifiable, account suspended; inquiry drafted, unsent
  spend this session: ZERO
```

The checkpoint permits "an attempt or a documented blocker". **This is the documented blocker, and it
is documented down to a 42,717-gas estimate and a `requiredForStart: true` config flag** — plus a
working integration standing behind it, re-verified from the chain rather than asserted from a bundle.

If decision #1 lands before 14 November, steps 2–3 are scripted and the checkpoint becomes an
*attempt* instead. Nothing else is in the way.
