# docs/hackathon/site — generated, read-only

Do not hand-edit `index.html`, `model.json` or `gate.json`. Rebuild them:

```bash
make review                 # or: counterproof review
```

They are rendered from the **sealed** bundle
`evidence/coordination/coord-cf847643ea71044b` and its provenance overlay. The
page has no JavaScript, no external asset and no network call: it opens from
`file://` offline, and every displayed value carries the artifact path it was read
from.

`model.json` is the exact data rendered into the page, so a reviewer can diff the
two. `gate.json` is the deterministic ACCEPT / HOLD / REJECT verdict with its rule
id and reason.

The page is deliberately excluded from `docs/hackathon/EVIDENCE_MANIFEST.sha256`:
it is derived from the evidence, so including it would churn on every rebuild.

**Current gate: HOLD, rule `G3`** — the paid answer carried no runnable action, so
nothing was independently executed. Read `gate.json` for the exact reason.
