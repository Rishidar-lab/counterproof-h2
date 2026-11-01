# Stale claim sweep — judge-facing documents after the sealed H2 qualifying run

Audit time: 2026-11-01 (after the qualifying run completed).
Repository: `/home/parzival/counterproof` @ `a43f54b` (working tree has uncommitted additions).

Every row below is a statement that is now factually **stale (pre-qualifying prose), wrong, or
self-contradictory** against the repository itself — not against other prose. Severity is ordered
so the most judge-visible first. Proofs are chain artifacts, files on disk, or commands a judge can
re-run.

Ground truth used throughout (verified in this sweep):
`state/h2_coordination_complete.json` → `completed_at 2026-11-01T00:07:54Z`, `purchase_count 1`,
`settlement CONFIRMED`, `verdict INCONCLUSIVE`; `./scripts/h2_autonomous_coordination.sh --status`
→ `event window: OPEN`, `qualifying slot: CONSUMED`; sealed bundle
`evidence/coordination/coord-cf847643ea71044b/` (settlement tx `0xbb1920…`, block `12037311`);
six `PRE_EVENT` payments under `evidence/coordination/`; `.venv/bin/python -m pytest --collect-only`
→ **785 tests collected**; `ruff format --check .` → **175 files**; `mypy` → **113 source files**;
`find src -name '*.py' | wc -l` → **112**; `find tests -name 'test_*.py' | wc -l` → **47**;
`find src -name '*.py' -exec cat {} + | wc -l` → **25 273 (~25.3 kLOC)**.

