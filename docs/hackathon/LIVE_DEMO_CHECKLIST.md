# Live demo checklist

Covers cold-open availability, fixtures, connectivity, explorer links, evidence viewer, spend panel,
failure handling, secrets, localhost dependencies, and recovery if a provider is unavailable.

Print this. Tick every box **before** recording or before a live judging session.

---

## 0. Secrets — verify first, they are the only unrecoverable mistake

- [ ] `~/.secrets/counterproof-h2.sepolia.key` exists, `chmod 600`, **outside git**.
- [ ] `git check-ignore` confirms the key never enters the repo. `.gitignore` covers `*.key`.
- [ ] `COUNTERPROOF_PAYER_KEY` is **not** set in the shell (otherwise it silently overrides the file).
- [ ] Nothing prints the key. `scripts/h2_wallet.sh` prints the address; `--fund-cmd` prints the
      funding command *including* the key — expect that and do not be alarmed on camera.
- [ ] No `.env` file is sourced that contains a secret you have forgotten.

**Never show:** the private key, a usable EIP-3009 signature (only digests are stored), RPC
credentials.

## 1. Cold-open availability (the machine, 10 minutes before)

- [ ] `.venv` exists and `python --version` = 3.12.x.
- [ ] `ruff`, `mypy`, `pytest` all resolvable from `.venv/bin`.
- [ ] Docker daemon reachable **and** the image present:
      `docker images | grep counterproof-sandbox` → `counterproof-sandbox:py3.12-pytest8.3.4`.
- [ ] `bwrap --version` succeeds (fallback backend).
- [ ] `counterproof doctor` → **all critical checks passed**. This is the single best pre-flight.
- [ ] Disk free > 2 GiB (`df -h .`).

## 2. Demo fixture (no network needed)

- [ ] `fixtures/repos/authz_demo` absent or rebuildable; `./scripts/demo.sh` regenerates it.
- [ ] `evidence/demo/positive/` and `evidence/demo/negative/` each contain at least one sealed
      `*-job-*` directory with a `manifest.json`.
- [ ] Both verify clean **right now**:
      `.venv/bin/counterproof verify-job evidence/demo/positive/*-job-*` → `findings: none`
      `.venv/bin/counterproof verify-job evidence/demo/negative/*-job-*` → `findings: none`
- [ ] `jq` present if you intend to pretty-print evidence.
- [ ] Window sized 120×34; font ≥14; **no scrollback of unrelated work above the prompt**.

## 3. Telegraph connectivity (the only external dependency)

- [ ] `curl -s -o /dev/null -w '%{http_code}' https://devnode.telegraphprotocol.com/api/miners` → `200`.
- [ ] `counterproof doctor` reports `telegraph_discovery … 200, N providers` **and** a live
      `provider:SECURITY_REVIEW_GENERAL` line with a provider id.
- [ ] Optional: `./scripts/h2_run.sh` (dry, ~2 s) completes and prints a bundle path. It does not spend.
- [ ] Record the **catalogue hash for today** if you will quote a provider count on camera — it moves.

## 4. Transaction explorer links

- [ ] `https://sepolia.etherscan.io/tx/<hash>` resolves for the **qualifying** tx
      `0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd`.
- [ ] A pre-event tx is also available if asked: `0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c`.
- [ ] Browser tab pre-opened, not typed on camera.
- [ ] You can state, without looking: block number, status `1`, gas used, and that it carries exactly
      two logs (`AuthorizationUsed`, `Transfer`).
- [ ] You can state plainly that the first tx is the **qualifying** H2 run, epoch `h2-qualifying-1`,
      and that the epoch is now consumed.

## 5. Evidence viewer

- [ ] `counterproof inspect <bundle>` works offline and lists artifacts with trust/stage.
- [ ] `counterproof verify-job <bundle>` works offline and exits **0**.
- [ ] You can point at, in order: `manifest.json`, `hashes.sha256`, `provider_request.json`,
      `quote.json`, `provider_response.json`, `verification/result.json`, `verdict.json`,
      `payment_receipt_claims.json`, `settlement_proof.json`.
- [ ] You can demonstrate the verdict is **re-derived**, not trusted, by editing a copy of
      `verification/result.json` and showing `verify-job` exit non-zero.

## 6. Spend panel

- [ ] Panel content matches `SPEND_PANEL_SPEC.md` **State A** (the actual qualifying run).
- [ ] Ceiling, actual, and "real vs standing in for mainnet" are visually distinct.
- [ ] `counterproof ledger` output is available on a pane.
- [ ] You have the numbers without looking: per-call `0.01`, epoch `0.10`, requests per run `1`.

## 7. Failure handling — rehearse these, do not improvise

| If this happens | Do this, on camera |
|---|---|
| Provider 402 changes shape / pin mismatch | Say "a drift is a stop by design", show `selection.json` + `SMOKE`/verdict `ERROR`, move on. **Do not debug live for >30 s.** |
| Telegraph devnode unreachable | Fall back to the sealed bundle. `verify-job` proves it offline. Say "this is a sealed run from today". |
| Sandbox backend unavailable | `counterproof doctor` shows it; `demo.sh` will skip. Use bubblewrap: `--sandbox bubblewrap`. |
| You want to buy again on stage | **Do not.** The same epoch is consumed. Show `counterproof ledger`, the sentinel `BLOCK`, and `verify-job` instead. |
| Docker slow on first call | Pre-warm: run `demo.sh` once before recording. |
| `--live` blocked by the gate | Expected. Show the sentinel status: `./scripts/h2_autonomous_coordination.sh --status` → `CONSUMED`. |

## 8. No-localhost / portability check

- [ ] Nothing in the demo binds a port, so "no localhost dependency" is satisfied by construction.
- [ ] The deterministic demo needs **no** network: pull the cable and run `./scripts/demo.sh` once to
      prove it.
- [ ] The live path needs only outbound 443 to `devnode.telegraphprotocol.com` and the pinned Sepolia
      RPC. No account, no API key, no login.
- [ ] Reproduction instructions do not reference `/home/parzival` where avoidable (they do in
      `MANUAL_ACTION_REQUIRED.md`, deliberately — note the path).

## 9. Recovery if a provider is unavailable (only relevant to a new run)

1. **Try the same profile again** (`doctor` first). The node's provider set changes; a mapped provider
   may have gone quiet.
2. **Fall back by intent**, in the profile's own order — `SECURITY_REVIEW_GENERAL` →
   `CODE_REVIEW_GENERAL` → `CODE_PATCH_VERIFY_GENERAL`. Record why.
3. **If the mapped provider is gone entirely**, selection will refuse rather than improvise; that is a
   legitimate, recordable outcome (`IDENTITY` failure class). Say so.
4. **If nothing is reachable**, present the sealed H2 bundle and the demo. The H2 epoch is already
   consumed, so no live run is required for the judging demo.

## 10. Post-record

- [ ] `git status --short` captured (new demo bundles appear under `evidence/demo/`).
- [ ] Any *new* live run's bundle path written down before closing the terminal.
- [ ] Screenshots taken of: the verdict pair, `verify-job` clean, the spend panel, one explorer page.
      Crop terminal clutter. **Each screenshot gets a caption saying what it proves.**
- [ ] Key still un-printed and un-committed.
