# RELEASE_FREEZE.md — frozen release candidate

**Project:** Counterproof · **Track:** Apps & Agents · **Mission:** Model Economy
**Frozen content commit:** `8af91fe929dd034726c1822f96403f3e50b13c96`
**Branch:** `main` · **Remote:** none configured · **Working tree at freeze:** clean
**Validation window (UTC):** `2026-11-01T16:38:31Z` → `2026-11-01T16:42:57Z`
**Freeze stamp:** `2026-11-01T16:38Z` (wall clock; all measured, none projected)

> This document and `FINAL_PREFLIGHT.md` were added in the commit immediately
> after the frozen content commit. `git log --oneline -2` shows both. The content
> commit is the revision every number below was measured at.

Boundaries honoured in this pass: **no new payment, no signing, no broadcast, no
wallet change, no secret exposure, no history rewrite, no deletion of sealed
evidence, no push, no deployment, no submission.**

---

## 1. What is frozen

| | |
|---|---|
| Sealed qualifying purchase | `evidence/coordination/coord-cf847643ea71044b` — untouched, byte-identical |
| Epoch / sentinel | `h2-qualifying-1` → `CONSUMED`, settlement `CONFIRMED` (observed) |
| Ledger | `evidence/ledger/payments.sqlite3` — `events ok: True`, one `SETTLED` row, no new spend |
| Evidence bytes | `git diff --stat evidence/` at the content commit: **empty** |

## 2. Validation at the content commit (re-run, not inherited)

| Check | Command | Result |
|---|---|---|
| Test suite | `pytest -ra` | **801 passed / 0 failed / 17 skipped** (818 collected) in 238.65 s |
| Lint | `ruff check .` | clean (rc 0) |
| Format | `ruff format --check .` | clean, 179 files already formatted (rc 0) |
| Types | `mypy` (strict) | success, 114 source files (rc 0) |
| Evidence manifest | `scripts/evidence_manifest.sh --check` | **90 entries, all OK** (rc 0) |
| Sealed bundles | `counterproof verify-job <each>` | **12 / 12 verify**, `findings: none`, 0 bad |
| Offline replay | `./scripts/demo.sh <dir>` | rc 0 — `CONFIRMED/REJECT` and `REJECTED/NO_EFFECT` |
| Judge path | `./scripts/judge_demo.sh` | `JUDGE DEMO: PASS` (rc 0) |
| Break-it | `pytest tests/adversarial/test_break_it_gate.py` | 12/12 fail-closed, canonical bundle untouched |
| Package | `counterproof --version`, import | ok |
| Site build | `make review` | rc 0, gate `HOLD` (rule `G3`) |

The 17 skips are **bubblewrap-backend tests only**: `bwrap` cannot create
unprivileged user namespaces in this container, so the Docker backend runs instead.
They are skips, not failures, and the Docker path is fully exercised.

## 3. Evidence manifest

`docs/hackathon/EVIDENCE_MANIFEST.sha256` — **90 SHA-256 entries** over the
immutable roots (the sealed qualifying bundle, its provenance overlay, the H2
dry-run bundles, the sentinel, the pinned Telegraph profile, and the claim-bearing
documents). Regenerable local state (the SQLite ledger, caches, the rendered site)
is deliberately excluded. Resealed in this pass after the claim-bearing docs were
corrected; `--check` passes.

**Sealed vs partial:** twelve directories carry a `manifest.json` and all twelve
verify. Two further directories
(`evidence/coordination/coord-c80bd5b3d6bffaa6`, `coord-fa2cca711a395409`) are
*recovery/partial* runs that never reached sealing; they are reported as
`unsealed_partial=2` and are **not** counted as failures. `verify-job` on them
correctly reports `no manifest.json`.

## 4. Defects fixed in this pass (both reproduced before the fix)

