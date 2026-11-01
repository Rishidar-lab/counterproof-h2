# U3 live-probe attempt — 2026-10-24

> **SUPERSEDED (endpoint discovery) — 2026-10-24.** The 502s below were against
> `api.telegraphprotocol.com`, the **wrong host**. The live documented surface is
> `devnode.telegraphprotocol.com`, which is **up**: discovery returns 200 and an
> unpaid x402 **402 challenge** was captured (Base Sepolia USDC, 0.01, scheme
> `exact`). See `U3_REVALIDATION_REPORT.md`. The **protocol-level** findings below
> (receipt proves payment, not delivered bytes; binding must be client-side) remain
> correct and are reinforced by the revalidation.


**U3:** does the real Telegraph/x402 surface expose a per-call receipt/signal
identifier, or a verifiable nonce relationship, that binds a specific *call* to a
specific *payment*?

## Status: **U3 NOT RESOLVED — blocked upstream**

The live probe **could not be executed**. Not for want of trying: the counterparty
API is not serving. No payment was attempted and no USDC was spent (there was
nothing to spend it on).

What *was* resolved, at zero cost, is the **protocol-level** half of the question,
which is reusable whenever Telegraph comes up. See §3 — it includes a negative
result that changes the Phase-2 design.

---

## 1. Ground rules observed

- Every request was an **unauthenticated read-only GET**. No payment, no signing,
  no credentials used.
- No Telegraph account or endpoint exists in this workspace (searched: no path,
  config, or doc named `telegraph`; `~/.config/telegraph` and `~/.config/x402`
  absent).
- The only wallet key present is `POC004_PK` in
  `~/.config/wallet-test/credentials.env`, which belongs to the **Venice bug-bounty
  FINDING-004 PoC**. It was **not** used. A key provisioned for one engagement is
  not repurposed to buy things on a marketplace.
- Nothing was mocked, simulated, or inferred into an evidence file.

## 2. Blocker evidence

Raw capture with UTC timestamps: `docs/u3-evidence/telegraph-probe.txt`.

| Target | Result |
|---|---|
| `https://api.telegraphprotocol.com/` | **HTTP 502** |
| `https://api.telegraphprotocol.com/health` | **HTTP 502** |
| `https://api.telegraphprotocol.com/openapi.json` | **HTTP 502** |
| `https://api.telegraphprotocol.com/v1/` | **HTTP 502** |
| `https://docs.telegraphprotocol.com/` | HTTP 307 → Next.js `not-found` chunk, title "Telegraph Docs", no published content at root |
| `https://telegraphprotocol.com/` | HTTP 200 (marketing SPA, 235 KB) |

`api.telegraphprotocol.com` resolves to Cloudflare addresses
(`2606:4700:3034::6815:3fc4`, `2606:4700:3033::ac43:abb9`) and Cloudflare answers,
but **every path returns 502 Bad Gateway** — the origin behind the proxy is not
serving.

**The consequence that matters:** in x402 the payment challenge is delivered as a
free `402` response *before* any money moves. That makes the cheapest and most
informative probe stage a zero-cost one. Here even that is impossible — **no 402
challenge is obtainable**, so the payment requirements cannot be inspected at any
price.

Telegraph Protocol itself is real (whitepaper at `telegraphprotocol.com`:
Miners supply inference, Validators grade them, Agents consume; deployed on Base;
"x402 payment interface and Port Contracts"). But the whitepaper describes an
architecture, not an operational API, and no API contract is published.

## 3. What the probe DID establish (protocol level)

From the authoritative x402 docs, fetched as raw markdown (saved under
`docs/u3-evidence/`, not summarized):

**A per-call receipt identifier exists.** `x402-facilitator.md`:

> `Resource server` returns a response to the `Client` with a `PAYMENT-RESPONSE`
> header containing the `Settlement Response` as Base64-encoded JSON. On success,
> this is a `200 OK` with the requested resource.

> The `SettlementResponse` carries the broadcast transaction hash in `transaction`
> and the network in `network`, so callers can reconcile on chain before deciding
> whether to retry.

So the same HTTP response carries **both** the purchased resource **and** an
on-chain transaction hash. That is a genuine call↔payment artifact.

**But it does not bind payment to the delivered bytes.** Two findings:

1. The settlement dedupe is keyed to the *payment payload*, not the response body:
   > the facilitator mechanism checks a `PendingSettlementStore` for the broadcast
   > transaction hash **keyed to the payment payload**.
