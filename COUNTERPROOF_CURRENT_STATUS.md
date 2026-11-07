# COUNTERPROOF_CURRENT_STATUS.md

**Author:** Jennifer (adversarial verification pass) · **Date:** 2026-11-07 (all times UTC)
**Host:** CYPHERDOME · **Operator:** Rishidar D
**Verdict:** **READY-BUT-BLOCKED → ENTRY_NOT_CONFIRMED.** Nothing has been submitted. Two
*new* substantive defects were found this pass, both in published material.

> Everything below was measured first-hand this session. Where a prior document or the public
> page asserted something I could not reproduce, I say so and name the document. Historical
> failing runs are preserved, not overwritten.

---

## 0. Headline findings new to this pass

| # | Finding | Severity |
|---|---|---|
| **F1** | The **public Space states "Full gate: 852 tests pass, 0 skipped"** and attributes it to `1d252b7 / h2-submission`. Both numbers are wrong for that ref. The frozen ref collects **840**, and the measured result is **820 passed / 0 failed / 20 skipped**. `852` is the collection count of a *development branch* that is deliberately not in the submission. | **HIGH — false claim on the entry's public page** |
| **F2** | The public Space asserts provider ids "routing 5530 / registration 4831 — **same provider**". `4831` appears **zero times** in the 2.9 MB live provider catalogue (1907 entries, captured 2026-11-03), which has exactly one `id` per provider and no separate registration-id field. The claim is an **inference published as fact**; the sealed evidence itself records it as an unresolved conflict. | **HIGH — unsupported claim on the entry's public page** |
| **F3** | The 2026-11-07T03:02Z note diagnosed 5 test failures as "`human_required` … the offline replay records a human dependency" and recommended **relaxing the 5 assertions**. That diagnosis is **factually wrong** (`autonomy_boundary.json` does not exist in the run; `human_interventions: []`, `autonomy_boundaries: []`). Real cause: **no sandbox backend provisioned**. Taking the recommendation would have permanently weakened a *correct* test to hide a missing dependency. | **HIGH — would have degraded a real check** |
| **F4** | The form-watcher polled **only `anjoman.ai`**. The official rules say "Final entries go through the **H2 website**", and `anjoman.ai` is never named as the submission host (it appears once, as a community session). Had the form opened at `hackathon.telegraphprotocol.com/submit`, the watcher would never have seen it. **Fixed this pass.** | **MEDIUM — deadline-miss risk** |
| **F5** | The buyer wallet is **empty**: 0 ETH and **2000 atomic** test-token vs the **10000** a purchase needs. No further live purchase is possible without a human-gated faucet top-up. | **MEDIUM — blocks reviewer re-run** |
| **F6** | Rules §6 arithmetic: 30 of 100 points (10 adoption + 20 growth) require external parties. With zero external users and zero public updates, the **attainable ceiling is ~70/100 — exactly the win threshold**, demanding a perfect score on everything else. | **STRATEGIC** |

---

## 1. Recovered state (verified refs, not remembered ones)

| Field | Value |
|---|---|
| Repo | `/home/parzival/counterproof` (no git remote) |
| Current branch / HEAD | `agent/jen-faucet-live-recon-20261103` @ **`0bde63e`** |
| Frozen application commit | `main` @ **`1d252b7`** "release: Counterproof Telegraph submission" |
| Submission tag | **`h2-submission`** → annotated obj `9a48382` → commit **`6e9e830`** (= branch `submission/h2-final`) |
| Ancestry (verified) | `a43f54bb` (sealed run) ⊆ `1d252b7` (frozen) ⊆ `6e9e830` (tag) |
| Other branch | `agent/claude-counterproof-closeout-20261102` @ `9f8e539` |
| Reviewer bundle | `out/counterproof-h2-submission.bundle`, sha256 `468a7337…89a4` |
| Public reviewer URL | `https://rishidar-counterproof-h2-reviewer.static.hf.space/` — **live, HTTP 200** |

