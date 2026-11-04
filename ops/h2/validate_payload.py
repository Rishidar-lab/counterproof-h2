#!/usr/bin/env python3
# ops/h2/validate_payload.py — validate the canonical H2 submission payload.
# Run: python3 -I ops/h2/validate_payload.py   (from the repo root; no third-party deps)
# Checks: required fields present + non-empty, and that every referenced local file exists.
# Exit 0 = PASS, 1 = FAIL. It does NOT submit anything.
import json
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PAYLOAD = os.path.join(REPO, "ops", "h2", "submission-payload.json")

REQUIRED_TOP = [
    "project",
    "reviewer_access",
    "demo",
    "x402_proof",
    "signal_and_receipt",
    "counterproof_verdict",
    "test_report",
    "commercial_questions",
    "public_summary",
    "known_limitations",
    "showcase_permission",
    "idempotency_key",
]
REQUIRED_PROJECT = ["name", "track", "intent", "one_line"]
REQUIRED_COMMERCIAL = [
    "who_is_it_for",
    "what_it_improves",
    "what_it_does_today",
    "why_adopt",
    "how_to_try",
]
# Referenced local files that must exist (payload keys -> repo-relative path value(s)).
FILE_REFS = [
    ("reviewer_access", "git_bundle"),
    ("reviewer_access", "offline_judge_page"),
    ("reviewer_access", "quickstart_doc"),
]


def fail(msg, errs):
    errs.append(msg)


def main():
    errs = []
    warns = []
    try:
        with open(PAYLOAD) as f:
            p = json.load(f)
    except Exception as e:
        print(f"FAIL: cannot read/parse {PAYLOAD}: {e}")
        return 1

    for k in REQUIRED_TOP:
        if k not in p or p[k] in (None, "", [], {}):
            fail(f"missing/empty top-level field: {k}", errs)

    proj = p.get("project", {})
    for k in REQUIRED_PROJECT:
        if not proj.get(k):
            fail(f"missing project.{k}", errs)

    comm = p.get("commercial_questions", {})
    for k in REQUIRED_COMMERCIAL:
        if not comm.get(k):
            fail(f"missing commercial_questions.{k}", errs)

    for section, key in FILE_REFS:
        rel = p.get(section, {}).get(key)
        if rel:
            path = os.path.join(REPO, rel)
            if not os.path.exists(path):
                fail(f"referenced file missing: {section}.{key} -> {rel}", errs)

    # Demo scripts list: each should exist.
    for rel in p.get("demo", {}).get("scripts", []):
        if not os.path.exists(os.path.join(REPO, rel)):
            fail(f"demo script missing: {rel}", errs)

    # Human-input placeholders are warnings, not failures (they are legitimately operator-gated).
    if "PENDING_OPERATOR" in json.dumps(proj):
        warns.append(
            "project.team_contact is PENDING_OPERATOR (operator must confirm before filing)"
        )
    if p.get("showcase_permission", {}).get("status") == "PENDING_OPERATOR":
        warns.append("showcase_permission is PENDING_OPERATOR (operator must choose before filing)")
    if "NONE" in p.get("reviewer_access", {}).get("hosted_url", ""):
        warns.append(
            "no hosted reviewer URL; git bundle is the fallback (confirm the form accepts a downloadable-bundle access model)"
        )

    for w in warns:
        print(f"WARN: {w}")
    if errs:
        for e in errs:
            print(f"FAIL: {e}")
        print(f"\nRESULT: FAIL ({len(errs)} error(s), {len(warns)} warning(s))")
        return 1
    print(
        f"\nRESULT: PASS (0 errors, {len(warns)} warning(s)) — payload is structurally ready; "
        f"warnings are operator-gated items, not blockers."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