2. **No nonce primitive appears anywhere in the published core docs.** Verified by
   exhaustive grep over 674 lines of the `exact` scheme spec plus `facilitator`
   and `http-402`: zero occurrences of `nonce`, `replay`, `validAfter`,
   `validBefore`, `salt`, `digest`, `commitment`, `resourceHash`.

### The design consequence

> An x402 receipt can prove *that a payment settled on-chain for a call to that
> server*. It cannot, by itself, prove *which bytes came back*.

Therefore the payload↔purchase binding **must be constructed client-side**:
Counterproof would have to capture the full HTTP response — `PAYMENT-RESPONSE`
header and body together — as one atomic artifact and hash it at the moment of
receipt. Its trustworthiness then rests on Counterproof's own capture, **not** on
any provider signature. There is no protocol primitive to delegate it to.

This is exactly the gap the Phase-1 report listed as "decide how a payload is
bound to a purchase". It is now established *why* it cannot be outsourced.

### Scope limit on this finding

`schemes/exact.md` is SDK-usage documentation (TypeScript/Python examples and the
`authorization` vs `upfront` flow ordering), **not** a wire-format type reference.
I did not locate a page enumerating the signed authorization fields, so I make no
claim about whether the resource URL is part of the signed payload. Settling that
needs either the type reference or a live `402` challenge — and the latter is
unobtainable while the API is 502.

## 4. External security finding (relevant, provenance flagged)

Search results report that on 2026-10-22 a flaw was disclosed in the x402 SDKs
whereby an agent could sign a payment for its **full token balance** if a
malicious API requested it, affecting agents that sign automatically without
spending limits (thehackernews.com). **I have not independently verified this**
and it is recorded here as a lead, not a fact.

It does not need to be verified to be actionable: Counterproof would be precisely
such an auto-paying agent. **Hard spend ceilings are a precondition for any live
procurement**, independent of this report.

## 5. Disposition — no code was changed

Amendment 2 instructed: if the real API does not expose a per-call
receipt/signal identifier or a verifiable nonce relationship matching the spec,
mark that verifier branch unsupported and fail closed.

That is **already the implemented behaviour** and remains correct:

- `procurement/` contained no live adapter *at that probe*; it now holds
  `procurement/telegraph/`, and `mock` is the offline fixture adapter.
- `policy/verdict.py` HOLDs with `PROCUREMENT_LIVE_UNSUPPORTED` if procurement is
  ever reported live.
- `verify/bundle.py` fails closed with `LIVE_UNSUPPORTED` /
  `RECEIPT_UNVERIFIABLE` / `LIVE_PURCHASE_UNVERIFIABLE`, and cannot emit a live
  classification.

The probe produced **no new capability to enable**, so nothing was implemented.
Writing receipt-verification code against a shape nobody has observed is the
specific thing Amendment 2 forbids.

## 6. What is needed to actually run this probe

In rough order of blocking power:

1. **A serving Telegraph API.** Today it is 502 on every path. Nothing downstream
   is testable until the origin is up. Worth asking the Telegraph operators
   directly whether a public or testnet endpoint exists.
2. **A published API contract** (OpenAPI/docs) or a reachable endpoint that will
   emit a `402` — that alone resolves most of U3 for free.
3. **An account / API identity**, if Telegraph gates the 402 behind one.
4. **A funded wallet dedicated to this purpose** — Base + USDC, with a hard spend
   ceiling, and *not* the Venice PoC key. Only needed for the final paid stage.
5. **Explicit operator authorization for the first paid call**, with the ceiling
   stated. I will not spend on my own initiative.

A testnet (Base Sepolia) path, if Telegraph offers one, would resolve the paid
stage at zero real cost and should be preferred.

## 7. Evidence manifest

| File | sha256 (first 16) |
|---|---|
| `u3-evidence/telegraph-probe.txt` | `5b385500f3b8ae16` |
| `u3-evidence/x402-facilitator.md` | `55532931f0112f98` |
| `u3-evidence/x402-http-402.md` | `fc23efb4b780b6f1` |
| `u3-evidence/x402-scheme-exact.md` | `e98440de23c3aa5d` |

Sources: [x402 HTTP 402](https://docs.x402.org/core-concepts/http-402),
[x402 facilitator](https://docs.x402.org/core-concepts/facilitator),
[x402 exact scheme](https://docs.x402.org/schemes/exact),
[Telegraph Protocol whitepaper](https://telegraphprotocol.com/Whitepapers%20-%20Telegraph%20Protocol.pdf),
[x402 SDK flaw report](https://thehackernews.com/2026/10/critical-x402-sdk-flaw-could-let.html).
