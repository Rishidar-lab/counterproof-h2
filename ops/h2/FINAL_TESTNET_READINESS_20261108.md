# FINAL TESTNET READINESS — funding, gas, signer, simulation (2026-11-08)

**Nothing signed for broadcast, nothing transferred, nothing purchased.** Frozen refs
`main`=`1d252b7`, `h2-submission`=`6e9e830` untouched. Buyer nonce still `0`, balance still `2000`.

---

## 1. Is the test token really freely mintable? — VERIFIED, three independent ways

The contract is **not source-verified** (Etherscan page meta: *"Contract: Unverified | Token Rep:
Unknown"*; Blockscout returns bytecode only; Sourcify has no match). So the selector alone was **not**
accepted as proof. Three independent lines of evidence were produced instead:

**(a) Official documentation, verbatim** —
`https://anjoman.ai/docs/protocol/addresses-and-params` (HTTP 200):
> `USDC (test token) 0xcc194e1a…Ae17 — anyone can mint it: mint(address to, uint256 amount)`

**(b) The deployed runtime bytecode itself** (`eth_getCode`, 4210 bytes). Dispatcher entry for
`PUSH4 0x40c10f19` sits at offset 90 → `EQ` @95 → `PUSH2 0x0627` @96 → `JUMPI` @99. Body at 1575:

```
1575 JUMPDEST · 1576 CALLVALUE · … calldata-size check …
1601 PUSH1 0x01 PUSH1 0x01 PUSH1 0xa0 SHL SUB AND   ; mask calldata to a 20-byte address
1610 PUSH1 0x24 CALLDATALOAD                         ; amount
1613 DUP2 ISZERO PUSH2 0x06a7 JUMPI                  ; require(amount != 0)
1619 PUSH32 0xddf252ad…b3ef                         ; Transfer topic
1660 PUSH1 0x03 SLOAD  →  totalSupply += amount
1687 SLOAD / 1694 SSTORE                             ; balances[to] += amount
1702 STOP
```

`CALLER` (0x33) occurs 18 times in the runtime — at offsets
`248, 449, 496, 917, 1050, 1454, 1906, 1960, 1993, 2148, 2217, 2287, 3069, 3711, 3808, 3977, 4083, 4209`
— **none of which falls inside the contiguous mint body 1575–1702.** There is no `onlyMinter`,
no `minters[msg.sender]` SLOAD, no role lookup.

**(c) Empirical, from three mutually-distinct senders** — `eth_call` returns `0x` (no revert) and
`eth_estimateGas` returns the identical `0xa6dd` for the buyer, for `0x…dEaD`, and for the **zero
address**. A `minters[addr]` mapping could not be satisfied by all three.

`faucet()` / `mint()` / `drip()` / `claim()` / `owner()` / `paused()` are all **absent** (bogus
selectors revert, so there is no permissive fallback). EIP-3009 is present and dispatched:
`transferWithAuthorization 0xe3ee160e`, `receiveWithAuthorization 0xef55bec6`,
`authorizationState 0xe94a0102`. No EIP-2612 `permit`.

→ **No provider faucet, no sandbox credit, no restricted minter. `mint(address,uint256)` it is.**

## 2. Sepolia gas — VERIFIED route, PENDING execution

`https://sepolia-faucet.pk910.de` → **HTTP 200**, titled "Sepolia PoW Faucet", own words: *"Just enter
your ETH Address and start mining. When you've collected enough ETH, stop mining and claim your
rewards."* No account, no captcha, no mainnet balance — only a few minutes of browser proof-of-work.
`powfaucet.xyz` does **not** resolve; `api.sepolia-faucet.pk910.de` does **not** resolve either
(the SPA builds its API base at runtime from `/js/powfaucet.js`).

The buyer `0xeA426bDB…5254` can receive it — the faucet pays to whatever address is pasted in.

**Workflow (human, browser):** open the faucet → paste `0xeA426bDBfA2f10f95E56199C0360eBF254285254` →
start mining → wait → claim. 0.000043 ETH is all the mint needs; the faucet pays far more.
**Note the alternative that needs no faucet at all:** any already-funded Sepolia key may send the
identical mint tx, because the buyer is only the recipient.

## 3. Signer readiness — VERIFIED (`scripts/h2_mint.py`)

Key is read from a **0600 file** (`~/.secrets/counterproof-h2.sepolia.key`); it is never an argv
value, never exported, never written into a repo file, never printed — only the derived address is.
The script derives `0xeA426bDBfA2f10f95E56199C0360eBF254285254`, which **equals** the recorded buyer.

It verifies chain/token identity, simulates, estimates gas, prints the fee, and **refuses to send
unless `--send` is passed** — that flag *is* the explicit approval. A `--max-fee-gwei 50` cap aborts
above threshold.

Simulation output (nothing sent):

```
chain 11155111 · token 0xcc194e1a…Ae17 USDC/6dp
selector 0x40c10f19 mint(address,uint256)
recipient 0xeA426bDB…5254 · amount 30000000 atomic = 30.0
simulation eth_call: 0x  (no revert)   estimated gas: 42741
worst-case cost: 42741001196748 wei = 0.0000427 ETH
signer ETH 0 → "fund this address first"
```

## 4. Payment simulation — VERIFIED (`scripts/h2_simulate_payment.py`)

A real EIP-3009 authorization was **signed in memory** and executed by the node twice, without
broadcasting:

| Simulation | Result |
|---|---|
| against real state | **revert — `ERC20: transfer amount exceeds balance`** (buyer holds 2000 < 10000) |
| with **only** the buyer's balance overridden to 10000 (storage slot `keccak(buyer,4)`) | **`0x` — SUCCESS** |

Alongside it: the challenge's declared EIP-712 domain recomputed and matched the on-chain
`DOMAIN_SEPARATOR`; `authorizationState(buyer, nonce)` is `0`.

**Conclusion: signature, domain, nonce, validity window and every argument are correct. The funding
gap is the sole remaining blocker.**

## 5. Scripts and receipts

| Purpose | Artifact |
|---|---|
| Mint (funding) | `scripts/h2_mint.py` — writes `ops/h2/MINT_RECEIPT_<tx>.json` on send |
| Preflight + guarded purchase | `scripts/h2_purchase.sh` (preflight now also runs the payment simulation) |
| Payment simulation | `scripts/h2_simulate_payment.py` |
| Purchase receipt + verification | `ops/h2/PURCHASE_RECEIPT_<epoch>.md` + `counterproof verify-job` |
| On-chain re-check | `python -m counterproof.evidence.onchain <dir>` |

## 6. GitHub eligibility — BLOCKED for the entrant, not the repo

Re-verified live 2026-11-08: repo `telegraphprotocol/bounties` **200** (public, 6 stars, not
archived); `api.github.com/users/Rishidar-lab` **404**; `/orgs/telegraphprotocol` **404** (it is a
user); `…/bounties/stargazers` **404** logged out; stargazers API needs auth.
→ the star is **unverifiable and unnamed**. Inquiry: `ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md`.
No star, identity or compliance result has been invented.

## 7. Exposed HF PAT — exact non-secret identification for revocation

| field | value |
|---|---|
| account | `Rishidar` (a user, not an org) |
| kind | **fine-grained** PAT, 37 chars |
| mask | `hf_MYzdmYQY…GkKG` |
| fingerprint | sha256[:12] `fb991ab47d90` |
| **UI display name** | **`Adaption buggy`** ← how the owner finds the exact row |
| route | HF → Settings → Access Tokens → the fine-grained entry named *Adaption buggy* |
| status | **STILL LIVE** — read-only `whoami` → HTTP 200, role `fineGrained` |
| copies on disk | `~/.env.autoscientist`, `~/.claude/history.jsonl` (no log deleted) |

Nothing was printed, exported, copied or written back.
