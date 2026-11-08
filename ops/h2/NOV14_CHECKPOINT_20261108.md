# NOV 14 CHECKPOINT — Counterproof (Apps & Agents, Telegraph Hackathon Season II)

**Prepared:** 2026-11-08 (UTC) · **Milestone:** 2026-11-14 · **Deadline:** 2026-12-01 23:59 UTC
**Status: content ready. NOT posted (needs an authenticated account). Nothing submitted.**

Rules §03, verbatim: *"Show your first working Telegraph intelligence request or purchase, an
attempt, or what is blocking you. This is a progress check, not a submission deadline or a
disqualification rule."* There is no milestone form; the channel is the community.

Reachability: **the bar is already exceeded.** One purchase is settled and chain-reconfirmed, and the
second attempt now reaches a genuine, reproducible 402. Below is exactly what is real.

---

## 1. What was built

Counterproof — a **merge gate for purchased intelligence**. It buys an adversarial test rather than
an opinion, then independently reproduces what it bought before allowing an irreversible action, and
fails closed. Architecture: discovery → x402 402 → spend policy → EIP-3009 sign → paid request →
response hashed client-side → response parsed into one constrained action (fenced pytest only, no
model, no network) → sandboxed BASE/HEAD differential replay → `ACCEPT / HOLD / REJECT`.

## 2. What actually executed

| Execution | Reality |
|---|---|
| **Purchase #1 — settled, in-window, chain-proven** | 2026-11-01T00:07:24Z, tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`, block 12037311, 10000 atomic, provider 5530, gas 0 via EIP-3009. Re-verified this pass against a public RPC → `INDEPENDENTLY_CONFIRMED`, every field reproduced, `finalized_head`. |
| **Purchase #2 — NOT made yet** | Fully preflighted, not executed. Blocked on 8000 atomic of test token. |
| Live unpaid requests | Reproducible on demand; three captured 2026-11-08, each a real server 402 |
| Gate on the working branch | `ruff`/format/`mypy --strict` clean; `pytest` 838 passed / 0 failed / 17 skipped, exit 0 (skips = bubblewrap lane unavailable *inside the harness sandbox*, not a code defect) |
| Reviewer one-command demo | `./scripts/judge_demo.sh` — 9 s, offline, $0, all four gate outcomes |

**Not claimed:** purchase #2 has not happened. No ACCEPT/REJECT has ever come from *paid* input.

## 3. Network and Intent

| | |
|---|---|
| Network | **Ethereum Sepolia testnet**, `eip155:11155111` (no mainnet) |
| Asset | test token `0xcc194e1a843B658526D0D5C431f670028582Ae17`, 6 dp, symbol "USDC" — **not Circle USDC** |
| Provider | `5530` "Telegraph Verity Intelligence" (slug `telegraph-verity-intelligence`) |
| Intent requested in the pending purchase | `CODE_PATCH_VERIFY_GENERAL` (5530 supports it; 24 live providers carry it) |
| Intent of the settled purchase | bound `SECURITY_REVIEW_GENERAL`; transmitted `SECURITY_REVIEW` |
| Rail | x402 `exact` / EIP-3009 `TransferWithAuthorization`; payer gas 0 |
| Real money | **$0.00** — testnet token |

## 4. Observed HTTP response (raw, this pass)

```
POST https://devnode.telegraphprotocol.com/miner-dispatcher/v1/5530/v1/intent
     {"intent":"CODE_PATCH_VERIFY_GENERAL","input":{"code":"fn add(a: u64, b: u64) -> u64 { a + b }"}}
→ HTTP 402   body: null   x-request-id: 20261108164102.833   cf-ray: …-SIN
  payment-required (base64, decoded):
  {"x402Version":2,"error":"Payment required",
   "resource":{"url":"…/miner-dispatcher/v1/5530/v1/intent","mimeType":"application/json",
               "description":"…Price is the on-chain committed minPriceUsdc floor…"},
   "accepts":[{"scheme":"exact","network":"eip155:11155111",
               "asset":"0xcc194e1a843B658526D0D5C431f670028582Ae17","amount":"10000",
               "payTo":"0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b",
               "maxTimeoutSeconds":60,"extra":{"name":"USD Coin","version":"2"}}]}
```

Independently strengthened: the token's on-chain `DOMAIN_SEPARATOR()`
(`0xf71b96bf…5032`) **exactly equals** the EIP-712 domain recomputed from the challenge's
`extra` + chain 11155111 + token address. So the 402 is genuine and a signature will validate.

## 5. Verified tests

| Claim | Evidence |
|---|---|
| 838 passed / 0 failed / 17 skipped, exit 0 | measured this pass on the branch |
| All four gate outcomes | `judge_demo.sh` PASS, exit 0 |
| Settlement real | `make verify-onchain` → `INDEPENDENTLY_CONFIRMED` |
| Published reviewer bundle byte-identical | sha256 `468a7337…89a4`, downloaded from the live Space, `git bundle verify` complete |
| The pending purchase's plumbing | `./scripts/h2_purchase.sh` preflight, live, exit 0 |

## 6. Cost / funding blocker

Buyer `0xeA426bDBfA2f10f95E56199C0360eBF254285254` holds **2000 atomic**; every live provider's floor
is **10000** → **shortfall 8000 atomic**. Real cost **$0.00**. Native ETH is 0 and irrelevant
(EIP-3009 is gasless). The blocker is one faucet step plus the documented mint — **not money**.

## 7. GitHub eligibility blocker

Rules §05-06 requires starring `github.com/telegraphprotocol/bounties` and §08-01 requires **the
GitHub username that starred it**. The repo is fine (200, public). The entrant's account
`github.com/Rishidar-lab` is **404** (HTML *and* API) and its local `gh` token is invalid.
`…/stargazers` 404s logged out and the stargazers API needs auth, so the star is currently
**unverifiable**. Inquiry drafted: `ops/h2/ORGANIZER_INQUIRY_GITHUB_20261108.md`.

## 8. Exact next step to complete a qualifying purchase

```bash
# 1. fund (human, free): mint test USDC to the buyer — the docs say "anyone can mint it"
#    any funded Sepolia key may send this; the buyer needs no ETH
cast send 0xcc194e1a843B658526D0D5C431f670028582Ae17 "mint(address,uint256)" \
  0xeA426bDBfA2f10f95E56199C0360eBF254285254 30000000 \
  --rpc-url https://ethereum-sepolia-rpc.publicnode.com --private-key $FUNDED_KEY
# (Sepolia ETH, if needed, from the pk910 PoW faucet — no login, no captcha)

# 2. release ONE payment (approval required)
cd ~/counterproof
./scripts/h2_purchase.sh                 # preflight, free — prints the approval decision
./scripts/h2_purchase.sh --live --epoch h2-followup-1
```

Expected: a settled 10000-atomic testnet tx, a captured provider response, a `verify-job`-clean
bundle, and a gate verdict of ACCEPT/REJECT/HOLD — **published exactly as it comes out, including a
second HOLD.**
