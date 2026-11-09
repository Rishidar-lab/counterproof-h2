#!/usr/bin/env bash
# ops/h2/check_form.sh — read-only discovery: is the Telegraph H2 Apps & Agents submission form open?
# Safe to run on a timer. No auth, no payment, single GET per URL, generic user-agent.
# Updates ops/h2/submission-state.json (form.open / last_checked / last_result) and appends
# ops/h2/form-checks.log. Exit 0 = closed/unknown (normal), 10 = looks OPEN (human should verify + file).
set -uo pipefail
cd "$(dirname "$0")"
TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
LOG="form-checks.log"
STATE="submission-state.json"
UA="counterproof-h2-formcheck/1.0 (+hackathon entrant; read-only)"

# Rules §1 (fetched 2026-11-07): "Register on the official H2 website ... Final entries go
# through the H2 website." The official H2 website is hackathon.telegraphprotocol.com — the
# rules page never names anjoman.ai as the submission host (anjoman.ai is a separate product;
# the rules mention Anjoman only as a community session). The anjoman.ai paths are kept as
# fallbacks because earlier recon treated them as candidates, but the H2 website is primary.
URLS=(
  "https://hackathon.telegraphprotocol.com/submit"
  "https://hackathon.telegraphprotocol.com/register"
  "https://hackathon.telegraphprotocol.com/entry"
  "https://hackathon.telegraphprotocol.com/apply"
  "https://hackathon.telegraphprotocol.com/build"
  "https://anjoman.ai/submit"
  "https://anjoman.ai/submit-app"
  "https://anjoman.ai/dashboard/submit"
  "https://anjoman.ai/hackathon/submit"
)

open_hit=0
summary=""
for u in "${URLS[@]}"; do
  body="$(curl -sS -L --max-time 20 -A "$UA" "$u" 2>/dev/null)"
  code="$(curl -sS -L --max-time 20 -A "$UA" -o /dev/null -w '%{http_code}' "$u" 2>/dev/null)"
  verdict="UNKNOWN"
  if printf '%s' "$body" | grep -qiE 'could not be found|404|page not found|opens later|coming soon'; then
    verdict="CLOSED"
  elif printf '%s' "$body" | grep -qiE '<form|name="project|name="track"|submission form|<textarea|type="file"'; then
    verdict="LOOKS_OPEN"; open_hit=1
  fi
  line="$TS  [$code $verdict] $u"
  echo "$line" | tee -a "$LOG"
  summary="$summary; $u=$code/$verdict"
done

# Update state JSON with stdlib python (no deps). Never hard-fail the checker on a JSON hiccup.
# ATOMIC: write a temp file in the same dir and os.replace() it in, so an ENOSPC / partial
# write can never truncate the real file. The pre-2026-11-09 in-place writer did `open(path,"w")`
# then json.dump, which under a full disk (observed: / at 100%, 260 MB free) left the file at
# 0 bytes. On ANY failure here, the original submission-state.json is left untouched.
python3 -I - "$STATE" "$TS" "$open_hit" "${summary# ; }" <<'PY' 2>/dev/null || echo "WARN: state update skipped (original preserved)"
import json,sys,os,tempfile
path,ts,open_hit,summary=sys.argv[1],sys.argv[2],sys.argv[3]=="1",sys.argv[4]
with open(path) as f:
    d=json.load(f)
d.setdefault("form",{})
d["form"]["open"]=bool(open_hit)
d["form"]["last_checked_utc"]=ts
d["form"]["last_result"]=summary
if open_hit:
    d["blocker"]="HUMAN_ACTION_REQUIRED:FORM_OPEN_AUTH_AND_SUBMIT"
d_dir=os.path.dirname(os.path.abspath(path)) or "."
fd,tmp=tempfile.mkstemp(dir=d_dir,prefix=".state-",suffix=".tmp")
try:
    with os.fdopen(fd,"w") as f:
        json.dump(d,f,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
except BaseException:
    try: os.unlink(tmp)
    except OSError: pass
    raise
PY

if [ "$open_hit" = "1" ]; then
  echo "$TS  RESULT: a candidate URL LOOKS OPEN — a human must verify the real form and file the entry (auth + irreversible submit)." | tee -a "$LOG"
  exit 10
fi
echo "$TS  RESULT: form not open (or SPA shell). No action." | tee -a "$LOG"
exit 0