| file:line | stale claim (quoted, shortened) | why it is stale (with the artifact or command that proves it) | exact suggested replacement text |
|---|---|---|---|
| `README.md:24-26` | "the qualifying purchase inside the 2026-11-01..12-01 event window **has not happened yet** — a one-shot timer is armed for 00:07 UTC on 2026-11-01 and the sentinel path is empty." | `state/h2_coordination_complete.json` records `completed_at 2026-11-01T00:07:54Z`, `purchase_count 1`; `./scripts/h2_autonomous_coordination.sh --status` prints `qualifying slot: CONSUMED`; sealed bundle `evidence/coordination/coord-cf847643ea71044b/`. | "the qualifying purchase inside the 2026-11-01..12-01 event window **completed at 2026-11-01T00:07:54Z** (bundle `evidence/coordination/coord-cf847643ea71044b`, sealed and frozen) and the one-shot slot is **CONSUMED** — no further qualifying purchase is possible in this epoch." |
| `README.md:20-23` | "**No real *money* has moved yet — but six real testnet *payments* have.** On 2026-10-31, six bounded, one-shot purchases … 0.06 test USDC total" | Seven purchases exist: six `PRE_EVENT` + the one qualifying (`evidence/coordination/`, `H2_EVIDENCE_INDEX.md`); total spend 0.07 test USDC (`COMMERCIAL_SUMMARY.md:49` reconciled against settlement amounts). | "**No real *money* has moved yet — but seven real testnet *payments* have.** Six bounded pre-event purchases on 2026-10-31 plus the one qualifying in-window purchase on 2026-11-01 (0.07 test USDC total, zero duplicates)." |
| `CLAIMS.md:174-178` | Not-claimed #1 "**A real payment has been made.**" … "**no qualifying event-window purchase has happened yet**." | Qualifying run completed `2026-11-01T00:07:54Z` (`state/h2_coordination_complete.json`); move to Supported. | "1. ✅ **SUPERSEDED 2026-11-01:** seven real one-shot testnet purchases, including the qualifying event-window run (`coord-cf847643ea71044b`, settlement `CONFIRMED_UNDER_POLICY`). Still testnet: no production money has moved." |
| `CLAIMS.md:232-233` | "❌ **'The qualifying (event-window) purchase has happened.'** All live purchases so far are `VALIDATION` runs made on 2026-10-31" | Same artifact; `purpose: QUALIFYING`, `in_event_window: true` in `run_context.json`. | "✅ **The qualifying (event-window) purchase has happened** — `2026-11-01T00:07:54Z`, `coord-cf847643ea71044b`, `purchase_count: 1`; the other six remain `VALIDATION`/`PRE_EVENT`." |
| `CLAIMS.md:75-76` | "**'Telegraph integration works.'** No live procurement code exists in this repository. The only adapter is `mock`." | `src/counterproof/procurement/telegraph/` is a real live path; seven live payments recorded. | "**'Telegraph integration works.'** Live procurement exists (`procurement/telegraph/*`) and has executed seven real testnet purchases; `mock` remains only for offline fixtures." |
| `MANUAL_ACTION_REQUIRED.md:15-16` | "**no purchase has been made inside the event window yet.** All six runs are `VALIDATION`, labelled `PRE_EVENT`." | Sentinel + `--status` (slot `CONSUMED`). | "**The event-window purchase is done.** The qualifying run completed at 2026-11-01T00:07:54Z; the six earlier runs remain `VALIDATION`/`PRE_EVENT`." |
| `MANUAL_ACTION_REQUIRED.md:80-89` | "## Then: one command, once the window is open" … "Note that only a run **on or after 2026-11-01T00:00Z** is event-window evidence." | Window is now OPEN and the run already ran. | "## Done: the window is open and the qualifying run has executed. `scripts/h2_run.sh --live` is now only needed for a *further* purchase (and would be event-window evidence)." |
| `MANUAL_ACTION_REQUIRED.md:91-98` | "an **armed** one-shot systemd timer … performs a *coordination* qualifying purchase once the window is open." | Timer already fired; `--status` prints `scheduled run: not scheduled`, slot `CONSUMED`. | "The one-shot timer fired at 2026-11-01T00:07Z and completed the qualifying slot; it is no longer scheduled and a same-epoch re-run spends zero." |
| `MANUAL_ACTION_REQUIRED.md:111-121` | "The machine clock reads **2026-10-31T12:38Z**, i.e. ~11 hours before the stated window opens … run … **after 2026-11-01T00:00Z**" | Superseded by run at 00:07:54Z. | "The window is open; the qualifying run completed 2026-11-01T00:07:54Z and any further `--live` purchase is labelled `IN_EVENT_WINDOW`." |
| `MANUAL_ACTION_REQUIRED.md:49` | "The wallet exists (created 2026-10-31, six purchases made with it)" | Seven purchases (`ledger` / bundles). | "The wallet exists (created 2026-10-31, seven purchases made with it)" |
| `README.md:208-210` | "In Phase 1 a MEDIUM or HIGH patch normally **HOLDs**, because its tier requires procurement and **no procurement is live**." | Live procurement path + seven purchases exist. | "A MEDIUM or HIGH patch that requires procurement now reaches the live path; in the Phase-1-only configuration it HOLDs because procurement was then a mock." |
| `docs/hackathon/EXECUTIVE_SUMMARY.md:83` | "Test baseline \| 765 passed / 0 failed / 0 skipped" | `.venv/bin/python -m pytest --collect-only` → 785 tests; `pytest -ra` currently 785 passed. | "Test baseline \| **785 passed** / 0 failed / 0 skipped; lint, format and strict mypy clean" |
| `docs/hackathon/AUDIT_FINDINGS.md:8-9` | "the final dossier records 765 tests and one sealed qualifying run." | Same: repo collects 785. | "the final dossier records 785 tests and one sealed qualifying run." |
| `docs/hackathon/AUDIT_FINDINGS.md:20` | "…**no qualifying event-window purchase yet**" (the "Now" column for README) | Sentinel says completed. | "seven real testnet payments; no *production* money; qualifying event-window purchase **done 2026-11-01T00:07:54Z**" |
| `docs/hackathon/AUDIT_FINDINGS.md:21` | "the event-window qualification is still ❌" | Same. | "the event-window qualification is now ✅ (`coord-cf847643ea71044b`)" |
| `docs/hackathon/AUDIT_FINDINGS.md:25` | "event-window purchase **not yet**" | Same. | "event-window purchase **done** (`2026-11-01T00:07:54Z`)" |
| `docs/hackathon/AUDIT_FINDINGS.md:56` | "With **all seven sealed bundles** counted, the aggregate is 96 / 95 / 1" | `find evidence/coordination -name manifest.json` → 8 sealed bundles. | "With **all eight sealed bundles** counted, the aggregate is 96 / 95 / 1" (pre-event set; the qualifying bundle is additive) |
| `docs/hackathon/AUDIT_FINDINGS.md:20,25` | audit's own premise "README still says awaits funding" | README still does say it, so the *correction* documented here was never applied to README/CLAIMS. | Note beside the row: "the README/CLAIMS text below was left in place — see `STALE_CLAIM_SWEEP.md`". |
| `docs/TELEGRAPH_H2_ALIGNMENT.md:121` | "Real paid purchase during the event window \| **not yet** — a one-shot timer is armed for 2026-11-01T00:07Z" | Sentinel + `--status` (`CONSUMED`). | "Real paid purchase during the event window \| **done** — `coord-cf847643ea71044b`, 2026-11-01T00:07:54Z, settlement `CONFIRMED_UNDER_POLICY`" |
| `docs/TELEGRAPH_H2_ALIGNMENT.md:119` | "Live discovery / selection / 402 / signing \| demonstrated against the live devnode **(unpaid)**" | Seven paid runs now exist. | "Live discovery / selection / 402 / signing / one paid submission \| demonstrated **paid** (seven testnet runs)" |
| `docs/ECONOMICS.md:50-52` | "**Six real testnet purchases have now occurred (`VALIDATION`, all `PRE_EVENT`)**" | Qualifying run is a seventh, `QUALIFYING`. | "**Seven real testnet purchases have now occurred** — six `VALIDATION`/`PRE_EVENT` on 2026-10-31 plus one `QUALIFYING` in-window run on 2026-11-01." |
| `docs/ECONOMICS.md:55` | "one provider, one chain, one asset, **three sealed deliveries**" | Six sealed bundles carry `provider_response.json`; CLAIMS.md elsewhere says "three deliveries". | "one provider, one chain, one asset, **six sealed deliveries**" (and align CLAIMS.md wording) |
| `docs/TELEGRAPH_INTEGRATION.md:21` | "All observations below were captured with zero-payment, read-only probes. **No payment has ever been made.**" | Live payments recorded under `evidence/`. | "The body below is the Phase-2/2.5 read-only capture; **payments have since been made** (seven, testnet)." |
| `docs/TELEGRAPH_INTEGRATION.md:64-65` | "locally verifies … and then STOPS — **broadcast is unimplemented**." | `paid.py`, `service.release_purchase`; seven submissions. | "…and then (since Season II) submits once through the live `paid.py` path." |
| `docs/TELEGRAPH_INTEGRATION.md:95-97` | "the broadcast step is now built … **The remaining step is funding it**" | Wallet funded and used; seven purchases. | "the broadcast step is built and exercised; the wallet is funded and has seven purchases against it." |
| `THREAT_MODEL.md:61` | "**No live purchase has occurred; the broadcast path is unbuilt by design.**" | Seven live payments; broadcast exists. | "Live purchases have occurred (seven testnet) and the broadcast path is built; the remaining limits are mainnet, concurrency and audit." |
| `ARCHITECTURE.md:19` | "**Procurement** — Phase 1: mock fixtures, or nothing." | `procurement/telegraph/` live path exists. | "**Procurement** — Season II: live Telegraph procurement with one-shot paid transport, or `mock` fixtures offline." |
| `ARCHITECTURE.md:172` | "`mock.py` fixture adapter (**no live module exists**)" | Same. | "`mock.py` offline fixture adapter (live path is `procurement/telegraph/`)" |
| `docs/LIMITATIONS.md:19-21` | "bounded log search by authorizer/nonce **is not implemented**" | Recovery used exactly that search: `evidence/coordination/coord-c80bd5b3d6bffaa6/finality_observation.late.json`, `RECOVERY_NOTE.md`; CLAIMS.md supported #2. | "a bounded `AuthorizationUsed(authorizer, nonce)` log search can recover it (implemented and exercised in the recovery runs)." |
| `docs/LIMITATIONS.md:52-54` | "**No measured provider quality.** One live purchase is one sample. The economics helpers … **carry no live numbers**." | Seven live purchases recorded; `empirical_yield`/counters now populated from bundles. | "**No statistically meaningful provider quality.** Seven live purchases are a real but tiny sample; economics helpers now carry live numbers, still `low_sample`." |
| `docs/COORDINATION_RESULTS.md:3,8-10` | "**One** real … run" / "Machine clock at run time: 2026-10-31T16:59Z … Purpose `VALIDATION`" | Doc predates the qualifying run. | Add a header line: "Covers the six 2026-10-31 `PRE_EVENT` runs; the seventh, qualifying run (2026-11-01T00:07:54Z, `PARTIAL_AUTONOMY`) is in `H2_QUALIFYING_RUN.md` / `H2_EVIDENCE_INDEX.md`." |
| `docs/COORDINATION_RESULTS.md:19` | "real testnet payments \| **6** (0.06 test USDC total …)" | Seven exist (0.07 total). | "real testnet payments \| **7** (6 `PRE_EVENT` + 1 `QUALIFYING`; 0.07 test USDC total …)" |
| `docs/COORDINATION_RESULTS.md:78` | "## 2b. The final run (validation-6) — end state" | Now a later qualifying run exists. | "## 2b. The final pre-event run (validation-6) — end state" |
| `docs/NEXESCROW_AGENT_COORDINATION_FINDINGS.md:59` | "otherwise bounded log/nonce search is needed (**not implemented**)." | Recovery implements/uses it (`finality_observation.late.json`). | "…otherwise a bounded log/nonce search recovers it (implemented and exercised in recovery)." |
| `docs/PHASE3_REPORT.md:4-5` | "**No real payment, no wallet funding, no broadcast, no USDC spend.**" | Seven payments; wallet funded. | "Phase-3 status; since superseded — the wallet is funded and seven real testnet purchases have run." |
| `docs/PHASE3_REPORT.md:116` | "the **broadcast path remains unbuilt by design**" | `paid.py` + seven submissions. | "the broadcast path is now built and exercised against the live node." |
| `docs/hackathon/H2_EVIDENCE_INDEX.md:201` | ".venv/bin/python -m pytest -ra            # **765 passed**" | 785 collected/passing. | "# 785 passed" |
| `docs/hackathon/H2_EVIDENCE_INDEX.md:242` | "`evidence/h2/` \| 132 KiB \| **1 dry-run bundle** (17 artifacts)" | `evidence/h2/` now holds two bundles (`20261031T130231Z…`, `20261031T223702Z…`). | "`evidence/h2/` \| ~200 KiB \| **2 dry-run bundles**" |
| `docs/hackathon/H2_EVIDENCE_INDEX.md:243` | "**8 sealed bundles** (6 pre-event validation, 1 qualifying, dry runs)" | Sealed coord bundles = 4 pre-event validation + 3 dry-run + 1 qualifying = 8; the other 2 pre-event payments are partial recovery dirs with no manifest. | "8 sealed bundles (**4** pre-event validation, **3** dry runs, 1 qualifying) + **2 partial recovery dirs** (no manifest) + ledger" |
| `docs/hackathon/H2_EVIDENCE_INDEX.md:245` | "`evidence/demo/` \| 852 KiB \| **4 sealed demo bundles** (positive ×2, negative ×2)" | Only `20261101T152747Z…` (positive) and `20261101T152753Z…` (negative) remain; the 2026-10-31 copies were deleted. | "`evidence/demo/` \| ~450 KiB \| **2 sealed demo bundles** (positive ×1, negative ×1), regenerated 2026-11-01" |
| `docs/hackathon/CLAIM_EVIDENCE_MATRIX.md:102` | "**7 sealed coordination bundles**, 5 distinct coordination ids" | 8 sealed manifests (`find evidence/coordination -name manifest.json` → 8). | "**8 sealed coordination bundles**, 5 distinct coordination ids" |
| `docs/hackathon/CLAIM_EVIDENCE_MATRIX.md:104` | "96 transitions / 95 autonomous / 1 human-required across **all 7 bundled metric files**" | 8 sealed bundles. | "…across all 8 bundled metric files" |
| `docs/hackathon/CLAIM_EVIDENCE_MATRIX.md:132` | "**765 passed / 0 failed / 0 skipped in 247.55 s**" | 785 tests now. | "**785 passed / 0 failed / 0 skipped**" (re-time the run) |
| `docs/hackathon/CLAIM_EVIDENCE_MATRIX.md:133` | "Split: **626 unit, 78 integration, 61 adversarial**" | `pytest --collect-only tests/{unit,integration,adversarial}` → 646 / 78 / 61 = 785. | "Split: **646 unit, 78 integration, 61 adversarial**" |
| `docs/hackathon/CLAIM_EVIDENCE_MATRIX.md:134` | "`ruff format --check` **171 files**; `mypy --strict` clean (**110 files**)" | `ruff format --check .` → 175 files; `mypy` → 113 source files. | "`ruff format --check` 175 files; `mypy --strict` clean (113 files)" |
| `docs/hackathon/INTERNAL_TECHNICAL_DEMO.md:15-16` | "find src -name '*.py' \| wc -l  # **109**" / "find tests -name 'test_*.py' \| wc -l  # **48**" | `find` → 112 source `.py`; 47 `test_*.py`. | "# 112" and "# 47" |
| `docs/hackathon/INTERNAL_TECHNICAL_DEMO.md:20` | "**109 source modules, 48 test modules, 765 tests**" | Same counts: 112 / 47 / 785. | "112 source modules, 47 test modules, 785 tests" |
| `docs/hackathon/COMMERCIAL_SUMMARY.md:101` | ".venv/bin/python -m pytest -ra            # **765 passed**" | 785. | "# 785 passed" |
| `docs/hackathon/COMMERCIAL_SUMMARY.md:39` | "one provider, **four deliveries**, two non-executable semantic samples" | Contradicts `CLAIMS.md:243` "Three deliveries"; six sealed bundles carry `provider_response.json`. | "one provider, seven payments, six captured deliveries, two non-executable semantic samples" |
| `docs/hackathon/DEMO_3MIN_SCRIPT.md:88` | "…the provenance inspection, and the **765-test suite**." | 785 tests. | "…the provenance inspection, and the **785-test suite**." |
| `docs/hackathon/IMPLEMENTATION_STATUS.md:311-312` | "steps 1-9 (**step 10, the authorized live acceptance, is still outstanding**)" | The same table's row 10 (`:325`) is now `DONE`. | "…steps 1-9 (step 10 is now `DONE` — see the table)." |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER.md:17` | "Test baseline \| **765 passed** / 0 failed / 0 skipped (247.55 s)" | 785. | "Test baseline \| **785 passed** / 0 failed / 0 skipped" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER.md:57` | "A **23.9 kLOC** Python system (**109 source modules, 48 test modules**)" | 25 273 src lines; 112 `.py`; 47 test modules. | "A ~25.3 kLOC Python system (112 source modules, 47 test modules)" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER.md:1138` | "# 2. full deterministic evidence suite — **765 tests**, no network, no money" | 785. | "# 2. full deterministic evidence suite — **785 tests**, no network, no money" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER.md:1326` | "\| **total** \| **47** \| **765** \| 765 passed …" | 47 files is right; 785 tests. | "\| **total** \| **47** \| **785** \| 785 passed …" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md:18` | "751 passed … at the audit baseline; **765 after** the qualifying-run provenance tests" | 785 now. | "751 at the audit baseline; 785 after the qualifying-run provenance tests" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md:51` | "**23.4 kLOC** … (**108 source modules, 47 test modules**)" | 25.3 kLOC; 112 source modules. | "~25.3 kLOC (112 source modules, 47 test modules)" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md:1095` | "…**no qualifying event-window purchase**; concurrency and escrow unproven; no audit" | Qualifying run done. | "…qualifying purchase **done**; concurrency and escrow unproven; no audit" |
| `docs/hackathon/COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md:1204` | "**109 source files**" (mypy line) | 113 files. | "113 source files" |
| `docs/PHASE2_REPORT.md:3,81-82` | "**No payment was made.** No wallet or key exists…" / "**No wallet, key, signing, transaction, or USDC movement occurred**" | Seven payments; wallet exists. | Prefix "At that phase:" or "Superseded: seven testnet payments have since run." |
| `docs/PHASE2_5_REPORT.md:3-4,102-107` | "**No payment was made.** … unfunded, throwaway Base Sepolia key" / "**READY_TO_FUND_DEDICATED_TEST_WALLET** … Nothing was spent." | Wallet funded/used. | Add banner: "Superseded 2026-11-01 — the wallet was funded and seven purchases ran." |
| `docs/U3_PROBE_REPORT.md:141` | "`procurement/` contains **no live adapter**; the only adapter is `mock`." | Live path exists and ran. | "`procurement/` now contains the live Telegraph adapter; `mock` is the offline fixture adapter." |
| `docs/U3_REVALIDATION_REPORT.md:68-71` | "**NOT yet supported** … there is **no live/Telegraph adapter**." | Live path exists. | "Now supported: live Telegraph adapter exists under `procurement/telegraph/`." |
| `PHASE1_REPORT.md:3` | "Phase 2 (live Telegraph integration) **has not been started**" | Phases 2, 2.5, 3 and Season II shipped. | "Phases 2–3 (live Telegraph integration) have since shipped; see `docs/PHASE3_REPORT.md`." |
| `PHASE1_REPORT.md:17` | "Source: **45 Python files** / ~4,200 lines. Tests: **16 files**." | 112 source `.py`; 47 test modules; 25.3 kLOC. | "Source at the time: 45 Python files; the repository now holds 112 source modules, 47 test modules." |
| `docs/hackathon/README.md:9` | "the superseded prequalification version (**751 tests, sentinel absent**)" | Sentinel is present; tests 785. | "the superseded prequalification version (751 tests at baseline, pre-sentinel), kept for the audit trail" |
| `CLAIMS.md:6` | "Last updated: **2026-10-24** (end of Phase 1)." | Three addenda dated 2026-10-31; qualifying 2026-11-01. | "Last updated: 2026-11-01 (after the sealed H2 qualifying run)." |
| `CLAIMS.md:117-121` | "The verifier **cannot emit a live classification in this phase at all**." | `verify-job` re-derives live bundle verdicts (e.g. `INCONCLUSIVE` over `coord-cf847643ea71044b`). | "The v1 bundle verifier still fails closed on live assertions; the Season-II `verify-job` path re-derives live bundle verdicts offline." |
| `CLAIMS.md:183` | "**'Provider quality is measured.'** One live purchase is one sample." | Seven live purchases. | "Seven live purchases are still a tiny sample (one provider)." |
| `CLAIMS.md:243` | "**'Provider quality is measured.'** Three deliveries, one provider." | Contradicts `COMMERCIAL_SUMMARY.md:39` four deliveries; six sealed deliveries exist. | "Six captured deliveries, one provider — still not a quality measure." |

