#!/usr/bin/env bash
# Counterproof — ONE-SHOT autonomous coordination experiment runner.
#
#   scripts/h2_autonomous_coordination.sh              # dry run against the live node (free)
#   scripts/h2_autonomous_coordination.sh --live       # ONE real testnet purchase (after 2026-11-01T00:00Z)
#   scripts/h2_autonomous_coordination.sh --status     # window + sentinel classification
#
# Two state concepts, deliberately separate:
#   * a PRE_EVENT_VALIDATION / VALIDATION record is informational; it is archived
#     to state/history/ and NEVER consumes the qualifying purchase slot;
#   * a machine-verifiable QUALIFYING record (schema v2, matching acquisition
#     epoch, confirmed settlement, sealed evidence) blocks any further signing
#     and spending for that epoch.
#
# Safety, in order:
#   1. event-window guard — a --live run refuses before 2026-11-01T00:00:00Z
#   2. one-shot sentinel  — a valid QUALIFYING record for the current epoch blocks
#   3. explicit gate      — --live also needs COUNTERPROOF_ENABLE_REAL_PURCHASE=true
#   4. bounded funding    — the sponsor may only mint the calculated amount
#   5. one release        — the ledger commits the attempt before the socket write
#
# The script itself enforces nothing that the code does not already enforce; it
# only decides *whether to start*. Classification and the gate are computed by
# counterproof.coordination.sentinel (deterministic, unit-tested).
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
EPOCH_EXPLICIT=0
[ -n "${COUNTERPROOF_ACQUISITION_EPOCH:-}" ] && EPOCH_EXPLICIT=1
SPONSOR_FILE="${COUNTERPROOF_SPONSOR_FILE:-$HOME/.secrets/counterproof-sponsor.sepolia.key}"
PY="$REPO_ROOT/.venv/bin/python"

MODE="dry"; [ "${1:-}" = "--live" ] && MODE="live"
if [ "${1:-}" = "--status" ]; then
  $PY -m counterproof.coordination.sentinel status --sentinel "$SENTINEL" --epoch "$EPOCH"
  exit 0
fi

echo "== counterproof autonomous coordination ($MODE) =="
$PY -m counterproof.coordination.sentinel show --sentinel "$SENTINEL" --epoch "$EPOCH"

if [ "$MODE" = "live" ]; then
  # Deterministic pre-sign gate: window first, then sentinel classification.
  GATE_ARGS=(gate --sentinel "$SENTINEL" --epoch "$EPOCH" --archive)
  [ -n "${COUNTERPROOF_FORCE_QUALIFYING:-}" ] && GATE_ARGS+=(--force)
  [ "$EPOCH_EXPLICIT" = 1 ] && GATE_ARGS+=(--explicit-epoch)
  set +e
  $PY -m counterproof.coordination.sentinel "${GATE_ARGS[@]}"
  GATE_CODE=$?
  set -e
  if [ "$GATE_CODE" -ne 0 ]; then
    echo "gate       : BLOCKED — nothing signed, nothing spent."
    exit 0
  fi
  export COUNTERPROOF_ENABLE_REAL_PURCHASE=true
  PURPOSE="QUALIFYING"
  LIVE_FLAG=(--live)
else
  PURPOSE="DRY_RUN"
  LIVE_FLAG=()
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
  "${LIVE_FLAG[@]}" --signer-file "$KEY_FILE" --sponsor-file "$SPONSOR_FILE"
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
