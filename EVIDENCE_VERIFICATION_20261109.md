# H2 — Independent Evidence Verification (Jennifer, 2026-11-09)

**Verifier:** Jennifer (adversarial-review agent) · **Machine:** CYPHERDOME · **User:** parzival
**Repo:** `/home/parzival/counterproof` · **Branch:** `agent/jen-faucet-live-recon-20261103`
**HEAD at verification:** `6ad7e22` — *"testnet(h2): prove the mint, the gas route and the payment — all without spending"*
**Session window:** 2026-11-09T04:01Z → 04:1xZ · **Nature:** agent-executed reproduction + live read-only on-chain verification. **No transaction was broadcast. No value was spent. No key was printed or exported.**

> This document is an *independent* re-verification. It does not restate prior sessions' prose;
> every row below was produced by a command run this session, with the command and result recorded.

---

## 0. Why this pass exists — a corrected premise

The task directive carried as "Known evidence": *"Actual purchase has NOT been demonstrated … successful `eth_call` returning `0x` with an overridden simulated balance … Observed balance 2,000 … Required 10,000."*

That statement is **true only of one narrow thing** — the *second* (follow-up) purchase, `h2-followup-1`, whose payment path is proven by **simulation only**. Taken as a blanket claim about H2 it is **wrong**. Reconciled against disk + chain:

| Claim | Verdict this session |
|---|---|
| "No real purchase has been demonstrated" (as a blanket) | **FALSE.** A real, settled, gas-less on-chain EIP-3009 purchase exists (`h2-qualifying-1`) and is independently confirmed on Sepolia below. |
| "The `evidence/h2/` purchase jobs are real purchases" | **FALSE.** All three `evidence/h2/*` jobs are **dry runs** (`allow_broadcast:false`, `verification/result.json → ran:false, "nothing was purchased"`). |
| "The follow-up purchase (`h2-followup-1`) has been executed" | **FALSE.** No sentinel `state/h2_purchase_h2-followup-1.json` exists → it has **not** run. |
| Memory note *"the Sepolia purchase is REAL — gas-less, buyer nonce 0"* | **TRUE** — now re-verified live (applies to the *qualifying* purchase, not the follow-up). |

**Bottom line:** the real on-chain achievement is **stronger** than the directive assumed, and the thing that is *not* done is **narrower** than the directive assumed. Both the over- and under-statements are corrected here.

---

## 1. On-chain settlement census (live, read-only, this session)

Verifier script (reproducible, zero-spend): `ops/h2/verify_settlements.py`
RPCs: `ethereum-sepolia-rpc.publicnode.com`, `sepolia.drpc.org`, `1rpc.io/sepolia` (load-balanced; receipts are intermittently null → the script sweeps all three with backoff).

Six coordination settlement proofs exist (`evidence/coordination/*/settlement_proof.json`). Live status:

| epoch | tx_hash | block | proof says | **live on-chain (this session)** |
|---|---|---|---|---|
| **h2-qualifying-1** | `0xbb1920…cb6dfd` | 12037311 | SETTLED | **REAL — 10/10 fields match** (status 0x1; Transfer buyer→payee 10000 atomic; AuthorizationUsed authorizer+nonce) |
| validation-6 | `0xa6d247…04091c` | 12035248 | SETTLED | **REAL — 10/10 fields match** |
| validation-5 | `0xf18938…2af0b17` | 12035238 | UNKNOWN | REAL success (to=token, 2 logs) — *system under-claimed* |
| validation-2 | `0xcc3793…1ba42` | 12035180 | UNKNOWN | REAL success (to=token, 2 logs) — *system under-claimed* |
| validation-3 | `0x7d0a12…1c9457` | 12035189 | UNKNOWN | **not found** on 2 RPCs → never settled |
| validation-4 | `0x743e67…d53faa` | 12035229 | UNKNOWN | **not found** on 2 RPCs → never settled |

**Qualifying purchase, fully decoded (`h2-qualifying-1`, tx `0xbb1920…`):**
- `status = 0x1` (success), block `12037311`, `to =` token `0xcc194e1a…Ae17`
- Transfer: `from = 0xeA426bDB…5254` (buyer/authorizer) → `to = 0x3624EB01…b99b` (payee), `amount = 10000` atomic
- AuthorizationUsed: `authorizer = 0xeA426bDB…5254`, `nonce = 0xea4cadf6…b223d2`
- tx sender (gas payer) = `0x5e437bee…` — the x402 **facilitator**, *not* the buyer ⇒ **gas-less; buyer nonce stays 0** (structurally confirmed)
- Telegraph receipt header decodes to: `settlement: onchain`, `tx_hash: 0xbb1920…`, `amount_uusdc: 10000`, `chain: eip155:11155111` ✓

