# SUBMISSION_EVIDENCE.md — independent verification package

**Purpose.** A reviewer should be able to check Counterproof's central claims
**without trusting the UI, the prose, or the authors**. Everything below runs
offline, from files, with no wallet, no network and no spend.

**Current verdict, stated up front:**

| | |
|---|---|
| Payment (about the money) | `CONFIRMED_UNDER_POLICY` — the purchase happened and settled |
| Verification (about the purchased intelligence) | `INCONCLUSIVE` |
| Patch effect | `NO_EFFECT` |
| Gate (ACCEPT / HOLD / REJECT) | **HOLD** — rule `G3`, "the purchased answer carried no runnable action" |

HOLD is the honest and correct outcome: the money moved, the bought answer was
delivered, but it contained nothing executable, so nothing was independently
established. The system did not pretend otherwise.

---

## 1. Transaction index

| # | Kind | Bundle | Tx | Block | State |
|---|---|---|---|---|---|
| 1 | **QUALIFYING** (in-window) | `evidence/coordination/coord-cf847643ea71044b` | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` | `12037311` | `SETTLED`, 2 confirmations |
| 2–7 | PRE_EVENT validation | `evidence/coordination/coord-*` (6 runs) | see `H2_EVIDENCE_INDEX.md §3` | — | `SETTLED` |
| 8 | gate-closed boundary run | `evidence/coordination/coord-*` | none | — | recorded as a result |
| — | dry runs (no money) | `evidence/h2/2026…` | none | — | `DRY_RUN` |
| — | offline replays | `evidence/demo/{positive,negative}/20261101T1527*` | none | — | regenerable |

Chain: `eip155:11155111` — **Ethereum Sepolia testnet**. Asset: test USDC
`0xcc194e1a843B658526D0D5C431f670028582Ae17`. Buyer
`0xeA426bDBfA2f10f95E56199C0360eBF254285254` (0 ETH — the facilitator pays gas).

## 2. Artifact manifest

`docs/hackathon/EVIDENCE_MANIFEST.sha256` — 90 SHA-256 entries over the
immutable evidence roots (sealed bundles, sentinel, profile, claim-bearing docs).

```bash
scripts/evidence_manifest.sh --check     # every line must print OK
```

Regenerable local state is deliberately excluded: the payment ledger is
git-ignored (it is recreated by SQLite), as are WAL sidecars and build caches.

## 3. Hash scheme

* **Per-artifact:** SHA-256, recorded in each bundle's `hashes.sha256`.
* **Manifest self-hash:** `manifest.json#/manifest_sha256`, computed over the
  manifest *without* its own self-hash field. Consequence: a plain
  `sha256sum -c hashes.sha256` reports exactly one `FAILED` line
  (`manifest.json`) and passes every artifact line. `verify-job` recomputes the
  self-hash the same way the writer produced it, so it passes.
* **Verdict recomputation:** `verify-job` re-derives the verdict as a pure
  function of the sealed evidence and compares it to the stored verdict.
* **Provenance:** the qualifying manifest self-hash is
  `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725`.
* **Immutable identifiers:** purchase
  `sha256:d754754d9b4c43dfc44b9c50dbff7d15defe7a38808bf560f75a28cfd9024770`;
  intent binding root
  `sha256:0e335d02f06e89054b22f1deb879dd9f1292515070979719d5270cd124e9a35e`;
  authorization fingerprint
  `sha256:5bb71bb03467f0581269c2a519aea73ec55faf2f851ba347eed5da1a5532f2d6`;
  signal
  `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a`.

What hashing proves: edits are detectable and internal consistency holds
(**tamper-evident**). What it does not prove: that execution happened, or that
the upstream provider is honest (**not tamper-proof**).

## 4. Verifier instructions

**One command runs all of steps 1–5, plus a tamper case:** `./scripts/judge_demo.sh`
(= `make judge-demo`). It asserts every expectation and exits non-zero on a
mismatch. The individual commands:

