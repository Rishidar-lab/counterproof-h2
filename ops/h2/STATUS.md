# ops/h2/STATUS.md — Counterproof H2 external-submission status

**Maintained by:** Jennifer (Claude Opus 4.8) · **Updated:** 2026-11-03T17:10Z
**Branch:** `agent/jen-faucet-live-recon-20261103` · **Authoritative engineering record:** `../../H2_CONTROL_ROOM.md`

> **SUPERSEDED, 2026-11-07 — see `ops/h2/FINAL_CLOSEOUT_20261107.md`.** The reviewer page and
> README are now **published and corrected** (Space revision `d42ddcce`), so the REVIEWER ACCESS
> blocker below is resolved. Historical note follows.
>
> **SUPERSEDED IN PART, 2026-11-07.** This file records the 2026-11-03 state and was never
> committed. Three lines below are now out of date: (a) REVIEWER ACCESS — the "PUBLIC URL still
> needs a non-GitHub git host" / Vercel blocker is **resolved**; the reviewer page and the signed
> bundle are live on a Hugging Face Space and the bundle was verified byte-identical from two public
> URLs. (b) The `852/0/0` figure is **wrong for the submission** — the frozen tag collects 840 and
> measures 820 passed / 0 failed / 20 skipped. (c) DEMO — a 3 m 21 s cast is now **recorded** at
> `ops/h2/demo/`. Current state: **`COUNTERPROOF_CURRENT_STATUS.md`**.

> Honesty rule for this file: a lane is only marked done when there is *delivered* evidence
> (a URL, a message id, a signed receipt). Local readiness is marked READY/PREPARED, never SENT.

```
COUNTERPROOF:            FROZEN — main @ 1d252b7; tests 852/0/0; verdict INCONCLUSIVE → gate HOLD (G3)
MILESTONE REPORT:        NOT SENT — report PREPARED (ops/h2/milestone/milestone-report.md); posting is
                         human-gated (no official form; channel is Discord/X; GitHub suspended)
MILESTONE PROOF:         none yet (will be a Discord/X message URL after the operator posts)
REVIEWER ACCESS:         git bundle out/counterproof-h2-submission.bundle — VERIFIED: clean clone →
                         git checkout h2-submission → tree intact (key_facts shows 1d252b7); sanitized
                         (wallet_state public-only, holds_key:false; no keys/env/pem ever committed);
                         SHA-256 ops/h2/reviewer-bundle.sha256 = 468a7337…89a4. Reproduce: clone →
                         git checkout h2-submission → make bootstrap → ./scripts/judge_demo.sh.
                         PUBLIC URL: static reviewer demo BUILT (ops/h2/reviewer-site/index.html, labelled
                         "recorded demo", secret-free). Vercel MCP connector is READ-ONLY — create_deployment
                         AND create_project both 403 "scope rishidar2000-6476s-projects" EVEN AFTER the operator
                         approved team access (confirmed 2026-11-03T17:40Z). Deploy path = Vercel CLI
                         (human `npx vercel login`, then `npx vercel deploy ops/h2/reviewer-site --prod`).
                         Primary clone-URL still needs a non-GitHub git host; bundle public upload still harness-gated
DEMO:                    scripts ready (docs/hackathon/DEMO_3MIN_SCRIPT.md, submission/demo.md);
                         2–5 min VIDEO human-gated (needs a recorder); offline judge page = candidate "equivalent"
FINAL SUBMISSION PAYLOAD: READY — ops/h2/submission-payload.json (passes ops/h2/validate_payload.py)
FINAL FORM STATUS:       NOT OPEN — anjoman.ai submit paths 404/CLOSED (watcher re-check 2026-11-03T17:06Z, 4/4 URLs);
                         rules say "opens later"; deadline 2026-12-01 23:59 UTC. Watched by the timer below
AUTO-SUBMISSION STATUS:  READY (state=READY, external blocker FORM_NOT_OPEN). Actual submit needs
                         form-open + operator auth + explicit confirm (irreversible) → HUMAN_ACTION_REQUIRED
MONITOR:                 counterproof-h2-formwatch.timer — ENABLED + ACTIVE, next 2026-11-03T23:21 IST,
                         every 45 min, linger on (runs headless). Read-only curl checker; NO funds/model/submit.
                         Old payment timer counterproof-h2-qualifying.* stays disabled/inactive
EVALUATOR INTENT:        candidate SECURITY_REVIEW_GENERAL / CODE_REVIEW_GENERAL (FEASIBLE; schema verified live)
EVALUATION DATA STATUS:  schema + EIP-191 signing protocol KNOWN (ops/h2/evaluator-feasibility.md); NOT built —
                         gated on the participant wallet + a small verified batch (quality over volume)
SIGNED UPLOAD STATUS:    BLOCKED — authorized participant wallet UNCONFIRMED (~/.secrets has the x402 buyer +
                         a sponsor key, no Anjoman participant key); EIP-191 signature is human-gated
ACCEPTED/CURATED ROWS:   n/a (nothing uploaded)
ACTUAL EXTERNAL BLOCKER: (1) final form not open; (2) no reviewer URL without GitHub (bundle is the fallback);
                         (3) every post/submit needs the operator's authenticated account; (4) Lane-C
                         participant wallet identity unknown
NEXT EXECUTABLE ACTION:  operator posts the prepared milestone update (Discord/X) and captures the URL;
                         Jen can deploy the static judge page on request; checker watches for form-open
```

## Lane status detail

- **Lane A (Nov-14 milestone):** report written and factual; there is **no dedicated milestone
  submission mechanism** — the rules say "show" it via community channels. Posting is operator-only
  (auth). Not a formal acceptance gate (progress check only).
- **Lane B (final entry):** payload complete and validated; blocked on the form opening + operator
  auth + the irreversible submit. Reviewer access solved via the verified git bundle; a hosted page
  is optional and ready to stage.
- **Lane C (evaluator material):** feasibility only. Two hard gates before any upload — a live read of
  the current evaluation-data schema, and confirmation of *which* wallet is the registered participant
  signer (must not be silently substituted).

## Finding carried from H2_CONTROL_ROOM.md §3 — RESOLVED 2026-11-03
Commit-hash drift reconciled: annotated tag `h2-submission` created on commit `6e9e830` (= `1d252b7`
+ the two paperwork fixes, on branch `submission/h2-final`). `SUBMISSION_CHECKLIST.md` and
`submission/artifacts/key_facts.json` now name the submission revision as tag `h2-submission`
(`1d252b7`) with the lineage noted; nothing rewritten, `main` stays at `1d252b7`. Canonical reviewer
bundle regenerated from the tag → `out/counterproof-h2-submission.bundle`.
