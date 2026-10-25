# Telegraph integration

Governing boundary: **Intelligence is purchased. Truth is reproduced.**

This document records the LIVE, observed Telegraph behaviour (not assumptions) and
where it differs from the published docs. All observations below were captured
with zero-payment, read-only probes. **No payment has ever been made.**

## Node and endpoints (observed live, 2026-10-25)

| | |
|---|---|
| Node | `https://devnode.telegraphprotocol.com` |
| Miner discovery | `GET /api/miners` → 200, **1918 active miners** |
| Machine-readable API | `GET /miner-dispatcher/openapi.json` → 200, 2244 paths |
| Direct miner route | `POST /miner-dispatcher/v1/{miner_id}/{endpoint}` (e.g. `/v1/901/chat`) → 402 |
| Engine (auto-routed) | `POST /engine/v1/ask` ("LLM-routed inference") → 402 |

## Two routing modes (Phase 3F)

- **DIRECT** — an explicit miner id + exact dispatcher route; reproducible provider
  selection; the Phase-2 behaviour. Default.
- **ENGINE** — express a falsification intent/query to `/engine/v1/ask`; Telegraph
  chooses the provider. Counterproof records only routing/result metadata the
  protocol actually returns; it fabricates none. The selected provider is **not**
  present in the 402 challenge and is therefore only knowable from a paid response
  (which this phase never fetches).

Both modes feed the identical downstream challenge → spend-policy → sign → (future)
reproduce path (`routing.py`).

## x402 challenge (observed)

x402 **V2**, `PAYMENT-REQUIRED` header, base64 JSON with `accepts[]`, `error`,
`resource`, `x402Version`. The eip155 `exact` accept observed for both DIRECT and
ENGINE:

- network `eip155:84532` (**Base Sepolia**, a testnet)
- asset `0x036CbD53842c5426634e7929541eC2318f3dCF7e` (Base Sepolia USDC)
- amount `10000` base units = **0.01 USDC**
- payTo `0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8`
- scheme `exact`, `extra = {name: USDC, version: 2}`

## Payment (x402 exact, EIP-3009)

The paid request uses the `PAYMENT-SIGNATURE` header carrying an EIP-3009
`TransferWithAuthorization` signed with EIP-712, per the authoritative
`x402-foundation` `scheme_exact_evm` spec. Counterproof's payer builds and
**locally verifies** this authorization (signature recovers to the signer; amount,
asset, recipient, bounded validity window, fresh nonce) and then STOPS — broadcast
is unimplemented. The signer key is read only from an environment variable or an
in-memory throwaway; it is never logged, serialized, or written to evidence.

## Code-relevant intents (favourable finding)

Telegraph exposes intents purpose-built for this use case, including
**`CODE_PATCH_VERIFY`** (16 miners), `CODE_REVIEW`, `SECURITY_REVIEW`,
`VULNERABILITY_TRIAGE`, and `LLM_OUTPUT_EVALUATION`. A `$0.01` `CODE_PATCH_VERIFY`
miner exists (`5530 Telegraph Verity Intelligence`).

## Live-vs-doc / assumption mismatches (recorded, not silently rewritten)

1. **Dispatcher routing vs. documented `/engine/v1/ask`.** The OpenAPI documents
   per-miner routes `/miner-dispatcher/v1/{id}/{endpoint}`; the Engine router lives
   at `/engine/v1/ask` and is absent from the OpenAPI `paths`. Both are live.
2. **A third, asset-less `escrow` accept.** The Engine 402 returns a third accept
   with `scheme: "escrow"` and **no `asset`** field. Counterproof's Phase-2 parser
   required `asset` on every accept and therefore rejected the whole Engine
   challenge. **Fixed in Phase 3:** the parser keeps such accepts (asset="") and the
   spend policy selects the supported `exact`+asset accept, ignoring the escrow
   sibling. The `escrow` scheme is recorded as observed-but-unsupported.
3. **Routing metadata is not in the challenge.** The Engine challenge exposes no
   provider/routing fields; such metadata (and any receipt / `signal_hash`) would
   appear only in a paid response. We do not invent it.
4. **A settlement receipt does not authenticate the response body.** As in Phase 2,
   the response bytes are bound solely by Counterproof's own local capture digest;
   see [EVIDENCE_MODEL.md](EVIDENCE_MODEL.md).

## The one future paid experiment

A single real paid probe needs: a dedicated, faucet-funded **Base Sepolia** key via
`--signer-env` (never a CLI arg; never a reused project key), explicit
authorization, and the broadcast step (deliberately unbuilt). One call costs
**0.01 testnet USDC ≈ $0**.
