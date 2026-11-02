# H2 evidence index

**The distinction this file exists to make:** *Pre-event validation* is **not** H2 qualifying volume.
They are separated visually and by name throughout.

| | |
|---|---|
| Event window (UTC) | `2026-11-01T00:00:00Z` … `2026-12-01T23:59:59Z` |
| Machine clock at this audit | `2026-11-01T03:32Z` — the window is **open** |
| Repository | `/home/parzival/counterproof`, branch `main`, qualifying bundle sealed at `a43f54bb57b426dfedb10cd781e45a4ee67edf88` |
| **QUALIFYING EVENT-WINDOW TRANSACTIONS** | **1** (`coord-cf847643ea71044b`, sealed and frozen) |
| PRE_EVENT validation transactions | 6 |
| Qualifying sentinel | **`PRESENT`** — epoch `h2-qualifying-1`, settlement `CONFIRMED`, `purchase_count: 1`; same-epoch repurchase `BLOCKED` |
| Preserved non-qualifying record | `state/history/pre_event_validation-20261031T172356Z.json` |
| Scheduled qualifying run | `counterproof-h2-qualifying.timer` — the `2026-11-01T00:07Z` fire completed the slot |

---

## 1. ✅ H2 QUALIFYING EVENT TRANSACTION — exactly **one**

The one qualifying purchase ran inside the window and is sealed. It spent once and settled under
policy. The purchased answer carried no runnable block, so the semantic verdict is `INCONCLUSIVE`.
No second qualifying payment has occurred; the sentinel blocks one in the same epoch.

| Field | Value |
|---|---|
| Epoch | `h2-qualifying-1` |
| Coordination / job | `coord-cf847643ea71044b` / `job-437fbb632bfb2ff5` |
| UTC | created `2026-11-01T00:07:01Z` · submitted `00:07:42Z` · confirmed `00:07:54Z` |
| Tx hash | `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd` |
| Block / confirmations | `12037311` / 2 (`DEPTH_2`, `CONFIRMED_UNDER_POLICY`) |
| Amount | `10000` atomic test USDC |
| Purchase id | `sha256:d754754d9b4c43dfc44b9c50dbff7d15defe7a38808bf560f75a28cfd9024770` |
| Signal hash | `0x98bf74226b838362b7aaf3f912422944c54e63230481bac4dc4206830488a92a` |
| Manifest self-hash | `4bf6d10ca6cdad64bda2c75c6c9419ecce90a26c36c6a0b6ee41533dc0c92725` |
| Verdict | `INCONCLUSIVE` / `NO_EFFECT`; provenance warning `TELEGRAPH_INTENT_METADATA_DIVERGENCE` |
| Evidence | `evidence/coordination/coord-cf847643ea71044b/` |

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b   # 28 artifacts, findings: none
```

Full record: `H2_QUALIFYING_RUN.md`. Neutral metadata note: `TELEGRAPH_PROVENANCE_NOTE.md`.

> `sha256sum -c hashes.sha256` reports `manifest.json: FAILED` in both the sealed bundle and the
> dry-run bundle. That line is the manifest **self-hash**, computed without the field that stores it;
> `verify-job` recomputes it the same way and passes. All 28 artifact lines verify, by construction.

---

## 2. ⚠️ PRE_EVENT VALIDATION TRANSACTIONS (6) — do **not** count these as qualifying volume

Purpose of these runs: de-risk the qualifying run a few hours before the window opened. All
`purpose: VALIDATION`, all `event_window: PRE_EVENT`, all on 2026-10-31.

Every row below was **re-fetched from a read-only Sepolia RPC during this audit**
(`eth_getTransactionReceipt` against `https://ethereum-sepolia-rpc.publicnode.com`, chain id
`11155111`): `status = 1`, `to = 0xcc194e1a…` (the pinned test USDC), exactly **2 logs**
(`AuthorizationUsed(address,bytes32)` then `Transfer(address,address,uint256)`).