**Correction to the stored memory:** it recorded the 11-04 payload reconciliation as *uncommitted*.
It is **committed** at `0bde63e`. HEAD had also moved `2a03afb` → `0bde63e`.

Working-tree state (preserved, nothing discarded): modified `ops/h2/{STATUS.md,form-checks.log,submission-state.json}`
(timer-churned) and `ops/h2/check_form.sh` (**my fix, F4**); untracked `CONTINUE.md`,
`COUNTERPROOF_HANDOFF.md`, `ops/h2/milestone/milestone-update-20261107.md`, `ops/h2/reviewer-site/`.

---

## 2. Test-count reconciliation — the precise result for the frozen ref

Every row below is a measurement with a timestamp. **No historical failure is erased.**

### 2.1 Authoritative measurement — frozen ref

Run 2026-11-07T14:42:28Z → 14:44:24Z, in an isolated `git worktree` at tag `h2-submission`,
with imports **PYTHONPATH-pinned to the worktree's own `src`** (verified: `counterproof.__file__`
resolved inside the worktree, so this is frozen code, not the working branch's).

```
ref                : tag h2-submission -> 6e9e8307537fcbd3453e5a1de662922da4661562
application commit : 1d252b7a2ec212e910084531fc235cbc0e9c307c
ruff check .               : All checks passed!            exit 0
ruff format --check .      : 181 files already formatted   exit 0
mypy --strict              : no issues, 115 source files   exit 0
pytest -ra                 : 820 passed, 20 skipped        exit 0   (840 collected)
```

**→ The frozen ref's gate is GREEN: `820 passed / 0 failed / 20 skipped` of `840 collected`, exit 0.**

The 20 skips are entirely the **Docker sandbox lane** (`counterproof-sandbox:py3.12-pytest8.3.4`
not built). I could not build it: **the disk is 100 % full, 945 MB free.** With the bubblewrap
backend provisioned the remaining 820 all pass.

Full log: `…/scratchpad/FROZEN-GATE-20261107T144228Z.log`

### 2.2 Where every historical number came from

| Figure | What it actually is | Status |
|---|---|---|
| **852** | **Collection count of the working branch** `0bde63e`. Measured today: **833 passed / 0 failed / 19 skipped**, exit 0. | Correct *for the branch*, **wrong for the submission** |
| **840** | **Collection count of the frozen ref.** The historical "840 passed / 0 / 0" is reproducible **only with both sandbox backends provisioned**. | Correct, environment-conditional |
| **820 / 0 / 20** | Frozen ref measured today, Docker lane absent. | **Authoritative today** |
| **727 / 5 / 120** | Recorded 2026-11-07T03:02Z. Reproduced: an **under-provisioned environment** (no `.venv-sandbox`, no Docker image). | Real observation, **misdiagnosed** — see §2.3 |
| **801 / 17** | Older figure published unconditionally in ~9 docs; the 17 were bwrap-parametrised skips. | Stale, environment-conditional |
| **806 / 818** | Older sealed/doc counts. `DEMO_3MIN_SCRIPT.md` still cites "818". | Stale drift |

**The arithmetic that resolves it:** `852 (branch) − 840 (frozen) = 12` — exactly the 12 tests added
by the faucet brace-safe fix `1074ba8`, which lives on the working branch and is **deliberately
excluded from the frozen submission**. And `727 + 5 + 120 = 852`: the 03:02Z run was the *branch*,
and its "852 passing" ancestor claim was always a **collection** count, never a pass count.

### 2.3 The 5 failures: reproduced, then correctly diagnosed

The 03:02Z note is right that 5 tests fail in a bare checkout, and right that they fail on the
frozen tag too. **Its stated cause is wrong.** I instrumented the run:

```
tests/integration/test_coordination_offline.py:231
  assert res.result == T.AUTONOMOUS_SUCCESS
  AssertionError: assert 'PARTIAL_AUTONOMY' == 'AUTONOMOUS_SUCCESS'
```

Dumping the run directory:

