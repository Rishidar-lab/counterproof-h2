# FINAL_PREFLIGHT.md

**Frozen content commit:** `8af91fe929dd034726c1822f96403f3e50b13c96`
**Preflight stamp (UTC):** 2026-11-01T16:43Z
**Evidence:** every line below was measured at that commit; see
[`RELEASE_FREEZE.md`](RELEASE_FREEZE.md) for the full record and
[`COMPLIANCE_MATRIX.md`](COMPLIANCE_MATRIX.md) for rule-by-rule proof.

---

## Re-measured 2026-11-02 — READY TO SUBMIT: YES (unchanged)

Re-run after the post-freeze additions (on-chain re-check + 22 tests + new
reproducibility docs): `pytest -ra` → **840 passed / 0 failed / 0 skipped** in
251.01 s; `ruff check`, `ruff format --check` and strict `mypy` clean; 12/12 sealed
bundles re-verify; 90-entry manifest OK; `judge_demo.sh` → `JUDGE DEMO: PASS`;
`make verify-onchain` → **`INDEPENDENTLY_CONFIRMED`**. Full record and the four
claim corrections: [`RELEASE_FREEZE.md`](RELEASE_FREEZE.md) "Amendment — 2026-11-02"
and [`REPRODUCIBILITY.md`](../../REPRODUCIBILITY.md).

The verdict below was measured at the frozen commit `8af91fe` and is retained as
written.

---

## READY TO SUBMIT: YES

The repository itself proves it: `pytest -ra` → **801 passed / 0 failed / 17
skipped** (818 collected); `ruff check`, `ruff format --check` and strict `mypy`
all clean; the 90-entry evidence manifest checks OK; **12/12 sealed bundles
re-verify with `findings: none`**; the offline replay reproduces both gate
outcomes; `./scripts/judge_demo.sh` ends `JUDGE DEMO: PASS`; the tamper suite
(`tests/adversarial/test_break_it_gate.py`) proves the gate fails closed without
touching the canonical evidence. No local, locally-fixable blocker remains.

## Blocking issues: NONE

* Nothing local is red, stale, or internally contradictory in the judge-facing
  set. Test counts, verdicts, transaction references and claim boundaries were
  reconciled across `JUDGE_DOSSIER.md`, `SUBMISSION_COPY.md`,
  `SUBMISSION_CHECKLIST.md`, `docs/hackathon/SUBMISSION_EVIDENCE.md`,
  `CLAIMS.md`, the dossier (markdown **and** rebuilt PDF) and this file.
* The 17 skips are bubblewrap-backend only (`bwrap` cannot create unprivileged
  user namespaces in this container); the Docker backend runs those paths.
* The 2 coordination directories without a manifest are deliberate partial
  recovery runs, not corrupted seals (`unsealed_partial=2`).

## Manual actions

1. **Push to a remote** — none is configured (`git remote -v` is empty). The
   rules' "reviewer access" is satisfied by a checkout or a published archive.
2. **Submit the form / upload the payload** — `SUBMISSION_COPY.md` is the text;
   the repo is the artifact. Irreversible, so it is left to the operator.
3. *Optional:* tag the frozen revision.
4. *Optional:* host `docs/hackathon/site/` (it is offline-safe from `file://`).

**Not needed:** another Telegraph purchase. The qualifying epoch slot is
`CONSUMED`, so a repeat in the same epoch spends nothing.

## Optional improvements (evidence-supported, not required)

* Close security item **F1** (overlapping-run double-send window) — a
  `may_send` decision carried through `authorize` → `release_purchase`, with an
  interleaving regression test.
* A second provider / second run for a small diversity sample (needs a new epoch
  or a fresh wallet, i.e. new spend).
* Resolve `LICENSE.PENDING`; add a coverage gate and mutation score gate.
* Host the judge page and the evidence bundle for one-click reviewer access.

---

### Proof behind the YES (all at the frozen commit)

| Gate | Result |
|---|---|
| `pytest -ra` | 801 passed / 0 failed / 17 skipped (818 collected), 238.65 s |
| `ruff check .` / `ruff format --check .` | clean / 179 files formatted |
| `mypy` (strict) | success, 114 source files |
| `scripts/evidence_manifest.sh --check` | 90 entries, all OK |
| sealed bundles | 12/12 verify, `findings: none` |
| `./scripts/demo.sh` | rc 0, both gate outcomes reproduced |
| `./scripts/judge_demo.sh` | `JUDGE DEMO: PASS` |
| `tests/adversarial/test_break_it_gate.py` | 12/12 fail-closed; canonical bundle byte-identical |
