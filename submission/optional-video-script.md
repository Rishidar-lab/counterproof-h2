# 3-minute demo script (official submission cut, 2–5 min band)

The Season II form asks for *"A 2–5 minute video or accessible equivalent showing the real input,
result, and Telegraph integration."* This script follows the Rules page's own flow:

> **Problem → Telegraph request → Intelligence and Provider evidence → Observed cost → Completed
> result → How to try it** `[Ref 1 §8]`

Record at 180 s ±15 s. Everything shown is a sealed artifact; no live purchase is needed.

**Pre-roll checklist** is in `LIVE_DEMO_CHECKLIST.md`.

---

## 0:00 – 0:20 · Problem

**Screen:** `evidence/demo/…/patch/patch.diff`; then the repo's own suite passing on both sides.

> "This is a small document service. Between these two commits a refactor replaces an explicit
> anonymous-write allow-list with a role lookup that defaults absent principals to *writer*. The
> repository's own suite passes four out of four on base **and** head. If your gate is the author's own
> tests — and it usually is — you see nothing."

## 0:20 – 0:40 · What Counterproof is

**Screen:** `figures/fig02_pipeline.png` for 6 s.

> "Counterproof does not ask a model whether this is safe. It buys a falsification hypothesis from an
> outside party on Telegraph and tries to reproduce it locally. Purchased intelligence is untrusted
> input: a hypothesis with a price tag, never a verdict."

## 0:40 – 1:20 · The real H2 request and purchase

**Screen:** `evidence/coordination/coord-cf847643ea71044b/provider_request.json` (scroll), then
`provider_selection.json`, then `quote.json`.

> "This is the actual qualifying payload from 1 November, inside the H2 window. The exact diff, the
> property the repository declared, and an output contract: return one fenced pytest that passes on
> base and fails on head. The repository is never uploaded.
>
> Twenty-one providers served this intent. Counterproof selected one deterministically — profile
> priority, price, then id — and recorded every rejection. It chose Telegraph Verity Intelligence,
> routing id 5530.
>
> The unpaid request returned HTTP 402. Chain, token, payee, EIP-712 domain, resource, amount and TTL
> were validated against a pinned profile before anything was signed."

## 1:20 – 1:50 · Observed cost, settlement, and the boundary

**Screen:** `SPEND_PANEL_SPEC.md` boundary rows, then `payment_observation.json` and
`settlement_proof.json`.

> "One cent per call, ten cents per epoch, one HTTP submission — enforced before a signature exists.
> The buyer needs no gas; a facilitator submits, so the buyer only signs an EIP-3009 authorization
> with a fresh ledger-unique nonce.
>
> The attempt marker is committed *before* the socket write. That ordering is why a lost response
> never becomes a second payment. This one settled under a named depth-2 policy at block 12037311.
> The same epoch is now consumed; a repeat is blocked with zero signing and zero spend."

## 1:50 – 2:20 · Intelligence — and why it is INCONCLUSIVE

**Screen:** `provider_response.json`, `provider_action.json`, `verification/result.json`.

> "The answer came back: 939 bytes, a static heuristic scan, no fenced code block. The provider's
> verdict and confidence are recorded and then ignored. The extractor returns `NO_TEST`. Nothing ran.
>
> So the verdict is **INCONCLUSIVE** — not CONFIRMED, not ERROR. The payment succeeded; the semantic
> claim did not become evidence. That is the product working."

## 2:20 – 2:45 · Provenance and evidence you can check

**Screen:** `provenance.json` intent layers, then `verify-job` with 28 artifacts and findings: none,
then the Sepolia tx.

> "The same call reports `SECURITY_REVIEW` from execution and `FACT_CHECK` from routing and receipt.
> Counterproof preserves all five intent layers and both identifier namespaces, and emits a non-fatal
> provenance warning. Nothing is normalised away and nothing changes the payment or the verdict.
>
> `verify-job` recomputes every hash and re-derives the verdict offline: 28 artifacts, findings none.
> Seven real testnet purchases, zero duplicates, two recovered from chain state without re-sending."

## 2:45 – 3:00 · How to try it, and the honest status

**Screen:** the four read-only commands, then an end card.

> "Four commands reproduce this with no secret and no network: the demo, the H2 bundle verification,
> the provenance inspection, and the 818-test suite.
>
> Honest status: testnet only, no production revenue, no external users yet. Everything you saw is
> real, and a stranger can re-verify it offline."

---

## Production notes

* **Resolution:** 1920×1080, terminal 120×34, ~15 pt monospace. Terminal only; no webcam.
* **Pacing:** hold 2 s on `INCONCLUSIVE`. It is the point, not a failure.
* **Never say** "the provider found nothing, so the patch is safe." It did not establish that.
* **Cut setup.** If a command takes >3 s, cut the wait and show the result.
* **Blur nothing** except a `cat` of the key. The address is fine.
* **Captions:** burn in the six flow labels as a corner tag so a judge can map video to rubric.
* **Fallback:** if anything live misbehaves, cut to the sealed bundle and say so. A sealed H2 run is
  more credible than a re-take.
