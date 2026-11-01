# Counterproof Phase 2.5 — decision fix + real EIP-3009 payer (pre-payment)

Date: 2026-10-25 (UTC). **Status at that phase:** no payment was made and no real or
reused key was used. The
only key material is an in-memory, unfunded, throwaway Base Sepolia key generated
for the dry run and never persisted.

---

## COUNTERPROOF PHASE 2.5

- **branch:** `main`
- **commit:** committed with this report (see git log).
- **total tests:** **458** (345 unit, 52 integration, 61 adversarial); +32 over
  Phase 2's 426. `ruff check`, `ruff format --check`, `mypy --strict` (58 source
  files) all clean.
- **decision semantics fixed:** yes. The purchased-claim boundary was reframed
  (`procurement/telegraph/reproduce.py`). A purchased claim now maps to one of five
  outcome classes with an explicit candidate effect:

  | outcome class | candidate effect |
  |---|---|
  | `REPRODUCED_CONTRADICTION` (blocking property) | **CONTRIBUTES_REJECT** |
  | `REPRODUCED_CONTRADICTION` (behavioural property) | CONTRIBUTES_HOLD |
  | `REPRODUCTION_ERROR` (our sandbox/infra, incl. infra-flaky) | CONTRIBUTES_HOLD |
  | `UNREPRODUCED_CLAIM` (passes both sides; miner-flaky) | INADMISSIBLE_NO_EFFECT |
  | `IRRELEVANT_CLAIM` (fails base too; unrelated to the diff) | INADMISSIBLE_NO_EFFECT |
  | `MALFORMED_CLAIM` (no test / invalid / candidate-only error) | INADMISSIBLE_NO_EFFECT |

  `CONTRIBUTES_REJECT` is reachable **only** from a reproduced blocking
  contradiction. The two cardinal rules hold by construction:
  *absence of a reproduced contradiction is not evidence the patch is bad*, and
  *bad miner output never rejects the candidate*. The core deterministic verifier
  is untouched and remains authoritative.

- **malicious-miner tests:** `tests/adversarial/test_telegraph_malicious_miner.py`
  runs each attack through the REAL sandbox against the demo repo and asserts
  `can_reject_patch is False`: nonsense/no-test, non-existent import, syntactically
  invalid code, a false always-failing assertion, and an unrelated test that passes
  both sides — even when the attacker names the real registered blocking property.
  A control proves a legitimate counterexample still rejects. Exhaustive pure-logic
  coverage of the full matrix is in `tests/unit/test_telegraph_reproduce.py`.

- **exact-EVM payer:** `procurement/telegraph/payer/` (isolated; depends on
  `eth-account==0.13.4`, optional extra `payer`). It implements the x402 `exact`
  EIP-3009 method per the authoritative spec
  (`x402-foundation/.../scheme_exact_evm.md`); no protocol field is invented. Every
  signed field's origin is documented in `eip3009.py`.

- **EIP-3009 authorization:** EIP-712 `TransferWithAuthorization(address from,
  address to, uint256 value, uint256 validAfter, uint256 validBefore, bytes32
  nonce)`. Domain `{name, version}` from the challenge `extra`, `chainId` from
  `eip155:84532`, `verifyingContract` = the USDC asset. `value` is exactly the
  challenged amount; `validAfter=0`; `validBefore = now + min(maxTimeoutSeconds,
  120s)` (hard-capped); `nonce` is a fresh 32 bytes per authorization.

- **local signer verification:** offline, no RPC. Tests cover challenge parse →
  authorization construction → typed-data/domain construction → signing →
  signature recovery to the signer address → amount/asset/recipient consistency →
  nonce uniqueness → bounded expiry → message-binding (a tampered amount no longer
  recovers to the signer). The payer re-validates chain/asset/amount/recipient
  independently and refuses on any mismatch.

- **live 402:** re-confirmed against `devnode.telegraphprotocol.com` miner 901;
  challenge unchanged (Base Sepolia / USDC `0x036CbD…CF7e` / 10000 / payTo
  `0x5a2324aA…87ff8` / scheme `exact`).

- **signed dry run:** `counterproof telegraph-probe --max-usdc 0.01
  --ephemeral-signer` against the real node →
  `final_status = SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED`, gate reached the
  real 402, ceiling authorized (`reasons: []`), a real EIP-3009 signature
  constructed and locally verified, `payment_made=false`, `broadcast=false`.

- **broadcast disabled:** there is no broadcast/RPC code in this phase. The CLI
  `--allow-broadcast` flag is explicitly **refused** (exit 5). The payer's
  `allow_broadcast` defaults False and the terminal state is the broadcast-disabled
  one.

- **at-most-once persistence:** `payment_machine.py` persists state to
  `payment_state.json` (non-secret). `PAYMENT_ATTEMPTED` is written BEFORE any
  (hypothetical) send; a restart in `PAYMENT_ATTEMPTED` / `PAYMENT_OUTCOME_AMBIGUOUS`
  refuses to attempt again (`no automatic retry`) and requires human review. Tested.

- **ambiguous-payment handling:** `PAYMENT_OUTCOME_AMBIGUOUS` exists, is reachable
  only from `PAYMENT_ATTEMPTED`, blocks re-attempt, and flags human review. All
  seven states exist, are mutually exclusive (single persisted value), and their
  transitions are tested.

- **secrets scan:** clean. No private key, mnemonic, `POC004_PK`, or 64-hex secret
  in source, tests, or evidence. The `KeyProvider` repr is redacted; the key is
  read only from env or an in-memory throwaway; the signature itself is not even
  persisted (only its digest). `SIGNED_PAYMENT.safe.json` holds addresses and
  digests only.

- **evidence path:** `docs/u3-evidence/phase25-signed-dryrun/` (DRYRUN.json,
  SIGNED_PAYMENT.safe.json, payment_state.json, challenge.decoded.json,
  unpaid-request.json, response-402.headers.json).

- **git status:** clean after this commit.

## FINAL PRE-PAYMENT STATE

**READY_TO_FUND_DEDICATED_TEST_WALLET**

The complete real Telegraph challenge was transformed into a valid, locally
verified EIP-3009 payment authorization, and Counterproof stops at
`SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED` — solely because broadcast is
disabled (there was no broadcast code yet). Nothing was spent. (Superseded: the
broadcast path exists and seven testnet purchases have run.)

### What funding a dedicated test wallet unlocks, and the guardrails already in place

To make one real paid probe you would: provision a dedicated Base Sepolia key
(faucet-funded USDC + a little gas), expose it via the `--signer-env` variable (not
a CLI arg), and implement the final broadcast step (deliberately absent now). The
spend ceiling, exact-amount authorization, recipient pinning, at-most-once state
machine, ambiguous-outcome fail-closed, and client-side response binding are all
already enforced. One call costs **0.01 testnet USDC ≈ $0** (faucet).

I will not fund, broadcast, or request a key myself. Holding for your instruction.