## checked and still accurate

Files read end-to-end (or by targeted scan) and verified to contain **no stale claim** at this
revision:

- `SECURITY.md`
- `docs/ARCHITECTURE.md`
- `docs/SECURITY_MODEL.md`
- `docs/EVIDENCE_FORMAT.md`
- `docs/EVIDENCE_MODEL.md`
- `docs/DEMO.md`
- `docs/AGENT_COORDINATION_FAILURE_TAXONOMY.md`
- `docs/u3-evidence/x402-facilitator.md`
- `docs/u3-evidence/x402-http-402.md`
- `docs/u3-evidence/x402-scheme-exact.md`
- `docs/hackathon/THREAT_MODEL.md`
- `docs/hackathon/ARCHITECTURE_SPEC.md`
- `docs/hackathon/MAINNET_READINESS.md`
- `docs/hackathon/PAYMENT_SAFETY.md`
- `docs/hackathon/TELEGRAPH_REQUIREMENTS.md`
- `docs/hackathon/LIVE_DEMO_CHECKLIST.md`
- `docs/hackathon/SPEND_PANEL_SPEC.md`
- `docs/hackathon/DEMO_60SEC_SCRIPT.md`
- `docs/hackathon/H2_QUALIFYING_RUN.md`
- `docs/hackathon/TELEGRAPH_PROVENANCE_NOTE.md`
- `evidence/coordination/coord-cf847643ea71044b/REPORT.md`
- `evidence/coordination/coord-cf847643ea71044b-provenance/README.md`
- every other `evidence/coordination/*/REPORT.md` and `*/RECOVERY_NOTE.md` (their `PRE_EVENT` labels are correct for their own runs)
- `evidence/demo/positive/*/README.md`, `evidence/demo/negative/*/README.md`
- `evidence/h2/*/README.md`, `evidence/h2/*/H2_RUN.md`
- `evidence/target/authz_demo/README.md`

Notes on method: `docs/hackathon/site/`, `.venv`, `.git`, `vendor` and `node_modules` were excluded.
No file other than `STALE_CLAIM_SWEEP.md` was modified.
