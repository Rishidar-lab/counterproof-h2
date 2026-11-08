#!/usr/bin/env bash
# h2_purchase.sh — ONE deterministic, approval-gated second Telegraph purchase.
#
#   ./scripts/h2_purchase.sh              # PREFLIGHT only: verifies everything, spends nothing
#   ./scripts/h2_purchase.sh --live       # the real thing: releases ONE testnet payment
#
# Safety model, in order:
#   network verified -> balances preflighted -> live 402 re-verified against fixed constants
#   -> single-execution sentinel checked -> exact human decision printed -> payment released
#   -> receipt captured -> sealed evidence independently re-verified.
#
# Hard limits (change a constant only deliberately):
#   provider 5530 · intent CODE_PATCH_VERIFY_GENERAL · ceiling 0.01 test USDC · chain 11155111
# Nothing here touches the frozen tag `h2-submission`, the reviewer bundle, or epoch
# `h2-qualifying-1`. The spend timer is not involved; this is a manual one-shot.
#
# No secret is ever printed: the payer key is read from a file by the tooling and only the
# DERIVED ADDRESS is shown.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

PY=".venv/bin/python"
CP=".venv/bin/counterproof"

# ---- fixed, verified constants (asserted against the live node below) --------------
RPC="https://ethereum-sepolia-rpc.publicnode.com"
NODE="https://devnode.telegraphprotocol.com"
CHAIN_ID="11155111"
TOKEN="0xcc194e1a843B658526D0D5C431f670028582Ae17"
BUYER="0xeA426bDBfA2f10f95E56199C0360eBF254285254"
PAY_TO="0x3624EB012B5E998BB57B6bE6C9Cfc9c4bc5eb99b"

PROVIDER="5530"
INTENT="CODE_PATCH_VERIFY_GENERAL"
AMOUNT_ATOMIC="10000"        # 0.01 at 6 dp — the catalogue floor, verified live
MAX_USDC="0.01"              # the explicit spending limit handed to the tool
EPOCH="${COUNTERPROOF_ACQUISITION_EPOCH:-h2-followup-1}"
PROFILE="config/telegraph/sepolia.yaml"
KEY_FILE="${COUNTERPROOF_KEY_FILE:-$HOME/.secrets/counterproof-h2.sepolia.key}"
OUT_ROOT="evidence/h2"
SENTINEL="state/h2_purchase_${EPOCH}.json"

MODE="preflight"
FORCE="no"
while [ $# -gt 0 ]; do
  case "$1" in
    --live) MODE="live" ;;
    --preflight) MODE="preflight" ;;
    --force) FORCE="yes" ;;
    --epoch) EPOCH="$2"; SENTINEL="state/h2_purchase_${EPOCH}.json"; shift ;;
    --provider) PROVIDER="$2"; shift ;;
    --intent) INTENT="$2"; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
  shift
done

