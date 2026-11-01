# H2 qualifying run — `coord-cf847643ea71044b`

**Status: sealed, complete, and frozen.** One qualifying purchase occurred inside the event
window. The payment settled under policy. The purchased intelligence was delivered but was not
executable, so the independently computed verification verdict is `INCONCLUSIVE`. No second
qualifying payment has occurred.

| Field | Value |
|---|---|
| Coordination id | `coord-cf847643ea71044b` |
| Job id | `job-437fbb632bfb2ff5` |
| Acquisition epoch | `h2-qualifying-1` |
| UTC execution window | `2026-11-01T00:07:01Z` … `2026-11-01T00:07:54Z` |
| Paid submission | `2026-11-01T00:07:42Z` (one submission, HTTP 200, 939 bytes) |
| Event window | `2026-11-01T00:00:00Z` … `2026-12-01T23:59:59Z`; label `IN_EVENT_WINDOW` |
| Network | `eip155:11155111` — Ethereum Sepolia, **testnet**; test USDC `0xcc194e1a…` |
| Payment status | **`CONFIRMED`** under policy `DEPTH_2`, block `12037311`, 2 confirmations |
| Settlement tx | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` |
| Buyer / authorizer | `0xeA426bDBfA2f10f95E56199C0360eBF254285254` (0 ETH — the facilitator pays gas) |
| Payee | `0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b` |
| Purchase id | `sha256:d754754d9b4c43dfc44b9c50dbff7d15defe7a38808bf560f75a28cfd9024770` |
| Intent hash (binding root) | `sha256:0e335d02f06e89054b22f1deb879dd9f1292515070979719d5270cd124e9a35e` |
| Authorization fingerprint | `sha256:5bb71bb03467f0581269c2a519aea73ec55faf2f851ba347eed5da1a5532f2d6` |
| Ledger reference | `evidence/ledger/payments.sqlite3`, epoch `h2-qualifying-1`, `reserved=10000 consumed=10000`; one `SETTLED` row (`sha256:d754754d…`), `events ok: True` |
| Provider | Telegraph Verity Intelligence — routing id **`5530`**, registration id **`4831`** |
| Requested intent | **`SECURITY_REVIEW_GENERAL`** |
| Provider execution intent | **`SECURITY_REVIEW`** (`provider_request.json#/payload/intent`, echoed at `provider_response.json#/result/intent`) |
| Telegraph routing intent | **`FACT_CHECK`** (`/engine/v1/signal/…`: `result.routing.intent`, `signal.intent_id`) |
| Receipt intent | **`FACT_CHECK`** (`payment_receipt_claims.json#/x_telegraph_receipt/decoded/intent`) |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| Manifest self-hash | `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725` |
| Git commit on the bundle | `a43f54bb57b426dfedb10cd781e45a4ee67edf88` |
| Local verification result | `{"ran": false, "reason": "no executable intelligence"}` |
| Final verdict | **`INCONCLUSIVE`** about the purchased intelligence · patch effect `NO_EFFECT` |
| Provenance warning | **`TELEGRAPH_INTENT_METADATA_DIVERGENCE`** (non-fatal, see the provenance note) |
| Evidence directory | `evidence/coordination/coord-cf847643ea71044b/` |

## What happened, in order

1. `00:07:01Z` — coordination created under `COORDINATION_INTENT` with
   `purpose=QUALIFYING`, `intent=SECURITY_REVIEW_GENERAL`, one purchase maximum, 10 000-atomic
   per-call ceiling.
2. `00:07:08Z` — 21 providers considered; `5530` is the only one with a native
   `verity_intent_v1` mapper. Intent frozen and hashed (`sha256:0e335d02…`).
3. `00:07:09Z` — live 402 captured: 10 000 atomic test USDC to the pinned payee.
4. `00:07:11Z` — 13 preflight bindings hold; budget reserved; EIP-3009 authorization signed.
5. `00:07:42Z` — exactly one submission, HTTP 200. Attempt was committed before the socket write.
6. `00:07:52Z`–`00:07:54Z` — a **separate** observer found `authorizationState = true`, a
   finalized receipt with matching `AuthorizationUsed` + `Transfer` logs, and confirmed under
   `DEPTH_2`. `observer_is_not_the_submitter: true`.
7. `00:07:54Z` — the response was classified `NO_TEST`: a static heuristic scan, zero fenced
   Python blocks, provider verdict `uncertain`, confidence `0.55`. Nothing local ran.
8. `00:07:54Z` — reconciliation: `PARTIAL_AUTONOMY`, zero mismatches, payment `CONFIRMED`,
   verdict `INCONCLUSIVE`. Evidence sealed; sentinel written.

## The two identifiers are not a conflict

`5530` is the API/YAML routing identifier the acquisition actually used (`quote.json`,
`provider_response.json#/miner_id`, `provider_selection.json`). `4831` is the registration
identifier carried by the Telegraph receipt claim. Both namespaces are preserved verbatim and
modelled separately; they are not treated as automatically conflicting. Shared settlement
bindings (same `tx_hash`, payer, amount and Telegraph intent) are what let them describe one
provider.

## Verification

```bash
cd /home/parzival/counterproof

# 28/28 artifact hashes and the verdict recompute; findings: none
counterproof verify-job evidence/coordination/coord-cf847643ea71044b

# provenance model, including a sealed-bundle drift check (findings: none)
counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json \
  --check

# hashes of the additive provenance overlay itself
cd evidence/coordination/coord-cf847643ea71044b-provenance && sha256sum -c hashes.sha256

# accounting: epoch reserved/consumed, events intact, exactly one SETTLED purchase
counterproof ledger
```

### Note on `sha256sum -c hashes.sha256` in the sealed bundle

The sealed `hashes.sha256` lists the manifest's **self-hash**, which is computed over the manifest
*without* its own `manifest_sha256` field. A plain `sha256sum -c` therefore reports
`manifest.json: FAILED` while all 28 artifact lines pass. That is the documented construction, not
corruption; `verify-job` recomputes the self-hash the same way and passes. The same convention is
used at `evidence/h2/20261031T223702Z-job-6796108b77af8bbd`.

## Boundaries

- Testnet only. Test USDC; no production revenue.
- The verdict is about the **purchased intelligence**, not the patch. `INCONCLUSIVE` means the
  bought answer could not be executed, not that the patch is safe.
- One provider, one chain, one asset, small N. Provider *diversity* is not claimed.
- Settlement `CONFIRMED` is `CONFIRMED_UNDER_POLICY`; irreversibility is not claimed.
