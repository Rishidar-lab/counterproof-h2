"""Live Telegraph x402 procurement adapter (Phase 2).

Isolated from Counterproof's generic model: nothing here leaks miner-901 request
or response shapes into the core claim/candidate schema. The adapter can reach a
real x402 402 challenge, validate it against a HARD spend policy, and STOP before
any signer exists. There is no signing, wallet, or key code in this package.
"""
