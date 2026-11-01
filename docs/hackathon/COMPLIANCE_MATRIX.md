# COMPLIANCE_MATRIX.md — Telegraph reviewer rules ↔ this repository

Track: **Apps & Agents**. Mission: **Model Economy**.
Every row names the code, the exact command, the artifact and the expected
output. **Nothing is marked PASS without a command a reviewer can run.**

Statuses: **PASS** = implemented and demonstrable now; **PARTIAL** = works but a
named gap exists; **FAIL** = absent.

Run everything from the repository root. Nothing on this page spends money, signs
anything, needs a secret, or uses the network — except where a row says
otherwise.

---

## R1 — RUN IT: run Counterproof against a realistic input

| | |
|---|---|
| Requirement | A reviewer can run the product against a realistic input. |
| Implementation | `src/counterproof/pipeline.py`, `src/counterproof/cli.py` (`demo`, `run`, `procure`), `src/counterproof/procurement/telegraph/reproduce.py`, fixture repo `fixtures/make_demo_repo.py` |
| Demo command | `./scripts/demo.sh` &nbsp;·&nbsp; or `counterproof demo --out-root <dir>` &nbsp;·&nbsp; or `make demo` |
| Evidence artifact | fresh bundles under `<dir>/{positive,negative}/<ts>-job-<id>/`, each with `manifest.json` + `hashes.sha256` |
| Expected output | `positive → CONFIRMED / patch REJECT`; `negative → REJECTED / patch NO_EFFECT`; exit `0` |
| Verification command | `counterproof verify-job <each bundle>` → `findings: none`, verdict recomputed |
| Status | **PASS** |
| Remaining gap | The input is a built fixture repo (a real git repo with a real regression), not a third-party repository. `--repo` accepts any git checkout. |

The run is the **real** path: state machine, 402 challenge, EIP-3009 signing with
a throwaway key, quote validation, sandbox BASE/HEAD execution, sealing. Only the
HTTP transport is replayed. This is stated on screen by the command itself
("A SYNTHETIC transport was used; the sandbox execution is real").

## R2 — CHECK IT: a useful ACCEPT / HOLD / REJECT result

| | |
|---|---|
| Requirement | The reviewer observes a useful decision word. |
| Implementation | `src/counterproof/reviewer/render.py` (`gate_for`, `action_gate`, rule table `G0`–`G5`), `src/counterproof/reviewer/model.py`, `src/counterproof/cli.py` (`review`) |
| Demo command | `make review` → `docs/hackathon/site/index.html` &nbsp;·&nbsp; `./scripts/judge_demo.sh` steps 4–5 |
| Evidence artifact | `docs/hackathon/site/gate.json`; and `<work>/{site-*}/gate.json` from the judge demo |
| Expected output | live bundle → **HOLD / `G3`**; positive replay → **REJECT / `G1`**; negative replay → **ACCEPT / `G2`** |
| Verification command | `./scripts/judge_demo.sh` asserts all three words and exits non-zero on mismatch |
| Status | **PASS** |
| Remaining gap | The word is about *whether to let a purchased signal move an irreversible action*; it is not a correctness proof of the patch (`CLAIMS.md`). |

All three words are reachable in one offline run. The rule table fails closed: a
bundle that does not re-verify is `G0` → HOLD **even if the sealed verdict says
REJECT**, and an unknown shape degrades to HOLD, never ACCEPT
(`tests/unit/test_reviewer.py`).

## R3 — INSPECT IT: the genuine Telegraph request plus transaction/accounting evidence

| | |
|---|---|
| Requirement | The reviewer can open the real request, the real settlement and the money trail. |
| Implementation | sealed bundle `evidence/coordination/coord-cf847643ea71044b/**`; readers `counterproof verify-job`, `counterproof inspect`, `counterproof ledger`, `counterproof provenance` |
| Demo command | `counterproof verify-job evidence/coordination/coord-cf847643ea71044b`<br>`counterproof inspect evidence/coordination/coord-cf847643ea71044b --artifact payment_observation.json`<br>`counterproof ledger` |
| Evidence artifact | `provider_request.json`, `quote.json` (HTTP 402), `payment_submission.json`, `payment_receipt_claims.json`, `payment_observation.json`, `settlement_proof.json`, `finality_observation.json`, `resource_requirements.json`, `wallet_state_before/after_funding.json` |
| Expected output | `28 artifacts checked`; `findings: none`; `recomputed verdict: INCONCLUSIVE`; ledger `events ok: True` with one `SETTLED` row in epoch `h2-qualifying-1` |
| Verification command | `make review` renders every value next to the artifact path it was read from; `sha256sum -c` inside the bundle; `scripts/evidence_manifest.sh --check` |
| Status | **PASS** |
| Remaining gap | One provider, one chain (Ethereum Sepolia), one asset (test USDC), one action type. The intent actually executed by the provider diverged (`TELEGRAPH_INTENT_METADATA_DIVERGENCE`, non-fatal, recorded). |