**What the qualifying purchase actually *produced* (the honest limit):**
`verdict.json → INCONCLUSIVE`, `patch_effect: NO_EFFECT`; `verification/result.json → ran:false, "no executable intelligence"`. The paid answer carried **no runnable counterexample**, so the gate correctly recorded **no disposition (HOLD)**. `reconciliation.json` *honestly logs a provider-claim conflict* (receipt: miner 4831/FACT_CHECK vs envelope: miner 5530/SECURITY_REVIEW) rather than hiding it — the system behaving per its "never trust a provider's self-asserted verdict" thesis.

**Integrity note (positive):** the system *under*-claims settlement — it marked two genuinely-successful transfers `UNKNOWN`, and never asserted the two that did not land. No over-claim found.

---

## 2. Reproducible gates re-run this session

| gate | command | result |
|---|---|---|
| Full CI gate | `make check` | **EXIT 0** — ruff clean · `ruff format --check` 185 files ok · mypy clean (115 files) · **pytest 858 passed, 0 failed, 0 skipped** (261.56 s) |
| Broadcast-safety audit | read of `scripts/h2_purchase.sh` | **SAFE** — default mode `preflight` ("signs in memory, broadcasts nothing" → `exit 0`); only `--live` reaches the procure tool; at-most-once sentinel guard needs `--force` to re-run; `MAX_USDC=0.01` hard cap. No path broadcasts without `--live`. |
| Key handling | `ls ~/.secrets/counterproof-h2.sepolia.key` | present, `0600`, 65 B — **not read, not printed, not exported**. |

**Uncommitted working-tree state (protected, snapshot at `…/scratchpad/h2_state_snapshot_20261109/`):**
- `scripts/h2_simulate_payment.py` — **formatting only** (ruff line-wrapping; logic identical).
- `scripts/h2_mint.py` — formatting **plus one substantive, safety-positive change**: `--amount` default `30_000_000 → 20_000` atomic (the authorized 0.02 cap). HEAD still defaults to 30M; the safer default is **uncommitted**.
- `ops/h2/form-checks.log`, `ops/h2/submission-state.json` — form-watch/probe updates.
- Untracked: `TELEGRAPH_H2_MILESTONE.md`, `ops/h2/TESTNET_EXECUTION_PLAN.md`.

---

## 3. Status — proven / not proven / blocked

**Proven (real, independently verified):**
- The end-to-end x402 / EIP-3009 **paid-intelligence rail works on real Sepolia** — ≥4 real successful gas-less transfers by the buyer; the qualifying one fully field-matched and in-window.
- The verification engine produces **INCONCLUSIVE/HOLD** when purchased intelligence has no runnable counterexample, and records provider-claim conflicts honestly.
- The code gate is green (858/0/0) and the purchase script cannot spend without `--live`.

**NOT proven (the actual "win condition"):**
- A paid answer carrying a **runnable counterexample** that the gate then reproduces (**G1 REJECT**) or fails to reproduce (**G2 ACCEPT**). Every real purchase so far → *no executable intelligence* → HOLD.
- The second purchase `h2-followup-1` that might (or, per `TESTNET_EXECUTION_PLAN.md §3.1`, might **not**) yield a real disposition is **not executed**.

**Blocked on non-engineering items (not resolvable by this agent):**
- H2 **submission form 404** on 9 URLs across both hosts → cannot submit (⇒ no duplicate risk).
- H2 **registration UNVERIFIED**.
- GitHub Rules **§5-06** "star the bounties repo" — mandatory, unverifiable, and the account is **suspended**.

---

## 4. Verdict

**PARTIAL / READY-FOR-OWNER-AUTHORIZATION.** The engineering milestone is reached and is *stronger* than the directive assumed; no further autonomous action legitimately advances the testnet milestone. The only paths forward require **human/owner action** (faucet captcha → owner-approved mint → owner-approved purchase) or **organizer action** (form, registration, §5-06). See `NEXT_ACTIONS_20261109.md`. The live-execution gate in `ops/h2/TESTNET_EXECUTION_PLAN.md` is independently confirmed as the correct stopping point; the `--live` flag is **not** authorization.