```
autonomy_boundary.json exists : False          <-- the claimed cause is absent
human_required_transitions    : 0
human_interventions           : []
autonomy_boundaries           : []
failure_classes               : {'VERIFICATION': 1}

verification/result.json:
  { "disposition": "REPRODUCTION_ERROR", "ran": false,
    "reason": "no usable sandbox backend (failing closed, no unsandboxed execution).
               docker: sandbox image not built …; bubblewrap: sandbox venv python missing …" }
reconciliation.json: "reason": "delivered but not locally verified"
```

So reconciliation reaches `PARTIAL_AUTONOMY` through the branch
`payment_ok and intelligence_received and not verification_ran` — **not** the `human_required`
branch. The chain is: *no sandbox → verifier fails closed → `ran: false` → label downgrades.*

**Proof:** symlinking a provisioned `.venv-sandbox` into the worktree made **all 5 pass** with no
code change (`4 failed, 816 passed, 20 skipped` — the 4 being a separate artefact, §2.4).

**Consequence:** the 03:02Z recommendation — "update the 5 assertions to accept `PARTIAL_AUTONOMY`" —
would have **permanently weakened a correct test** so that a missing sandbox backend no longer
showed up. Do not do it. The assertions are right; the environment was unprovisioned.

**The genuine (minor) defect:** these 5 tests have a hard dependency on a provisioned sandbox but
**no skip guard**, unlike their siblings which carry `docker`/`bwrap` markers and skip cleanly. The
correct fix is a skip guard, not a weaker assertion. Because the submission points at a frozen tag,
I have **not** changed code; I instead made the prerequisite explicit in
`COUNTERPROOF_REPRODUCIBILITY.md`, which Rules §8 item 03 requires anyway.

### 2.4 The other 4 failures were my own harness, not the code

`tests/integration/test_h2_sentinel_script.py` (4 tests) failed with exit **127**:
`…/frozen-h2/.venv/bin/python: No such file or directory` — the shell script hardcodes
`$REPO_ROOT/.venv/bin/python`, which a bare worktree lacks. Symlinking `.venv` → **4 passed**.
Pure environment artefact. Recorded so it is not mistaken for a regression.

---

## 3. The live Telegraph purchase — re-verified

`make verify-onchain`, 2026-11-07T14:45:52Z, read-only, 5 RPC calls → **`INDEPENDENTLY_CONFIRMED`**.

| Claimed by the bundle | Reproduced from chain |
|---|---|
| block `12037311` | `12037311` ✓ |
| block hash `0xd7471b85…bc0ec1` | identical ✓ |
| log indexes `25/26` | `25/26` ✓ |
| amount `10000` atomic | `10000` ✓ |
| authorizer `0xea426bdb…285254` | identical ✓ |
| payee `0x3624eb01…5eb99b` | identical ✓ |
| token `0xcc194e1a…82ae17` | identical ✓ |

tx `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`,
network `eip155:11155111` (Ethereum Sepolia), finality **`finalized_head`** (46 964 confirmations),
findings **none**. Chain block timestamp **`2026-11-01T00:07:24Z`** — inside the event window
(Nov 1 → Dec 1), anchored on-chain rather than by local clock.

The purchase is **real, settled and in-window.** This is the strongest part of the entry.

### 3.1 Intent and provider identification — the divergence is worse than "disclosed"

Four layers disagree. All four are in the sealed evidence; **none of it is on the public page.**

| Layer | Artefact | Intent | Provider |
|---|---|---|---|
| Counterproof's bound intent | `coordination_intent.json` | `SECURITY_REVIEW_GENERAL` | `5530` |
| **What was actually transmitted** | `provider_request.json` → `/payload/intent` | **`SECURITY_REVIEW`** | `5530` |
| Response envelope | `provider_response.json` | `SECURITY_REVIEW` | `5530` |
| **Telegraph's own signal record** | `signal_lookup.raw.json` (served by `devnode…/engine/v1/signal/0x98bf74…`) | **`FACT_CHECK`** | subnet `5530` |
| **x402 receipt header** | `payment_receipt_claims.json` | **`FACT_CHECK`** | miner **`4831`** |