Real values, not narrative: tx `0xbb1920…5cb6dfd`, block `12037311`,
`eip155:11155111`, 10 000 atomic test USDC, 2 confirmations,
`CONFIRMED_UNDER_POLICY`, observed by a process that is not the submitter.

## R4 — BREAK IT: a realistic failure/tamper case, safe behaviour

| | |
|---|---|
| Requirement | The reviewer damages something realistic and the product fails closed. |
| Implementation | `src/counterproof/evidence/jobbundle.py` (`verify_job_bundle`), `src/counterproof/reviewer/render.py` (`G0` precedence) |
| Demo command | `./scripts/judge_demo.sh` step 6 (tampers a **copy**) |
| Evidence artifact | `<work>/tampered-live/verdict.json` (edited), plus the generated `site-tampered-live-HOLD/gate.json` |
| Expected output | `[TAMPER] hash mismatch …` and `[TAMPER] verdict mismatch …`; `verify-job` exits `1`; gate **HOLD / `G0`** |
| Verification command | `tests/adversarial/test_break_it_gate.py` (12 deterministic cases), `tests/adversarial/test_jobbundle_hardening.py` (16 cases) |
| Status | **PASS** |
| Remaining gap | Hashing is tamper-**evident**, not tamper-proof: an attacker who rewrites every artifact *and* re-seals can produce a self-consistent forgery. `tests/adversarial/test_jobbundle_hardening.py::_reseal` models exactly that. |

Cases covered: artifact hash mismatch; missing artifact; absent manifest;
malformed manifest; edited manifest without re-sealing; a `CONFIRMED` claim whose
own evidence says otherwise; truncated artifact; `hashes.sha256`-only edits; path
escape from the bundle root; claimed execution with no sealed run logs. The
canonical bundle is byte-identical afterwards — asserted.

## R5 — REPRODUCE IT: documented commands, independent reproduction

| | |
|---|---|
| Requirement | An independent reviewer follows docs and reaches the same result. |
| Implementation | `scripts/judge_demo.sh`, `scripts/demo.sh`, `scripts/evidence_manifest.sh`, `docs/hackathon/JUDGE_QUICKSTART.md`, `Makefile` |
| Demo command | `./scripts/judge_demo.sh` (one command, whole path) |
| Evidence artifact | `docs/hackathon/EVIDENCE_MANIFEST.sha256` (90 entries) |
| Expected output | every line `OK`; `judge demo: PASS`; no payment, no key, no network needed |
| Verification command | `scripts/evidence_manifest.sh --check`; `make check`; `counterproof verify-job <bundle>`; `./scripts/demo.sh` |
| Status | **PASS** |
| Remaining gap | Reproducing the *live purchase itself* (not just verifying its bytes) needs a funded wallet and would spend testnet-only value; the rules do not require it because the bundle is frozen. |

## Apps & Agents — an actual autonomous machine-to-machine Telegraph purchase

| | |
|---|---|
| Requirement | One real autonomous purchase/sale over Telegraph, inside the event window. |
| Implementation | `src/counterproof/coordination/**` (intent → funding ladder → discovery → quote validation → authorization → single submit → observer → reconciliation → sentinel), `src/counterproof/procurement/telegraph/payer/eip3009.py`, `.../payment_machine.py` |
| Demo command (no spend) | `./scripts/h2_autonomous_coordination.sh --status` |
| Evidence artifact | `evidence/coordination/coord-cf847643ea71044b/**` (28 artifacts, sealed), `state/h2_coordination_complete.json`, `evidence/ledger/payments.sqlite3` |
| Expected output | window `OPEN`, qualifying slot `CONSUMED`; sentinel `settlement: CONFIRMED`, `run_class: QUALIFYING`, `event_window: IN_EVENT_WINDOW`; ledger one `SETTLED` row |
| Verification command | `counterproof verify-job evidence/coordination/coord-cf847643ea71044b` → 28 artifacts, findings none; `counterproof ledger` → events ok |
| Status | **PASS** |
| Remaining gap | A second purchase is **not** required and **must not** be made in this pass: the epoch slot is consumed and a repeat would be blocked by the sentinel. |

The purchase was autonomous (no per-request human signature) and machine-to-machine:
the agent chose the provider from a live catalogue, validated the 402 challenge
against a pinned profile, signed an EIP-3009 authorization locally, submitted
exactly once, and had a **separate process** observe the on-chain settlement.

---

## Not claimed (so the matrix does not overstate)

* No third-party user, no external adoption, no revenue — all evidence is first-party.
* One provider, one chain, one asset, one action type, small N.
* Mainnet is configuration-only and unexercised on chain.
* No third-party audit, no coverage gate, no mutation score gate.
* `LICENSE.PENDING` is unresolved.

Cross-references: [`FINAL_PREFLIGHT.md`](FINAL_PREFLIGHT.md),
[`RELEASE_FREEZE.md`](RELEASE_FREEZE.md), [`SUBMISSION_EVIDENCE.md`](SUBMISSION_EVIDENCE.md).
