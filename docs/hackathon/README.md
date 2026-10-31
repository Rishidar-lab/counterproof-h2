# docs/hackathon — judge-facing index

Everything here is written to be read *out of order* by someone trying to falsify it.

| File | What it is | Read it if |
|---|---|---|
| **`COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.md`** | the main dossier — ~30 PDF pages incl. cover, contents, 8 figures and appendices; ~10 900 words | you want the whole argument |
| **`COUNTERPROOF_TECHNICAL_DOSSIER_PREQUALIFICATION.pdf`** | the same, typeset | you want to read or print it properly |
| `EXECUTIVE_SUMMARY.md` | one page | you have one minute |
| `COMMERCIAL_SUMMARY.md` | the five submission questions, answered straight | you score commercial viability |
| `DEMO_60SEC_SCRIPT.md` | 60-second cut | you are watching a social post |
| `DEMO_3MIN_SCRIPT.md` | the 2–5 minute submission video | you are recording |
| `LIVE_DEMO_CHECKLIST.md` | pre-flight, failure handling, no-secret rules | you are about to demo live |
| `SPEND_PANEL_SPEC.md` | exact spend-boundary content, real values | you score the spend boundary |
| `MAINNET_READINESS.md` | 27-row gap analysis with classifications | you score mainnet readiness |
| `CLAIM_EVIDENCE_MATRIX.md` | every claim → artifact → reproducible? → confidence | you want to falsify a specific sentence |
| `H2_EVIDENCE_INDEX.md` | transaction appendix + reproduction workflow | you want to click a transaction |
| `INTERNAL_TECHNICAL_DEMO.md` | 12-minute engineer-to-engineer walkthrough | you want the internals |
| `AUDIT_FINDINGS.md` | what this audit found wrong and what changed | you want to know what the audit caught |
| `figures/` | `.mmd` sources **and** rendered `.png` | you want the diagrams |

## The three facts to check first

1. **Nothing qualifying has run yet.**
   `./scripts/h2_autonomous_coordination.sh --status` → `event window: PRE_EVENT`,
   `qualifying sentinel: ABSENT`.

2. **Six real testnet payments did run**, and the code is fixed at this commit:
   `git rev-parse HEAD` → `691c1da242e5801d8f6661826d98740d8bb8d33b`;
   `git status --short` clean.

3. **The whole thing reproduces offline:**
   `./scripts/demo.sh && .venv/bin/counterproof verify-job evidence/demo/positive/*-job-*`

## The three facts that most constrain the claims

1. One provider, one chain, one asset, one action type, small N.
2. The sealed live provider answer carried **no runnable block** ⇒ `INCONCLUSIVE`, not a verdict.
3. Zero external users. All evidence is first-party.

## Vocabulary

The repository is strict about two words. Judges should hold it to them.

* **provider diversity**, never "provider independence" — a distinct provider *label* is what is
  observable; organisational, model, training-data and failure independence are not claimed.
* **tamper-evident**, never "tamper-proof" — hashes prove internal consistency and detect edits; they
  do not prove that execution happened.
