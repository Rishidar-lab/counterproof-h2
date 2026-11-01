# ARCHITECTURE.md

How a Counterproof run is assembled, and why the integrity chain has the shape it
does.

---

## 1. Pipeline order (forced by the integrity chain)

`pipeline.py::run_gate`:

1. **Identity** — resolve `base`/`head` to full SHAs, run the fixed diff command,
   hash its raw stdout. No execution yet.
2. **Policy + risk** — load and hash the policy, classify every changed path into
   LOW/MEDIUM/HIGH, detect `gate_modified`. Pure path analysis.
3. **Sandbox selection** — pick a backend or **fail closed**.
4. **Local checks** — run the repository's own suite at head (and base only if
   head fails) inside the sandbox.
5. **Procurement** — Season II: live Telegraph procurement with one-shot paid
   transport, or `mock` fixtures offline.
6. **Reproduction** — per candidate: preflight, validate, then 3 runs on a clean
   base snapshot and 3 on head; classify.
7. **Write artifacts** and collect each one's hash.
8. **Build `EVIDENCE_INDEX.json`** over those artifacts; hash the index.
9. **Compute the verdict** from normalized inputs; reference the index hash.
10. **Pack the bundle.**

## 2. The integrity chain

```
VERDICT.json
  ├─ inputs_digest ──────────► hash of the normalized verdict inputs
  └─ evidence_index_hash ───► EVIDENCE_INDEX.json
                                 └─ per-entry hash ──► each evidence artifact
```

`VERDICT.json` and `VERDICT.md` are **deliberately not indexed**. Indexing a
document that embeds the index's own hash would be circular. Instead the verdict
is secured by **recomputation**: the verifier rebuilds the inputs from the indexed
artifacts, recomputes the verdict with the same pure function, and compares every
derived field. Tampering with the verdict is caught because it no longer matches
the evidence; tampering with the evidence is caught by the index hashes; swapping
the index is caught because the verdict references its hash.