1. **Sandbox payloads/snapshots mounted from a daemon-invisible temp dir.** The
   Docker daemon here does not share the caller's `/tmp`, so every payload and
   snapshot mounted from it appeared empty and runs failed with
   `can't open file '/payload/_entry.py'`. Before the fix this made many
   integration/adversarial tests and `./scripts/demo.sh` fail. Fixed by
   `src/counterproof/sandbox/tmp.py`: temp roots are chosen where the *selected
   backend* can read them (explicit override → system temp if visible → a
   workspace-local fallback), with a one-shot visibility probe that degrades to
   "not visible" instead of raising.
2. **Shell scripts died on an unwritable `$TMPDIR`.** `mktemp` obeys `TMPDIR`
   blindly; the exported one was read-only, so `scripts/evidence_manifest.sh
   --check` aborted before checking anything. Scripts (and the PDF build) now pick
   the first writable candidate.
3. **`counterproof inspect` refused a sealed job-bundle directory.** It now lists
   a job bundle from its own `hashes.sha256` and `--artifact` pretty-prints a
   named file; the `run` tar-bundle path is unchanged.

## 5. Known limitations (unchanged, state them honestly)

* one provider, one chain (Ethereum Sepolia **testnet**), one asset (test USDC),
  one action type, small N — provider *diversity*, not independence;
* the live purchase proved the **gap**: payment `CONFIRMED_UNDER_POLICY` (depth 2,
  not irreversible), purchased intelligence `INCONCLUSIVE`, gate `HOLD`;
* zero external users, zero production revenue, all evidence first-party;
* mainnet is configuration-only and unexercised on chain;
* no third-party audit, no coverage gate, no mutation score gate;
* hashing is tamper-**evident**, not tamper-proof;
* `LICENSE.PENDING` is unresolved;
* open security items F1, F7, F9, F11, F13, F14, F16–F19, F21–F23 in
  `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md` — F1 is the overlapping-run
  double-send window (single-process at-most-once is safe and tested).

## 6. Security recheck (this pass)

* **Secrets:** the payer key (`~/.secrets/counterproof-h2.sepolia.key`) and the
  sponsor key never appear in tracked files; `.env`, `*.key` are git-ignored and
  only `.env.example` (placeholders) is tracked; `wallet_state_*.json` in bundles
  are public reads (`holds_key: false`, `read_only: true`).
* **Subprocess:** no `shell=True`, no `os.system`, no `eval`/`exec`, no `pickle`;
  argv vectors are lists.
* **Deserialisation:** `yaml.safe_load` only; JSON everywhere else; the archive
  extractor validates every member and destination before writing.
* **Path handling:** bundle-relative paths are resolved and rejected on escape
  (tested); archive members are checked for traversal.
* **Replay / duplicate purchase:** durable attempt marker before the socket write;
  epoch sentinel blocks a same-epoch repurchase; release guard releases once.
* **Fail-open:** an unverifiable or unrecognised bundle/decision degrades to HOLD.

## 7. Manual / external actions still outstanding

| # | Action | Why a human | Status |
|---|---|---|---|
| 1 | Push to a remote | no remote is configured | **outstanding** |
| 2 | Submit the hackathon form / upload | irreversible publication | **outstanding** |
| 3 | Optionally tag the revision | release bookkeeping | optional |
| 4 | Optionally host `docs/hackathon/site/` | the page is offline-safe from `file://` | optional |
| 5 | Optional further live purchase | needs a new epoch or a fresh wallet; not required | optional |

**No further payment is required.** The qualifying epoch slot is consumed; a
repeat in the same epoch spends nothing.

See [`FINAL_PREFLIGHT.md`](FINAL_PREFLIGHT.md) for the go/no-go and
[`COMPLIANCE_MATRIX.md`](COMPLIANCE_MATRIX.md) for the rule-by-rule evidence.

---

## Amendment — 2026-11-02 (re-measured and extended; this supersedes the freeze above)

The freeze above records what was measured **at content commit `8af91fe`** and is
left unchanged, because a freeze record that is edited to match later numbers is
not a record. What follows was measured after it.

**What changed in the repository after the freeze**

