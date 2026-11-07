# ops/h2/milestone/POST_READY.md — paste-ready milestone posts

**Prepared:** 2026-11-07 by Jennifer · **Status: NOT POSTED — no channel is available to an agent.**

Posting requires your authenticated Discord or X account. There are no API credentials on this host
(`~/.secrets/` holds only the Anthropic key and two Sepolia keys; no `DISCORD_*`/`TWITTER_*` env vars
or config files), `/usr/bin/discord` is the desktop app rather than a postable CLI, the `browser-use`
CLI is absent, and no CDP endpoint is running. So these are drafts for you to paste.

**Canonical long-form record:** `H2_MILESTONE_20261114.md`. This file is only the channel-fitted text.
Every character count below was measured, not estimated.

---

## ⚠️ Read this before pasting

1. **Fix the reviewer page first** — ~2 minutes, and these posts link to it. The live page still says
   *"852 tests pass, 0 skipped"* and *"registration 4831 — same provider"*, which is exactly what
   these posts correct; a reader clicking through would hit the contradiction. The corrected file is
   committed at `ops/h2/reviewer-site/index.html` — upload it via the Space's **Files → Add file**
   tab, or export a write-scoped `HF_TOKEN` and I'll push it.
2. **The original draft said the page was "Fixed." — that was false and is now "Being corrected" /
   "Being fixed".** If you publish the page before posting, change it back to "Fixed."; only then.
3. **Posting today (Nov 7) beats waiting for Nov 14.** The rules call Nov 14 a *progress check, not a
   deadline*, and showing early is never penalised. Rules §6 awards growth points for *"at least
   three meaningful original updates on separate dates"* and you have **zero**, so starting the clock
   now is worth more than a tidy date match. Nothing below is date-stamped "Nov 14", so it reads
   correctly on any day up to it.
4. Rules §6 requires disclosing hackathon participation and the prize incentive. Both versions do.

---

## A · Discord — Telegraph server, one message

Channel: `https://discord.gg/telegraphprotocol` (build/progress channel).
**1 992 characters — 8 under Discord's 2 000 limit.** Markdown renders natively; the angle brackets
around the URL suppress the link preview. Paste exactly as-is.

```
**Counterproof — first integration milestone (H2, Apps & Agents)**

The integration works, and the result it produced is a refusal.

On 1 Nov 2026 at 00:07:24 UTC an autonomous x402 purchase settled on Ethereum Sepolia — tx `0xbb1920…cb6dfd`, block 12037311, 10000 atomic to provider **5530 "Telegraph Verity Intelligence"**, buyer gas 0 via EIP-3009. Re-verified today against a public RPC.

Counterproof is a merge gate — it treats purchased intelligence as a *claim* and independently reproduces it before allowing any irreversible action. The paid answer came back `findings: []`, confidence 0.55, provider's own verdict `"uncertain"`. Nothing to run — `ran: false`, `"no executable intelligence"` — so the gate returned **HOLD**.

The answer wasn't *refuted*, it was *unverifiable* — and that isn't good enough to merge on.

**Three integration findings:**

**1.** Intent metadata diverges across four layers: I bound `SECURITY_REVIEW_GENERAL`, the payload sent `SECURITY_REVIEW`, and Telegraph's signal record + receipt both say `FACT_CHECK` (miner `4831`). `4831` isn't in the 2055-entry catalogue, and bare `FACT_CHECK` has zero providers. I record all four and resolve none. Is `intent_id` on a `direct_result` signal meant to carry the routing intent rather than the requested one?

**2.** A settled payment doesn't prove the provider was paid — the payee is the x402 `payTo`, not 5530's registered `fee_address`.

**3.** Every Sepolia faucet is captcha-gated, so the one step a machine *can't* do is get funded. Hence my honest label, `PARTIAL_AUTONOMY`.

Correcting myself: my page said "852 tests pass, 0 skipped". On the submitted tag it's **820 passed / 0 failed / 20 skipped of 840** — 852 was a dev branch's *collection* count. Being corrected.

Reproduce offline in 9s for $0 — source + evidence, sha256 `468a7337…89a4`:
<https://rishidar-counterproof-h2-reviewer.static.hf.space/>

Testnet only, small N. Zero external users, no revenue. Hackathon S2 entry; prizes offered.
```

