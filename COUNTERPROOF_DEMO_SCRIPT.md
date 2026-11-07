# COUNTERPROOF_DEMO_SCRIPT.md

**Author:** Jennifer · **Date:** 2026-11-07 · **Target length:** 4 min 00 s (rules allow 2–5 min)
**Satisfies:** Rules §8 item 02 — *"A 2–5 minute video **or accessible equivalent** showing the real
input, result, and Telegraph integration. A screen recording is fine."*

> **Status: RECORDED 2026-11-07T15:12:28Z** → `ops/h2/demo/counterproof-h2-demo.cast`
> (asciinema v2, **3 m 21 s**, ~16 KB, all 7 beats, every command real and every output genuine).
> See `ops/h2/demo/README.md` for how to play it and the disclosed re-timing note.
> No *video file* exists yet — a `.cast` needs `agg` (not installed here) to render to GIF/MP4.
> This file remains the shot-by-shot script *and* the written accessible equivalent. Every command was executed on 2026-11-07 and every
> "expected output" below is real measured output, not an illustration.
>
> Supersedes `docs/hackathon/DEMO_3MIN_SCRIPT.md`, which cites a stale "818-test suite".

---

## 0. Setup before you hit record

```bash
cd ~/counterproof
clear
export PS1='$ '            # clean prompt
# Terminal at ~110x32, font large enough to read at 720p.
```

Two things to have open: this terminal, and a browser tab on
`https://sepolia.etherscan.io/tx/0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`

**Say nothing that the terminal does not show.** The whole point of the project is that claims get
checked, so the demo must not make a claim the screen does not back.

---

## Beat 1 — The problem and the initial input · 0:00–0:35

**Say:**
> "An agent buys an answer. The answer is a claim, not proof. Counterproof is a merge gate that
> buys adversarial tests and then refuses to act on anything it cannot independently reproduce.
> Here's the real input: a 141-line authorisation diff, and the question is whether a refactor lets
> anonymous principals write documents."

**Show:**

```bash
cat evidence/coordination/coord-cf847643ea71044b/coordination_intent.json
```

Point at:

```
intent               : SECURITY_REVIEW_GENERAL
provider             : 5530
verification_target  : AUTH_NO_ANONYMOUS_WRITE
asset                : 0xcc194e1a843b658526d0d5c431f670028582ae17
maximum_payment_atomic: 10000
```

**Say:** *"The intent, the provider and a hard 10 000-atomic ceiling are frozen and hashed before
any money moves. The gate cannot be talked into spending more than this."*

---

## Beat 2 — The Telegraph purchase · 0:35–1:10

**Say:**
> "This went out over x402 to provider 5530, Telegraph Verity Intelligence — a real registered
> provider, 35 supported intents, minimum price 10 000. The unpaid POST returns HTTP 402 with an
> x402 challenge; the agent signs an EIP-3009 authorisation for exactly the quoted amount and no
> more, and the facilitator settles. Buyer gas zero."

**Show:**

```bash
cat evidence/coordination/coord-cf847643ea71044b/provider_request.json
```

```json
{ "method": "POST", "endpoint": "/v1/intent",
  "payload": { "input": { "code": "…141 lines…" }, "intent": "SECURITY_REVIEW" } }
```

**Say — do not skip this:**
> "One honest wrinkle you should see rather than discover later. We bound the intent
> `SECURITY_REVIEW_GENERAL`; the payload actually transmitted `SECURITY_REVIEW`; and Telegraph's own
> signal record and receipt classify the call as `FACT_CHECK`, with receipt miner `4831`. We record
> all of them and resolve none of them, because `4831` does not appear anywhere in the live
> 1907-entry provider catalogue, so we cannot honestly claim it's the same provider. Receipt headers
> are treated as claims, never as proof."

**Show:**

```bash
python3 -c "import json;print(json.dumps(json.load(open('evidence/coordination/coord-cf847643ea71044b/reconciliation.json'))['provider_claims'],indent=2))"
```

```
{ "bound_intent": "SECURITY_REVIEW_GENERAL", "bound_provider": "5530",
  "envelope_intent": "SECURITY_REVIEW",      "envelope_provider": "5530",
  "receipt_intent": "FACT_CHECK",            "receipt_provider": "4831" }
```

