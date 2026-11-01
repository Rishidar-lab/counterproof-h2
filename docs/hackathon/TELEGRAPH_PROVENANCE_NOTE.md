# Telegraph provenance note — intent metadata divergence

**Status: non-fatal provenance warning, retained unchanged.** The qualifying payment succeeded;
the semantic verification result is `INCONCLUSIVE`. This note explains one metadata difference
without upgrading or downgrading either fact.

## What was observed

One qualifying acquisition (`coord-cf847643ea71044b`, epoch `h2-qualifying-1`) produced five
distinct intent layers. They are kept separate on purpose:

| Layer | Value | Raw source |
|---|---|---|
| Requested (Counterproof) | `SECURITY_REVIEW_GENERAL` | `run_context.json#/intent` |
| Quoted | `SECURITY_REVIEW_GENERAL` | `quote.json#/intent` |
| Provider execution | `SECURITY_REVIEW` | `provider_request.json#/payload/intent`; echoed at `provider_response.json#/result/intent` |
| Telegraph routing | `FACT_CHECK` | stored signal `result/routing/intent` (and `signal/intent_id`) |
| Receipt | `FACT_CHECK` | `payment_receipt_claims.json#/x_telegraph_receipt/decoded/intent` |

The direct provider request/result path and Telegraph's stored routing/receipt metadata therefore
name different intents for the same call. The requested family and the provider execution argument
also differ lexically (`SECURITY_REVIEW_GENERAL` → `SECURITY_REVIEW`), but that difference is the
profile's declared `verity_intent_v1` mapper, so it is not counted as divergence.

## How Counterproof models it

Counterproof observed a difference between Telegraph's stored routing/receipt Intent metadata and
the Intent represented in the direct provider request and execution result. The raw artifacts are
retained unchanged. Counterproof treats this as a provenance warning rather than inferring either
successful semantic verification or protocol failure.

The warning code is **`TELEGRAPH_INTENT_METADATA_DIVERGENCE`**. It is emitted by
`counterproof/coordination/provenance.py`, recorded as `severity: WARNING`,
`non_fatal: true`. It does **not**:

- invalidate payment settlement (`CONFIRMED` stays `CONFIRMED`);
- rewrite provider output;
- turn `INCONCLUSIVE` into `ERROR`;
- claim fraud;
- claim a protocol vulnerability.

The derived document copies payment status and the independently computed verdict through with
`modified_by_provenance: false`:

```json
"effects": {
  "payment_status":       {"value": "CONFIRMED",    "modified_by_provenance": false},
  "settlement_verdict":   {"value": "CONFIRMED_UNDER_POLICY", "modified_by_provenance": false},
  "verification_verdict": {"value": "INCONCLUSIVE", "modified_by_provenance": false}
}
```

## Two identifiers, two namespaces

The same call carries two provider identifiers:

| Namespace | Value | Where |
|---|---|---|
| API/YAML routing id | `5530` | quote, response envelope, selection, signal routing |
| Registration id | `4831` | receipt claim `x_telegraph_receipt.decoded.miner` |

They are modelled separately and are **not** treated as automatically conflicting. The conclusion
that both describe one provider rests on shared settlement bindings — the same `tx_hash`, payer,
amount and Telegraph intent value — not on an assumption that the namespaces are equivalent. The
raw strings stay strings; neither is normalised into the other.

## Why this is not (yet) called a Telegraph bug

The difference is observable and reproducible from the raw artifacts. What is **not** established
is the protocol's intended semantics: which intent a routing record is *defined* to carry, and
whether `FACT_CHECK` is a default, a category label, or a mis-tag. Without that external
confirmation, Counterproof records the divergence and names it a provenance warning.

## Reproduce

```bash
cd /home/parzival/counterproof
counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json \
  --check
```

The signal lookup is a free read-only `GET`; no second payment was made. Its exact response bytes
live in `evidence/coordination/coord-cf847643ea71044b-provenance/` and are hash-listed there.

## Related record

- `H2_QUALIFYING_RUN.md` — the run, its payment reference and its `INCONCLUSIVE` verdict.
- `evidence/coordination/coord-cf847643ea71044b-provenance/provenance.json` — the derived model.
- `tests/unit/test_provenance.py` — 14 tests, including immutability and no-second-payment.