---

## B · X — 7-post thread

Tag `@Telegraphprotoc` (post 1 does). All seven are under 280 raw characters; post 7 is 278 raw but
X counts a URL as 23 regardless of length, so it lands at ~252 there.

**1/7** — 272 chars
```
Counterproof — first integration milestone for @Telegraphprotoc Hackathon S2 (Apps & Agents).

The integration works. The result it produced is a refusal.

An autonomous x402 purchase settled on Ethereum Sepolia on 1 Nov, 00:07:24 UTC. Then my gate refused to act on it. 🧵
```

**2/7** — 265 chars
```
The purchase is real and checkable:

tx 0xbb1920…cb6dfd
block 12037311
10000 atomic → provider 5530 "Telegraph Verity Intelligence"
buyer gas 0, EIP-3009, facilitator settles

Re-verified today against a public RPC — every field reproduced, finality finalized_head.
```

**3/7** — 273 chars
```
Counterproof is a merge gate. It treats purchased intelligence as a *claim* and tries to independently reproduce it before any irreversible action.

The paid answer: findings[] empty, confidence 0.55, provider's own verdict "uncertain".

Nothing to run. Gate returned HOLD.
```

**4/7** — 268 chars
```
Precision matters: the answer didn't *fail* reproduction. Reproduction never ran — "no executable intelligence".

It wasn't refuted. It was unverifiable. And that isn't good enough to merge on.

Promoting it into "security reviewed, ship it" would have been dangerous.
```

**5/7** — 258 chars
```
Finding 1: intent metadata diverges across 4 layers.

I bound SECURITY_REVIEW_GENERAL. The payload sent SECURITY_REVIEW. Telegraph's signal record + receipt say FACT_CHECK, miner 4831.

4831 isn't in the 2055-entry catalogue. Bare FACT_CHECK has 0 providers.
```

**6/7** — 265 chars
```
Finding 2: a settled payment doesn't prove the provider was paid — the payee is the x402 payTo, not 5530's registered fee_address.

Finding 3: every Sepolia faucet is captcha-gated, so the one step a machine can't do is get funded. Hence my label: PARTIAL_AUTONOMY.
```

**7/7** — 278 chars raw / ~252 as X counts it
```
Correction: my page said "852 tests pass, 0 skipped". On the submitted tag: 820 passed / 0 failed / 20 skipped of 840 — 852 was a dev branch's collection count. Being fixed.

Reproduce offline, 9s, $0:
rishidar-counterproof-h2-reviewer.static.hf.space

H2 entry; prizes offered.
```

---

## C · After you post

Capture the URLs — they are the only acceptable proof the milestone happened, and they feed the
Rules §6 growth points:

```
=== MILESTONE POST RECEIPT ===
posted_at_utc   :
channel         :        # discord | x | both
message_url     :        # Discord: right-click message -> Copy Message Link
thread_url      :        # X: URL of post 1/7
page_corrected  :        # yes/no - was the reviewer page fixed BEFORE posting?
=== END ===
```

Then: update `ops/h2/STATUS.md` (`MILESTONE REPORT: NOT SENT` → `SENT <url>`), set `MILESTONE PROOF`
to the URL, and add the link to `ops/h2/submission-payload.json` under the growth-links block —
Rules §8 says those links go in the existing public-summary or evidence field, so no new form field
is needed.

**Updates #2 and #3** (needed on *separate dates* for the growth points): the obvious candidates are
the corrected reviewer page going live with a short note on what was wrong and why, and the
`mapping.py` dependency-finding work from `ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md` §7 step 1 — a
walkthrough of making a purchased claim actually runnable is exactly the "useful technical tutorial"
the rubric asks for.
