# Audit findings — what the dossier audit found wrong

This file exists so the corrections are auditable. Every item is a **documentation** defect found while
writing the dossier, not a product defect; where a number was wrong it is now the chain- or
file-derived number.

Audit context: repository `691c1da`, working tree clean at audit start, 2026-10-31. The 751-test
baseline and "no qualifying purchase" statements below are **historical to that audit**; the final
dossier records 818 tests and one sealed qualifying run.

---

## A. Stale "no payment has been made" claims after the first live runs landed

Six real testnet payments were executed on 2026-10-31, but several judge-facing documents still
described the project as unfunded. These are the *first* files a judge reads, so they mattered.

| File | Was | Now |
|---|---|---|
| `README.md` | "No real payment has been made yet… the H2 testnet wallet was created 2026-10-31 and awaits funding" | six real testnet payments; no *production* money; qualifying purchase **done 2026-11-01T00:07:54Z** |
| `CLAIMS.md` (Not claimed #1) | "A real payment has been made." marked ❌ | marked SUPERSEDED with the six-run fact; the event-window qualification is now ✅ (`coord-cf847643ea71044b`) |
| `CLAIMS.md` (coordination addendum) | no positive claim about paid purchase | new Supported item 0: six one-shot purchases, zero duplicates, receipts re-verified |
| `MANUAL_ACTION_REQUIRED.md` | "One thing cannot be done from this machine: funding the testnet wallet" | two once-only human steps (key creation, first sponsor funding); faucet is a *route* boundary, not a blocker; the outstanding item is the **event-window run** |
| `docs/LIMITATIONS.md` §19 | "Manual funding… the repository cannot complete it" | faucet is browser-gated; the sponsor route completes funding autonomously |
| `docs/TELEGRAPH_H2_ALIGNMENT.md` §7 | "Real paid purchase during the event window — not yet; the wallet … is unfunded" | two separate rows: paid purchase **done 6×** (PRE_EVENT); event-window purchase **done** (`2026-11-01T00:07:54Z`) |
| `docs/ECONOMICS.md` | "No live purchase has occurred, so provider economics … have no live samples yet" | six runs exist; sample is real but *not statistically meaningful* |

**Why this was safe to fix rather than a rewrite.** The claim *boundaries* were unchanged — no
production revenue, testnet only, "provider diversity" vocabulary, no measured provider quality. Only
the factual status of "has a payment happened" changed, and it is now consistent across all seven files.

## B. An unreproducible gas figure

`docs/COORDINATION_RESULTS.md` stated:

> `sponsor gas spent provisioned the token | 12 605 076 wei across 6 bounded mint transactions`

**Recomputed from the six funding-mint receipts** (`eth_getTransactionReceipt`, read-only public RPC,
2026-10-31):

```
6 txs × 42 342 gasUsed = 254 052 gas
fees = 1 397 286 × 5  +  1 481 970  =  8 468 400 wei
```

Cross-checks that also fail to produce 12 605 076: `gasUsed × maxFeePerGas` = 15 158 436;
`gasLimit × effectiveGasPrice` = 41 760 000; sum of the recorded per-run
`sponsor_gas_estimate_wei` = 16 905 000 across eight runs. The *plan* basis was
`70 000 gas × 20 wei × 1.5 = 2 100 000 wei` per run (recorded in `resource_requirements.json`).

**Fixed** to the receipt-derived number, with the estimate basis and a pointer that the old figure was
not reproducible. Nothing was deleted.

## C. An ambiguous "sealed runs" definition

The same totals table said `79 total / 79 autonomous / 0 human-required`. With all eight sealed bundles
counted, the aggregate is **96 / 95 / 1** (the extra row is a deliberate gate-closed boundary run).

The 79 *is* correct under the intended reading — one row per **distinct coordination id** (5 runs:
14 + 17 + 13 + 18 + 17 = 79). Nothing was wrong; the definition was implicit.

**Fixed** by stating the definition inline and publishing the all-bundle aggregate beside it, so both
numbers can be checked.

## D. One test-count claim checked and left alone

The task brief mentioned "751 passing tests" and commit `691c1da` as *unverified prior claims*. Both
were **verified as correct**: 751 passed / 0 failed / 0 skipped in 249.25 s at that exact commit, with
`ruff` and `mypy --strict` clean. No change needed.

## E. Things found and deliberately **not** changed

| Finding | Why left alone |
|---|---|
| No git remote is configured | a packaging decision, not a defect; noted in the dossier so a judge is not surprised |
| `README.md` still describes the Phase-1 spine at length below the Season II section | accurate and useful as provenance |
| `docs/TELEGRAPH_INTEGRATION.md` still documents the historical Base Sepolia capture as its main body | it is explicitly marked historical, with a live-drift banner; rewriting it would destroy provenance |
| `LICENSE.PENDING` unresolved | deliberate ("ownership/licensing is unambiguous" gate), noted as an adoption blocker |
| No coverage gate, no mutation testing | disclosed rather than papered over |
| The demo's `paid_response` fixtures are marked `synthetic: true` | correct: they replay a *shape* observed live; the sealed live run is a separate artifact and is labelled as such |

## F. Residual disagreement a judge should know about

The sealed live run's purchased answer (a static heuristic scan with no runnable block) is a
**stronger** argument for the project's thesis than the synthetic demo fixture is. A judge comparing
the demo to the live run will notice the demo looks better. That is stated explicitly in the dossier:

> the demo proves the *mechanism*; the live run proves the *gap*.

---

## G. Commit trail produced by this audit

| Commit | Subject |
|---|---|
| `691c1da` | inspected HEAD — `fix(h2): distinguish validation state from qualifying purchase sentinel` (751 passed) |
| `e258a2b` | `docs(hackathon): judge-facing dossier for Telegraph Season II Apps & Agents` |
| `ed5c3f3` | `docs: correct stale payment status and an unreproducible gas figure` (items A and B above) |

Nothing in the product code changed. The audited behaviour at `691c1da` is what the dossier describes.

---

## H. A definitional precision, so a judge counting the trace gets the same number

The metrics' `transitions` counter includes the journal's first event
(`COORDINATION_CREATED`, `null → JOB_CREATED`) on top of the real state-machine moves, because the
metric's published definition is *"…over journaled state changes"*. So validation-6 reports
`transitions: 18` while the trace contains 17 `STATE_*` moves.

Neither number is wrong; the ambiguity was implicit. **Fixed by stating it inline** in the dossier,
next to the sequence, so a hand-count reproduces the published figure exactly.

Not a defect in the metric: it is stable, transparent, and its ratio is unaffected (both numerator
and denominator include the same bootstrap event).

## I. Verification commands used for this audit

```bash
git rev-parse HEAD && git status --short
.venv/bin/python -m pytest -ra
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
./scripts/demo.sh && .venv/bin/counterproof verify-job evidence/demo/positive/*-job-*
.venv/bin/counterproof verify-job evidence/h2/20261031T130231Z-job-9e3df0319f89b75e
.venv/bin/counterproof doctor
./scripts/h2_autonomous_coordination.sh --status
systemctl --user list-timers counterproof-h2-qualifying.timer --all
curl -sS https://devnode.telegraphprotocol.com/engine/v1/intents
# plus read-only eth_chainId / eth_blockNumber / eth_getTransactionReceipt over 12 txs
```
