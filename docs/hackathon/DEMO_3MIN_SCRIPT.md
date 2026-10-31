# 3-minute demo script (official submission cut, 2–5 min band)

The Season II submission form asks for *"A 2–5 minute video or accessible equivalent showing the real
input, result, and Telegraph integration."* This is the 3:00 version. The Rules page also gives an
explicit useful flow, which this script follows exactly:

> **Problem → Telegraph request → Intelligence and Provider evidence → Observed cost → Completed
> result → How to try it** `[Ref 1 §8]`

Record at 180 s ±15 s. Use `DEMO_60SEC_SCRIPT.md` beats verbatim for 0:00–0:40 if you want a shorter
social cut.

**Pre-roll checklist** is in `LIVE_DEMO_CHECKLIST.md`.

---

## 0:00 – 0:20 · Problem (beats 1)

**Screen:** `evidence/demo/…/patch/patch.diff`; then the repo's own suite passing on both sides.

> "This is a small document service. Between these two commits, a refactor replaces an explicit
> anonymous-write allow-list with a role-table lookup that defaults absent principals to *writer*.
> The repository's own test suite passes four out of four on base **and** on head. If your gate is the
> author's own tests — and it usually is — you see nothing.
>
> The patch already passed CI. The open question is whether a failure mode exists that the author's
> own tests cannot see."

## 0:20 – 0:40 · What Counterproof is (beat 2 setup)

**Screen:** the architecture figure (`figures/fig02_pipeline.png`) for 6 s.

> "Counterproof does not ask a model whether this is safe. It buys a **falsification hypothesis** from
> an outside party on Telegraph, and then reproduces it locally. Purchased intelligence is treated as
> untrusted input — a hypothesis with a price tag, not a verdict."

## 0:40 – 1:20 · Telegraph request (beat 2)

**Screen:** `telegraph/brief.txt` (scroll two screens), then the selection record, then the decoded
402 with `amount`, `payTo`, `network`, `extra`.

> "This is the entire payload. The exact diff, and the property the repository itself declared:
> anonymous or unknown principals must never be able to write. The repository is never uploaded —
> only this brief crosses the network.
>
> Telegraph's live catalogue returns eighteen hundred active providers. Twenty-one of them serve
> `SECURITY_REVIEW_GENERAL` right now. Counterproof picks deterministically — profile priority, then
> advertised price, then provider id — and records everyone it considered and why. Provider selection
> is an acquisition decision; it confers no truth value.
>
> The unpaid request returns HTTP 402. The challenge is decoded and stored raw, and validated against a
> pinned profile before anything is signed: chain, token contract, payee, the EIP-712 domain, the
> resource, the exact amount, and the quote's freshness. A drift is a stop, never an adoption."

## 1:20 – 1:50 · Observed cost and the spend boundary (beat 4)

**Screen:** the spend panel (`SPEND_PANEL_SPEC.md`), then the ledger row.

> "Here is the cost boundary. One cent per call, ten cents per epoch, one HTTP submission per run —
> and every one of those is enforced before a signature exists. The buyer needs no gas at all: on this
> rail a facilitator submits, so the buyer only signs an EIP-3009 authorization with a fresh nonce
> that is unique in a durable ledger.
>
> The attempt marker is written to disk *before* the socket write. That single ordering is why a lost
> response never becomes a second payment."

## 1:50 – 2:20 · Intelligence, then the completed result (beats 3 and 5)

**Screen:** the delivered response, then the extractor's action record, then `verify-job` on the two
demo bundles.

> "The answer comes back — and its `verdict` and `confidence` are recorded and then ignored. The
> response is parsed into a bounded action: only a fenced pytest becomes executable. Everything else
> degrades safely and cannot reject anything.
>
> That test is materialised into clean snapshots of base and head and run three times per side inside
> a sandbox with no network, a read-only host, capped memory and a wall-clock kill. Base passes three
> for three; head fails three for three, attributed to the project. **That** is the only thing allowed
> to reject a patch — verdict about the intelligence: `CONFIRMED`; patch effect: `REJECT`.
>
> Now the counter-case. Same patch, but the provider's proposed test passes on both sides. The
> provider said *Secure* with ninety percent confidence. Local reproduction says `REJECTED` and
> `NO_EFFECT`. A purchase that does not reproduce is thrown away, not forwarded."

## 2:20 – 2:45 · Evidence you can check (beat 6)

**Screen:** `counterproof verify-job …` → `findings: none`, then one Sepolia tx on Etherscan, then
`git status`.

> "Every run seals a directory: the raw 402, the delivered bytes, the signed authorization without the
> signature, six sandbox runs, a reconciliation, and a manifest hashing all of it. `verify-job`
> recomputes every hash *and re-derives the verdict* — no network, no key, no trust in us.
>
> On testnet: six real one-shot purchases, zero duplicates, two of them recovered from chain state
> after a lost response without ever re-sending."

## 2:45 – 3:00 · How to try it, and the honest status (beat 6 close)

**Screen:** the three commands, then an end card.

> "Three commands reproduce all of this with no secret and no network. `scripts/demo.sh`, then
> `verify-job`, then the test suite — seven hundred and fifty-one tests.
>
> Honest status: testnet only, no production revenue, no external users yet, and the event-window
> purchase is the next thing on the list. Everything else you just saw is real, and re-verifiable
> offline by a stranger."

---

## Production notes

* **Resolution:** 1920×1080, terminal 120×34, ~15 pt monospace. Record the terminal only; no webcam.
* **Pacing:** hold 2 s on each verdict word. Do not rush `CONFIRMED` / `REJECTED` — they are the point.
* **Cut the setup.** If a command takes >3 s, cut the wait and show the result.
* **Blur nothing** except a `cat` of the key. The address is fine to show.
* **Captions:** burn in the six flow labels (Problem / Telegraph request / Intelligence and Provider
  evidence / Observed cost / Completed result / How to try it) as a small corner tag so a judge can
  map the video to the rubric without reading.
* **If the live node misbehaves during recording:** fall back to the sealed bundle and say so on
  camera. "This is a sealed run from earlier today" is more credible than a re-take.
