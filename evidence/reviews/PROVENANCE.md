# PROVENANCE — sealed pytest log for the r2 candidate release

**Purpose:** satisfy the G3 evidence gap (frozen-revision pytest result not sealed in the evidence manifest) using an **existing authentic raw log**, not a reconstructed one.

## Sealed artifact

| Field | Value |
|---|---|
| In-tree path | `evidence/reviews/pytest_20261122T150519Z.log` |
| Source path (outside repo) | `/home/parzival/two-project-sprint-20261122/logs/counterproof_make_test.log` |
| Source sha256 | `195452acb59898967a55bea8c90dc9c75bdc692a1cf3c95fa4c9a29c9ae3f241` |
| In-tree sha256 | `195452acb59898967a55bea8c90dc9c75bdc692a1cf3c95fa4c9a29c9ae3f241` (byte-identical copy) |
| Size | 1 081 bytes |
| Command recorded in the log | `.venv/bin/python -m pytest -ra` |
| Launch time recorded in the log | `2026-11-22T15:05:19Z` |
| HEAD recorded in the log | `a85ca733a9df88411b4ffdf2ea0bb110bee688c2` — the exact base of the repair branch and of tag `h2-submission-r2` |
| Result recorded in the log | `858 passed in 277.98s (0:04:37)` — 858 passed / 0 failed / 0 skipped |
| Environment line recorded in the log | `df: 1.2G` |

## Why this log and not the 2026-11-07 frozen-ref log

The gap report cites a historical frozen-ref log at `…/scratchpad/FROZEN-GATE-20261107T144228Z.log`
(820 passed / 0 failed / 20 skipped of 840). A filesystem search on 2026-11-22 found **no such file**
under `/home/parzival`, `/mnt/p5-data` or `/mnt/cold-store`. It is therefore **not** reproduced, copied
or invented here. Its figures remain a **REPORTED** historical measurement documented in
`COUNTERPROOF_CURRENT_STATUS.md` §2.1 and `H2_SUBMISSION_RECEIPT.md`.

The log sealed above is the authentic, byte-preserved full-gate run on the **same HEAD** from which the
r2 candidate is built. It is the strongest actual log available on this host.

## Reproducibility

The log is included in `evidence/reviews`, which is an explicit root in
`scripts/evidence_manifest.sh`; its sha256 is in `docs/hackathon/EVIDENCE_MANIFEST.sha256`.
Verify with:

```bash
cd <r2 checkout>
sha256sum -c docs/hackathon/EVIDENCE_MANIFEST.sha256 | grep reviews
scripts/evidence_manifest.sh --check
```

## Honesty limits

- This is a **working-branch HEAD** log, not a log of the old frozen tag. The old tag's figures are not re-measured here.
- The log is first-party, captured on CYPHERDOME. No third-party reproduction is claimed.
- No test was re-run to produce this artifact; it is a byte-identical copy of a pre-existing raw output.