Checked against the live catalogue (`docs/telegraph-live-probe-20261103T152242Z/catalogue/miners.body`,
1907 entries): provider **5530** = slug `telegraph-verity-intelligence`, name "Telegraph Verity
Intelligence", registered `2026-10-25T00:48:51Z`, active, `min_price_usdc 10000`, 35 supported intents.

- `SECURITY_REVIEW_GENERAL` **is** a supported intent of 5530 → the binding was legitimately chosen. ✓
- `SECURITY_REVIEW` (what was sent) is **not** in that list.
- `FACT_CHECK` (what Telegraph recorded) is **not** in that list either — `FACT_CHECK_GENERAL` is.
- **`4831` is not an `id` anywhere in the catalogue** (0 occurrences in 2.9 MB). The schema has one
  `id` per provider plus a `registered_at` *timestamp* — there is **no registration-id field** for
  "4831" to be. **F2: the "same provider" reconciliation is unsupported.**
- Provider 5530's registered `fee_address` is `0xa5600c2b…cb436`, but the on-chain payee is
  `0x3624eb01…5eb99b` (the x402 `payTo`). Consistent with facilitator settlement — but it means
  **the chain alone does not prove payment reached provider 5530**; that link rests on Telegraph's
  signal record. Counterproof's own Phase-2 conclusion said exactly this; the page does not.

**Why this matters for judging:** Rules §9 says judges check "actual network evidence". A judge who
looks up signal `0x98bf74…` sees **`FACT_CHECK`**. The entry declares `SECURITY_REVIEW_GENERAL`.
`JUDGE_DOSSIER.md §6` discloses this as `TELEGRAPH_INTENT_METADATA_DIVERGENCE`; the **public page
does not disclose it at all** and instead prints a single flat intent plus an unsupported
"same provider" gloss. That is the gap to close.

---

## 4. Downstream behaviour — the HOLD is real, and the mission's phrasing needs one correction

`./scripts/judge_demo.sh` → **PASS, exit 0**, 9 s, 2026-11-07T14:51:05Z. No payment, no signing,
no network, canonical evidence untouched. It exercises **all four** gate outcomes:

| Outcome | Rule | Input |
|---|---|---|
| **REJECT** | G1 | reproduced contradiction (positive replay) |
| **ACCEPT** | G2 | unreproduced claim (negative replay) |
| **HOLD** | **G3** | **the real paid purchase — nothing runnable** |
| **HOLD** | G0 | tampered evidence copy (hash + verdict mismatch detected) |

Ledger: epoch `h2-qualifying-1` `reserved=10000 consumed=10000`, slot **CONSUMED**
(`coord-cf847643ea71044b`), settlement CONFIRMED.

**Correction to the mission brief.** It says "the purchased answer **fails** independent
reproduction". It did not. The precise facts:

```
verification/result.json : { "disposition": null, "ran": false,
                             "reason": "no executable intelligence" }
verdict.json             : verdict INCONCLUSIVE · patch_effect NO_EFFECT
                           reason CONFIRMED_UNDER_POLICY
                           verdict_is_about "the PURCHASED INTELLIGENCE, not the patch"
```

The provider returned `findings: []`, `confidence: 0.55`, its own verdict `"uncertain"`,
`lines_reviewed: 141`, `dependency_scan_performed: false`. **Reproduction never ran, because there
was nothing to run.** The gate then refused to promote the claim → **HOLD (G3)**.

This distinction is not pedantry: "failed reproduction" would mean the claim was tested and refuted.
What actually happened is weaker and more honest — the claim was **never verifiable**, and the gate
declined to act on it. Keep that wording everywhere. **This proven HOLD is categorically different
from a successful verified intelligence result**, which Counterproof has demonstrated only on a
**synthetic planted-regression fixture** (the 3/3 pass-BASE/fail-HEAD run), never on paid input.

---

## 5. Match to the current official rules

Fetched first-hand 2026-11-07: `hackathon.telegraphprotocol.com/rules` (HTTP 200, 75 488 B) and
`/timeline` (200). Window **Nov 1 – Dec 1 2026**, deadline **Dec 1 23:59 UTC**, $7 000 main pool,
**≥70/100 to win**, technical minimum **24/35**.

