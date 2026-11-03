# JUDGE_QUICKSTART.md — no prior context needed

Counterproof is an **accept gate**: purchased machine intelligence may only move
an irreversible action if Counterproof independently reproduces it. It answers in
one word — **ACCEPT / HOLD / REJECT** — and fails closed.

This page takes you from a clean checkout to the gate word, the live purchase,
and a tamper case. **Nothing below pays, signs, contacts the network, or needs a
secret.** Budget: five minutes.

Track: **Apps & Agents** (Telegraph Season II). The autonomous purchase the rules
ask for **already happened** and is frozen; you do not trigger a new one.

---

## 0. Set up (≈60 s, only if `.venv` is missing)

```bash
cd /home/parzival/counterproof
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e '.[dev]'
bash sandbox_assets/provision.sh      # builds the sandbox image (needs Docker)
```

Check the environment whenever you like:

```bash
.venv/bin/counterproof doctor
```

## 1. The one command (≈40 s)

```bash
./scripts/judge_demo.sh          # same as: make judge-demo
```

It runs, in order, each step asserting its own expectation:

1. re-hashes all 28 artifacts of the frozen purchase and re-derives the verdict;
2. checks the provenance overlay for drift;
3. prints the ledger and the qualifying sentinel — **why no new spend is needed**;
4. replays the mechanism offline and shows **both** outcomes (REJECT and ACCEPT);
5. prints the gate for the **live** purchase;
6. damages a **copy** of the live bundle and shows the gate **fail closed**.

Ends with `JUDGE DEMO: PASS`. It exits non-zero, with a single `FAIL` line, if
any expectation is unmet. The work directory is kept so the printed page paths
still open; `--clean` removes it.

**RUN → CHECK → INSPECT → BREAK → REPRODUCE, in one command.**

## 2. Look at the page (≈30 s)

```bash
make review
xdg-open docs/hackathon/site/index.html     # or open it yourself
```

The page opens on the live, sealed, already-paid run and prints the gate word at
the top: **HOLD**, rule `G3`, with the artifact it read. Every number names the
file it came from; click a path to read the sealed bytes.

## 3. Verify without trusting anything (≈60 s)

```bash
counterproof verify-job evidence/coordination/coord-cf847643ea71044b
counterproof inspect  evidence/coordination/coord-cf847643ea71044b
counterproof ledger
scripts/evidence_manifest.sh --check
```

Expected: `28 artifacts checked`, `findings: none`, `recomputed verdict:
INCONCLUSIVE`; ledger `events ok: True` with one `SETTLED` row in epoch
`h2-qualifying-1`; 90 manifest lines, all `OK`.

## 4. Break it yourself

```bash
cp -a evidence/coordination/coord-cf847643ea71044b /tmp/cp-tamper
printf '{"verdict": "CONFIRMED", "patch_effect": "REJECT"}\n' > /tmp/cp-tamper/verdict.json
counterproof verify-job /tmp/cp-tamper          # exits 1, prints [TAMPER]
counterproof review --bundle /tmp/cp-tamper --out /tmp/cp-tamper-site
```

Expected: HOLD / rule `G0`. A forged claim cannot survive a broken hash chain —
the gate fails closed over the top of it.

## 5. The claim boundaries (the honest part)

* one provider, one chain (Ethereum Sepolia **testnet**), one asset (test USDC),
  one action type, small N — provider *diversity*, not independence;
* the live purchase proved the *gap*: payment `CONFIRMED`, purchased intelligence
  `INCONCLUSIVE` (no runnable block), so the gate said HOLD — and the offline
  replay proves the *mechanism* on both other outcomes;
* `CONFIRMED_UNDER_POLICY` at depth 2, **not** irreversible;
* hashes are tamper-**evident**, not tamper-proof;
* zero external users, no revenue claimed; mainnet is configuration-only.

Full boundaries: [`CLAIMS.md`](../../CLAIMS.md) · requirements matrix:
[`COMPLIANCE_MATRIX.md`](COMPLIANCE_MATRIX.md) · freeze record:
[`RELEASE_FREEZE.md`](RELEASE_FREEZE.md).

## Troubleshooting

| Symptom | Meaning |
|---|---|
| `no .venv` | step 0 not run |
| `no usable sandbox backend` | Docker not reachable and `bwrap` cannot make namespaces; verify/inspect/ledger/provenance/review still work |
| `mktemp: Read-only file system` | the scripts pick a writable temp dir themselves; if your checkout is read-only set `TMPDIR` to a writable path |
| `judge_demo` exit 2 | bad argument, or missing `.venv`; the message says which |
