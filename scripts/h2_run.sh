#!/usr/bin/env bash
# Counterproof H2 live run — ONE bounded genuine Telegraph purchase, then local
# independent verification of what was bought.
#
# Safety: nothing here spends until you opt in, and every gate is checked before
# the signed header is released. The default ceiling is 0.01 test USDC.
#
#   scripts/h2_run.sh                 # dry run against the LIVE node (free)
#   scripts/h2_run.sh --live          # the real thing (needs a funded wallet)
#
# Prerequisites for --live:
#   1. scripts/h2_wallet.sh   (creates ~/.secrets/counterproof-h2.sepolia.key)
#   2. fund that address with a little Sepolia ETH and mint the test USDC
#      (the exact commands are printed by scripts/h2_wallet.sh --fund-cmd)
#   3. COUNTERPROOF_ENABLE_REAL_PURCHASE=true (this script sets it for you)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

MODE="dry"
[ "${1:-}" = "--live" ] && MODE="live"

REPO="${COUNTERPROOF_TARGET_REPO:-$REPO_ROOT/evidence/target/authz_demo}"
OUT="${COUNTERPROOF_OUT:-$REPO_ROOT/evidence/h2}"
KEY_FILE="${COUNTERPROOF_KEY_FILE:-$HOME/.secrets/counterproof-h2.sepolia.key}"
PROFILE="${COUNTERPROOF_PROFILE:-config/telegraph/sepolia.yaml}"
EPOCH="${COUNTERPROOF_ACQUISITION_EPOCH:-h2-$(date -u +%Y%m%d)}"

# ---- build the (deterministic, ethically safe, local) target if needed
if [ ! -d "$REPO/.git" ]; then
  mkdir -p "$(dirname "$REPO")"
  .venv/bin/python fixtures/make_demo_repo.py "$REPO" >/dev/null
fi
REVS=$(.venv/bin/python - "$REPO" <<'PY'
import subprocess, sys
out = subprocess.run(["git", "-C", sys.argv[1], "rev-list", "--reverse", "HEAD"],
                     capture_output=True, check=True).stdout.decode().split()
print(out[0]); print(out[1])
PY
)
BASE=$(echo "$REVS" | sed -n 1p)
HEAD=$(echo "$REVS" | sed -n 2p)

CLAIM="The _can_write refactor silently allows anonymous and unknown principals to write documents (property AUTH_NO_ANONYMOUS_WRITE)."

echo "== counterproof H2 run ($MODE) =="
echo "target : $REPO"
echo "base   : $BASE"
echo "head   : $HEAD"
echo "profile: $PROFILE"
echo "out    : $OUT"
echo

# procure exit codes are OUTCOMES, not failures: 0 CONFIRMED, 10 INCONCLUSIVE,
# 20 REJECTED (about the intelligence), 30 ERROR. Keep going either way.
if [ "$MODE" = "dry" ]; then
  if [ -s "$KEY_FILE" ]; then
    set +e
    .venv/bin/counterproof procure \
      --repo "$REPO" --base "$BASE" --head "$HEAD" --claim "$CLAIM" \
      --profile "$PROFILE" --out-root "$OUT" --h2 --signer-file "$KEY_FILE"
    echo "procure exit: $?"
    set -e
  else
    set +e
    .venv/bin/counterproof procure \
      --repo "$REPO" --base "$BASE" --head "$HEAD" --claim "$CLAIM" \
      --profile "$PROFILE" --out-root "$OUT" --h2 --ephemeral-signer
    echo "procure exit: $?"
    set -e
  fi
else
  : "${COUNTERPROOF_ENABLE_REAL_PURCHASE:=true}"
  export COUNTERPROOF_ENABLE_REAL_PURCHASE
  set +e
  .venv/bin/counterproof procure \
    --repo "$REPO" --base "$BASE" --head "$HEAD" --claim "$CLAIM" \
    --profile "$PROFILE" --out-root "$OUT" --h2 --live \
    --signer-file "$KEY_FILE" --epoch "$EPOCH"
  echo "procure exit: $?"
  set -e
fi

echo
echo "== verify the sealed bundle offline =="
NEWEST=$(ls -dt "$OUT"/*/ 2>/dev/null | head -1 || true)
if [ -n "${NEWEST:-}" ] && [ -f "$NEWEST/manifest.json" ]; then
  .venv/bin/counterproof verify-job "$NEWEST"
  echo
  echo "evidence: $NEWEST"
  echo "ledger  : .venv/bin/counterproof ledger"
else
  echo "(no bundle written)"
fi
