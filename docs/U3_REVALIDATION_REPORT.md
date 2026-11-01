# U3 revalidation — devnode surface — 2026-10-24

Supersedes the endpoint-discovery half of `U3_PROBE_REPORT.md`. The earlier 502
was `api.telegraphprotocol.com` — the **wrong host**. The documented live surface
is `devnode.telegraphprotocol.com`, and it is up.

**Phases A–C executed. No payment attempted. Hard spend gate reached (Phase D).**

Evidence: `docs/u3-evidence/revalidation-20261024T232221Z/` (raw headers, decoded
challenge, catalogue summary; the 2.9 MB miner list and 12 MB OpenAPI are gzipped
with their uncompressed sha256 recorded alongside).

---

## U3 REVALIDATION

- **documented node:** `https://devnode.telegraphprotocol.com` (DNS → Cloudflare
  `2606:4700:3034::6815:3fc4`, `…3033::ac43:abb9`). Context: git
  `ca646d4`, node v22.23.3 / npm 10.9.9, curl 8.5.0.

- **discovery status:** LIVE.
  - `GET /api/miners` → **HTTP 200**, 2,896,707 bytes, `application/json`,
    sha256 `4d58a58a…`. A JSON array of **1918 miners**.
  - `GET /miner-dispatcher/openapi.json` → **HTTP 200**, 12,209,513 bytes,
    sha256 `f43fa9b3…`. OpenAPI 3.0.3, "Telegraph Intelligence Network API",
    server `…/miner-dispatcher`, **2244 paths**.

- **miner catalogue:** all 1918 `activation_status=active`; `protocol` = `generic`
  (1909), `bittensor` (7), `""` (2); `kind` = `miner` for all. `min_price_usdc` is
  **integer base units**, min `10000`, max `200000`. USDC has 6 decimals, so the
  floor is **0.01 USDC**. Live `/api/miners` is treated as authoritative over the
  documentation (no static miner ID assumed). Top intents: CRYPTO_PRICE (56),
  ONCHAIN_METRIC_VERIFY (35), VULNERABILITY_TRIAGE (35), … including
  CODE_GENERATION / CODE_REVIEW / SECURITY_REVIEW / LLM_OUTPUT_EVALUATION on the
  larger miners.

- **selected candidate miner:** **`901` "Telegraph Groq LPU Miner"**
  (slug `groq-llama31-instant-miner`). Intents `CHAT_COMPLETION`,
  `LANGUAGE_GENERATION`, `TEXT_GENERATION`. Chosen because it is at the cheapest
  tier, has the simplest required input (`messages` only), is OpenAI-shaped, and
  is Telegraph first-party. Live path (from the OpenAPI, authoritative):
  `POST https://devnode.telegraphprotocol.com/miner-dispatcher/v1/901/chat`,
  which documents exactly two responses: `200` ("Successful inference response")
  and `402` ("Payment required — submit x402 USDC payment and retry").
  *(Note: the documented `/engine/v1/ask/{miner_id}` route from the task text was
  not the live shape; the dispatcher routes per-miner as `/v1/{id}/{endpoint}`.)*

- **minimum advertised price:** `10000` base units = **0.01 USDC** (the challenge
  confirms this is "the on-chain committed minPriceUsdc floor").

- **unpaid x402 challenge:** `POST /v1/901/chat` with body
  `{"messages":[{"role":"user","content":"ping"}],"max_tokens":16,"stream":false}`
  and **no payment header** → **HTTP 402**, `content-length: 4` body `null`; the
  challenge is carried in the base64 `payment-required` header (x402 V2). Decoded
  (`phaseB-challenge.json`): two `accepts` entries (Base + Solana), `error`
  "Payment required", `resource.url` echoing the request URL, `x402Version: 2`.

- **payment network:** `eip155:84532` — **Base Sepolia (testnet)** — matches the
  hypothesis. (A second accept offers `solana:EtWTRABZ…`.)

- **asset:** `0x036CbD53842c5426634e7929541eC2318f3dCF7e` — Base Sepolia USDC —
  matches the hypothesis. `extra: {name: USDC, version: 2}`.

- **amount:** `10000` base units = **0.01 USDC**; `payTo`
  `0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8`; `scheme` `exact`;
  `maxTimeoutSeconds` 60.