```bash
cd /home/parzival/counterproof

# 1. every artifact hash and the verdict recompute; expect 28 artifacts, findings: none
.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b

# 2. the provenance model + sealed-drift check; expect "sealed drift : none"
.venv/bin/counterproof provenance evidence/coordination/coord-cf847643ea71044b \
  --signal evidence/coordination/coord-cf847643ea71044b-provenance/signal_lookup.raw.json \
  --check

# 3. the package manifest; expect 90 × OK
scripts/evidence_manifest.sh --check

# 4. spend accounting; expect events ok: True and exactly one SETTLED row
.venv/bin/counterproof ledger

# 5. render the judge page from the same bytes; expect gate HOLD (rule G3) and exit 0
.venv/bin/counterproof review
```

## 5. Replay instructions (no network, no key, no money)

```bash
./scripts/demo.sh
```

Expected: positive bundle → `CONFIRMED` / `REJECT`; negative bundle →
`REJECTED` / `NO_EFFECT`; both `verify-job` runs report `findings: none`. The
negative case is the load-bearing one: an unreproduced paid claim is discarded.

## 6. Environment requirements

* Python 3.12, `uv` for the pinned venv (`make bootstrap`).
* A sandbox backend for the replay: Docker **or** bubblewrap. `counterproof
  doctor` reports which are usable; the offline demo needs one.
* No GPU, no network, no key, no funds for §4–§5.
* A funded wallet is needed **only** to make a *new* purchase.

## 7. Expected outputs (exact strings)

```
# verify-job
artifacts checked  : 28
stored verdict     : INCONCLUSIVE
recomputed verdict : INCONCLUSIVE
findings           : none (every hash and the verdict recompute)

# review
gate   : HOLD  (rule G3)

# status
event window: OPEN
qualifying sentinel: PRESENT (epoch h2-qualifying-1, settlement CONFIRMED, …)
qualifying slot: CONSUMED (epoch h2-qualifying-1; additional purchase BLOCKED)
```

## 8. Evidence provenance

Every artefact is produced by the tooling in this repository and sealed at the
moment of the run; the qualifying bundle records its sealing commit
(`a43f54bb…`) and a `git_dirty: true` flag, because judge docs were being edited
around it. That flag is preserved rather than cleaned up, so the record shows
what actually happened.

The provider identifier arrives in **two namespaces** — routing id `5530` (the
API/YAML id the acquisition routed on) and registration id `4831` (carried by
the Telegraph receipt claim). They are modelled separately and are not treated
as automatically conflicting; the link is the shared settlement binding
(same `tx_hash`, payer, amount, Telegraph intent).

## 9. Known limitations

* testnet only; test USDC; **no production revenue**.
* one provider, one chain, one asset, one action type, small N. Provider
  *diversity* is not independence.
* settlement is `CONFIRMED_UNDER_POLICY` at depth 2; irreversibility is not
  claimed.
* `INCONCLUSIVE` is about the purchased intelligence, not about the patch.
* the provenance divergence is recorded, not resolved: the protocol's intended
  semantics for that routing field are not established externally.
* hashing is tamper-evident, not tamper-proof.

## 10. What a reviewer can falsify, and how

| Claim | Falsify by |
|---|---|
| "the payment is real and settled" | fetch the tx from a read-only Sepolia RPC |
| "the bundle is unmodified" | `verify-job`, then `evidence_manifest.sh --check` |
| "the verdict recomputes" | `verify-job` compares stored vs recomputed |
| "an unreproduced claim cannot reject a patch" | `./scripts/demo.sh` negative case |
| "no further payment is needed" | `./scripts/h2_autonomous_coordination.sh --status` → slot CONSUMED |
| "the gate fails closed" | `tests/unit/test_reviewer.py` — unverified overrides REJECT; unknown degrades to HOLD |
| "tampering a copy is detected and cannot reach ACCEPT" | `./scripts/judge_demo.sh` step 6 → `[TAMPER] hash mismatch`, gate HOLD rule `G0`; `tests/adversarial/test_break_it_gate.py` |