| # | Epoch | Coordination | Job id | UTC (intent created) | Tx hash | Block | Confirmations pol. | Result | Duplicates |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `validation-1` | `coord-c80bd5b3d6bffaa6` | `job-5fb66b203549c13e` | 2026-10-31T16:54:47Z | `0xe0f60cc07811f49464d0003f15c35c238dbf6bb2d0d006d385a4ea2b6b9ac2d2` | 12035165 | late revision | response lost, **recovered from chain** | 0 |
| 2 | `validation-2` | `coord-fa2cca711a395409` | `job-7dee85afa09f5a9f` | 2026-10-31T16:57:25Z | `0xcc3793669d241109c3ccfdb8b588c60743f7a18e52ec7d7d22396471cba1ba42` | 12035180 | late revision | crashed after delivery, **recovered from chain** | 0 |
| 3 | `validation-3` | `coord-6ffec07cc4c37c5c` | `job-c7343ecdd51e7741` | 2026-10-31T16:59:19Z | `0x7d0a1279619f0b125279f8cf248ce170a60ba1699e9bc8067a99826d811c9457` | 12035189 | sealed → late revision | sealed; `INCONCLUSIVE` (semantic gap) | 0 |
| 4 | `validation-4` | `coord-753c8c22ddc7ce8a` | `job-f70705b1bbc7ef1a` | 2026-10-31T17:07:47Z | `0x743e6794bb78b006caffbb483d284fef96e5714429131f95d8b7afb8afd53faa` | 12035229 | `INCLUDED`, depth missing | sealed; observer accepted "included" too early | 0 |
| 5 | `validation-5` | `coord-e7561a092e78300d` | `job-80d804dd72acc509` | 2026-10-31T17:09:10Z | `0xf189384d9ee91a170849c7d44ba9e356b611b7baf66dfe205ae53997d2af0b17` | 12035238 | `INCLUDED`, 0 confs | sealed; depth-wait still missing in the outer retry | 0 |
| 6 | **`validation-6`** | `coord-d373f8021b658583` | `job-9f71286f2fec4ff3` | 2026-10-31T17:11:02Z | `0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c` | 12035248 | **`SETTLED` in-run, depth 2** | **`PARTIAL_AUTONOMY`**, 18/18 autonomous | 0 |

**Aggregates (measured, not estimated):**

| | |
|---|---|
| payments | 6, one-shot, **0 duplicates** |
| total spent | **0.06 test USDC** (60 000 atomic, 10 000 per call) |
| settlement gas (facilitator-paid) | 985 440 gas; the buyer holds **0 ETH** and never submits |
| funding mints executed autonomously | 6 txs, 254 052 gas, **8 468 400 wei** total fee (recomputed from receipts in this audit) |
| buyer endpoint | 0.002 test USDC, 0 ETH |

> **Documentation discrepancy found in this audit.** `docs/COORDINATION_RESULTS.md` states
> *"12 605 076 wei across 6 bounded mint transactions"*. Recomputing `gasUsed × effectiveGasPrice`
> over the six mint receipts gives **8 468 400 wei**; the number is not reproducible from receipts, and
> the recorded per-run *estimates* (`sponsor_gas_estimate_wei`) sum to 16 905 000 across eight runs.
> The doc has been corrected to the receipt-derived figure with the estimate basis noted.

### 2b. Dry-run bundles — no money at all

| Bundle | Purpose | Event label | Verdict | Artifacts |
|---|---|---|---|---|
| `evidence/h2/20261031T130231Z-job-9e3df0319f89b75e` | `DRY_RUN` (live 402, real signature) | `PRE_EVENT` | `INCONCLUSIVE` / `NO_EFFECT`, reason `DRY_RUN` | 17 |
| `evidence/coordination/coord-4f6a59a89b73729d` | `DRY_RUN` | `PRE_EVENT` | `INCONCLUSIVE` / `NO_EFFECT` | sealed |
| `evidence/coordination/coord-4f6a59a89b73729d-2` | `DRY_RUN` at the closed live gate | `PRE_EVENT` | `HUMAN_INTERVENTION_REQUIRED` | sealed |
| `evidence/coordination/coord-4f6a59a89b73729d-3` | `DRY_RUN` rerun | `PRE_EVENT` | `INCONCLUSIVE` / `NO_EFFECT` | sealed |

