#!/usr/bin/env python3
"""h2_simulate_payment.py — prove the x402 payment WOULD settle, without broadcasting.

Simulation only. It signs in memory (nothing is broadcast, no nonce is consumed) and
then asks an archive-free Sepolia node to execute the resulting EIP-3009
`transferWithAuthorization` twice:

  1. against real current state      -> expected to REVERT, because the buyer holds
                                        2000 atomic against a 10000 price.
  2. against a state override that   -> expected to SUCCEED ('0x'). This proves the
     raises ONLY the buyer's balance     signature, EIP-712 domain, nonce, validity
                                         window and all arguments are correct, and
                                         that the funding gap is the sole blocker.

The key is read from a 0600 file and never printed.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from eth_abi import encode
from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils import keccak

NODE = "https://devnode.telegraphprotocol.com"
RPC = "https://ethereum-sepolia-rpc.publicnode.com"
CHAIN_ID = 11155111
TOKEN = "0xcc194e1a843B658526D0D5C431f670028582Ae17"
BUYER = "0xeA426bDBfA2f10f95E56199C0360eBF254285254"
PROVIDER = "5530"
INTENT = "CODE_PATCH_VERIFY_GENERAL"
DEFAULT_KEY = Path(
    os.environ.get("COUNTERPROOF_KEY_FILE", Path.home() / ".secrets/counterproof-h2.sepolia.key")
)
UA = {"content-type": "application/json", "User-Agent": "counterproof-h2_sim/1"}
TWA = "e3ee160e"  # transferWithAuthorization(address,address,uint256,uint256,uint256,bytes32,uint8,bytes32,bytes32)


def rpc(method: str, params: list) -> dict:
    req = urllib.request.Request(
        RPC,
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        UA,
    )
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"error": f"HTTP {e.code}"}


def get_challenge() -> dict:
    body = json.dumps(
        {"intent": INTENT, "input": {"code": "fn add(a: u64, b: u64) -> u64 { a + b }"}}
    ).encode()
    url = f"{NODE}/miner-dispatcher/v1/{PROVIDER}/v1/intent"
    req = urllib.request.Request(
        url, body, {"content-type": "application/json", "User-Agent": UA["User-Agent"]}
    )
    try:
        r = urllib.request.urlopen(req, timeout=30)
        hdrs, status = r.headers, r.status
    except urllib.error.HTTPError as e:
        hdrs, status = e.headers, e.code
    if status != 402:
        raise SystemExit(f"expected 402 from {url}, got {status}")
    return {
        "x_request_id": hdrs.get("x-request-id"),
        "challenge": json.loads(base64.b64decode(hdrs["payment-required"])),
    }


def main() -> int:
    kf = Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_KEY)
    key = kf.read_text().strip()
    acct = Account.from_key(key)
    assert acct.address.lower() == BUYER.lower(), f"key is not the buyer ({acct.address})"

    live = get_challenge()
    acc = live["challenge"]["accepts"][0]
    token, pay_to, amount = acc["asset"], acc["payTo"], int(acc["amount"])
    assert acc["network"] == f"eip155:{CHAIN_ID}" and acc["scheme"] == "exact"
    assert (
        token.lower() == TOKEN.lower()
        and pay_to.lower() == "0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b"
    )

    # ---- on-chain domain must equal the challenge's declared domain ----------------
    dom_types = {
        "EIP712Domain": [
            {"name": "name", "type": "string"},
            {"name": "version", "type": "string"},
            {"name": "chainId", "type": "uint256"},
            {"name": "verifyingContract", "type": "address"},
        ]
    }
    domain = {
        "name": acc["extra"]["name"],
        "version": acc["extra"]["version"],
        "chainId": CHAIN_ID,
        "verifyingContract": token,
    }
    onchain = rpc("eth_call", [{"to": token, "data": "0x3644e515"}, "latest"])["result"]
    typehash = keccak(
        text="EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
    )
    recomputed = (
        "0x"
        + keccak(
            encode(
                ["bytes32", "bytes32", "bytes32", "uint256", "address"],
                [
                    typehash,
                    keccak(text=domain["name"]),
                    keccak(text=domain["version"]),
                    CHAIN_ID,
                    token,
                ],
            )
        ).hex()
    )
    assert recomputed.lower() == onchain.lower(), "domain separator mismatch"

    now = int(time.time())
    nonce = secrets.token_bytes(32)
    msg = {
        "from": BUYER,
        "to": pay_to,
        "value": amount,
        "validAfter": now - 600,
        "validBefore": now + acc["maxTimeoutSeconds"] * 60,
        "nonce": nonce,
    }
    types = {
        "TransferWithAuthorization": [
            {"name": "from", "type": "address"},
            {"name": "to", "type": "address"},
            {"name": "value", "type": "uint256"},
            {"name": "validAfter", "type": "uint256"},
            {"name": "validBefore", "type": "uint256"},
            {"name": "nonce", "type": "bytes32"},
        ]
    }
    signed = acct.sign_message(
        encode_typed_data(
            full_message={
                "types": {**types, **dom_types},
                "primaryType": "TransferWithAuthorization",
                "domain": domain,
                "message": msg,
            }
        )
    )

    calldata = (
        "0x"
        + TWA
        + encode(
            [
                "address",
                "address",
                "uint256",
                "uint256",
                "uint256",
                "bytes32",
                "uint8",
                "bytes32",
                "bytes32",
            ],
            [
                BUYER,
                pay_to,
                amount,
                msg["validAfter"],
                msg["validBefore"],
                nonce,
                signed.v,
                signed.r.to_bytes(32, "big"),
                signed.s.to_bytes(32, "big"),
            ],
        ).hex()
    )

    auth_state = int(
        rpc(
            "eth_call",
            [
                {
                    "to": token,
                    "data": "0xe94a0102" + encode(["address", "bytes32"], [BUYER, nonce]).hex(),
                },
                "latest",
            ],
        )["result"],
        16,
    )
    assert auth_state == 0, "nonce already used"

    # ---- simulation 1: real state --------------------------------------------------
    live_call = rpc("eth_call", [{"from": pay_to, "to": token, "data": calldata}, "latest"])

    # ---- simulation 2: override ONLY the buyer's token balance ---------------------
    bal_slot = "0x" + keccak(encode(["address", "uint256"], [BUYER, 4])).hex()
    override = {token: {"stateDiff": {bal_slot: "0x" + amount.to_bytes(32, "big").hex()}}}
    funded_call = rpc(
        "eth_call", [{"from": pay_to, "to": token, "data": calldata}, "latest", override]
    )

    bal_now = int(
        rpc(
            "eth_call",
            [{"to": token, "data": "0x70a08231000000000000000000000000" + BUYER[2:]}, "latest"],
        )["result"],
        16,
    )

    def w(k, v):
        print(f"  {k:<30} {v}")

    print("=" * 66)
    print(" x402 EIP-3009 authorization — SIMULATED, nothing broadcast")
    print("=" * 66)
    print("\n[challenge, live]")
    w("x-request-id", live["x_request_id"])
    w("scheme / network", f"{acc['scheme']} / {acc['network']}")
    w("amount / asset", f"{amount} / {token}")
    w("payTo", pay_to)
    w(
        "validity window",
        f"{acc['maxTimeoutSeconds']}s  (msg: {msg['validAfter']}..{msg['validBefore']})",
    )
    print("\n[signature]")
    w("signer", acct.address)
    w("v / r / s", f"{signed.v} / {hex(signed.r)[:10]}… / {hex(signed.s)[:10]}…")
    w("domain sep vs on-chain", "MATCH")
    w("nonce (fresh)", "0x" + nonce.hex())
    w("authorizationState", f"{auth_state} (unused)")
    print("\n[simulation]")
    w("against real balance", f"{bal_now} atomic")
    w("  eth_call result", str(live_call.get("result") or live_call.get("error"))[:90])
    w("with balance overridden", f"-> {amount}")
    w("  eth_call result", str(funded_call.get("result") or funded_call.get("error"))[:90])
    print()
    if funded_call.get("result") == "0x":
        print("VERDICT: the signature, domain, nonce and arguments are all VALID.")
        print("         The ONLY thing standing between here and a settled payment is")
        print(f"         the buyer's balance ({bal_now} < {amount} atomic).")
    else:
        print("VERDICT: even funded, the call did not succeed — investigate.")
    return 0 if funded_call.get("result") == "0x" else 4


if __name__ == "__main__":
    sys.exit(main())