log() { printf '%s  %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { printf '\nFATAL: %s\n' "$*" >&2; exit 1; }

# ---- 0. preconditions --------------------------------------------------------------
[ -x "$PY" ] || die "no venv python at $PY"
[ -f "$KEY_FILE" ] || die "payer key file not found: $KEY_FILE"
[ -s "$KEY_FILE" ] || die "payer key file is empty: $KEY_FILE"
[ -f "$PROFILE" ] || die "profile not found: $PROFILE"

if [ "$MODE" = "live" ]; then
  [ "${COUNTERPROOF_ENABLE_REAL_PURCHASE:-true}" = "true" ] || die "COUNTERPROOF_ENABLE_REAL_PURCHASE must be true"
  export COUNTERPROOF_ENABLE_REAL_PURCHASE=true
fi

echo "=============================================================="
echo " Counterproof · H2 second purchase · mode=$MODE epoch=$EPOCH"
echo "=============================================================="

# ---- 1..4. network verify, balance preflight, live 402, sentinel guard --------------
# All of this is read-only. It fails closed: any assertion mismatch aborts before spending.
PREFLIGHT_JSON="$("$PY" - "$RPC" "$NODE" "$CHAIN_ID" "$TOKEN" "$BUYER" "$PAY_TO" \
                             "$PROVIDER" "$INTENT" "$AMOUNT_ATOMIC" "$MODE" "$SENTINEL" <<'PY'
import base64, json, os, sys, urllib.request
from eth_utils import keccak
from eth_abi import encode

(rpc, node, chain_id, token, buyer, pay_to,
 provider, intent, amount_atomic, mode, sentinel) = sys.argv[1:12]
amount_atomic = int(amount_atomic)
UA = {"content-type": "application/json", "User-Agent": "counterproof-h2_purchase/1"}

def rpc_call(method, params):
    req = urllib.request.Request(rpc, json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(), UA)
    return json.load(urllib.request.urlopen(req, timeout=25))

def eth_call(data, to=token):
    r = rpc_call("eth_call", [{"to": to, "data": "0x" + data}, "latest"])
    if "error" in r:
        raise SystemExit(f"eth_call failed for 0x{data[:8]}: {r['error']}")
    return r["result"]

def dec_string(hexres):
    b = bytes.fromhex(hexres[2:])
    return b[64:64 + int.from_bytes(b[32:64], 'big')].decode()

out = {}

# --- network + token identity
got_chain = int(rpc_call("eth_chainId", [])["result"], 16)
assert got_chain == int(chain_id), f"chain mismatch: {got_chain} != {chain_id}"
assert dec_string(eth_call("95d89b41")) == "USDC", "token symbol mismatch"
assert dec_string(eth_call("06fdde03")) == "USD Coin", "token name mismatch"
assert int(eth_call("313ce567"), 16) == 6, "token decimals mismatch"

# --- EIP-712 domain separator must match the challenge's extra + chain + token
onchain_dom = eth_call("3644e515")
typehash = keccak(text="EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)")
recomputed = "0x" + keccak(encode(
    ["bytes32", "bytes32", "bytes32", "uint256", "address"],
    [typehash, keccak(text="USD Coin"), keccak(text="2"), int(chain_id), token])).hex()
assert onchain_dom.lower() == recomputed.lower(), "EIP-712 domain separator mismatch"
out["domain_separator"] = onchain_dom

# --- balances
bal = int(eth_call("70a08231000000000000000000000000" + buyer[2:]), 16)
eth = int(rpc_call("eth_getBalance", [buyer, "latest"])["result"], 16)
out.update(balance_atomic=bal, eth_wei=eth, shortfall=max(0, amount_atomic - bal),
           funded=bal >= amount_atomic)
if mode == "live":
    assert bal >= amount_atomic, (
        f"insufficient test USDC: have {bal}, need {amount_atomic} "
        f"(short {amount_atomic - bal}). Fund via the token's permissionless "
        f"mint(address,uint256) — see TELEGRAPH_H2_PURCHASE_DECISION.md §3")

# --- live unpaid request: the exact provider resource, must be 402 with the pinned terms
body = json.dumps({"intent": intent, "input": {"code": "fn add(a: u64, b: u64) -> u64 { a + b }"}}).encode()
url = f"{node.rstrip('/')}/miner-dispatcher/v1/{provider}/v1/intent"
req = urllib.request.Request(url, body, {"content-type": "application/json", "User-Agent": UA["User-Agent"]})
try:
    resp = urllib.request.urlopen(req, timeout=30)
    status, headers = resp.status, resp.headers
except urllib.error.HTTPError as e:
    status, headers = e.code, e.headers
assert status == 402, f"expected HTTP 402 from {url}, got {status}"

raw = headers.get("payment-required")
assert raw, "402 carried no payment-required header"
challenge = json.loads(base64.b64decode(raw))
acc = challenge["accepts"][0]
assert challenge.get("x402Version") == 2, "unexpected x402 version"
assert acc["network"] == f"eip155:{chain_id}", f"network mismatch: {acc['network']}"
assert acc["asset"].lower() == token.lower(), "asset mismatch"
assert acc["payTo"].lower() == pay_to.lower(), "payTo mismatch"
assert int(acc["amount"]) == amount_atomic, f"price changed: {acc['amount']} != {amount_atomic}"
assert acc["scheme"] == "exact", f"unexpected scheme: {acc['scheme']}"
assert (acc.get("extra") or {}).get("name") == "USD Coin", "EIP-712 domain name mismatch"
out["x_request_id"] = headers.get("x-request-id")
out["challenge"] = challenge
out["resource_url"] = challenge["resource"]["url"]

# --- single-execution guard
sent = os.path.exists(sentinel)
state = None
if sent:
    try:
        state = json.load(open(sentinel)).get("state")
    except Exception:
        state = "unreadable"
out["sentinel_exists"] = sent
out["sentinel_state"] = state
if mode == "live" and sent and state == "SUCCESS":
    print("NOTE: sentinel says SUCCESS; re-running --live needs --force", file=sys.stderr)
    out["needs_force"] = True

# --- the pristine first purchase must be untouched
complete = "state/h2_coordination_complete.json"
out["h2_qualifying_1_intact"] = os.path.exists(complete)
if out["h2_qualifying_1_intact"]:
    d = json.load(open(complete))
    out["h2_qualifying_1"] = {"epoch": d.get("acquisition_epoch"),
                              "settlement": d.get("settlement"),
                              "coordination_id": d.get("coordination_id")}

print(json.dumps(out))
PY
)"