- **Counterproof adapter compatibility:** **NOT yet supported — construction
  required, by design.** Verified on disk:
  - `src/counterproof/procurement/` contained only `base.py` + `mock.py`; there was
    **no live/Telegraph adapter** at that time (one now exists under
    `procurement/telegraph/`).
  - The reproduction engine executes **`PYTEST_FILE`** candidates
    (`candidate.payload_bytes` → `cp_candidate_test.py` → pytest). Miner 901
    returns chat prose (`output`/`confidence`/`reason`), **not** a runnable test.
    A live adapter must therefore either target a code-emitting intent
    (`CODE_GENERATION`/`CODE_REVIEW` exist on larger miners) or extract a pytest
    file from a chat response, then pass it through the existing
    preflight/validate/reproduce path.
  - **The binding question (U3's core) is now answered at the contract level:**
    the documented `200` response carries `output`/`confidence`/`reason`/`choices`
    /`usage` and **no receipt field**; `X-TELEGRAPH-RECEIPT`, `PAYMENT-RESPONSE`,
    and `signal_hash` appear **0 times** in the 12 MB OpenAPI. An x402 settlement
    receipt (the `PAYMENT-RESPONSE` header, a protocol feature) can at most prove a
    payment settled to `payTo`; nothing in the documented contract binds it to the
    bytes the miner returns. **Amendment 2's rule therefore stands and is
    reinforced:** Counterproof must bind the locally-captured response
    (headers + body) in its own digest; it may not treat a settlement receipt as
    evidence of delivered content. No code was weakened.

- **evidence path:** `docs/u3-evidence/revalidation-20261024T232221Z/`

- **git status:** HEAD `ca646d4`, clean except the new (untracked) evidence
  directory. **No source changed** by this probe.

## VERDICT

**READY_FOR_ONE_PAID_PROBE** — for the *protocol probe*, conditional on wallet
provisioning. Upstream is not blocked and the Counterproof code is not broken; the
only things between here and a single paid retry are a funded key and your
authorization.

**Exact maximum for ONE call:** **0.01 USDC** (10000 base units of Base Sepolia
USDC `0x036CbD…CF7e`) to `payTo 0x5a2324aA…87ff8`, plus Base Sepolia **testnet gas**
(a few hundred gwei of Sepolia ETH). Because this is **testnet**, the real-money
cost is **≈ $0** — both the USDC and the gas are free from faucets. Budget ceiling
to authorize: **≤ 0.01 testnet USDC + ≤ 0.001 Sepolia ETH gas, one call, one time.**

### Preconditions before any spend (I cannot satisfy these myself, and will not)

1. **A dedicated Base Sepolia wallet + private key, provisioned by you**, funded
   with testnet USDC + a little Sepolia ETH. None exists in this workspace. I will
   **not** reuse `POC004_PK` (the Venice FINDING-004 key) or any other unrelated
   key, will not print any key, and will not put a key in shell history.
2. **Explicit authorization to make the one paid call** at the ceiling above.
3. A decision on *how* the paid probe runs. It does **not** require the (unbuilt)
   Counterproof adapter — I would run it as a minimal standalone x402 `exact`-EVM
   client (EIP-3009 `transferWithAuthorization` signed for exactly 10000 units,
   `validBefore` within the 60 s window), capture the full paid response
   (status + all headers incl. any `PAYMENT-RESPONSE` + body) atomically and hash
   it, and record whether a Telegraph receipt / `signal_hash` actually appears at
   runtime. That observation is the last open piece of U3.

### What the paid probe will and will not settle

- **Will:** confirm that paying 0.01 testnet USDC flips 402 → 200, and reveal the
  *runtime* response shape — specifically whether a settlement receipt and/or a
  Telegraph `signal_hash` are emitted (neither is in the documented contract).
- **Will not:** by itself make Counterproof production-ready. The live procurement
  adapter, the chat-prose → PYTEST_FILE extraction, and the client-side
  response-binding record all remain to be **built** in Phase 2. This revalidation
  does not change any Counterproof source.

I am holding here. Tell me how you want to proceed on the wallet, and whether to
run the single paid probe once a key is in place.
