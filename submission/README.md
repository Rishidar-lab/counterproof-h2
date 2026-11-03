# Counterproof — submission bundle

Assembled by `scripts/make_submission.sh` on 2026-11-03T15:14:42Z. This directory is a thin
index over the canonical material; it is **not** a second copy of the project.

> **Intelligence is purchased. Truth is reproduced.**

## Start here

| | |
|---|---|
| Canonical entry point | [`../JUDGE_DOSSIER.md`](../JUDGE_DOSSIER.md) |
| Canonical submission pack | [`../docs/hackathon/`](../docs/hackathon/) |
| One command that proves it | `make judge-demo` (offline, no money) |
| Re-check the chain claim | `make verify-onchain` (read-only, needs network) |

## What is in here

| path | source |
|---|---|
| `architecture.md` | copy of `../ARCHITECTURE.md` |
| `threat-model.md` | copy of `../THREAT_MODEL.md` |
| `demo.md` | copy of `../docs/hackathon/JUDGE_QUICKSTART.md` |
| `optional-video-script.md` | copy of `../docs/hackathon/DEMO_3MIN_SCRIPT.md` |
| `artifacts/key_facts.json` | **derived** from the sealed bundle; no value typed |
| `artifacts/judge-demo.out` | verbatim capture of `make judge-demo` |
| `artifacts/verify-onchain.out` | verbatim capture of `make verify-onchain` |
| `artifacts/sealed_verdict.json` | the sealed qualifying bundle's verdict |
| `artifacts/EVIDENCE_MANIFEST.sha256` | hashes of the frozen evidence |
| `artifacts/CLAIMS.md` | every claim with its supporting evidence |

## What Counterproof does that an ordinary x402 agent does not

An ordinary x402 agent pays, receives an answer, and acts on it. The payment
proves a transfer; it proves nothing about the answer. Counterproof separates the
two:

1. **At-most-once, not at-least-once.** The durable attempt marker is committed
   by compare-and-swap *before* the socket write, and a transport failure is
   classified as *settlement unknown — reconcile*, never *unpaid — retry*. Two
   real runs recovered from a lost response without ever re-sending.
2. **The quote cannot redirect the money.** Asset and recipient are pinned
   identically in the profile, the signed intent **and** the provider's quote;
   any disagreement fails the gate before signing.
3. **The verdict is re-derived, not read.** `verify-job` recomputes the verdict
   from the artifacts. A tampered bundle therefore fails closed — demonstrated:
   a damaged copy recomputes `INCONCLUSIVE` against a stored `CONFIRMED`.
4. **It applies its own standard to itself.** `make verify-onchain` re-checks
   the project's strongest external claim against public RPCs, because an offline
   verifier cannot distinguish a real settlement from a self-consistent fabrication.
5. **Purchased intelligence is never authority.** It can move a patch toward
   REJECT in exactly one case: Counterproof turned it into a local executable that
   passes on BASE and fails on HEAD for a property the repository declared.

## Four gate outcomes, all demonstrated by one command

```
REJECT (G1)  reproduced contradiction
ACCEPT (G2)  unreproduced claim — the paid answer was discarded
HOLD   (G3)  nothing runnable — this is the REAL purchase
HOLD   (G0)  the evidence itself is broken
```

## The honest headline

The real qualifying purchase settled on Ethereum Sepolia **testnet** and the
payment is `CONFIRMED` — independently reproduced from the public chain. The
purchased intelligence was **INCONCLUSIVE** (the paid answer carried no runnable
block), so the gate returned **HOLD** rather than a confident merge.

That is the result we are submitting: the mechanism worked by *refusing* to let a
paid answer carry a decision. No mainnet, no real money, one provider, one chain,
one asset, a small sample — and we call it small.

## Not claimed

Does not prove code correct · does not eliminate hallucinations · does not
guarantee security · does not offer "trustless" verification.
