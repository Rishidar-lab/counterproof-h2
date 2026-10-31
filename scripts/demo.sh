#!/usr/bin/env bash
# Counterproof offline demo — ONE command, no network, no money, no key.
#
#   ./scripts/demo.sh
#
# Runs the REAL pipeline (state machine, ledger, EIP-3009 signing with a throwaway
# key, validation, sandbox BASE/HEAD reproduction, evidence sealing, offline
# verdict recomputation) over a frozen transport session.
#
# Two cases are shown on purpose:
#   positive — the provider's counterexample reproduces  => CONFIRMED, patch REJECT
#   negative — the provider's claim does not reproduce    => REJECTED,  patch NO_EFFECT
#
# The negative case is the point: Counterproof is not forwarding a paid answer.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
PY="$REPO_ROOT/.venv/bin/python"
OUT="${1:-$REPO_ROOT/evidence/demo}"

if [ ! -x "$PY" ]; then
  echo "no .venv; create it first:" >&2
  echo "  uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -e '.[dev]'" >&2
  exit 2
fi

echo "== counterproof offline demo =="
echo "python : $($PY -V)"
echo "output : $OUT"
echo

"$REPO_ROOT/.venv/bin/counterproof" demo --out-root "$OUT"

echo
echo "== independently verify the sealed bundles (offline, recomputes the verdict) =="
for d in "$OUT"/positive/*-job-* "$OUT"/negative/*-job-*; do
  [ -d "$d" ] || continue
  echo "--- $d"
  "$REPO_ROOT/.venv/bin/counterproof" verify-job "$d"
done
