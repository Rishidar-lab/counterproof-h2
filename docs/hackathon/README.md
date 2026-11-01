# docs/hackathon — judge-facing index

Everything here is written to be read *out of order* by someone trying to falsify it.

> **Fastest path:** `make review` → open [`site/index.html`](site/index.html). It is a
> read-only page rendered from the sealed bundle, opening on the gate word. Start at
> the repo-root [`JUDGE_DOSSIER.md`](../../JUDGE_DOSSIER.md) if you prefer prose.

| File | What it is | Read it if |
|---|---|---|
| **`site/index.html`** | **rendered read-only judge page** — gate, transaction panel, evidence viewer, differential, spend boundary; every value names its artifact | you want the product in 60 seconds |
| **`SUBMISSION_EVIDENCE.md`** | independent verification package: transaction index, manifest, exact expected outputs | you verify without trusting the UI |
| **`SECURITY_FAILURE_REVIEW_H2.md`** | security / failure-open audit with severities and file:line | you score robustness |
| `STALE_CLAIM_SWEEP.md` | every stale pre-qualifying sentence found and corrected | you want the audit trail |
| `EVIDENCE_MANIFEST.sha256` | 90 SHA-256 entries over the immutable evidence | you want one command to check it all |
| **`COUNTERPROOF_TECHNICAL_DOSSIER.md`** | **the final dossier** — 26 PDF pages incl. cover, 3 figures, H2 case study and appendices | you want the whole argument |
| **`COUNTERPROOF_TECHNICAL_DOSSIER.pdf`** | the same, typeset and page-inspected | you want to read or print it properly |
| `COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md` / `.pdf` | the superseded prequalification version (751 tests at that baseline, pre-sentinel), kept for the audit trail | you want to diff what changed after H2 |
| `EXECUTIVE_SUMMARY.md` | one page | you have one minute |
| `COMMERCIAL_SUMMARY.md` | the five submission questions, answered straight | you score commercial viability |
| `DEMO_60SEC_SCRIPT.md` | 60-second cut | you are watching a social post |
| `DEMO_3MIN_SCRIPT.md` | the 2–5 minute submission video | you are recording |
| `LIVE_DEMO_CHECKLIST.md` | pre-flight, failure handling, no-secret rules | you are about to demo live |
| `SPEND_PANEL_SPEC.md` | exact spend-boundary content, real values | you score the spend boundary |
| `MAINNET_READINESS.md` | 27-row gap analysis with classifications | you score mainnet readiness |
| `CLAIM_EVIDENCE_MATRIX.md` | every claim → artifact → reproducible? → confidence | you want to falsify a specific sentence |
| `H2_EVIDENCE_INDEX.md` | transaction appendix + reproduction workflow | you want to click a transaction |
| `H2_QUALIFYING_RUN.md` | the one qualifying run: payment, verdict, hashes, verify command | you are auditing the qualifying claim |
| `TELEGRAPH_PROVENANCE_NOTE.md` | the intent-metadata divergence, explained neutrally | you saw `FACT_CHECK` and want to know why |
| `INTERNAL_TECHNICAL_DEMO.md` | 12-minute engineer-to-engineer walkthrough | you want the internals |
| `AUDIT_FINDINGS.md` | what this audit found wrong and what changed | you want to know what the audit caught |
| `figures/` | `.mmd` sources **and** rendered `.png` | you want the diagrams |

## The three facts to check first

1. **One qualifying purchase has run and is frozen.**
   `./scripts/h2_autonomous_coordination.sh --status` → `event window: OPEN`,
   `qualifying slot: CONSUMED`. `counterproof verify-job evidence/coordination/coord-cf847643ea71044b`
   → 28 artifacts, findings: none, verdict `INCONCLUSIVE` recomputes.

2. **Six real pre-event testnet payments also ran.** The qualifying bundle was sealed at commit
   `a43f54bb57b426dfedb10cd781e45a4ee67edf88`; the provenance overlay and these docs are later,
   working-tree additions. `H2_EVIDENCE_INDEX.md` carries the full split.

3. **The whole thing reproduces offline:**
   `./scripts/demo.sh && .venv/bin/counterproof verify-job evidence/demo/positive/*-job-*`

## The three facts that most constrain the claims

1. One provider, one chain, one asset, one action type, small N.
2. The qualifying transaction **succeeded** (settlement `CONFIRMED_UNDER_POLICY`) while the semantic verification
   result was `INCONCLUSIVE`: the sealed provider answer carried **no runnable block**.
3. Zero external users. All evidence is first-party.

## Vocabulary

The repository is strict about two words. Judges should hold it to them.

* **provider diversity**, never "provider independence" — a distinct provider *label* is what is
  observable; organisational, model, training-data and failure independence are not claimed.
* **tamper-evident**, never "tamper-proof" — hashes prove internal consistency and detect edits; they
  do not prove that execution happened.
