"""x402 exact-EVM payer (Phase 2.5) — ISOLATED signer.

Nothing in the core, nor in the discovery/challenge/policy/binding/adapter
modules, imports this package. It depends on ``eth-account`` (optional extra
``payer``). A private key is accepted ONLY from an environment variable or a
runtime-provided value; it is never committed, logged, echoed, placed in CLI
arguments, written to evidence, or serialized into an error. No broadcast / RPC
code lives here in this phase.
"""
