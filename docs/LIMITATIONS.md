# Limitations — stated, not discovered by a judge

Anything not on the "works" list is a limitation. Nothing here is a promise.

## Network / money

1. **Testnet only.** Everything observed and signed is Ethereum Sepolia
   (`eip155:11155111`) with a test USDC (`0xcc194e…`, decimals 6). The mainnet
   profile exists but has never been exercised on chain.
2. **No production revenue.** Not one cent of real money has moved. "0.01 test
   USDC" is a network number, not a price point.
3. **One network, one scheme.** Only x402 `exact` + EIP-3009 `transferWithAuthorization`.
   The `escrow` accept is parsed and recorded but not signed; Solana/other accepts
   are recorded only.
4. **No facilitator logic of our own.** Counterproof signs an authorization and
   sends one HTTP request. The facilitator submits the token transfer. Counterproof
   never calls `transferWithAuthorization` itself, so it cannot prove gas/fee
   mechanics.
5. **No tx-hash search when the receipt omits it.** If no `tx_hash` appears in a
   receipt, settlement stays `UNKNOWN` (a bounded `AuthorizationUsed(authorizer, nonce)`
   log search recovers it; implemented and exercised in the recovery runs).
6. **One coordinator per wallet/ledger.** Parallel processes are serialised by
   SQLite locking and the durable attempt row; a second machine sharing a wallet
   is out of scope.
7. **A new run with the same `--epoch` does not buy again.** That is deliberate
   (at-most-once), but it means "just run it again to see it work" needs a new
   `--epoch`, and a same-epoch re-run reports `INCONCLUSIVE` rather than replaying
   the previous delivery.

## Verification

8. **A purchased response is not cryptographically bound to the payment.** The
   settlement receipt proves a transfer; the delivered bytes are bound only by
   Counterproof's own local capture digest. That is stated in the bundle itself.
9. **The provider must return a fenced pytest.** A prose-only answer yields
   `INCONCLUSIVE` even if it is correct. Only one action type exists
   (`RUN_PYTEST_FILE`); no JSON-input/structured oracle action yet.
10. **One property family in the shipped demo.** The BASE-pinned registry decides
    blocking status; the demo has `AUTH_NO_ANONYMOUS_WRITE` and
    `DOC_READ_AFTER_WRITE`. Other repositories must bring their own registry.
11. **Local git objects only.** Submodules, LFS pointers, and non-Python targets
    are unsupported. The sandbox image is provisioned, so target dependencies must
    be in it — no runtime installs.
12. **Not a proof of safety.** `MERGE`/`NO_EFFECT` means "nothing was found by
    these checks", never "the patch is correct".
13. **Hash consistency is not authenticity.** A host that re-seals everything
    consistently can still lie. Independent rerun or an externally retained root
    is the stronger check, and is not automated here.

## Provider intelligence

14. **No statistically meaningful provider quality.** Seven live purchases are a real
    but tiny sample. The economics helpers (`verification/economics.py`) exist and are
    unit-tested; they now carry live numbers, still flagged low-sample.
15. **No multi-provider agreement.** The HIGH tier wants two providers; the first
    live run uses one. Quorum/voting is explicitly *not* implemented.
16. **`signal_hash` lookup is a convenience, not proof.** It is fetched and
    recorded when present; the hash is not recomputed from the miner payload by
    Counterproof (the endpoint returns the payload to do so, which is a future
    step).
17. **Provider selection is deterministic, not adaptive.** Pinned priority, then
    advertised price, then id. Ranking is acquisition metadata, never truth.

## Process / harness

18. **The event-window label comes from the local clock.** The machine reported
    2026-10-31T12:38Z via `date -u` and was cross-checked against an HTTP `Date`
    header; a wrong local clock would mislabel a run (never *relabel* it, since the
    label is written into the evidence at capture time).
19. **Faucet funding is a browser step.** Acquiring Sepolia ETH *from the public
    faucets* is a captcha/browser step; the repository cannot complete it. It is
    **not** a per-run blocker: a configured sponsor key completes funding
    autonomously (route `SPONSOR_MINT`), and the faucet boundary is recorded rather
    than circumvented. See `MANUAL_ACTION_REQUIRED.md`.
20. **Provisioning needs network.** `sandbox_assets/provision.sh` builds the
    sandbox image/provisioning once; the offline demo still needs it to have run.
21. **`LICENSE.PENDING` is still unresolved.** No licence is granted yet.

## Claims deliberately *not* made

* "production ready", "audited", "fully decentralised", "cryptographically proven";
* "independent providers" (the vocabulary is *provider diversity*);
* "saves money", "improves detection" — the mutation benchmark is N=4 and the
  fixtures are ours;
* "works without Telegraph" — the verification layer works, but the *intelligence*
  would have to be hand-written, which is the entire point of the purchase.
