# NexEscrow × Counterproof — agent coordination findings

Scope: what one real, bounded, testnet-only autonomous coordination experiment
teaches about machine↔machine settlement. **This does not prove NexEscrow
production readiness.** NexEscrow was not modified; Counterproof was the harness.

The experiment's chain:

```
intent → resource requirements → wallet → balance → funding ladder → discovery →
provider selection → quote → preflight bindings → authorization → ONE submission →
independent observation → finality → intelligence → local verification →
reconciliation → sealed evidence
```

## The principle this experiment exists to expose

**Settlement correctness ≠ coordination completeness.**

A deterministic contract core can be perfectly correct while the agents around it
still fail — on resource provisioning, identity, finality observation, RPC
reliability, signing compatibility, indexing, policy and recovery. The two failure
classes observed in this run were *not* contract bugs:

| Observed (this experiment) | Layer | Consequence |
|---|---|---|
| A signal is not a settlement: an included-but-shallow transaction must not be treated as done | observation/finality | a naive agent settles early |
| A previously observed block hash can change under you | indexing/recovery | naive indexers double-count or lose state |
| An unsupported recipient shape (zero-balance, code-less) silently needs ~10× the gas of a funded one | provisioning | a "correct" gas cap produces an out-of-gas *revert*, not an error |
| The buyer needs **no** gas at all for x402 `exact` | gas sponsorship | an agent that insists on funding gas wastes effort and adds a boundary |
| A faucet with a browser-fingerprint captcha is a hard autonomy boundary | onboarding | resource provisioning is where autonomy breaks first |
| A well-known shared test key is enough to be a sponsor | identity | bounded authority, not key scarcity, is the design constraint |

## Mapping to future NexEscrow layers

| Counterproof artefact | NexEscrow analogue | What transfers |
|---|---|---|
| `CoordinationIntent` (hashed, immutable bindings) | `AgreementIntent` | terms must be a hash, and every later step bound to it |
| `Bindings.require(...)` before signing | agreement pre-execution checks | refuse on drift; never "adopt" a new counterparty/mandate silently |
| buyer/provider addresses bound before payment | participant identity binding | identity is *bound*, not inferred at execution time |
| `maximum_payment` + wallet authority + ledger reservation | escrow funding authorization | bounded mandate, ceilings enforced before signing |
| `SESSION_KEY_EXPERIMENT = DEFERRED` (plain key file, no 7702) | session-key adapter | a restricted session key must carry chain+amount+expiry+action limits |
| `UNIQUE(chain,token,authorizer,nonce)` + attempt marker before send | replay protection | idempotency belongs in durable state *before* the irreversible action |
| `payment_observation.json` from a separate observer | milestone settlement observation | the submitter is not the witness |
| `CONFIRMED_UNDER_POLICY` (depth + receipt + logs, never "irreversible") | indexing/finality policy | name the policy; do not claim finality the chain cannot give |
| `reconcile_directory()` recomputed from files | agreement state reconciliation | reconcile from evidence, not from memory |
| reorg fixtures + demotion rules | production indexer recovery | a reorg must *demote*, never silently rewrite |
| `autonomy_boundary.json` + intervention categories | agent onboarding limits | record the human step; do not hide it |

## Can autonomous agents…?

| Capability | Verdict from this experiment |
|---|---|
| provision resources | **Partial.** Bounded sponsor provisioning works with only a key. The public faucet path does not (captcha). |
| enter agreements | **Yes**, mechanically: a hashed intent plus bindings is sufficient and cheap. |
| authorize bounded spending | **Yes.** Chain/token/payee/amount/expiry validated before a signature exists. |
| establish counterparty identity | **Yes for one hop.** Provider identity comes from a discovery snapshot; there is no attestation, only an id and endpoint. |
| settle | **Yes for the payment leg**, via a facilitator; the agent never sends a transaction of its own for the purchase. |
| observe settlement | **Yes, if a tx hash is exposed**; otherwise a bounded log/nonce search recovers it (implemented and exercised in recovery). |
| independently reconcile | **Yes.** Reconciliation is recomputed from evidence files and detects intent-vs-observation drift. |
| recover after losing RPC visibility | **Partially.** Bounded re-observation works; a *second send* is deliberately avoided. |
| recover from a reorg | **Tested with fixtures only** (demotion + re-observe); no real reorg was induced. |

## What must be built before any agent↔agent settlement claim

1. **Resource provisioning**: either a machine faucet or an operator-funded sponsor
   with explicit bounded authority (this experiment's route 1).
2. **Attestation**: provider identity beyond an id — signed provider records, so
   "who am I paying" is not just a discovery field.
3. **Settlement observation without discarding state**: durable cursors, bounded
   log search by `(authorizer, nonce)`, explicit `UNKNOWN → SETTLED | FAILED_FINAL`
   rules (partially present here).
4. **Reorg policy**: what a demotion means for downstream agreements, and how a
   party proves it re-observed rather than re-sent.
5. **Reconciliation as a first-class artefact**: both parties must be able to
   recompute the same outcome from evidence (implemented here for one side).

## Explicitly deferred

The optional session-key experiment is **DEFERRED** on purpose: the buyer uses a
plain key file (`~/.secrets/counterproof-h2.sepolia.key`), and no smart-account or
EIP-7702 stack was introduced. The comparison "full wallet key vs restricted
session authority" therefore remains an untested design hypothesis here.

## Honest limits of these findings

* One purchase leg, one provider, one chain (Sepolia), one asset, small N.
* The facilitator is trusted for settlement submission; only its result is observed.
* No real reorg was observed — reorg handling is fixture-tested.
* Session keys / smart accounts were **deferred**, not evaluated: the buyer uses a
  plain key file. The comparison "session authority vs full key" is therefore
  unexplored.
* Provider usefulness is unmeasured (one live sample).
