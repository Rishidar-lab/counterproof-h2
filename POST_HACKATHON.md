# POST_HACKATHON.md — recorded, deliberately **not** implemented

Everything here was identified while closing the release candidate and left
unbuilt on purpose. Each item says what it would change and what makes it more
than a one-line edit, so a later pass does not rediscover the same reasoning.

Nothing in this list blocks submission. If an item were a blocker it would be in
`AGENT_STATUS.md` instead.

---

## 1. Make the demo's job ids reproducible — needs a ledger-scoping decision first

**What.** `deterministic_job_id()` is already pure, but the demo rebuilds its
fixture repository every run and `fixtures/make_demo_repo.py::_commit` does not pin
`GIT_AUTHOR_DATE` / `GIT_COMMITTER_DATE`, so base/head SHAs — and therefore the job
id and bundle directory — change each time (see `REPRODUCIBILITY.md` §7.2).

**Why it is not a two-line fix.** Pinning the dates makes the job id *constant*
across runs. The job id is also what the durable payment ledger keys an acquisition
slot on, and the demo writes a ledger into its own out-root. Two runs into the same
out-root would then present the *same* job id to the same ledger, which is exactly
the at-most-once path (`SLOT_ALREADY_ATTEMPTED`) — so the second run could stop
instead of replaying. That is arguably correct behaviour, but it changes what the
demo does, and the demo is the primary reviewer-facing artifact. The honest order is:
decide whether a replay is a new acquisition or a re-run of the same one, scope the
ledger accordingly, then pin the dates. Until then the nondeterminism is documented
rather than papered over.

## 2. Make `make review` byte-reproducible

The rendered judge page embeds `generated <UTC>`, and `docs/hackathon/site/` is
tracked, so running the documented command dirties the tree by one line. Either
honour `SOURCE_DATE_EPOCH`, or move the timestamp into the untracked
`gate.json`/`model.json` sidecar and have the page cite it. Measured: two renders
of the same bundle differ in exactly that one line and nothing else.

## 3. Default `scripts/demo.sh` output to a gitignored directory

With no argument it writes into `evidence/demo/`, a tracked directory, adding a new
timestamped bundle per run. `judge_demo.sh` already does the right thing (it writes
into `.counterproof-tmp/`). Changing the default would contradict `docs/DEMO.md`'s
current wording, so both would move together.

## 4. Close security item F1 — the overlapping-run double-send window

Carry a `may_send` decision through `authorize` → `release_purchase` and add an
interleaving regression test. Single-process at-most-once is already safe and
tested; F1 is the two-concurrent-processes case. Tracked with F7, F9, F11, F13,
F14, F16–F19, F21–F23 in `docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md`.

## 5. Offer the on-chain re-check inside the judge path

`scripts/judge_demo.sh` is deliberately offline — no network, no secret — and that
property is worth more than convenience, so `make verify-onchain` stays separate. A
future pass could add an opt-in `--onchain` flag that runs it and reports
`UNVERIFIED` without failing the judge demo when there is no network. The same
applies to CI: a non-blocking job, never a gate, because a flaky public endpoint
must not be able to turn the build red.

## 6. Pin an archival RPC endpoint in the profile

The profile pins `https://ethereum-sepolia-rpc.publicnode.com`, which served the
sealed transaction's receipt in **1 of 5** attempts (measured 2026-11-02; see
`REPRODUCIBILITY.md` §7.3). It was fine at capture time, when the receipt was
fresh and every member of the load balancer had it. For *historical*
re-verification an archival endpoint would be better. Changing `rpc_url` edits a
pinned protocol profile that sealed evidence was captured against, so it belongs in
a deliberate profile revision with its own observation note, not in a cleanup pass.

## 7. A second provider, for an actual diversity sample

Needs a new epoch or a fresh wallet, i.e. new spend. One provider is one provider;
no amount of documentation turns N=1 into a diversity claim. Honesty requires
calling the sample small either way, so this buys a real sample, not a better
adjective.

## 8. Resolve `LICENSE.PENDING`

Still deliberately unresolved: no license is asserted and the absence of one is not
an implied grant. This is an ownership decision, not an engineering one.

## 9. Coverage and mutation-score gates

There is no coverage gate and no mutation testing. Both would strengthen the claim
that the 840-case suite actually pins the behaviour it appears to pin. A coverage
gate added without a target threshold argument is theatre, so it needs a decision on
what the threshold means for this codebase first.

## 10. Dependency installation for real target repositories

The long-standing gap recorded since Phase 1: snapshots run against the sandbox's
pinned pytest, so only root-importable targets work. Arbitrary public repositories
with their own dependency trees are out of reach until the sandbox can install them
— which is a security-boundary change, not a convenience feature.