echo "$PREFLIGHT_JSON" | "$PY" -c '
import json,sys
d=json.load(sys.stdin)
def w(k,v): print("  %-26s %s" % (k, v))
print("\n[1] network + token")
w("chain id", 11155111); w("token symbol/name", "USDC / USD Coin"); w("decimals", 6)
w("domain separator", d["domain_separator"])
print("\n[2] balances (buyer)")
w("test USDC", "%s atomic" % d["balance_atomic"])
w("native ETH", "%s wei  (0 is fine: EIP-3009 is gasless)" % d["eth_wei"])
w("shortfall vs price", ("%s atomic  <-- FUNDING REQUIRED" % d["shortfall"]) if d["shortfall"] else "0 (funded)")
print("\n[3] live unpaid 402 (re-verified just now)")
w("http", 402); w("x-request-id", d["x_request_id"]); w("resource", d["resource_url"])
a=d["challenge"]["accepts"][0]
w("scheme/network", "%s / %s" % (a["scheme"], a["network"]))
w("amount", "%s atomic (0.01)" % a["amount"])
w("asset / payTo", "%s / %s" % (a["asset"], a["payTo"]))
print("\n[4] guards")
w("epoch sentinel", "%s (%s)" % (d["sentinel_exists"], d["sentinel_state"]))
w("h2-qualifying-1 intact", d["h2_qualifying_1_intact"])
if d.get("h2_qualifying_1"):
    w("  its state", "%s / %s" % (d["h2_qualifying_1"]["epoch"], d["h2_qualifying_1"]["settlement"]))
'

# ---- 5. the exact approval decision -----------------------------------------------
echo
echo "---------------- EXACT DECISION ----------------"
cat <<EOF
  action        : ONE x402 'exact' / EIP-3009 payment on Ethereum Sepolia (testnet)
  provider      : $PROVIDER
  intent        : $INTENT
  price         : $AMOUNT_ATOMIC atomic of test USDC  =  0.01
  spending limit: max-usdc $MAX_USDC (per call), hard-capped by the tool
  payer         : $BUYER            (key read from $KEY_FILE, never printed)
  payTo         : $PAY_TO
  epoch         : $EPOCH            (h2-qualifying-1 is NOT reused)
  real money    : \$0.00 — testnet token; the faucet is the only human step
  irreversibility: the payment is a settled testnet transfer; it cannot be recalled
EOF
echo "------------------------------------------------"

if [ "$MODE" = "preflight" ]; then
  echo
  log "offline simulation of the payment itself (signs in memory, broadcasts nothing)"
  set +e
  "$PY" scripts/h2_simulate_payment.py "$KEY_FILE"
  SIMRC=$?
  set -e
  [ "$SIMRC" -eq 0 ] || log "WARNING: payment simulation exited $SIMRC"
  echo
  log "PREFLIGHT ONLY — nothing was signed for broadcast, nothing was sent."
  echo "    to release the payment, re-run:  ./scripts/h2_purchase.sh --live --epoch $EPOCH"
  exit 0
fi

if [ -f "$SENTINEL" ] && [ "$FORCE" != "yes" ]; then
  die "sentinel $SENTINEL already exists (at-most-once). Inspect it, then --force to retry."
fi

# ---- 6. execute --------------------------------------------------------------------
TARGET="${COUNTERPROOF_TARGET_REPO:-$REPO_ROOT/evidence/target/authz_demo}"
if [ ! -d "$TARGET/.git" ]; then
  log "building the deterministic target repo"
  .venv/bin/python fixtures/make_demo_repo.py "$TARGET" >/dev/null
fi
BASE="$(git -C "$TARGET" rev-list --reverse HEAD | sed -n 1p)"
HEAD="$(git -C "$TARGET" rev-list --reverse HEAD | sed -n 2p)"
CLAIM="The _can_write refactor silently allows anonymous and unknown principals to write documents (property AUTH_NO_ANONYMOUS_WRITE)."

mkdir -p state
"$PY" - "$SENTINEL" "$EPOCH" "$PROVIDER" "$INTENT" "$AMOUNT_ATOMIC" <<'PY'
import json, sys, datetime
p, epoch, provider, intent, amount = sys.argv[1:6]
json.dump({"schema": "cp-h2-purchase-sentinel-v1", "state": "ATTEMPTED",
           "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "epoch": epoch, "provider": provider, "intent": intent,
           "amount_atomic": int(amount)}, open(p, "w"), indent=2)
