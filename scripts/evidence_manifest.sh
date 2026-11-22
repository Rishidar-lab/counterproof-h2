#!/usr/bin/env bash
# Deterministic manifest over the *immutable* submission evidence.
#
#   scripts/evidence_manifest.sh            # write docs/hackathon/EVIDENCE_MANIFEST.sha256
#   scripts/evidence_manifest.sh --check    # verify the tree still matches it
#
# Regenerable local state is deliberately excluded (the payment ledger is
# git-ignored; WAL sidecars and pytest/target caches are not evidence).
#
# The manifest walks the sealed bundles in sorted path order, so the output is
# byte-stable for an unchanged tree.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Shell `mktemp` obeys $TMPDIR blindly, and some sandboxes export a TMPDIR that is
# not writable. Pick the first writable candidate rather than dying.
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

OUT="${OUT:-docs/hackathon/EVIDENCE_MANIFEST.sha256}"

# Immutable roots. New qualifying bundles are added by editing this list, which
# is why the list is explicit rather than a glob over everything.
# `docs/hackathon/site/` is deliberately excluded: it is derived from the entries
# below by `make review`, so it would otherwise churn on every build.
ROOTS=(
  "evidence/reviews"
  "evidence/coordination/coord-cf847643ea71044b"
  "evidence/coordination/coord-cf847643ea71044b-provenance"
  "evidence/h2"
  "state/h2_coordination_complete.json"
  "state/README.md"
  "config/telegraph"
  "docs/hackathon/H2_QUALIFYING_RUN.md"
  "docs/hackathon/TELEGRAPH_PROVENANCE_NOTE.md"
  "docs/hackathon/H2_EVIDENCE_INDEX.md"
  "docs/hackathon/SPEND_PANEL_SPEC.md"
  "docs/hackathon/CLAIM_EVIDENCE_MATRIX.md"
  "docs/hackathon/SUBMISSION_EVIDENCE.md"
  "docs/hackathon/STALE_CLAIM_SWEEP.md"
  "docs/hackathon/SECURITY_FAILURE_REVIEW_H2.md"
  "docs/EVIDENCE_FORMAT.md"
  "CLAIMS.md"
  "JUDGE_DOSSIER.md"
  "SECURITY.md"
)

FILES=()
for r in "${ROOTS[@]}"; do
  if [ -d "$r" ]; then
    while IFS= read -r -d '' f; do FILES+=("$f"); done \
      < <(find "$r" -type f \
            -not -path '*/.git/*' \
            -not -path '*/__pycache__/*' \
            -not -path '*/target/*' \
            -not -name '*.pyc' \
            -not -name '*.sqlite3*' \
            -print0)
  elif [ -f "$r" ]; then
    FILES+=("$r")
  else
    echo "evidence_manifest: MISSING root $r" >&2
  fi
done

if [ "${#FILES[@]}" -eq 0 ]; then
  echo "evidence_manifest: nothing to hash" >&2
  exit 2
fi

TMP="$(mktemp)"
# LC_ALL=C keeps the ordering identical across machines and locales.
printf '%s\0' "${FILES[@]}" \
  | xargs -0 sha256sum \
  | LC_ALL=C sort -k2 \
  > "$TMP"

if [ "${1:-}" = "--check" ]; then
  if [ ! -f "$OUT" ]; then
    echo "evidence_manifest: $OUT not found; run without --check first" >&2
    exit 2
  fi
  sha256sum -c "$OUT"
  echo "evidence_manifest: $(wc -l < "$OUT") entries checked against $OUT"
else
  mv "$TMP" "$OUT"
  echo "evidence_manifest: wrote $(wc -l < "$OUT") entries to $OUT"
fi