### 2c. The six payment transactions are **not** the only on-chain activity

Twelve transactions are referenced in the coordination evidence in total: **6 funding mints** (sponsor)
and **6 settlements** (facilitator). None is a transaction submitted by the buyer — the buyer holds
zero ETH by design.

---

## 3. Explorer appendix — copy/paste

Base: `https://sepolia.etherscan.io/tx/`

```
# settlements (facilitator-submitted, status 1)
0xe0f60cc07811f49464d0003f15c35c238dbf6bb2d0d006d385a4ea2b6b9ac2d2   block 12035165
0xcc3793669d241109c3ccfdb8b588c60743f7a18e52ec7d7d22396471cba1ba42   block 12035180
0x7d0a1279619f0b125279f8cf248ce170a60ba1699e9bc8067a99826d811c9457   block 12035189
0x743e6794bb78b006caffbb483d284fef96e5714429131f95d8b7afb8afd53faa   block 12035229
0xf189384d9ee91a170849c7d44ba9e356b611b7baf66dfe205ae53997d2af0b17   block 12035238
0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c   block 12035248

# funding mints (sponsor-submitted, status 1, 42 342 gas each)
0xf8a04aae55f1868bffcde9f749ce2add20f1ed2aa13c0d3b9e8b485df219ea96   block 12035178
0xce0457d5ad5c130b3d1bb278fd79dc8666e43193edabd54c24f638abb5c1a2a4   block 12035187
0xa86ed74c44e5285b1c2fa304f50e40c7473feabb55a0e97650fd99cb7fb171e3   block 12035224
0x36ba5c2071591026235005c2b10af5d70f40ed1550380916813defbb9f7245b6   block 12035236
0xf9a8132530426fdfe9be290194d5d0f6979322ea177fb8baa24c5b4edbccc963   block 12035246
0x3632bf11d3d6b42bfffbe2415bf74ef64be3d90a23235e820f8275efc8a2c540   block 12035883
```

Party addresses (not secrets):

```
buyer / authorizer   0xeA426bDBfA2f10f95E56199C0360eBF254285254
token (test USDC)    0xcc194e1a843B658526D0D5C431f670028582Ae17
node payee           0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b
sponsor              0x8fd379246834eac74B8419FfdA202CF8051F7A03
```

---

## 4. Bundle anatomy — where to look, in order

For any bundle under `evidence/coordination/<coord-id>/`:

| Read this | To see |
|---|---|
| `run_context.json` | UTC, event-window label, chain, commit, dirty flag, honesty block |
| `coordination_intent.json` + `.pre_binding.json` | the frozen, hashed agreement; provider/chain/token/amount/recipient bound **before** signing |
| `provider_selection.json` | everyone considered, who was chosen, and why |
| `quote.json` | the decoded 402 as observed |
| `authorization.json` | the EIP-3009 fields, no signature |
| `payment_submission.json` | one submission, HTTP status |
| `payment_observation.json` | the **separate** observer's finding; `observer_is_not_the_submitter: true` |
| `settlement_proof.json` | tx, block, matching `AuthorizationUsed` + `Transfer` log indices |
| `provider_response.json` + `.sha256` | delivered bytes and their digest |
| `provider_action.json` | the constrained action (`RUN_PYTEST_FILE` or `NO_TEST`) |
| `verification/result.json` | classification, differential, origin, disposition |
| `reconciliation.json` | findings **and** mismatches, recomputed from files |
| `coordination_trace.jsonl` | hash-chained journal, one line per event, with `prev_hash` |
| `hashes.sha256`, `manifest.json` | content addresses over all of the above |
| `REPORT.md` | human narrative generated **from** the journal, not written by hand |

Verification, offline, no key, no network:

```bash
counterproof verify-job <dir>          # recomputes every hash AND re-derives the verdict
counterproof coordinate --reconcile <dir>
counterproof provenance <dir> --signal <raw-signal-body> --check
```