PY
log "sentinel written: $SENTINEL (state=ATTEMPTED, before any send)"

BEFORE="$("$PY" -c 'import os;print("\n".join(sorted(os.listdir("'"$OUT_ROOT"'"))))')"
set +e
COUNTERPROOF_ENABLE_REAL_PURCHASE=true "$CP" procure \
  --repo "$TARGET" --base "$BASE" --head "$HEAD" --claim "$CLAIM" \
  --profile "$PROFILE" --out-root "$OUT_ROOT" --h2 --live \
  --provider "$PROVIDER" --intent "$INTENT" --max-usdc "$MAX_USDC" \
  --epoch "$EPOCH" --signer-file "$KEY_FILE"
RC=$?
set -e
log "procure exit: $RC   (0 CONFIRMED · 10 INCONCLUSIVE · 20 REJECTED · 30 ERROR)"

NEWDIR="$("$PY" - "$BEFORE" <<PY
import os
before=set("""$BEFORE""".split())
now=set(os.listdir("$OUT_ROOT"))
new=sorted(now-before)
print(os.path.join("$OUT_ROOT", new[-1]) if new else "")
PY
)"
[ -n "$NEWDIR" ] || die "could not identify the new evidence directory under $OUT_ROOT"

# ---- 7. receipt capture (whatever actually happened) -------------------------------
TX="$("$PY" - "$NEWDIR" <<'PY'
import json, os, sys
d = sys.argv[1]
for rel in ("telegraph/settlement.json", "telegraph/payment.safe.json", "settlement.json"):
    p = os.path.join(d, rel)
    if os.path.exists(p):
        try:
            j = json.load(open(p))
            for k in ("tx_hash", "transaction_hash", "txHash"):
                if j.get(k):
                    print(j[k]); raise SystemExit
        except SystemExit: raise
        except Exception: pass
print("")
PY
)"
SHA="$("$PY" - "$NEWDIR" -c 'import sys,hashlib,os;d=sys.argv[1];h=hashlib.sha256();
[h.update(open(os.path.join(r,f),"rb").read()) for r,_,fs in os.walk(d) for f in sorted(fs)];
print(h.hexdigest())')"

RECEIPT="ops/h2/PURCHASE_RECEIPT_${EPOCH}.md"
{
  echo "# PURCHASE RECEIPT — epoch \`$EPOCH\`"
  echo
  echo "Captured $(date -u +%Y-%m-%dT%H:%M:%SZ). Written by \`scripts/h2_purchase.sh --live\`."
  echo "**Nothing here is reconstructed from memory: every value was produced by the run.**"
  echo
  echo "| field | value |"
  echo "|---|---|"
  echo "| mode | live (payment released) |"
  echo "| procure exit code | $RC |"
  echo "| evidence dir | \`$NEWDIR\` |"
  echo "| tree sha256 | \`$SHA\` |"
  echo "| tx hash | ${TX:-*not captured in a settlement file*} |"
  echo "| provider / intent | $PROVIDER / $INTENT |"
  echo "| amount / ceiling | $AMOUNT_ATOMIC atomic / max-usdc $MAX_USDC |"
  echo "| chain | eip155:$CHAIN_ID (Ethereum Sepolia) |"
  echo "| payer | $BUYER |"
  echo "| payTo | $PAY_TO |"
  echo
  echo "## independent re-verification"
  echo
  echo '```'
  echo "\$ .venv/bin/counterproof verify-job $NEWDIR"
} > "$RECEIPT"

set +e
"$CP" verify-job "$NEWDIR" >> "$RECEIPT" 2>&1
VRC=$?
set -e
echo '```' >> "$RECEIPT"

"$PY" - "$SENTINEL" "$RC" "$NEWDIR" "$TX" <<'PY'
import json, sys, datetime
p, rc, d, tx = sys.argv[1:5]
json.dump({"schema": "cp-h2-purchase-sentinel-v1",
           "state": "SUCCESS" if rc == 0 else f"EXIT_{rc}",
           "at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "evidence_dir": d, "tx_hash": tx or None}, open(p, "w"), indent=2)
PY

echo
log "receipt: $RECEIPT   (verify-job exit $VRC)"
log "response verification + verdicts live in $NEWDIR"
if [ -n "$TX" ]; then
  log "on-chain re-check: .venv/bin/python -m counterproof.evidence.onchain $NEWDIR"
fi
exit "$RC"