---

## Beat 3 — Real settlement evidence · 1:10–1:55

**Say:** *"The payment is real and it is on a public chain. Don't take my word for it — re-check it."*

**Run live:**

```bash
make verify-onchain
```

**Real output (2026-11-07T14:45:52Z, 2 s, exit 0):**

```
tx                : 0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd
claimed by the bundle -> reproduced from the chain
  block           : 12037311 -> 12037311
  log indexes     : 25/26 -> 25/26
  amount (atomic) : 10000 -> 10000
  authorizer      : 0xea426bdb…285254 -> 0xea426bdb…285254
  payee           : 0x3624eb01…5eb99b -> 0x3624eb01…5eb99b
  token           : 0xcc194e1a…82ae17 -> 0xcc194e1a…82ae17
finality at re-check : finalized_head (confirmations 46964)
rpc calls issued     : 5 (read-only)
findings             : none
result               : INDEPENDENTLY_CONFIRMED
```

**Cut to the Etherscan tab.** Block 12037311, status 1.

**Say:**
> "Chain timestamp 2026-11-01 00:07:24 UTC — inside the event window, anchored on-chain, not by my
> laptop's clock. And one boundary I'll state plainly: the payee is the x402 `payTo` address, not
> provider 5530's registered fee address. The chain proves the money moved on the facilitator route.
> It does not by itself prove it reached 5530 — that link rests on Telegraph's signal record."

---

## Beat 4 — The returned intelligence · 1:55–2:25

**Say:** *"Here is what $0.01 of testnet money actually bought."*

**Show:**

```bash
python3 -m json.tool evidence/coordination/coord-cf847643ea71044b/provider_response.json
```

```json
{ "miner_id": "5530", "miner_name": "Telegraph Verity Intelligence",
  "cost_usd": 0.01, "duration_ms": 12642,
  "result": { "answer": { "findings": [], "lines_reviewed": 141,
                          "scope": "static-security-heuristics",
                          "dependency_scan_performed": false },
              "confidence": 0.55, "verdict": "uncertain", "evidence": [] } }
```

**Say:**
> "Zero findings. Confidence 0.55. The provider's own verdict is `uncertain`, and it says so
> explicitly: a bounded static heuristic scan, not an audit, and no findings do not prove the system
> is secure. That is a *well-behaved* provider being honest. It is also completely unactionable."

---

## Beat 5 — Independent reproduction · 2:25–3:05

**Say:**
> "Now the part that matters. Counterproof does not grade the answer on confidence or prose. It
> tries to *run* it. Watch all four gate outcomes."

**Run live:**

```bash
./scripts/judge_demo.sh
```

**Real output (2026-11-07T14:51:05Z, 9 s, exit 0) — point at these lines:**

```
== 4. DETERMINISTIC REPLAY — the mechanism on both outcomes (offline)
   OK  reproduced contradiction (positive replay) -> gate REJECT (rule G1)
   OK  unreproduced claim (negative replay)       -> gate ACCEPT (rule G2)

== 5. THE LIVE BUNDLE — what the gate says about the real purchase
   OK  live qualifying purchase -> gate HOLD (rule G3)

== 6. BREAK IT — damage a COPY and watch the gate fail closed
   [TAMPER] hash mismatch verdict.json: 12a4a635… != e753ae04…
   [TAMPER] verdict mismatch: stored 'CONFIRMED' != recomputed 'INCONCLUSIVE' from evidence
   OK  tampered copy (hash mismatch) -> gate HOLD (rule G0)

================ JUDGE DEMO: PASS ================
```

**Say:**
> "G1: a purchased claim that reproduces as a real contradiction blocks the merge. G2: a claim that
> does not reproduce gets discarded and the patch proceeds — a bad answer can never force a reject.
> G0: tamper with the evidence and the gate refuses on that alone. No money, no signing, no network,
> and the canonical evidence is untouched — step 6 breaks a copy."

---

## Beat 6 — The HOLD decision · 3:05–3:35

**Say:** *"So what did the real purchase get? A HOLD. And I want to be precise about why."*

**Show:**

