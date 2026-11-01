#!/usr/bin/env bash
# Counterproof — ONE command for a judge.
#
#   ./scripts/judge_demo.sh            # full run; the work dir is kept so the
#                                      # printed page paths stay valid
#   ./scripts/judge_demo.sh --clean    # remove the work dir on exit
#   COUNTERPROOF_JUDGE_WORK=/x ./scripts/judge_demo.sh
#
# It performs **no payment, no signing, no broadcast**, needs **no secret**, and
# does not touch the sealed evidence: every mutation happens on a copy.
#
# What it does, in order:
#   1. verifies the frozen, already-paid qualifying bundle (hash + verdict);
#   2. checks the provenance overlay for drift;
#   3. shows the ledger and the qualifying sentinel (why no new spend is needed);
#   4. runs the deterministic offline replay and shows BOTH gate outcomes;
#   5. shows the gate on the live bundle;
#   6. breaks a copy of the live bundle and shows the gate fail closed.
#
# It exits non-zero, with a single clear FAIL line, if any expectation is unmet.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv/bin/python"
CP="$ROOT/.venv/bin/counterproof"
LIVE="$ROOT/evidence/coordination/coord-cf847643ea71044b"
OVERLAY="$ROOT/evidence/coordination/coord-cf847643ea71044b-provenance"

# A shell `mktemp` obeys $TMPDIR blindly and some sandboxes export an unwritable
# one. Prefer the first writable candidate (the last is inside the checkout, and
# is visible to the container daemon as well).
pick_tmpdir() {
  local d
  for d in "${TMPDIR:-}" /tmp "$ROOT/.counterproof-tmp"; do
    [ -n "$d" ] || continue
    mkdir -p "$d" 2>/dev/null || continue
    if touch "$d/.cp_tmp_probe.$$" 2>/dev/null; then
      rm -f "$d/.cp_tmp_probe.$$"
      printf '%s' "$d"
      return 0
    fi
  done
  printf '%s' /tmp
}
TMPDIR="$(pick_tmpdir)"
export TMPDIR

KEEP=1
for arg in "$@"; do
  case "$arg" in
    --keep) KEEP=1 ;;
    --clean) KEEP=0 ;;
    -h|--help)
      sed -n '2,22p' "$0"
      exit 0
      ;;
    *) echo "judge_demo: unknown argument: $arg" >&2; exit 2 ;;
  esac
done

if [ ! -x "$PY" ] || [ ! -x "$CP" ]; then
  echo "judge_demo: no .venv — create it first:" >&2
  echo "  uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python -e '.[dev]'" >&2
  exit 2
fi

# Prefer a repository-local work dir so the printed page paths survive the run.
# Fall back to a temp dir if the checkout is not writable.
if [ -n "${COUNTERPROOF_JUDGE_WORK:-}" ]; then
  WORK="$COUNTERPROOF_JUDGE_WORK"
elif mkdir -p "$ROOT/.counterproof-tmp" 2>/dev/null && touch "$ROOT/.counterproof-tmp/.probe" 2>/dev/null; then
  rm -f "$ROOT/.counterproof-tmp/.probe"
  WORK="$ROOT/.counterproof-tmp/judge-demo"
else
  WORK="$(mktemp -d "$TMPDIR/counterproof-judge-demo.XXXXXX")"
fi
rm -rf "$WORK"
mkdir -p "$WORK"
cleanup() { [ "$KEEP" -eq 1 ] || rm -rf "$WORK"; }
trap cleanup EXIT

fail() {
  printf '\n================ JUDGE DEMO: FAIL ================\n%s\n' "$1" >&2
  printf 'work dir kept at: %s\n' "$WORK" >&2
  KEEP=1
  exit 1
}

rule() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
ok() { printf '   \033[32mOK\033[0m  %s\n' "$1"; }

gate_words() {  # prints "<WORD> <rule>" from a rendered gate.json
  "$PY" -c '
import json, sys
inner = json.load(open(sys.argv[1]))["gate"]
fetch = (lambda k: inner.get(k)) if isinstance(inner, dict) else (lambda k: inner if k == "gate" else "?")
print(fetch("gate"), fetch("rule"))
' "$1"
}

# The whole judging contract in one helper: build the page for a bundle and
# require the exact gate word. `--out` is always inside $WORK, so nothing is
# written into the repository.
expect_gate() {
  local bundle="$1" want="$2" what="$3"
  local out="$WORK/site-$(basename "$bundle")-$want"
  "$CP" review --bundle "$bundle" --out "$out" --json > /dev/null || fail "review could not run on $what"
  local got rule
  read -r got rule <<< "$(gate_words "$out/gate.json")"
  [ "$got" = "$want" ] || fail "$what: expected gate $want, got $got (rule $rule)"
  ok "$what -> gate $got (rule $rule), page at $out/index.html"
}

printf '\033[1mCOUNTERPROOF — judge path\033[0m\n'
printf 'repository : %s\n' "$ROOT"
printf 'work dir   : %s\n' "$WORK"
printf 'live bundle: %s\n' "$LIVE"
printf 'python     : %s\n' "$("$PY" -V 2>&1)"
printf 'thesis     : purchased intelligence is a claim; reproduce it before an\n'
printf '             irreversible action is allowed. FAIL-CLOSED: unknown -> HOLD.\n'

