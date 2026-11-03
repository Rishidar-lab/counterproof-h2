# Lane C — Evaluator contribution feasibility (C1)

**Assessed 2026-11-03 from the live Anjoman docs** (`anjoman.ai/docs/scoring/contribute-evaluation-data`
and `…/build-a-scoring-module`, fetched read-only; raw saved in session scratchpad). This is the
feasibility verdict only — **nothing is built or uploaded** (C2–C4 are gated, see below).

## Verdict: evaluation-DATA is FEASIBLE and well-aligned; WASM scoring-module is DEFER

Counterproof's differential methodology (a claim is real only if a test passes on BASE and fails on
HEAD, 3/3) is a legitimate, reproducible **labelling oracle** for a code/security review
preference pair — stronger than opinion. The docs' own example Intent is `CODE_REVIEW_GENERAL`,
which (with `SECURITY_REVIEW_GENERAL`, our bound Intent, 24 miners live) is a direct fit.

## Verified eval-pool schema (JSONL, one row per line)
```json
{"prompt":"Review this Go function for bugs: func div(a,b int) int { return a/b }",
 "chosen":"It panics when b is 0. Check b and return an error instead of dividing.",
 "rejected":"Looks fine, no issues.",
 "label_kind":"preference_pair",
 "provenance":{"source_kind":"human","source_url":"https://example.com/review/123"}}
```
- `prompt` required; `chosen`/`rejected` the better/worse answer; `label_kind:"preference_pair"`.
- **Provenance class is decisive:** a row with an `http(s)` `source_url` is **attested**; a row whose
  `source_kind` is `llm`/`synthetic`/`generated` is treated as **unverified even with a URL**.
- **Dedup:** first valid upload of a question (per Intent) keeps it; later identical ones are
  `duplicate`. Avoid near-duplicates and any hidden eval cases.
- **Response is not acceptance:** `{received, accepted, duplicate, rejected, errors[], curated,
  state_counts:{admitted, rejected, superseded, quarantine}}` — a 200 does not mean rows were admitted.

## Verified signed-upload protocol (EIP-191)
POST `…/submit?intent_id=<INTENT>&submitter=<your address>` with headers:
- `X-Evalpool-Signature`: EIP-191 `personal_sign` of the message below, 65-byte hex.
- `X-Evalpool-Nonce`: fresh, 8–128 chars, once per signer.
Signed message = exactly these 5 lines joined by `\n`, no trailing newline:
```
Telegraph eval-pool submission v1
intent_id: <INTENT>
body_sha256: <lowercase hex sha256 of the exact request body>
nonce: <the X-Evalpool-Nonce value>
chain_id: <the node's chain ID>
```
**Every row is credited to the signing address.** → the signer must be the registered **participant
wallet**, not the disposable x402 buyer.

## Why C2–C4 are gated (do not proceed without these)
1. **Participant wallet UNKNOWN.** `~/.secrets` holds the x402 buyer (`counterproof-h2.sepolia.key`)
   and a sponsor key — **no Anjoman participant key**. The brief forbids silently substituting
   wallets, and rows are credited to the signer. *Operator must confirm which wallet is the
   registered contributor identity.*
2. **The EIP-191 signature is human-gated** (brief §11: wallet signatures need explicit human
   confirmation). Jen can build the exact 5-line message + body sha256 and hand it over; the operator
   signs.
3. **Provenance honesty.** To be *attested*, rows need a genuine public `source_url` (a real
   CVE/advisory/public PR). If Counterproof *generates* the pair, `source_kind` must be
   `synthetic`/`llm` and the row is classified unverified — never mislabel generated as human.
4. **Quality over volume** (brief §7): start with a small, representative, test-verified batch and
   check actual admission; do not bulk-upload to inflate row count.

## Proposed small-batch plan (NOT executed)
- Pick 5–10 real, public, *verifiable* review cases (e.g. a published CVE patch or a public PR whose
  fix is known) → `source_url` = that public reference, `source_kind:"human"` (the human-authored
  source), with `chosen` = the review that names the real defect (Counterproof-reproducible) and
  `rejected` = a realistic miss.
- Validate schema locally, compute `body_sha256`, build the 5-line message.
- Hand the message to the operator for EIP-191 signing with the **confirmed participant wallet**;
  POST; record the full response `state_counts`. Honestly log accepted/duplicate/rejected/curated.

## WASM scoring module — DEFER (brief §9)
`rank_answer`/MiniLM modules are **retired** ("rejected straight away"). A new module needs on-chain
registration (keccak256 of the `.wasm`, `metaTxNonce`, the Diamond contract, gas) and a correct new
adapter kind. Only consider after the Apps & Agents entry is filed and eval-data has passed quality
checks; if the supported route is too costly/inapplicable, report that and do not register.
