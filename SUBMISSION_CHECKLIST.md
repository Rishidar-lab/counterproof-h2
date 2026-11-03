# SUBMISSION_CHECKLIST.md — prepare, do **not** submit

Status: everything below is prepared and verified. The submission itself has not
been performed. No new payment, no signing, no broadcast has happened in this pass.

---

## A. Ready to submit — verified in this pass

| # | Item | Evidence it is ready |
|---|---|---|
| 1 | Judge page renders from the sealed bundle | `make review` → `docs/hackathon/site/index.html`, gate `HOLD` (`G3`), exit 0 |
| 2 | Gate is deterministic and fails closed | `tests/unit/test_reviewer.py` (18 tests) |
| 3 | Live qualifying evidence intact | `counterproof verify-job evidence/coordination/coord-cf847643ea71044b` → 28 artifacts, findings none |
| 4 | Provenance overlay clean | `counterproof provenance … --check` → sealed drift none |
| 5 | Evidence package + manifest | `docs/hackathon/SUBMISSION_EVIDENCE.md`, `EVIDENCE_MANIFEST.sha256` (90 entries, `--check` OK) |
| 6 | Test/lint/type baseline | **840 passed / 0 failed / 0 skipped** in 251 s where both sandbox backends are available (this host); 801 passed / 17 skipped where `bwrap` cannot create unprivileged user namespaces — same 840 collected either way, see [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) §7.4. `ruff check` clean; `ruff format --check` clean; `mypy --strict` clean |
| 6b | One-command judge path | `./scripts/judge_demo.sh` → `JUDGE DEMO: PASS` (RUN/CHECK/INSPECT/BREAK/REPRODUCE, no money) |
| 6c | Break-it is tested, not just scripted | `tests/adversarial/test_break_it_gate.py` (12 cases, all fail-closed) |
| 6d | **Settlement independently re-checked on chain** | `make verify-onchain` → `INDEPENDENTLY_CONFIRMED`, exit 0; every claimed field reproduced from a public Sepolia endpoint, under the stricter `finalized_head` rule at 10 940 confirmations (measured 2026-11-02T13:04Z) |
| 6e | All published tx hashes exist on chain | 8 / 8 confirmed at exactly their claimed blocks, receipt status `1` (qualifying + 6 validation + 2 funding) |
| 6g | At-most-once proven unattended, not just unit-tested | 18 systemd firings with `COUNTERPROOF_ENABLE_REAL_PURCHASE=true`, 18 × `BLOCKED — nothing signed, nothing spent`, 0 failures, 0 new ledger rows — [`docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md`](docs/hackathon/TIMER_AT_MOST_ONCE_EVIDENCE.md) + raw journal |
| 6f | Environment and nondeterminism documented | [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) — measured env, offline/online split, every known nondeterminism with its cause |
| 7 | Offline replay of both outcomes | `./scripts/demo.sh <dir>` → CONFIRMED/REJECT and REJECTED/NO_EFFECT, both verified |
| 8 | Submission prose | `SUBMISSION_COPY.md` |
| 9 | Judge dossier | `JUDGE_DOSSIER.md` |
| 10 | Stale-claim audit applied | `docs/hackathon/STALE_CLAIM_SWEEP.md`; 61 corrections landed |
| 11 | Security review | `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md` |
| 12 | Spend boundary honest | `docs/hackathon/SPEND_PANEL_SPEC.md`; page section "Spend boundary" |

## B. Confirm immediately before submitting

```bash
cd /home/parzival/counterproof
make check                                        # must be fully green
./scripts/judge_demo.sh                           # must end JUDGE DEMO: PASS
make review                                       # must print gate HOLD (rule G3)
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
scripts/evidence_manifest.sh --check
./scripts/h2_autonomous_coordination.sh --status  # window OPEN, slot CONSUMED
git status --short                                # review what is uncommitted
```

Expected: no failures, `findings: none`, 90 × `OK`, `qualifying slot: CONSUMED`.

## C. Manual decisions that are NOT automatable here

| # | Decision | Why it needs a human | Default |
|---|---|---|---|
| 1 | ~~Commit the working tree~~ **DONE** | 274 entries committed as `8c95ca4` (docs, reviewer package, tests, hardened verifier, regenerated demo bundles) | optionally tag the submission revision |
| 2 | **Push to a remote** | no git remote is configured | add remote + push if the rules need a URL |
| 3 | Submit the form / upload | irreversible publication | this document's §A list is the payload |
| 4 | Optional: one more live purchase | the epoch is consumed, so it needs a new epoch or a fresh wallet | not needed for the demo |
| 5 | Optional: second provider for diversity | needs a new paid run | not needed; honesty requires calling the sample small either way |
| 6 | Publish the judge page | could be opened from `file://` or hosted | hosting is optional; the page is offline-safe |
| 7 | ~~**Leave or disable the armed timer**~~ → **RESOLVED, the operator disabled it.** Measured 2026-11-03: `systemctl --user is-enabled` → `disabled`, `is-active` → `inactive`, and no `counterproof` row in `list-timers --all`. The unit files remain in `~/.config/systemd/user/`, so re-arming is possible but now requires an explicit `systemctl --user enable --now`. **There is no standing spend authorisation on this machine.** | nothing left to decide; the text below describing it as "still live" was true on 2026-11-02 and is **no longer true** |

## D. Do NOT do in the submission pass

* do not re-run `--live` in epoch `h2-qualifying-1` expecting new evidence — the
  sentinel blocks it (it would spend nothing but would not be the qualifying run);
* do not rewrite `evidence/coordination/coord-cf847643ea71044b/**` — it is sealed;
* do not relabel the six `PRE_EVENT` runs as qualifying;
* do not upgrade `CONFIRMED_UNDER_POLICY` to "irreversible";
* do not describe `INCONCLUSIVE` as "the patch is safe".

## E. Known gaps to state honestly in the submission

1. One provider, one chain, one asset, one action type, small N.
2. The qualifying paid answer carried no runnable block → the demo proves the
   *mechanism*, the live run proves the *gap*.
3. No external users; all evidence is first-party.
4. Mainnet is config-only and unexercised on chain.
5. No third-party audit; no coverage gate; no mutation testing.
6. `LICENSE.PENDING` is still unresolved.

## F. Exit criteria for "submission-ready"

- [x] a judge can reach the gate word in under 60 seconds
- [x] every displayed value names the artifact it came from
- [x] every important claim is reproducible offline without trusting the UI
- [x] the live purchase is frozen, hash-listed and re-verifiable
- [x] no further payment is required
- [x] committed (`8c95ca4`) and (optionally) pushed — **push is human step C2**
- [ ] form submitted — **human step C3**