The last command models the two provider identifier namespaces and the five intent layers without
writing into the sealed directory. It emits `TELEGRAPH_INTENT_METADATA_DIVERGENCE` as a non-fatal
warning and reports sealed drift separately.

---

## 5. Exact reproduction workflow

### Prerequisites
Python 3.12 · `uv` · `git` · `bubblewrap` (required) · Docker with the sandbox image (preferred, for
the cgroup-backed isolation guarantees). ~2 GiB disk, outbound 443 only for the optional live steps.

### 1. Environment
```bash
cd ~/counterproof
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh          # one-time; needs network
```

### 2. Health (one unpaid GET, no signing)
```bash
.venv/bin/counterproof doctor             # expect "all critical checks passed"
```

### 3. Deterministic demo — **no network, no key, no money**
```bash
./scripts/demo.sh
.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*   # exit 0, findings: none
.venv/bin/counterproof verify-job evidence/demo/negative/*-job-*   # exit 0, verdict REJECTED recomputes
```
Expected verdicts: `positive → CONFIRMED / REJECT`; `negative → REJECTED / NO_EFFECT`.

### 4. Committing test baseline
```bash
.venv/bin/python -m pytest -ra            # 840 collected: 840 passed / 0 skipped here; 801/17 where bwrap is unusable
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
```

### 5. Re-verify a real testnet bundle (offline)
```bash
.venv/bin/counterproof verify-job evidence/h2/20261031T130231Z-job-9e3df0319f89b75e
.venv/bin/counterproof verify-job evidence/coordination/coord-cf847643ea71044b   # qualifying, 28 artifacts
```
Expected: `findings: none` and exit 0 for both. The dry run checks 17 artifacts; the qualifying
bundle checks 28 and recomputes `INCONCLUSIVE`.

### 6. Unpaid dry run against the LIVE node
```bash
./scripts/h2_run.sh
```
Real discovery, real 402, real EIP-3009 signature recovered locally, **no money**.

### 7. Optional: ONE bounded live purchase
Requires `COUNTERPROOF_ENABLE_REAL_PURCHASE=true` and a funded key at
`~/.secrets/counterproof-h2.sepolia.key` (address printed by `scripts/h2_wallet.sh`; the key is never
printed unless asked).
```bash
COUNTERPROOF_ENABLE_REAL_PURCHASE=true ./scripts/h2_run.sh --live
```
A same-epoch re-run does **not** re-spend. A deliberate repurchase needs a new epoch:
`COUNTERPROOF_ACQUISITION_EPOCH=h2-2`.

### 8. The qualifying coordination path
```bash
./scripts/h2_autonomous_coordination.sh --status    # window + sentinel classification
./scripts/h2_autonomous_coordination.sh             # dry
./scripts/h2_autonomous_coordination.sh --live      # ONE qualifying purchase, after the window opens
```

---

## 6. Evidence inventory at audit time

| Path | Size | Contents |
|---|---|---|
| `evidence/h2/` | ~200 KiB | 2 dry-run bundles |
| `evidence/coordination/` | ~1.4 MiB | 8 sealed bundles (4 pre-event validation, 3 dry runs, 1 qualifying) + 2 partial recovery dirs + ledger |
| `evidence/coordination/coord-cf847643ea71044b-provenance/` | 8 KiB | additive provenance overlay: raw signal lookup, derived model, hashes (sealed bundle untouched) |
| `evidence/demo/` | ~450 KiB | 2 sealed demo bundles (positive ×1, negative ×1), regenerated 2026-11-01 |
| `evidence/ledger/payments.sqlite3` | 76 KiB | durable payment state (git-ignored) |
| `docs/u3-evidence/` | 1.8 MiB | historical live-probe captures (raw headers, decoded challenges) |

**Not committed / regenerable:** `evidence/ledger/`, `evidence/target/`, `evidence/jobs/`,
`evidence/coordination/ledger.sqlite3`, `benchmark/runs/` (see `.gitignore`).
