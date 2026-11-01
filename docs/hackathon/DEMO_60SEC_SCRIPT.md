# 60-second demo script

**Purpose:** a sharp 60-second cut. The official Season II form asks for a **2–5 minute** video, so
`DEMO_3MIN_SCRIPT.md` is the submission-grade version built on the same beats. Use this one for social
posts, the milestone update, and the first 60 seconds of the longer recording.

**Hard rule:** no terminal setup on camera. The environment is warm before recording; the first frame
is already a result.

**Prepared terminal state:** three panes, `cwd = ~/counterproof`, window 120×34, font size ~14.
No secrets on screen. `evidence/demo/` already populated from a prior run.

---

## Beat sheet

| t | On screen | Voice-over |
|---|---|---|
| 0:00–0:05 | Title card: **COUNTERPROOF — Intelligence is purchased. Truth is reproduced.** | "A coding agent's own tests are written by the same process that wrote the patch. So they share its blind spots." |
| 0:05–0:13 | Open `evidence/demo/…/patch/patch.diff` for two seconds, then the repo's own suite result | "This refactor silently drops an anonymous-write guard. The repository's own suite passes four out of four on **both** sides. A local-only gate sees nothing." |
| 0:13–0:20 | `./scripts/demo.sh` pressed. Live output scrolls. | "Counterproof buys a counterexample from a stranger on Telegraph — and then refuses to believe it." |
| 0:20–0:30 | Cut to the **spend panel** (`SPEND_PANEL_SPEC.md` State A). Hold on the boundary rows. | "The boundary is enforced *before* any signature exists: one cent per call, ten cents per epoch, pinned chain, token, payee, domain, amount." |
| 0:30–0:38 | Back to the terminal: the `positive` case result. Highlight `CONFIRMED` and `patch effect: REJECT`. | "The provider's words decide *what gets executed*. They never decide *what is true*. Base passes three times, head fails three times, in a sandbox with no network." |
| 0:38–0:45 | The `negative` case result: highlight provider `verdict: "Secure"`, `confidence: 0.9`, then `REJECTED`, `NO_EFFECT`. | "Here the provider said *Secure* with ninety percent confidence. It didn't reproduce — so it was **thrown away**, not forwarded." |
| 0:45–0:53 | `counterproof verify-job evidence/coordination/coord-cf847643ea71044b` → **28 artifacts, findings: none, INCONCLUSIVE recomputes**. Then one real Sepolia tx link (`0xbb1920…`). | "The H2 qualifying run: payment settled, answer delivered, evidence sealed. A stranger recomputes every hash and re-derives the verdict offline — no network, no key, no trust in us." |
| 0:53–1:00 | End card: **7 real testnet payments · 0 duplicates · INCONCLUSIVE is the result**. | "Seven real testnet purchases, zero duplicates, two recovered from chain state without re-sending. Telegraph is the market. Counterproof is the gate." |

---

## The one line to hit

> "The provider's words decide **what gets executed**. They never decide **what is true**."

If a viewer remembers one sentence, this is it. Do not paraphrase it into something vaguer.

## What must be on screen, exactly

1. The patch and the fact that the repo's own suite passes on **both** sides.
2. The spend boundary with real ceiling numbers.
3. A reproduced `CONFIRMED`, a repudiated `REJECTED`, and the real H2 `INCONCLUSIVE`.
4. `verify-job` exiting clean.
5. One clickable Sepolia transaction.

## What must **not** be on screen

* the private key;
* a terminal at a fresh prompt with no context (trim setup);
* any number that is not in the repository;
* the word "production" without "testnet" nearby.

---

## Ready-to-paste voice-over, continuous

> A coding agent's own tests are written by the same process that wrote the patch, so they share its
> blind spots. This refactor silently drops an anonymous-write guard — and the repository's own suite
> passes four out of four on both sides. A local-only gate sees nothing.
>
> Counterproof buys a counterexample from a stranger on Telegraph, and then refuses to believe it. The
> boundary is enforced before any signature exists: one cent a call, ten cents an epoch, pinned chain,
> token, payee, domain and amount.
>
> The provider's words decide *what gets executed*. They never decide *what is true*. Base passes three
> times, head fails three times, in a sandbox with no network — that is a `REJECT`.
>
> And here the provider said *Secure*, with ninety percent confidence. It did not reproduce. So it was
> thrown away, not forwarded.
>
> Everything is sealed and content-addressed; a stranger recomputes every hash and re-derives the
> verdict offline. In the H2 qualifying run the payment settled and the answer still came back
> INCONCLUSIVE, because the provider returned no runnable test. That is the gate working. Seven real
> testnet purchases, zero duplicates. Telegraph is the market. Counterproof is the gate.