```bash
cat evidence/coordination/coord-cf847643ea71044b/verification/result.json
cat evidence/coordination/coord-cf847643ea71044b/verdict.json
```

```json
{ "disposition": null, "ran": false, "reason": "no executable intelligence" }

{ "verdict": "INCONCLUSIVE", "patch_effect": "NO_EFFECT",
  "coordination_result": "PARTIAL_AUTONOMY",
  "reason": "CONFIRMED_UNDER_POLICY",
  "verdict_is_about": "the PURCHASED INTELLIGENCE, not the patch" }
```

**Say — the single most important sentence in the demo:**
> "`ran: false`. The answer did **not fail** reproduction. Reproduction **never ran**, because there
> was nothing in the answer to run. So the gate returns HOLD — and note what it does *not* do: it
> does not call the provider wrong. The paid answer is not asserted false. It is unverified, and
> unverified is not good enough to merge on."

---

## Beat 7 — The practical consequence · 3:35–4:00

**Say:**
> "The practical consequence is that $0.01 bought a decision, not an answer — and the decision was
> *don't act yet*. A system that promoted that 0.55-confidence, zero-findings reply into 'security
> reviewed, ship it' would have been actively dangerous. This one spent the money, kept the receipt,
> failed closed, and told you it still doesn't know.
>
> That is the whole product: purchased intelligence is a claim, and the gate is what stands between
> a claim and an irreversible action.
>
> Everything you just saw reproduces from one signed bundle — SHA-256 `468a7337…89a4`, published, and
> I verified the download hashes identically today. Clone it, check out tag `h2-submission`, run
> `judge_demo.sh`. It's a nine-second offline run and it costs nothing."

**Final screen:**

```
https://rishidar-counterproof-h2-reviewer.static.hf.space/
bundle sha256 468a733700adab33b982463d0bd4014d2e5732baaf0e65f7cab9f97ced7189a4
git clone counterproof-h2-submission.bundle cp && cd cp \
  && git checkout h2-submission && ./scripts/judge_demo.sh
```

---

## What this demo deliberately does NOT claim

State these in the description if they are not said aloud:

- Testnet only. Ethereum Sepolia, `eip155:11155111`. No mainnet, no real funds.
- The asset is a Telegraph test token, **not Circle USDC**.
- One provider, one chain, one asset, small N — **provider diversity, not independence**.
- **Zero external users, zero revenue.** All evidence is first-party.
- `ACCEPT`/`REJECT` are shown on a **synthetic planted-regression fixture**, never on paid input.
  No paid purchase has yet produced a verified-useful result.
- Autonomy is `PARTIAL_AUTONOMY`: the run was timer-fired against a pre-scripted need, and the key
  and faucet funding were human-onboarded. "No human signature" is a first-party journal claim.
- The sealed run executed from a worktree recorded `git_dirty: true`.
- No live re-run is possible today — epoch slot consumed, buyer wallet holds 2000 atomic of a
  10 000 price and 0 ETH.

---

## Recording notes

| Item | Note |
|---|---|
| Tool | **`asciinema` (`~/.local/bin/asciinema`) and `ffmpeg` (`/usr/bin/ffmpeg`) are both installed on this host — verified 2026-11-07.** A terminal recording is therefore possible *today* with no new software. `wf-recorder`, OBS, `agg` and the rest are **not** installed. |
| Fastest viable capture | `asciinema rec counterproof-demo.cast` → run beats 1–7 → `Ctrl-D`. This whole demo is terminal-only except the one Etherscan cutaway, so a terminal cast loses almost nothing. An `.cast` file is small (KB), self-hosting, and can be embedded or converted with `ffmpeg` if a real video file is required. |
| Timing | Beats 3 and 5 are live runs: 2 s and 9 s. The script fits 4 min without cuts. |
| Secrets | Nothing in these commands prints a key. `~/.secrets/` is never touched. Do not `cat` the profile; use `profile.redacted.json` if you must show it. |
| Disk | **945 MB free.** A 4-minute 720p capture is fine; a 1080p60 capture may not be. Free space first. |
| If you cannot record | Ship this file as the "accessible equivalent" together with the corrected reviewer page. Rules §8 item 02 explicitly permits an equivalent — but acceptance is the judges' call, so prefer an actual recording if you can. |
