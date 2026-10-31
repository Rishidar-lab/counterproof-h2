#!/usr/bin/env bash
# Counterproof — ONE-SHOT autonomous coordination experiment runner.
#
#   scripts/h2_autonomous_coordination.sh              # dry run against the live node (free)
#   scripts/h2_autonomous_coordination.sh --live       # ONE real testnet purchase (after 2026-11-01T00:00Z)
#   scripts/h2_autonomous_coordination.sh --status     # what the sentinel says
#
# Safety, in order:
#   1. one-shot sentinel  — a completed QUALIFYING run blocks further spending
#   2. event-window guard — a QUALIFYING run refuses before 2026-11-01T00:00:00Z
#   3. explicit gate      — --live also needs COUNTERPROOF_ENABLE_REAL_PURCHASE=true
#   4. bounded funding    — the sponsor may only mint the calculated amount
#   5. one release        — the ledger commits the attempt before the socket write
#
# The script itself enforces nothing that the code does not already enforce; it
# only decides *whether to start*.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

SENTINEL="${COUNTERPROOF_SENTINEL:-state/h2_coordination_complete.json}"
TARGET="${COUNTERPROOF_TARGET_REPO:-$REPO_ROOT/evidence/target/authz_demo}"
PROFILE="${COUNTERPROOF_PROFILE:-config/telegraph/sepolia.yaml}"
OUT="${COUNTERPROOF_OUT:-evidence/coordination}"
KEY_FILE="${COUNTERPROOF_KEY_FILE:-$HOME/.secrets/counterproof-h2.sepolia.key}"
#: A STABLE epoch: retries share one slot, so a retry can never buy twice.
EPOCH="${COUNTERPROOF_ACQUISITION_EPOCH:-h2-qualifying-1}"
SPONSOR_FILE="${COUNTERPROOF_SPONSOR_FILE:-$HOME/.secrets/counterproof-sponsor.sepolia.key}"
PY="$REPO_ROOT/.venv/bin/python"

MODE="dry"; [ "${1:-}" = "--live" ] && MODE="live"
if [ "${1:-}" = "--status" ]; then
  if [ -f "$SENTINEL" ]; then echo "sentinel PRESENT ($SENTINEL):"; cat "$SENTINEL"; else echo "sentinel ABSENT: a QUALIFYING purchase has not completed yet"; fi
  $PY - <<'PY'
from counterproof.procure import event_window_label, EVENT_WINDOW_START
print("event window:", event_window_label(), "opens", EVENT_WINDOW_START.isoformat())
PY
  exit 0
fi

echo "== counterproof autonomous coordination ($MODE) =="
$PY - <<'PY'
from counterproof.coordination.orchestrator import _sentinel_present, SENTINEL
from counterproof.procure import event_window_label
doc = _sentinel_present(SENTINEL)
print("sentinel     :", "PRESENT" if doc else "absent")
print("event window :", event_window_label())
PY

if [ "$MODE" = "live" ]; then
  if [ -f "$SENTINEL" ] && [ -z "${COUNTERPROOF_FORCE_QUALIFYING:-}" ]; then
    echo "ABORT: sentinel present — a qualifying purchase already completed."
    echo "       set COUNTERPROOF_FORCE_QUALIFYING=1 (with a new --epoch) to buy again."
    exit 0
  fi
  export COUNTERPROOF_ENABLE_REAL_PURCHASE=true
  PURPOSE="QUALIFYING"
else
  PURPOSE="DRY_RUN"
fi

[ -d "$TARGET/.git" ] || $PY fixtures/make_demo_repo.py "$TARGET" >/dev/null
BASE=$($PY -c "import subprocess,sys;print(subprocess.run(['git','-C',sys.argv[1],'rev-list','--reverse','HEAD'],capture_output=True,check=True).stdout.decode().split()[0])" "$TARGET")
HEAD=$($PY -c "import subprocess,sys;print(subprocess.run(['git','-C',sys.argv[1],'rev-list','--reverse','HEAD'],capture_output=True,check=True).stdout.decode().split()[1])" "$TARGET")

echo "target       : $TARGET"
echo "base..head   : ${BASE:0:12}..${HEAD:0:12}"
echo "purpose      : $PURPOSE"
echo "epoch        : $EPOCH  (stable across retries -> at-most-once per slot)"
echo

set +e
.venv/bin/counterproof coordinate \
  --repo "$TARGET" --base "$BASE" --head "$HEAD" \
  --claim "The _can_write refactor silently allows anonymous and unknown principals to write documents (property AUTH_NO_ANONYMOUS_WRITE)." \
  --profile "$PROFILE" --out-root "$OUT" --purpose "$PURPOSE" --epoch "$EPOCH" \
  ${MODE:+--live} --signer-file "$KEY_FILE" --sponsor-file "$SPONSOR_FILE"
CODE=$?
set -e

echo
echo "coordinate exit: $CODE   (0 success, 10 partial/inconclusive, 20 failed, 30 human required)"
NEWEST=$(ls -dt "$OUT"/*/ 2>/dev/null | head -1 || true)
if [ -n "${NEWEST:-}" ] && [ -f "$NEWEST/manifest.json" ]; then
  echo "== independent verification =="
  .venv/bin/counterproof verify-job "$NEWEST" || true
  echo "== independent reconciliation =="
  .venv/bin/counterproof coordinate --reconcile "$NEWEST" || true
  echo
  echo "evidence: $NEWEST"
fi