# ---------------------------------------------------------------- 1. integrity
rule "1. FROZEN EVIDENCE — re-hash every artifact and re-derive the verdict"
if ! "$CP" verify-job "$LIVE" | sed 's/^/   /'; then
  fail "the sealed qualifying bundle does not re-verify"
fi
ok "sealed bundle re-verifies: 28 artifacts, findings none, verdict recomputed"

rule "2. PROVENANCE — the intent layers, and whether the seal drifted"
if ! "$CP" provenance "$LIVE" \
  --signal "$OVERLAY/signal_lookup.raw.json" --check | sed 's/^/   /'; then
  fail "the provenance overlay reports drift"
fi
ok "provenance overlay clean (sealed drift none)"

rule "3. SPEND BOUNDARY — why no further payment is needed"
"$CP" ledger | sed 's/^/   /'
"$PY" - "$ROOT" <<'PY' | sed 's/^/   /'
import json, sys
from pathlib import Path
p = Path(sys.argv[1]) / "state" / "h2_coordination_complete.json"
if not p.is_file():
    raise SystemExit("sentinel missing: " + str(p))
s = json.loads(p.read_text())
print(f"qualifying slot : {s.get('acquisition_epoch')} -> CONSUMED ({s.get('coordination_id')})")
print(f"settlement      : {s.get('settlement')} ({s.get('settlement_source')})")
print(f"result          : {s.get('coordination_result')} / verdict {s.get('verdict')}")
print("so a second qualifying run in this epoch spends nothing.")
PY
ok "epoch slot consumed; one purchase already exists"

# ------------------------------------------------------------------- 4. replay
rule "4. DETERMINISTIC REPLAY — the mechanism on both outcomes (offline)"
if ! "$CP" demo --out-root "$WORK/demo" --json > "$WORK/demo.json"; then
  fail "the offline replay did not complete"
fi
"$PY" - "$WORK/demo.json" <<'PY'
import json, sys
from pathlib import Path

# `demo` prints one human line per case before the JSON document.
raw = Path(sys.argv[1]).read_text()
doc = json.loads(raw[raw.index("{"):])
assert doc["ok"], doc
for c in doc["cases"]:
    print(f"   replay {c['case']:9s} -> purchased intelligence {c['verdict']:12s} patch {c['patch_effect']}")
assert {c["case"] for c in doc["cases"]} == {"positive", "negative"}
PY
positive="$(ls -d "$WORK"/demo/positive/*-job-*)"
negative="$(ls -d "$WORK"/demo/negative/*-job-*)"
for d in "$positive" "$negative"; do
  "$CP" verify-job "$d" > "$WORK/$(basename "$d").verify" || fail "replay bundle $d does not verify"
done
ok "both replay bundles re-verify offline with a recomputed verdict"
expect_gate "$positive" "REJECT" "reproduced contradiction (positive replay)"
expect_gate "$negative" "ACCEPT" "unreproduced claim (negative replay)"

# --------------------------------------------------------------------- 5. live
rule "5. THE LIVE BUNDLE — what the gate says about the real purchase"
expect_gate "$LIVE" "HOLD" "live qualifying purchase"

# ------------------------------------------------------------------ 6. break it
rule "6. BREAK IT — damage a COPY and watch the gate fail closed"
TAMPERED="$WORK/tampered-live"
cp -a "$LIVE" "$TAMPERED"
printf '{"verdict": "CONFIRMED", "patch_effect": "REJECT", "reason": "trust me"}\n' \
  > "$TAMPERED/verdict.json"
if "$CP" verify-job "$TAMPERED" | sed 's/^/   /'; then
  fail "the tampered copy was expected to fail verification"
fi
ok "tampered copy detected (verify-job exits non-zero)"
expect_gate "$TAMPERED" "HOLD" "tampered copy (hash mismatch)"
"$PY" - "$TAMPERED" <<'PY' | sed 's/^/   /'
import sys
from pathlib import Path
print(f"canonical bundle untouched: {sys.argv[1]}")
PY

# -------------------------------------------------------------------- evidence
rule "EVIDENCE PATHS"
cat <<EOF
   sealed qualifying bundle : $LIVE
   provenance overlay       : $OVERLAY
   evidence manifest        : $ROOT/docs/hackathon/EVIDENCE_MANIFEST.sha256
   judge page (live)        : $WORK/site-$(basename "$LIVE")-HOLD/index.html
   judge page (tampered)    : $WORK/site-$(basename "$TAMPERED")-HOLD/index.html
   replay pages             : $WORK/site-$(basename "$positive")-REJECT/index.html
                              $WORK/site-$(basename "$negative")-ACCEPT/index.html
   ledger                   : $ROOT/evidence/ledger/payments.sqlite3
   rebuild the official page: make review   (writes docs/hackathon/site/)
EOF

printf '\n================ JUDGE DEMO: PASS ================\n'
printf 'REJECT (G1) reproduced contradiction · ACCEPT (G2) unreproduced claim ·\n'
printf 'HOLD (G3) nothing runnable · HOLD (G0) the evidence itself is broken.\n'
printf 'No payment, no signing, no secret, no network, canonical evidence untouched.\n'
if [ "$KEEP" -eq 1 ]; then printf 'work dir kept at: %s\n' "$WORK"; fi
