# JUDGE_DOSSIER.md

**Counterproof** — Apps & Agents, Telegraph Hackathon Season II.
The one-sentence thesis: **when purchased machine intelligence is about to
trigger an irreversible action, Counterproof decides whether the evidence is
trustworthy enough to ACCEPT, HOLD or REJECT that action.**

Everything below is checkable. Nothing here is a mock-up, and nothing is a
projection.

---

## 1. Look at this first (60 seconds)

**One command, no payment, no secret, no network:**

```bash
cd /home/parzival/counterproof
./scripts/judge_demo.sh          # = make judge-demo
```

It verifies the frozen, already-paid purchase, replays both gate outcomes
offline, prints the gate on the live bundle, then **damages a copy** and shows the
gate fail closed. It ends `JUDGE DEMO: PASS`; it exits non-zero, with one clear
`FAIL` line, if any expectation is unmet. Requirements matrix:
[`docs/hackathon/COMPLIANCE_MATRIX.md`](docs/hackathon/COMPLIANCE_MATRIX.md).
No-context walkthrough: [`docs/hackathon/JUDGE_QUICKSTART.md`](docs/hackathon/JUDGE_QUICKSTART.md).

Then the page:

```bash
make review            # builds a static read-only page from the sealed bundle
xdg-open docs/hackathon/site/index.html
```

