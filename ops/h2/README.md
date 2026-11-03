# ops/h2 — Counterproof H2 external-submission operator

Separate operational directory (brief §12) for the *external* workflow. It changes nothing in the
frozen application (`main @ 1d252b7`) and spends nothing.

## Files
| File | Purpose |
|---|---|
| `STATUS.md` | live source of truth for the three lanes (brief's reporting format) |
| `submission-payload.json` | canonical final-entry payload; every value traces to a repo file |
| `validate_payload.py` | `python3 -I validate_payload.py` → checks required fields + referenced files exist |
| `submission-state.json` | durable state machine (DISCOVERING→…→VERIFIED + blocker states) |
| `check_form.sh` | read-only discovery: is the H2 submit form open yet? updates state; safe to cron |
| `milestone/milestone-report.md` | Nov-14 progress update, post-ready |
| `milestone/CHANNEL.md` | where/how the milestone is reported, and why posting is human-gated |

## Submission state machine
`DISCOVERING → PREPARING → READY → FORM_OPEN → PREFLIGHT → AUTHENTICATED → SUBMITTING → SUBMITTED → VERIFIED`
plus `HUMAN_ACTION_REQUIRED`, `RETRYABLE_ERROR`, `EXTERNAL_BLOCKER`. Current: **READY**, blocked
`FORM_NOT_OPEN`.

Idempotency: a single logical submission is keyed by `payload.idempotency_key`
(`counterproof-h2-apps-1d252b7`). The operator must record `SUBMITTED` with the returned
confirmation id **before** treating the run as complete; a timeout re-enters `PREFLIGHT` and
re-checks for an existing entry before ever filing again — a timeout must never produce a second entry.

## Why the browser auto-filler is not pre-written blind
The live form is not open and its field labels are unknown. Per the brief ("do not invent unknown
fields or endpoints; inspect real form labels and adapt"), the fill step must read the real form at
runtime. When `check_form.sh` reports open, the operator step is:
1. launch Chromium (Playwright 1.61.1 is installed) to the form URL, screenshot it, dump every
   `label`/`input`/`select`/`textarea` name;
2. map those real fields to `submission-payload.json` (no invented fields);
3. **STOP** — authentication and the final irreversible submit are `HUMAN_ACTION_REQUIRED`.

## Human-gated steps (structural, not avoidable by more automation)
- Posting the milestone update (operator's Discord/X; GitHub suspended).
- Authenticating to the H2 site and pressing submit (irreversible competition entry).
- Any EIP-191 evaluator upload (wallet signature + confirming the participant wallet).
- Recording a demo video (or accepting the offline judge page as the equivalent).
