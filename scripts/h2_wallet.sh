#!/usr/bin/env bash
# Counterproof H2 wallet helper — a dedicated Ethereum Sepolia test wallet.
#
#   scripts/h2_wallet.sh            # create if absent, then show address + balances
#   scripts/h2_wallet.sh --fund-cmd # print the exact commands to fund it
#
# The key lives OUTSIDE the repository (~/.secrets) so it can never be committed,
# and it is only ever printed on demand. It is a testnet-only key: treat it as
# disposable, never reuse it on mainnet.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEY_FILE="${COUNTERPROOF_KEY_FILE:-$HOME/.secrets/counterproof-h2.sepolia.key}"
RPC="${COUNTERPROOF_RPC:-https://ethereum-sepolia-rpc.publicnode.com}"
TOKEN="0xcc194e1a843B658526D0D5C431f670028582Ae17"

mkdir -p "$(dirname "$KEY_FILE")"
chmod 700 "$(dirname "$KEY_FILE")" 2>/dev/null || true

if [ ! -s "$KEY_FILE" ]; then
  "$REPO_ROOT/.venv/bin/python" - <<PY > "$KEY_FILE"
from eth_account import Account
a = Account.create()
print(a.key.hex())
PY
  chmod 600 "$KEY_FILE"
  echo "created new key: $KEY_FILE"
else
  echo "using existing key: $KEY_FILE"
fi

ADDR="$("$REPO_ROOT/.venv/bin/python" - <<PY
from eth_account import Account
key = open("$KEY_FILE").read().strip()
print(Account.from_key(key).address)
PY
)"

echo "address : $ADDR"
echo "network : eip155:11155111 (Ethereum Sepolia testnet)"
echo

rpc() { curl -sS -m 15 -X POST -H 'content-type: application/json' --data "$1" "$RPC"; }

ETH_WEI=$(rpc "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"eth_getBalance\",\"params\":[\"$ADDR\",\"latest\"]}" \
  | "$REPO_ROOT/.venv/bin/python" -c 'import json,sys;print(int(json.load(sys.stdin)["result"],16))')
USDC=$(curl -sS -m 15 -X POST -H 'content-type: application/json' \
  --data "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"eth_call\",\"params\":[{\"to\":\"$TOKEN\",\"data\":\"0x70a08231000000000000000000000000${ADDR#0x}\"},\"latest\"]}" \
  "$RPC" | "$REPO_ROOT/.venv/bin/python" -c 'import json,sys;r=json.load(sys.stdin).get("result","0x0");print(int(r,16) if r not in (None,"0x") else 0)')

echo "ETH balance : $(python3 -c "print($ETH_WEI/1e18)")  (gas is only needed to mint; the facilitator pays transfer gas)"
echo "USDC balance: $(python3 -c "print($USDC/1e6)") test USDC"
echo

if [ "${1:-}" = "--fund-cmd" ] || [ "$USDC" -lt 10000 ]; then
  cat <<EOF
To fund this wallet (needs a browser for the ETH faucet; 0.01 test USDC is enough):

  1. get a little Sepolia ETH for gas, e.g. https://www.alchemy.com/faucets/ethereum-sepolia
     or https://cloud.google.com/application/web3/faucet/ethereum/sepolia      (address above)

  2. mint the test USDC to yourself (10 USDC, one transaction):

     cast send $TOKEN "mint(address,uint256)" $ADDR 10000000 \\
       --rpc-url $RPC \\
       --private-key \$(cat $KEY_FILE)

  3. re-run scripts/h2_wallet.sh to confirm the balance.

Alternatively send 0.02 USDC of the token $TOKEN from any Sepolia wallet.
EOF
fi
