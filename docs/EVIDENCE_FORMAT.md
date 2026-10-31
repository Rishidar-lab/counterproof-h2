# Evidence format

Every completed job writes one self-contained directory. It is written **once**;
later reconciliation would be a new bundle, not an edit.

```
evidence/<timestamp>-<job_id>/
├── manifest.json                     every artifact: path, sha256, size, role, trust
├── hashes.sha256                     `sha256  path` lines, incl. the manifest
├── README.md                         how to read the bundle
├── H2_RUN.md                         judge-facing narrative (--h2 runs only)
├── run_context.json                  UTC time, event-window label, network, commit, dirty flag
├── job.json                          canonical job record (claim, target, constraints)
├── verdict.json                      the verdict, and what it is a verdict *about*
├── patch/patch.diff                  the exact bytes under review
├── profile/profile.redacted.json     the pinned protocol profile actually used
├── evidence/
│   ├── registry/invariants.yaml      the repository's properties, read at BASE
│   └── state_transitions.json        the job state machine log (append-only)
├── telegraph/
│   ├── selection.json                provider + intent + why, and who was considered
│   ├── brief.txt                     the exact text sent to the provider
│   ├── request.json                  the exact request body
│   ├── quote.raw.b64                 the raw 402 challenge header
│   ├── quote.json                    the decoded challenge
│   ├── payment.safe.json             signed authorization WITHOUT the signature
│   ├── attempt.json                  when/why the submission was committed
│   ├── response.safe_headers.json    safe response headers only
│   ├── response.body                 the delivered bytes, verbatim
│   ├── receipts.json                 receipt CLAIMS with PRESENT/NOT_PROVIDED/UNPARSEABLE
│   ├── settlement.json               read-only chain observation (or UNKNOWN + reason)
│   ├── signal.json / signal.body     the engine signal round-trip, when offered
│   └── ledger_export.json            the durable payment ledger rows + event chain
└── verification/
    ├── action.json                   the constrained action extracted from the response
    ├── environment.json              sandbox backend, limits, python version
    ├── result.json                   classification, differential, disposition, effect
    ├── summary.json                  the same, presented
    └── purchased/{base,head}-{0,1,2}.stdout
```

## Trust classes

`manifest.json` marks each artifact `TRUSTED` or `UNTRUSTED`. Everything that came
from the network (quote, response body, receipts, provider brief echo) is
`UNTRUSTED` *even though it is hashed*: a hash proves the bytes were captured, not
that they are true.

## Hashing

* SHA-256 over exact bytes, `sha256:<64 hex>` in JSON, `hashes.sha256` in the
  coreutils format.
* `manifest.json` carries its own `manifest_sha256` computed with that field
  removed, so the manifest cannot be edited without detection.
* Bundle writes are write-once: overwriting a path with different bytes raises.

## Verification

```bash
counterproof verify-job evidence/<job>          # exit 0 = intact, 1 = findings
counterproof verify-job evidence/<job> --json   # machine-readable findings
```

`verify-job` checks:

1. every artifact exists and matches its manifest hash;
2. the manifest self-hash;
3. the stored verdict **recomputes** from `verification/result.json` via the pure
   function `derive_verdict` — a verdict that disagrees with its own evidence is a
   finding.

It needs no network, no key and no trust in the producer's verdict. It does *not*
re-execute the sandbox; that is a separate, explicitly-labelled action
(`--rerun`, not implemented in v1).

## Event-window evidence

`--h2` additionally: names the directory `<UTC timestamp>-<job_id>`, and writes
`H2_RUN.md` plus an `event_window` label (`PRE_EVENT | IN_EVENT_WINDOW |
POST_EVENT`) in `run_context.json`. A purchase made before 2026-11-01 is labelled
`PRE_EVENT`; it is never relabelled afterwards.

## What is deliberately absent

* The payer **private key** (never written).
* The **usable signature** (a spend capability; only its digest is kept).
* Cookies, auth headers, RPC credentials (a credentialed RPC URL keeps only host).
