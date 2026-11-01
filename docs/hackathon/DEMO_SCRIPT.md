# DEMO_SCRIPT.md — the 3-minute take

A spoken script keyed to exact commands. Nothing here needs a wallet, a key, or
the network. Total runtime measured on this repository: ≈2:20 of commands plus
≈40 s of narration if you let `judge_demo.sh` finish.

Before you start:

```bash
cd /home/parzival/counterproof
make review                     # optional: builds the page you point at in §4
```

---

## 0:00–0:20 — Problem

> "An agent's tests are written by the same process as the patch, so they share
> its blind spots. Buying a second opinion from Telegraph is cheap and easy.
> The dangerous part is the next step: acting on that opinion before anybody
> checked it. A bought answer is a *claim*, and the action is irreversible."

Show the page's opening line (no scrolling further): `docs/hackathon/site/index.html`.

## 0:20–0:45 — Thesis

> "Counterproof buys a falsifiable counterexample from a Telegraph provider over
> HTTP 402 / x402 — and then refuses to believe it. The paid answer only moves
> anything if Counterproof turns it into a local executable that passes on BASE
> and fails on HEAD, three times, against a property the repository itself
> declared. Otherwise the product says HOLD. Purchase is cheap; trust is not."

Point at (`render.py`) the rule table `G0`–`G5`. Say the fail-closed line:
"a bundle that does not re-verify is HOLD even when its own verdict says REJECT."

## 0:45–1:15 — Telegraph purchase and evidence

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
counterproof inspect evidence/coordination/coord-cf847643ea71044b --artifact payment_observation.json
counterproof ledger
```

> "This is one real autonomous purchase, already executed in the event window,
> and frozen. EIP-3009 authorization signed locally, exactly one paid submission,
> settlement observed read-only on Ethereum Sepolia by a process that is not the
> submitter, at two confirmations. 10 000 atomic test USDC. The epoch slot is
> consumed, so **no new payment is required for this demo**."

Facts on screen: tx `0xbb1920…5cb6dfd`, block `12037311`, `eip155:11155111`,
`CONFIRMED_UNDER_POLICY`.

## 1:15–1:45 — Evidence verification

```bash
counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json --check
scripts/evidence_manifest.sh --check
```

> "28 artifacts re-hash to their sealed digests and the verdict is re-derived
> from the evidence rather than read from it. Ninety manifest entries check out.
> The provenance overlay shows the five intent layers were preserved honestly —
> including a recorded, non-fatal divergence."

## 1:45–2:10 — The gate

```bash
./scripts/judge_demo.sh        # steps 4 and 5
```

Or, page-only: `make review` → point at the badge.

> "HOLD, rule `G3`: the paid answer carried no runnable block, so nothing was
> executed and nothing was accepted. That is the honest outcome of this live
> purchase — payment CONFIRMED, intelligence INCONCLUSIVE, patch untouched.
> In the same offline run the mechanism produces REJECT (`G1`) on a reproduced
> contradiction and ACCEPT (`G2`) when the claim runs and fails to distinguish
> BASE from HEAD. Unknown shape degrades to HOLD, never ACCEPT."

## 2:10–2:35 — Break it

```bash
./scripts/judge_demo.sh        # step 6; or run it with --keep and open the tampered page
```

> "Now damage a **copy**: rewrite `verdict.json` to claim CONFIRMED. The verifier
> prints `[TAMPER] hash mismatch` and `[TAMPER] verdict mismatch`, exits non-zero,
> and the gate drops to HOLD rule `G0` — over the top of the very claim we just
> fabricated. The canonical sealed bundle is byte-identical afterwards."

## 2:35–3:00 — Reproducibility and close

```bash
make check                                   # ruff, strict mypy, the full suite
git log --oneline -1
```

> "Everything you saw is offline, deterministic and re-runnable from the
> repository at this commit: `scripts/judge_demo.sh` reproduces the whole path —
> verify, replay, gate, tamper — with one command and no money. Counterproof is
> the accept gate between *bought machine intelligence* and *irreversible
> actions* — and it fails closed."

---

## Fallbacks

| If… | Do |
|---|---|
| No Docker daemon | `verify-job`, `inspect`, `ledger`, `provenance` and `review` still work (they touch no sandbox); only the replay needs a backend, and `bubblewrap` is the fallback. |
| No browser | Everything except the page is terminal; the page is one static file and opens from `file://`. |
| Short on time | `./scripts/judge_demo.sh` alone covers RUN, CHECK, INSPECT, BREAK and REPRODUCE. |
| Asked "did you spend money?" | No. One purchase exists and is frozen; the judge paths spend nothing. |