1. `src/counterproof/evidence/onchain.py` — an independent on-chain re-check of a
   sealed bundle's settlement claim, plus `make verify-onchain`. It closes the one
   place where this project did not apply its own standard to itself: `verify-job`
   is offline and so cannot distinguish a real settlement from a self-consistent
   fabrication. Read-only (`eth_chainId`, `eth_getTransactionReceipt`,
   `eth_getBlockByNumber`); nothing is signed, sent or spent.
2. `tests/unit/test_onchain_recheck.py` — 22 cases against a stubbed RPC, covering
   the three outcomes that must never be confusable: confirmed, refuted, and
   *could not learn*.
3. `REPRODUCIBILITY.md` and `POST_HACKATHON.md` — new.
4. Documentation corrections listed under "Claims corrected" below.

**No evidence byte changed.** No new payment, no signing, no broadcast, no wallet
change, no secret touched, no history rewrite, no sealed bundle modified, no push.

**Validation re-measured 2026-11-02 on Ubuntu 24.04.5, Python 3.12.3, Docker
29.8.2, bubblewrap 0.9.0**

| Check | Result |
|---|---|
| `pytest -ra` | **840 passed / 0 failed / 0 skipped** (840 collected) in 251.01 s, 13:05:13Z→13:09:24Z |
| `ruff check .` / `ruff format --check .` | clean / 181 files already formatted |
| `mypy` (strict) | success, 115 source files |
| `scripts/evidence_manifest.sh --check` | 90 entries, all OK |
| sealed bundles | **12 / 12** verify, `findings: none` |
| `./scripts/demo.sh <dir>` | rc 0 — `CONFIRMED/REJECT` and `REJECTED/NO_EFFECT`, 30 artifacts each |
| `./scripts/judge_demo.sh` | `JUDGE DEMO: PASS` in 13 s |
| `counterproof doctor` | all critical checks passed; both sandbox backends usable; devnode 200, 1870 providers |
| `make verify-onchain` | **`INDEPENDENTLY_CONFIRMED`**, exit 0 |

**New independent evidence**

* The sealed settlement was re-established from a public Sepolia endpoint: block
  `12037311`, that block's hash, log indexes `25`/`26`, amount `10000` atomic,
  authorizer, payee and token all reproduced. The capture-time observation used
  `depth_2_confirmations`; the re-check satisfied the **stricter** `finalized_head`
  rule at 10 940 confirmations. Still `CONFIRMED_UNDER_POLICY`, **not**
  "irreversible".
* All **8** transaction hashes published across the judge documents (qualifying + 6
  validation + 2 funding) exist on chain at exactly their claimed block numbers
  with receipt status `1`.
* An independent secrets scan of every tracked file (64-hex strings and key-shaped
  keywords) returned only transaction hashes, manifest digests and code
  identifiers. `tests/data/*.key` are generated test fixtures (`0x1111…`,
  `0xaaaa…`), gitignored and untracked.

**Claims corrected in this amendment**

| Was | Measured | Where |
|---|---|---|
| "801 passed / 17 skipped", with the skips explained as an environment limitation | 840 passed / 0 skipped on this host; 801/17 only where `bwrap` cannot create unprivileged user namespaces. Both are true in their own environment; only one was published | 9 documents; `REPRODUCIBILITY.md` §7.4 |
| demo bundle "job ids deterministic" | the id function is pure, but the demo rebuilds its fixture repo with unpinned commit dates, so job ids and bundle names change per run. The verdicts do not | `CURRENT_STATE.md` §3; `REPRODUCIBILITY.md` §7.2 |
| `make review` implied reproducible | byte-identical except one embedded generation timestamp, and it dirties a tracked path | `REPRODUCIBILITY.md` §7.1 |
| the pinned RPC implied usable for re-verification | it served the sealed receipt in **1 of 5** attempts; four other public endpoints measured | `REPRODUCIBILITY.md` §7.3 |

**Still outstanding, unchanged:** push to a remote (none configured) and submit the
form. Both are human steps. No further payment is required.
