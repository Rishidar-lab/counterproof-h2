# Mainnet readiness — an actual gap analysis

Telegraph mainnet is planned for **January 2027** and the hackathon's own framing is "same contracts,
same settlement path, same proof format, so nothing you build is rewritten later" `[Ref 2]`. So
"mainnet readiness" here means: **what specifically changes, how big is the change, and what can
break.** It is not "change the chain id".

Legend for the classification column:
`CONFIGURATION ONLY` · `MINOR ENGINEERING` · `SUBSTANTIAL ENGINEERING` · `OPERATIONAL` ·
`SECURITY REVIEW REQUIRED` · `NOT YET PROVEN`

| # | Component | Testnet state today | Mainnet change | Code change? | Operational change? | Classification | Risk if skipped |
|---|---|---|---|---|---|---|---|
| 1 | Contracts | none of our own; Telegraph's Diamond + USDC are external | none (we deploy nothing) | no | no | `CONFIGURATION ONLY` | low |
| 2 | Chain id | `eip155:11155111` pinned | new pin in a new profile file | no | no | `CONFIGURATION ONLY` | wrong-chain signature; `chain_id == CAIP-2` consistency check already catches it |
| 3 | Token address | test USDC pinned, `DOMAIN_SEPARATOR()` verified on chain | mainnet USDC address + re-verify separator | no | one-time verify | `CONFIGURATION ONLY` + `SECURITY REVIEW REQUIRED` (the verify) | signatures valid on the wrong token contract |
| 4 | EIP-712 domain | `USD Coin` / `2`, matched to on-chain separator | re-confirm against mainnet USDC | no | one-time verify | `CONFIGURATION ONLY` | signatures that recover but do not settle |
| 5 | Payee | node payee pinned; drift is a STOP | re-pin from the first real 402 | no | yes (observe first) | `CONFIGURATION ONLY` (pin) · `OPERATIONAL` (observation) | paying the wrong address — literal loss |
| 6 | Price source | floor `10000`; ceiling hardcoded `0.01` | mainnet floor × **demand multiplier** can exceed a hardcoded ceiling | **yes** | yes | `MINOR ENGINEERING` | a `0.01` ceiling silently rejects every busy-period quote — you stop buying, loudly but too late |
| 7 | Provider discovery | live `/api/miners`, 1 876 providers, bytes hashed | same endpoint; selection must tolerate a much larger set | no | yes | `CONFIGURATION ONLY` | low — selection is already catalogue-driven, not hardcoded |
| 8 | Provider diversity | 1 provider used; policy HIGH wants 2 | pick a second mapped provider | no | yes | `NOT YET PROVEN` | single-provider correlation on the semantic gap |
| 9 | Authorization | EIP-3009 `exact`, locally recovered, nonce UNIQUE | unchanged | no | no | `CONFIGURATION ONLY` | low |
| 10 | Escrow rail | parsed and recorded, **never signed** | adopt to cut facilitator latency and per-request settlement | **yes** (a second payer path, EIP-191 `X-PAYMENT`) | yes | `SUBSTANTIAL ENGINEERING` | not a blocker, but the per-call on-chain cost stays |
| 11 | Wallet / key custody | plain `0600` key file, human-created | KMS or session key; possibly per-job keys | minor | **yes** | `OPERATIONAL` + `SECURITY REVIEW REQUIRED` | key compromise = unbounded wallet loss outside the ceilings reached so far |
| 12 | Spend policy ceilings | `0.01` / `0.10` USDC | real-money ceilings, per-team and per-day budgets | minor | yes | `SECURITY REVIEW REQUIRED` | the ceilings are testnet-shaped; `0.10` epoch cap is an arbitrary number |
| 13 | Gas | buyer needs **none** on `exact`; sponsor mint 42 342 gas | sponsor must hold real ETH | no | yes | `OPERATIONAL` | funding ladder stalls before the first purchase |
| 14 | Facilitator | trusted third party submits | unchanged, but now with value | no | yes (monitor) | `OPERATIONAL` | a facilitator outage looks like our own failure; classify correctly |
| 15 | Finality policy | explicit `DEPTH_2`; `finalized` tag ≈13 min behind | per-chain policy; mainnet finality semantics are stronger and slower | minor | yes | `MINOR ENGINEERING` | treating mainnet depth as safer than it is |
| 16 | Reorg handling | fixture-tested; **no real reorg observed** | expect real reorgs | no | yes | `NOT YET PROVEN` | a demoted record is handled; a *reorg during a purchase* is untested |
| 17 | RPC redundancy | one pinned public RPC | multi-RPC quorum read; per-RPC timeout and fallback | **yes** | yes | `MINOR ENGINEERING` | one unavailable RPC stalls observation; single point of lie |
| 18 | Concurrency | **one coordinator per wallet/ledger**; SQLite single-writer | multi-job concurrency, per-job ledgers or a real queue | **yes** | yes | `SUBSTANTIAL ENGINEERING` | two jobs on one wallet can serialise or conflict |
| 19 | Secrets in ops | key file, path in config | secrets manager, rotation, redaction in logs | minor | yes | `OPERATIONAL` | accidental key log |
| 20 | Observability | none beyond `doctor` and the journal | metrics, alerting, dashboards | **yes** | yes | `OPERATIONAL` (currently thin) | you learn about a stall from a bundle, not a page |
| 21 | Rate limits | provider-level, not modelled | model 429/503 with `X-RateLimit-*`, back off | minor | yes | `MINOR ENGINEERING` | retry logic is currently *deliberately absent*; at volume it must exist without breaking at-most-once |
| 22 | Recovery | reconcile-first, bounded re-observe, log scan | multi-RPC + durable cursor for the log scan | minor | yes | `MINOR ENGINEERING` | the strongest property depends on an RPC that may be down |
| 23 | Evidence storage | local filesystem, write-once, ~128 KiB/bundle | durable object store + externally retained root | minor | yes | `OPERATIONAL` | content addressing proves consistency, not that execution happened |
| 24 | Sandbox / target support | Docker + bubblewrap; `pytest` Python targets only; no runtime installs | multi-language, dependency install, image supply chain | **yes** | yes | `SUBSTANTIAL ENGINEERING` | principal limitation on who can use it at all |
| 25 | Audit / assurance | none; only self-adversarial tests | external review of sandbox + verifier | no | yes | `SECURITY REVIEW REQUIRED` | a boundary claim without an auditor |
| 26 | Licence | `LICENSE.PENDING`, no licence granted | resolve before commercial distribution | no | yes | `OPERATIONAL` | legal, blocking for adoption |
| 27 | Session keys / smart accounts | `SESSION_KEY_EXPERIMENT = DEFERRED`, plain key file | restricted session authority with chain/amount/expiry limits | **yes** | yes | `NOT YET PROVEN` | an untested design hypothesis, not a finding |