**Track requirement (Apps & Agents), verbatim:**
> "Your app must make at least one genuinely autonomous machine-to-machine purchase or sale using the
> supported Telegraph flow, **then use the intelligence to perform a meaningful task**. A supported
> testnet implementation can qualify."

| Conjunct | Status |
|---|---|
| ≥1 genuinely autonomous M2M purchase via the supported flow | **SATISFIED** — settled, chain-confirmed, in-window |
| "**then use the intelligence to perform a meaningful task**" | **AT RISK** — the intelligence was unusable; nothing downstream consumed it |

**Mission acceptance (verbatim), five things a reviewer must be able to do:**

| # | Requirement | Status |
|---|---|---|
| 1 | **Run it** — "Run your app with a **new, realistic input**" | **NOT SATISFIED** — needs a live purchase; epoch slot consumed, wallet empty |
| 2 | **Check it** — "Check the **useful result**" | **WEAK** — the result is a HOLD; defensible but a judge may read it as "no result" |
| 3 | **Inspect it** — real Telegraph request + transaction evidence | **SATISFIED (strong)** |
| 4 | **Break it** — test a reasonable failure case | **SATISFIED (strong)** — `judge_demo.sh` steps 4 & 6 |
| 5 | **Reproduce it** — follow your instructions | **SATISFIED** — bundle verified, clone-tested |

Rules §9 "How we verify results" is decisive: *"Judges use your instructions to test realistic
**new inputs**, relevant failures, and actual network evidence"*, and **Mission Verified** requires
*"an independent reviewer **reproduced the qualifying app workflow** on the stated network"*.

### 5.1 Answer to "does the HOLD demonstration qualify, or is one more integration required?"

**One bounded additional integration IS required.** Not because the HOLD is wrong — it is the
product working — but because **two independent rule clauses demand something the HOLD run cannot
provide**: "then use the intelligence to perform a meaningful task", and a reviewer being able to
"run it with a new, realistic input" / reproduce the workflow.

The minimum that closes both:

1. **A reviewer-runnable live purchase on a new input** — a second bounded purchase in a *new*
   epoch, against an intent whose output is *actually runnable* (e.g. `CODE_PATCH_VERIFY`, or a
   provider whose answer carries a counterexample), so at least one paid run reaches **ACCEPT or
   REJECT** rather than HOLD. That makes "use the intelligence to perform a meaningful task"
   demonstrable rather than argued.
2. **Failing that** (wallet/faucet blocked), a documented, funded, one-command path a reviewer can
   execute themselves, plus explicit framing that the HOLD arm is the *honest-unresolved* arm and
   the gate's decision is the useful output.

**Exact cost of option 1 — measured, read-only, 2026-11-07:**

| Item | Value |
|---|---|
| Buyer `0xeA426bDBfA2f10f95E56199C0360eBF254285254` native ETH | **0 wei** |
| Buyer test-token `0xcc194e1a…82Ae17` balance (6 dp) | **2000 atomic** = 0.002 |
| Required per purchase | **10000 atomic** = 0.01 |
| **Shortfall** | **8000 atomic** (0.008) |
| **Real money cost** | **$0.00** — testnet token from a faucet |
| Buyer gas | 0 under EIP-3009 facilitator settlement (buyer currently has 0 ETH regardless) |
| **Actual blocker** | **A human-solved captcha on a faucet.** All three Sepolia faucets are bot-gated (pk910 Turnstile, quicknode 403, triangle 503) |

**No spend has been attempted and none will be without your explicit approval.** The spend timer
`counterproof-h2-qualifying.timer` is **`disabled` + `inactive`** (re-verified this session); only
the read-only `counterproof-h2-formwatch.timer` is enabled/active.

### 5.2 Scoring reality (F6) — the uncomfortable arithmetic

