#!/usr/bin/env python3
"""h2_mint.py — the ONLY thing that funds the H2 buyer. Simulation by default.

    .venv/bin/python scripts/h2_mint.py                 # simulate, spend nothing
    .venv/bin/python scripts/h2_mint.py --send           # sign + broadcast ONE mint tx

Why this exists: the buyer (0xeA426bDB…5254) holds 2000 atomic of the Telegraph
test USDC against a 10000 floor, so no purchase is possible until it holds more.
The token's own contract exposes a **permissionless** `mint(address,uint256)` and
the official docs say "anyone can mint it". Gas: the buyer has 0 ETH, so either the
buyer is funded first (pk910 PoW faucet — no login) or any other funded key sends
this same tx.

Credential discipline: the key is read from a 0600 FILE. It is never an argv
value, never exported, never written to a repo file, and it is never printed —
only the derived address is.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

RPC = "https://ethereum-sepolia-rpc.publicnode.com"
CHAIN_ID = 11155111
TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
DECIMALS = 6
SYMBOL = "USDC"
DEFAULT_KEY = Path(
    os.environ.get("COUNTERPROOF_KEY_FILE", Path.home() / ".secrets/counterproof-h2.sepolia.key")
)
UA = {"content-type": "application/json", "User-Agent": "counterproof-h2_mint/1"}
MINT_SELECTOR = "40c10f19"  # mint(address,uint256) — verified present in the deployed runtime


def rpc(method: str, params: list) -> dict:
    req = urllib.request.Request(
        RPC,
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        UA,
    )
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())


def must(method: str, params: list):
    r = rpc(method, params)
    if "error" in r:
        raise SystemExit(f"RPC {method} failed: {r['error']}")
    return r["result"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--amount",
        type=int,
        default=20_000,
        help="atomic units to mint (default 20000 = 0.02, the authorized cap)",
    )
    ap.add_argument("--to", default=None, help="recipient (default: the signer itself)")
    ap.add_argument("--key-file", default=str(DEFAULT_KEY))
    ap.add_argument(
        "--send", action="store_true", help="sign and broadcast. Without it: simulation only."
    )
    ap.add_argument(
        "--max-fee-gwei", type=float, default=50.0, help="hard cap on maxFeePerGas; abort above it"
    )
    a = ap.parse_args()

    from eth_account import Account

    kf = Path(a.key_file)
    if not kf.exists() or kf.stat().st_size == 0:
        raise SystemExit(f"key file missing/empty: {kf}")
    key = kf.read_text().strip()
    acct = Account.from_key(key)
    who = acct.address
    to = a.to or who

    out: dict = {"signer": who, "recipient": to, "amount_atomic": a.amount}

    # ---- identity: chain, token, signer -------------------------------------------
    cid = int(must("eth_chainId", []), 16)
    assert cid == CHAIN_ID, f"wrong chain: {cid}"
    sym_hex = must("eth_call", [{"to": TOKEN, "data": "0x95d89b41"}, "latest"])
    sym = bytes.fromhex(sym_hex[2:])[
        64 : 64 + int.from_bytes(bytes.fromhex(sym_hex[2:])[32:64], "big")
    ].decode()
    dec = int(must("eth_call", [{"to": TOKEN, "data": "0x313ce567"}, "latest"]), 16)
    assert sym == SYMBOL and dec == DECIMALS, f"token identity mismatch: {sym}/{dec}"
    assert len(must("eth_getCode", [TOKEN, "latest"])) > 2, "token has no code"
    out["chain_id"] = cid
    out["token"] = {"address": TOKEN, "symbol": sym, "decimals": dec}

    # ---- the mint is permissionless: prove it from call+gas from the SIGNER ---------
    data = "0x" + MINT_SELECTOR + "000000000000000000000000" + to[2:] + f"{a.amount:064x}"
    sim = rpc("eth_call", [{"from": who, "to": TOKEN, "data": data}, "latest"])
    est = rpc("eth_estimateGas", [{"from": who, "to": TOKEN, "data": data}, "latest"])
    if "error" in sim:
        raise SystemExit(f"mint simulation reverted: {sim['error']}")
    gas = int(est["result"], 16)
    out["simulation"] = {"eth_call": sim.get("result"), "estimate_gas": gas}

    # ---- balances and fee ----------------------------------------------------------
    bal = int(
        must(
            "eth_call",
            [{"to": TOKEN, "data": "0x70a08231000000000000000000000000" + who[2:]}, "latest"],
        ),
        16,
    )
    eth = int(must("eth_getBalance", [who, "latest"]), 16)
    nonce = int(must("eth_getTransactionCount", [who, "pending"]), 16)
    base = int(must("eth_getBlockByNumber", ["latest", False])["baseFeePerGas"], 16)
    prio = 1_000_000_000  # 1 gwei tip
    max_fee = base * 2 + prio
    fee_cap = int(a.max_fee_gwei * 1e9)
    cost = gas * max_fee
    out.update(
        balance_atomic=bal,
        eth_wei=eth,
        nonce=nonce,
        base_fee_wei=base,
        max_fee_wei=max_fee,
        worst_case_cost_wei=cost,
        fee_cap_wei=fee_cap,
        affordable=eth >= cost,
    )
    if max_fee > fee_cap:
        raise SystemExit(f"fee {max_fee / 1e9:.2f} gwei exceeds cap {a.max_fee_gwei} gwei")

    def w(k, v):
        print(f"  {k:<28} {v}")

    print("=" * 62)
    print(f" Telegraph test-USDC mint — {'SEND' if a.send else 'SIMULATE ONLY'}")
    print("=" * 62)
    print("\n[identity]")
    w("chain", f"{cid} (Ethereum Sepolia)")
    w("token", f"{TOKEN} {sym}/{dec}dp")
    w("signer (from key file)", who)
    w("key file", str(kf) + "   (value never printed)")
    print("\n[the call]")
    w("selector", f"0x{MINT_SELECTOR}  mint(address,uint256)")
    w("recipient", to)
    w("amount", f"{a.amount} atomic = {a.amount / 10**dec} token units")
    w("simulation eth_call", str(sim.get("result")) + "  (no revert -> callable by this signer)")
    w("estimated gas", gas)
    print("\n[cost]")
    w("base fee", f"{base} wei  ({base / 1e9:.6f} gwei)")
    w("maxFeePerGas", f"{max_fee / 1e9:.3f} gwei  (cap {a.max_fee_gwei:.1f})")
    w("worst-case cost", f"{cost} wei = {cost / 1e18:.9f} ETH")
    print("\n[balances]")
    w("signer test USDC", f"{bal} atomic")
    w("signer ETH", f"{eth} wei")
    w("nonce", nonce)
    w("can pay gas", "YES" if eth >= cost else "NO  <-- fund this address with Sepolia ETH first")
    print()

    if not a.send:
        print("NOT SIGNED, NOT SENT.  Re-run with --send to broadcast this exact tx.")
        return 0 if eth >= cost else 3

    if eth < cost:
        raise SystemExit(f"insufficient ETH for gas: have {eth}, need {cost}")

    tx = {
        "chainId": cid,
        "to": TOKEN,
        "value": 0,
        "data": data,
        "gas": int(gas * 12 // 10),
        "maxFeePerGas": max_fee,
        "maxPriorityFeePerGas": prio,
        "nonce": nonce,
        "type": 2,
    }
    signed = acct.sign_transaction(tx)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    txh = must("eth_sendRawTransaction", ["0x" + raw.hex()])
    print(f"BROADCAST: {txh}")

    for _ in range(60):
        rc = rpc("eth_getTransactionReceipt", [txh])
        if rc.get("result"):
            r = rc["result"]
            ok = int(r["status"], 16) == 1
            print(f"status   : {'1 (success)' if ok else '0 (reverted)'}")
            print(f"block    : {int(r['blockNumber'], 16)}  gasUsed: {int(r['gasUsed'], 16)}")
            print(f"explorer : https://sepolia.etherscan.io/tx/{txh}")
            new_bal = int(
                must(
                    "eth_call",
                    [
                        {"to": TOKEN, "data": "0x70a08231000000000000000000000000" + to[2:]},
                        "latest",
                    ],
                ),
                16,
            )
            print(f"balance {to} now {new_bal} atomic (was {bal if to == who else 'n/a'})")
            rec = Path("ops/h2") / f"MINT_RECEIPT_{txh[:10]}.json"
            rec.write_text(
                json.dumps(
                    {
                        **out,
                        "broadcast": True,
                        "tx_hash": txh,
                        "status": r["status"],
                        "block": int(r["blockNumber"], 16),
                        "gas_used": int(r["gasUsed"], 16),
                        "balance_after_atomic": new_bal,
                        "explorer": f"https://sepolia.etherscan.io/tx/{txh}",
                    },
                    indent=2,
                )
            )
            print(f"receipt  : {rec}")
            return 0 if ok else 4
        import time

        time.sleep(3)
    print("no receipt after ~180 s — check the explorer")
    return 5


if __name__ == "__main__":
    sys.exit(main())
