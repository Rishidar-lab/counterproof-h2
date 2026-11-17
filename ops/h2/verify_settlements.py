#!/usr/bin/env python3
"""Independent read-only on-chain verification of Counterproof H2 coordination settlements.
Zero spend: only eth_getTransactionReceipt / eth_getTransactionByHash.
Jen verification pass, 2026-11-09. Compares live Sepolia receipts to settlement_proof.json claims.
"""

import json
import sys
import time
import urllib.error
import urllib.request

RPCS = [
    "https://ethereum-sepolia-rpc.publicnode.com",
    "https://sepolia.drpc.org",
    "https://1rpc.io/sepolia",
]
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
# AuthorizationUsed(address indexed authorizer, bytes32 indexed nonce)
AUTHUSED = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"

CLAIMS = {
    "coord-cf847643ea71044b": {
        "tx_hash": "0xbb19208357f7da5b906dab1a2c3a366a5a834ddb480a51da98f7e20885cb6dfd",
        "block_number": 12037311,
        "amount_atomic": "10000",
        "authorizer": "0xea426bdbfa2f10f95e56199c0360ebf254285254",
        "payee": "0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b",
        "token": "0xcc194e1a843b658526d0d5c431f670028582ae17",
        "nonce": "0xea4cadf6752d90d17416a067ada951f806e81fb2073d31092f678b6dc2b223d2",
    },
    "coord-d373f8021b658583": {
        "tx_hash": "0xa6d247d582a696448ad88d7cbd01412fc7309be91e018db89030d83f8f04091c",
        "block_number": 12035248,
        "amount_atomic": "10000",
        "authorizer": "0xea426bdbfa2f10f95e56199c0360ebf254285254",
        "payee": "0x3624eb012b5e998bb57b6be6c9cfc9c4bc5eb99b",
        "token": "0xcc194e1a843b658526d0d5c431f670028582ae17",
        "nonce": "0x2ae3eed0703197e172642c848628dbf9c439b24f5997402ce7a9ce91ea231548",
    },
}


def rpc(url, method, params, tries=1):
    for _ in range(tries):
        try:
            req = urllib.request.Request(
                url,
                json.dumps(
                    {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
                ).encode(),
                {"content-type": "application/json", "User-Agent": "cp-verify/1"},
            )
            return json.load(urllib.request.urlopen(req, timeout=25)).get("result")
        except Exception:
            time.sleep(1)
    return "RPC_ERROR"


def get_receipt(tx, rounds=4):
    # Public Sepolia RPCs are load-balanced and flaky; sweep all endpoints several
    # rounds with backoff before concluding a receipt is unavailable.
    for rnd in range(rounds):
        for url in RPCS:
            r = rpc(url, "eth_getTransactionReceipt", [tx])
            if isinstance(r, dict):
                return r, f"{url} (round {rnd + 1})"
        time.sleep(2)
    return None, None


def addr(topic):
    return "0x" + topic[-40:]


def ck(label, got, want):
    ok = str(got).lower() == str(want).lower()
    print(f"    {'PASS' if ok else 'FAIL'}  {label}: got={got} want={want}")
    return ok


allok = True
for cid, c in CLAIMS.items():
    print(f"\n=== {cid}  tx={c['tx_hash']} ===")
    rcpt, src = get_receipt(c["tx_hash"])
    if not rcpt:
        print("    UNRESOLVED: no receipt from any RPC")
        allok = False
        continue
    print(f"    receipt source: {src}")
    fields = {"status": None, "block": None, "from": None, "to": None}
    status = int(rcpt.get("status", "0x0"), 16)
    block = int(rcpt.get("blockNumber", "0x0"), 16)
    ok = True
    ok &= ck("status==success(1)", status, 1)
    ok &= ck("block_number", block, c["block_number"])
    ok &= ck("tx 'to' == token", rcpt.get("to"), c["token"])
    print(f"    relayer (receipt.from) = {rcpt.get('from')}  (gas payer; buyer is the authorizer)")
    transfer_seen = auth_seen = False
    for log in rcpt.get("logs", []):
        t0 = log["topics"][0]
        if t0 == TRANSFER and log["address"].lower() == c["token"].lower():
            transfer_seen = True
            frm, to, amt = addr(log["topics"][1]), addr(log["topics"][2]), int(log["data"], 16)
            ok &= ck("Transfer.from == authorizer/buyer", frm, c["authorizer"])
            ok &= ck("Transfer.to == payee", to, c["payee"])
            ok &= ck("Transfer.amount_atomic", amt, int(c["amount_atomic"]))
        if t0 == AUTHUSED:
            auth_seen = True
            ok &= ck("AuthorizationUsed.authorizer", addr(log["topics"][1]), c["authorizer"])
            if len(log["topics"]) > 2:
                ok &= ck("AuthorizationUsed.nonce", log["topics"][2], c["nonce"])
    ok &= ck("Transfer log present", transfer_seen, True)
    ok &= ck("AuthorizationUsed log present", auth_seen, True)
    print(f"    => {cid}: {'ALL FIELDS MATCH (REAL, SETTLED)' if ok else 'MISMATCH / INCOMPLETE'}")
    allok &= ok

print(
    f"\n==== OVERALL: {'BOTH SETTLEMENTS INDEPENDENTLY VERIFIED' if allok else 'AT LEAST ONE NOT FULLY VERIFIED'} ===="
)
sys.exit(0 if allok else 2)