The page opens **on the live, sealed, already-paid run** and prints one word at
the top: **HOLD**, rule `G3` ("the purchased answer carried no runnable action,
so nothing was executed"), with the artifact it read. That single word is the
product.

Then, in a terminal:

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
```

Output: `28 artifacts checked`, `findings: none`, `recomputed verdict: INCONCLUSIVE`.

## 2. Strongest technical proof — the gate is deterministic and fails closed

The gate is a pure function of sealed evidence, with a stable rule id:

| Rule | Condition | Word |
|---|---|---|
| `G0` | the bundle does not re-verify | HOLD (overrides everything) |
| `G1` | blocking counterexample reproduced BASE-pass / HEAD-fail 3/3 | REJECT |
| `G2` | the claim was executed and did *not* distinguish BASE from HEAD | ACCEPT |
| `G3` | the answer carried no runnable action | HOLD |
| `G4` | local verification errored | HOLD |
| `G5` | unknown shape | HOLD |

Two properties fall out of the table and are unit-tested
(`tests/unit/test_reviewer.py`): **an unknown shape degrades to HOLD, never to
ACCEPT**, and **a broken hash chain overrides even a REJECT**. A malformed or
missing artefact cannot silently become an ACCEPT.

That is tested against the *real sealed bundle*, not a mock:
`tests/adversarial/test_break_it_gate.py` copies it, applies twelve attacks
(hash mismatch, missing/malformed/edited manifest, forged `CONFIRMED` claim,
truncated artifact, deleted required file, path escape), asserts `G0` every time,
and asserts the canonical bundle is byte-identical afterwards. `./scripts/judge_demo.sh`
step 6 shows the same thing live on a copy.

Reproduce the mechanism on both outcomes offline (no network, no money):

```bash
./scripts/demo.sh
```

positive bundle → `CONFIRMED` / patch `REJECT` (gate `G1`); negative bundle →
`REJECTED` / patch `NO_EFFECT` (gate `G2`). The negative one is the point:
Counterproof is **not** forwarding a paid answer.

## 3. Strongest Telegraph-native proof — a real 402/x402 settlement, observed by a third party

| Field | Value |
|---|---|
| Settlement tx | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` |
| Chain / block | `eip155:11155111` (Ethereum Sepolia, **testnet**) · block `12037311` |
| Payment | 10 000 atomic test USDC, `CONFIRMED_UNDER_POLICY` at depth 2 |
| Endpoint | `https://devnode.telegraphprotocol.com/engine/v1/ask/5530` → HTTP `402`, then one HTTP `200` |
| Provider | Telegraph Verity Intelligence — routing id `5530`, registration id `4831` |
| Authorization | EIP-3009, signed locally, recovered locally, `authorizationState = true` read back on-chain by an observer that is **not** the submitter |
| At-most-once | attempt marker committed before the socket write; repeated epoch does not re-spend — and **demonstrated unattended: 18 timer firings with real purchasing enabled, 18 blocked before signing, 0 spend, 0 failures** ([`docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md`](docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md)) |
| Submission count | exactly one — the sealed bundle records `one_submission_only` |

The discovery, the priced challenge, the payment path and the settlement are all
real Telegraph protocol surface, not a local simulation.

## 4. Strongest commercial / product argument

Coding agents grade their own homework: the tests and the patch come from the
same process and share the same blind spots. Buying a second opinion is cheap
and easy — but a bought opinion is just a *claim*, and acting on a claim is the
irreversible part.

Counterproof makes the boundary explicit and priced:

* the purchase is capped (`per_call_cap_usdc: 0.01`, epoch cap `0.10`) and
  at-most-once;
* the paid answer is recorded and then **ignored** until it is reproduced;
* an unreproduced claim cannot reject a patch — only a locally reproduced
  contradiction against a property the repository itself declared can;
* when the bought answer is unusable, the outcome is HOLD, not a merge.

That is the missing trust layer for agent economies: **purchase is cheap, trust
is not**. The same gate generalises to any irreversible action behind any
purchased signal.

## 5. Strongest reproducibility proof

The whole claim set is recomputable offline, from files, with no key and no
network:

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b   # 28 artifacts, verdict recomputed
counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json --check
counterproof ledger                                                    # events ok: True, one SETTLED row
sha256sum -c evidence/coordination/coord-cf847643ea71044b-provenance/hashes.sha256
```

Manifest self-hash `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725`.
`verify-job` recomputes the manifest self-hash the same way the writer built it,
which is why the documented `sha256sum -c` reports exactly one `FAILED` line
(`manifest.json`) — it is the self-hash convention, not corruption.

What hashing does and does not prove: it is **tamper-evident** (edits are
detected, internal consistency holds). It is not tamper-*proof* and it does not
prove that execution happened.

### …and one check that is deliberately *not* offline

Offline recomputation proves the bundle is internally consistent. It cannot, by
construction, tell a real settlement from a self-consistent fabrication — both are
only bytes in the bundle. So the project's own standard ("a claim is not evidence
until it is reproduced against something the claimant does not control") is applied
to Counterproof's own payment claim:

```bash
make verify-onchain      # read-only: eth_chainId, eth_getTransactionReceipt, eth_getBlockByNumber
```

Measured 2026-11-02T13:04Z → **`INDEPENDENTLY_CONFIRMED`, exit 0**. Every field the
bundle asserts — block `12037311`, that block's hash, log indexes `25`/`26`, amount
`10000` atomic, authorizer, payee and token — was reproduced from a public Sepolia
endpoint. The capture-time observation used `depth_2_confirmations`; the re-check
satisfied the **stricter** `finalized_head` rule at 10 940 confirmations. It is
still `CONFIRMED_UNDER_POLICY`, **not** "irreversible".

All **eight** transaction hashes published across the judge documents (the
qualifying settlement, the six validation settlements and the two funding
transactions) were independently confirmed to exist at exactly their claimed block
numbers with receipt status `1`.

Exit codes matter here, and `UNVERIFIED` is not a failure: a public endpoint that
does not serve a historical receipt answers `result: null`, which looks exactly
like a transaction that never existed. The pinned endpoint did that on 4 of 5
attempts (see [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) §7.3), so the check retries
and falls through a list of endpoints, and reports `UNVERIFIED` (exit 3) rather than
`MISMATCH` when nothing could answer — a flaky endpoint must never be able to make a
true claim look refuted. Only a *served* receipt that disagrees exits 1.

## 6. Exact live evidence, in one place

*Sealed qualifying run — `coord-cf847643ea71044b`, epoch `h2-qualifying-1`,
executed `2026-11-01T00:07:01Z`…`00:07:54Z`, `IN_EVENT_WINDOW`.*

| | |
|---|---|
| Verdict | `INCONCLUSIVE` **about the purchased intelligence**; patch effect `NO_EFFECT` |
| Why | the paid answer was a static heuristic scan with zero runnable Python blocks → nothing local ran |
| Purchase id | `sha256:d754754d9b4c43dfc44b9c50dbff7d15defe7a38808bf560f75a28cfd9024770` |
| Intent hash | `sha256:0e335d02f06e89054b22f1deb879dd9f1292515070979719d5270cd124e9a35e` |
| Ledger | epoch `h2-qualifying-1` reserved=consumed=10000, one `SETTLED` row |
| Sentinel | `state/h2_coordination_complete.json` → any further purchase in this epoch is blocked |
| Provenance warning | `TELEGRAPH_INTENT_METADATA_DIVERGENCE` — non-fatal; routing metadata names `FACT_CHECK` while the direct request names `SECURITY_REVIEW_GENERAL`/`SECURITY_REVIEW`. Payment stays `CONFIRMED`; verdict stays `INCONCLUSIVE`. |

The honest headline is that **the live run proves the gap, and the offline demo
proves the mechanism** — the paid answer did not execute, and the product's
correct response to that was HOLD rather than a confident merge.

## 7. Demo sequence (3 minutes)

0. `./scripts/judge_demo.sh` → the whole path in one command: integrity, replay,
   gate, tamper. Point at `REJECT (G1)`, `ACCEPT (G2)`, `HOLD (G3)`, `HOLD (G0)`.
1. `make review` → open the page. Point at **HOLD / rule G3** and the artifact it read.
2. Click an artifact path in section 4 — you are reading the sealed bytes.
3. Section 7: the paid answer produced no BASE/HEAD runs; the two replay bundles
   below show the mechanism producing `REJECT` and `ACCEPT` honestly.
4. `counterproof verify-job evidence/coordination/coord-cf847643ea71044b` → 28 artifacts, findings none.
5. `./scripts/demo.sh` → both replay outcomes verified offline.
6. `./scripts/h2_autonomous_coordination.sh --status` → window OPEN, slot CONSUMED,
   so **no further payment is needed**.
7. Close on the thesis: purchased intelligence was recorded, ignored until
   reproduced, and the action was held when it could not be.

## 8. What is *not* claimed

* testnet only; test USDC; no production revenue;
* one provider, one chain, one asset, one action type, small N — provider
  *diversity*, never independence;
* `CONFIRMED_UNDER_POLICY`, not irreversible;
* the purchased-intelligence verdict is not a statement that the patch is safe;
* no external users; every artefact is first-party;
* hashing is tamper-evident, not tamper-proof.

Full claim boundaries: [`CLAIMS.md`](CLAIMS.md). Stale-claim audit:
[`docs/hackathon/STALE_CLAIM_SWEEP.md`](docs/hackathon/STALE_CLAIM_SWEEP.md).