An attacker who edits an artifact *and* re-seals every hash *and* the verdict's
index reference is still caught, because the recomputed verdict (or a re-derived
run classification, or the policy's semantic hash) no longer agrees. This is
asserted by the `*_resealed_*` tests in `tests/adversarial/test_tamper.py`.

### Canonical JSON everywhere

Structured artifacts are written as their **RFC 8785 (JCS) canonical bytes**, so a
file's raw-byte hash *is* its canonical-JSON hash. There is exactly one hash per
artifact and no ambiguity about which form was hashed. The cost is single-line
files; `counterproof inspect` pretty-prints them for humans.

Raw artifacts — candidate payloads, stdout/stderr, JUnit reports, the patch diff,
the policy file — are hashed as **raw bytes, never normalized**.

The verifier also checks that each indexed JSON artifact *is* canonical, which
catches a semantically-equal but re-serialized substitution.

## 3. Trust classification

Every index entry carries `trust`:

- **TRUSTED** — produced deterministically by Counterproof: the manifest, risk
  decision, local-check results, reproduction classifications, the policy copy,
  the run log, the index itself.
- **UNTRUSTED** — externally originated, or the output of executing untrusted
  code: candidate records and payloads, purchase/provenance records, all captured
  stdout/stderr/reports, and **the patch under evaluation**.

The patch is UNTRUSTED on purpose: it is the subject of the judgement, not an
attestation by the gate.

## 4. Where authority comes from

Only two things can block a merge, and neither is a candidate's word:

- a **required local check** failing in a way attributable to the patch
  (`FAIL`, with the failing-test set compared against base so a pre-existing
  failure cannot be mistaken for a regression), or
- a **`REPRODUCED_BLOCKING`** candidate: base 3×PASS, head 3×FAIL, failure origin
  `PROJECT`, and a property the **repository** registered as blocking in
  `.counterproof/invariants.yaml`.

A candidate naming a ref the repository never declared is downgraded to
`BEHAVIORAL_EXPECTATION` (HOLD at most). This is the rule that stops a provider
from minting a blocking invariant by naming one.

Because the registry *decides* blocking, it is treated as evidence in its own
right:

- it is read **from the head commit** (`git show <head>:.counterproof/invariants.yaml`),
  not the working tree, so an uncommitted edit cannot change what counts as
  blocking;
- its raw bytes are captured in the bundle at `evidence/registry/invariants.yaml`
  and indexed as TRUSTED;
- the verifier **re-resolves every reproduction's property against the bundled
  registry** and rejects a mismatch.

That last check closes the dangerous direction specifically. Verdict
recomputation consumes the stored *classification*, so on its own it could not
see a forged `blocking: false` that quietly turns a REJECT into a HOLD;
re-resolution can.

## 5. Failure attribution

`sandbox/classify_origin.py` maps a tool exit code plus its JUnit report to an
`(outcome, origin)` pair:

| Observation | Outcome | Origin |
|---|---|---|
| exit 0 | PASS | NONE |
| exit 1 with recorded `<failure>` | FAIL | **PROJECT** |
| exit 1/2 with only `<error>` (collection/setup) | ERROR | CANDIDATE |
| exit 5 (nothing collected) | ERROR | CANDIDATE |
| exit 3/4, no exit code, harness produced no JSON | ERROR | INFRASTRUCTURE |
| wall-clock timeout | TIMEOUT | INFRASTRUCTURE |

Only `PROJECT` origin can contribute to a blocking verdict. Infrastructure
failure is never evidence about the patch. The same function is used by the
offline verifier to **re-derive** each stored run's labels, so a forged
`origin: PROJECT` is detectable.

## 6. Sandbox execution model

The host never reads files back out of the sandbox. A small in-sandbox harness
(`sandbox/_entry.py`, stdlib only) is mounted read-only, copies the read-only
`/src` snapshot into a tmpfs `/work`, runs pytest there, reads the JUnit report
itself, and emits **one JSON document on stdout** carrying the exit code and
base64 streams. If the harness fails, stdout is not valid JSON and the run is
classified INFRASTRUCTURE — never as a project defect.

Snapshots come from `git archive <sha>`, so no working-tree state can bleed in.

## 7. Module map

```
src/counterproof/
├── cli.py                  run / verify / inspect
├── pipeline.py             orchestration (section 1)
├── properties.py           trusted .counterproof/invariants.yaml registry
│
├── identity/   patch.py    fixed diff command, raw-bytes hash, dirty-tree flag
│               run.py      run_id, environment block, RUN_MANIFEST
├── schemas/    loader.py   locate/cache the 7 JSON Schemas
│               validation.py  same validators on write AND verify
├── evidence/   hashing.py  JCS canonical JSON + raw-byte SHA-256
│               writer.py   validate-then-write canonical bytes
│               index.py    EVIDENCE_INDEX with trust/stage
│               bundle.py   pack + hostile-input-safe extraction
├── local/      base.py     statuses, ExecOutcome, SuiteRunner protocol
│               pytest_check.py  FAIL vs FAIL_PREEXISTING by failing-test set
│               registry.py SandboxSuiteRunner + mypy/ruff detection hooks
├── risk/       rules.py    glob matcher (**, *, ?) + per-path tier
│               engine.py   RiskDecision artifact
├── candidates/ model.py    Candidate record
│               extract.py  fixture -> Candidate (forces mock/synthetic)
│               preflight.py conservative AST scan (NOT a boundary)
│               validate.py schema + Phase-1 semantics
├── sandbox/    limits.py   SandboxLimits
│               runner.py   DockerBackend, BubblewrapBackend, fail-closed selector
│               workspace.py git_snapshot, harness dir, harness parser
│               _entry.py   in-sandbox harness (stdlib only)
│               classify_origin.py  outcome/origin attribution
├── reproduction/ engine.py 3x base / 3x head, raw logs, artifact
│                classifier.py  the 5 classifications
├── policy/     loader.py   policy model + semantic hash
│               verdict.py  PURE compute_verdict + fixed language + VERDICT.md
├── procurement/ base.py    interface; `live` is the only authority
│                mock.py    offline fixture adapter (live: procurement/telegraph/)
└── verify/     bundle.py   offline verifier
                verdict.py  independent recomputation + field comparison
```

### Deviations from the specified layout

- `pipeline.py` and `properties.py` are additions: the spec's layout provided no
  slot for run orchestration or the property registry.
- `sandbox/workspace.py` and `sandbox/_entry.py` are additions, factored out so
  the reproduction engine and the local-check runner share one definition of
  "a clean snapshot of commit X" and one harness parser.
- `candidates/preflight.py` is split out of `validate.py` to keep the
  "not a security boundary" code visibly separate from schema validation.
- Phase-1 artifacts are emitted one file per type: `LOCAL_CHECKS.json` lives at
  `evidence/local/`, with one `candidates/<id>.json` and one
  `reproductions/<id>.json` per candidate.

## 8. Bundle layout

```
RUN_MANIFEST.json              TRUSTED   identity
RISK_DECISION.json             TRUSTED   risk
VERDICT.json                   (not indexed; secured by recomputation)
VERDICT.md                     (not indexed)
EVIDENCE_INDEX.json            (not indexed; its hash is in the verdict)
policy/<name>-<version>.yaml   TRUSTED   policy    (located by the name the manifest declares)
evidence/registry/invariants.yaml TRUSTED policy    (the repo's property registry, as of head)
patch/patch.diff               UNTRUSTED identity
evidence/local/LOCAL_CHECKS.json  TRUSTED local_check
candidates/<id>.json           UNTRUSTED procurement
purchases/<id>.json            UNTRUSTED procurement
purchases/README.NOT-LIVE.txt  TRUSTED   procurement
reproductions/<id>.json        TRUSTED   reproduction
untrusted/candidates/<id>/<payload>          UNTRUSTED procurement
untrusted/local/pytest-<sha>.{stdout,stderr,report.xml}   UNTRUSTED local_check
untrusted/reproductions/<id>/{base,head}-<n>.{stdout,stderr,report.xml}  UNTRUSTED reproduction
logs/run.log                   TRUSTED   logs
```

## 9. Determinism guarantees

- **Patch hash** depends only on the two commit trees — stable across rebuilds of
  the fixture repository, and unaffected by a dirty working tree.
- **Policy hash** is the JCS hash of the parsed document, so YAML reformatting
  does not change identity but any semantic edit does.
- **Verdict inputs** are deterministically ordered (checks by tool, reproductions
  by candidate id), so `inputs_digest` is order-independent.
- **`evidence_complete`** is derived as a pure count comparison
  (`reproductions == candidates`) by *both* the run and the verifier, so neither
  has to trust a self-report.
- **Run identity** (`run_id`, timestamps) intentionally varies per run; it is not
  part of any reproducibility claim.

---

## Phase 3 additions (competitive hardening)

```
src/counterproof/
├── verification/
│   ├── differential.py   3B: base/head differential primitive (4 classes + REPRODUCTION_ERROR),
│   │                         N-run stability, explicit policy threshold
│   ├── minimize.py       3C: deterministic ddmin counterexample reduction (oracle owns execution)
│   ├── expand.py         3D: seeded local adversarial-variant generator (no external model)
│   ├── voi.py            3E: transparent verification-need score + procurement decision
│   ├── aggregate.py      3G: multi-claim aggregation over reproduced facts (not votes)
│   ├── economics.py      3J: per-provider empirical yield with sample counts, low_sample guard
│   └── dashboard.py      3K: status object that separates purchased intelligence from verified evidence
├── evidence/dag.py       3I: evidence DAG + verify_graph (run-root digest, tamper detection)
└── procurement/telegraph/
    └── routing.py        3F: DIRECT vs ENGINE routing (same downstream path)

benchmark/                3H: curated baseline-evading mutation specimens + runner -> benchmark.json / BENCHMARK.md
```

New CLI: `counterproof telegraph-probe --mode {direct,engine}` (3F), `counterproof
verify-evidence <EVIDENCE_DAG.json>` (3I).

The target data flow — candidate patch → deterministic baseline → uncertainty
assessment (VoI) → procurement decision → Telegraph intelligence (DIRECT/ENGINE) →
normalized falsifiable claim → local reproduction (differential) → evidence DAG →
admission decision — is realised across these modules without changing the Phase-1
deterministic verifier, which remains authoritative.