| Criterion | Max | Realistic today | Why |
|---|---|---|---|
| Technical quality & mainnet readiness | 35 (min 24) | 24–30 | Strong engineering; testnet-only, one provider, small N |
| Commercial viability | 25 | 10–16 | Clear problem, no user, no revenue |
| **Genuine independent adoption & retention** | **10** | **0** | Zero external users — stated honestly everywhere |
| Telegraph integration & usage quality | 5 | 4–5 | Real settled purchase, good evidence |
| Reproducibility / demo / verifiable proof | 5 | 3–5 | Bundle + judge_demo strong; **no video** |
| **Organic growth, education, activation** | **20** | **0–2** | Needs ≥3 public updates on separate dates, sharing beyond own team, and an **independent developer acting on the work**. **Nothing has been posted.** |
| **Total** | **100** | **~41–58** | **Below the 70 threshold** |

Even a flawless technical + commercial showing caps at ~70 with 0/30 on the people-dependent
criteria. **The excellence/prize path is not realistically winnable on technical merit alone.**
The reachable target is the **delivery awards** (8 × $225), selected by mission coverage and
distinct accepted apps among *qualifying* entries rather than by raw score — which makes clearing
Section 5 eligibility and "Mission Verified" status the rational objective, and makes the
reviewer-runnable path (§5.1) the highest-value remaining work.

The 20 growth points are also the **cheapest** points available and are currently at zero purely
because nothing has been published. That is a decision for you, not an engineering blocker — see
`H2_MILESTONE_20261114.md`.

---

## 6. Reviewer access — verified end-to-end, with one real gap

| Check | Result |
|---|---|
| Space page | `https://rishidar-counterproof-h2-reviewer.static.hf.space/` → **200** |
| Space repo | `https://huggingface.co/spaces/Rishidar/counterproof-h2-reviewer` → **200** |
| Published files | `index.html`, `style.css`, `README.md`, `.gitattributes`, **`counterproof-h2-submission.bundle` (7 179 807 B)** |
| LFS oid of the published bundle | `468a733700adab33…` = the recorded sha256 ✓ |
| Downloaded from static host | sha256 **`468a7337…89a4`** ✓ |
| Downloaded from `resolve/main` | sha256 **`468a7337…89a4`** ✓ |
| Local recorded expectation | `468a7337…89a4` ✓ **three-way match** |

**Reviewer access to the actual frozen source is SATISFIED** — the bundle is genuinely public and
byte-identical to the sealed local artefact. This closes the old "no reviewer URL / GitHub
suspended" blocker.

**The gap:** the rendered page contains **exactly one hyperlink — Etherscan.** There is no link to
the bundle. A reviewer reading the page is told a bundle exists and given a `git clone` command, but
no URL; they must guess it or find the HF "Files" tab. Fixed in the corrected page (§7).

---

## 7. Prepared but NOT published — your decision

`ops/h2/reviewer-site/index.html` — the corrected page, written this pass and now **promoted in
place** (the pre-correction version is backed up in the session scratchpad). It fixes, with evidence:

1. **F1** — replaces "852 tests pass, 0 skipped" with the measured `820 / 0 / 20` of `840`, and
   explains where 852 came from.
2. **F2** — removes "same provider"; states that `4831` is absent from the catalogue.
3. Adds the full **intent/provider divergence** disclosure (incl. that a judge will see `FACT_CHECK`).
4. **Adds a working download link for the bundle** (§6 gap).
5. "Recorded demonstration" → "Static evidence page — **no video recording exists**".
6. Adds prerequisites (the sandbox dependency, §2.3), the payee ≠ fee_address caveat, the
   test-token-is-not-Circle-USDC caveat, and the `git_dirty: true` provenance caveat.

**RESOLVED 2026-11-07 — PUBLISHED.** (History kept, because the failure mode will recur.)

```
$ hf auth whoami          -> user=Rishidar
$ hf upload Rishidar/counterproof-h2-reviewer index.html index.html --repo-type space
403 Forbidden: you must use a write token to upload to a repository.
$ curl -H "Authorization: Bearer $HF_TOKEN" .../api/whoami-v2
   token role : read
   token name : Gensyn _ redo
```