---

## What the H2 qualifying run changes in this table

It proves the complete autonomous lifecycle on a public testnet: discovery → binding → bounded
authorization → one submission → independent settlement observation → delivery capture →
reconciliation → sealing. For `x402 exact`, the end-to-end path is no longer unexercised.

It does **not** change any row above. Testnet success does not demonstrate mainnet token semantics,
real-money ceilings, custody, a second provider, concurrency, an external audit, durable storage, RPC
redundancy or production observability. The correct phrase is **testnet-demonstrated,
mainnet-shaped — not mainnet-ready**.

## Summary

**Migrates on configuration (0 code change):** contracts, chain id, token, EIP-712 domain, payee,
provider discovery, authorization, and — importantly — the buyer's *gas* position.

**Needs real engineering before mainnet:** price/ceiling coupling (6), the escrow rail (10),
concurrency (18), observability (20), RPC redundancy (17), rate limiting (21), multi-language target
support (24).

**Needs operational maturity, not code:** key custody, gas for the sponsor, monitoring, evidence
storage, licence, audit.

**Cannot be claimed yet:** provider diversity, reorg-in-the-wild, session keys, mainnet economics.

### The one-line honest answer

> The money path migrates by editing a profile. **The operational envelope around it does not** — and
> that, not the chain id, is what "mainnet readiness" should mean.

### Highest-value mainnet work, in order

1. Make the ceiling a *policy* derived from the challenge's demand multiplier, not a constant (6).
2. Add a second RPC and a bounded cursor for the `eth_getLogs` recovery path (17, 22).
3. Multi-provider selection so the HIGH tier's `min_provider_diversity: 2` is satisfiable (8).
4. Observability: counters and an alert when a purchase stalls (20).

`[Repo: docs/LIMITATIONS.md] [Repo: docs/SECURITY_MODEL.md] [Ref: live `/api/miners`, qualifying bundle, 2026-11-01]`