**The only HF token on this host is `role: read`** (and belongs to an unrelated project), so the
Space cannot have been published with it. The corrected page **has** been promoted to
`ops/h2/reviewer-site/index.html` locally (old version backed up in the scratchpad) and is ready to
go, but the live Space still serves the two wrong claims.

**To finish it, either:**
1. Create a **write** token at `https://huggingface.co/settings/tokens` (scope: write, or
   fine-grained with write access to `Rishidar/counterproof-h2-reviewer`), then
   `export HF_TOKEN=hf_...` and I run one command; **or**
2. Upload `ops/h2/reviewer-site/index.html` yourself via the Space's **Files → Add file** tab —
   it is a single self-contained 9.4 KB HTML file, no build step.

**F7 RESOLVED.** With the refreshed OAuth token (and `env -u HF_TOKEN`, since the stale read-only
`HF_TOKEN` overrides the token file), the corrected `index.html` and `README.md` are **live**:
Space revision `d0e5ae67` → `4b9ce50c` → **`d42ddcce`**. Published bytes fetched back and
**hash-identical** to local; `index.html` verified **25/25** against frozen evidence, `README.md`
**10/10**. Two further false README claims were found and fixed in the same pass — "sandboxed replay
is optional and skips cleanly" (the opposite is true) and `5 failed / 727 passed / 120 skipped` as a
property of the code. Receipts: `ops/h2/PUBLICATION_RECEIPTS.md`.

**`hf upload` gotcha worth keeping:** it calls `create_repo` first, which for a Space needs an SDK
declaration; without one the API returns a misleading `402 Payment Required` about PRO, for a Space
that already exists and is `static`. There is no `--space-sdk` flag — use `HfApi.upload_file()`,
which never calls `create_repo`.

---

## 8. Safety posture (re-verified 2026-11-07)

- `counterproof-h2-qualifying.timer` (spend): **`disabled` + `inactive`**, absent from `list-timers --all`.
- `counterproof-h2-formwatch.timer` (read-only): `enabled` + `active`, next fire 20:54 IST.
- Epoch `h2-qualifying-1` slot **CONSUMED**; no second purchase possible in-epoch.
- **Nothing on this machine can spend.** No purchase, signing, mainnet tx or deploy this session.
- Frozen refs `1d252b7` / `h2-submission` **untouched**. Only `ops/h2/check_form.sh` was modified
  (F4 fix); revert with `git checkout -- ops/h2/check_form.sh`.
- Secrets: `tests/data/*.key` are gitignored throwaway fixtures (`0x11…`/`0xaa…`) written by a test
  fixture, not real keys. No secret read, printed or published.
- **Host risk:** disk **100 % full, 945 MB free** (memory recorded 2.4 GB). This blocked building the
  Docker sandbox image and will block `make bootstrap` for anyone reproducing on this host.

---

## 9. Status summary

| Layer | Status |
|---|---|
| Frozen local package | **READY** — gate green, bundle verified three ways |
| On-chain qualifying purchase | **INDEPENDENTLY_CONFIRMED**, in-window |
| Public reviewer access | ✅ **LIVE AND CORRECTED** — Space revision `d42ddcce`; read-back hash-identical; F1 and F2 withdrawn |
| Nov 14 milestone | **PREPARED, NOT POSTED** (`H2_MILESTONE_20261114.md`) |
| Demo | ✅ **RECORDED** — `ops/h2/demo/counterproof-h2-demo.cast`, 3 m 21 s, all 7 beats, real commands and outputs |
| Additional purchase | **PLANNED, NOT AUTHORIZED** — runbook at `ops/h2/ADDITIONAL_PURCHASE_RUNBOOK.md` |
| Anjoman/forum listing | **NOT LISTED** |
| Official entry | **NOT SUBMITTED** — form 404 on the official host *and* anjoman.ai |
| Registration | ✅ **CONFIRMED by the operator, 2026-11-07.** (The website control is a JS `<button>` with no href and the repo holds no record, so this rests on the operator's confirmation, not on an artifact.) |
| Overall | **ENTRY_NOT_CONFIRMED** |
