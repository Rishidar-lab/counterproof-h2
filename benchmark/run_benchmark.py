"""Mutation benchmark (Phase 3H).

Curated small specimens representative of baseline-EVADING AI coding regressions:
each has a clean base, a mutated head, an invariant, and a repo test-suite that
PASSES on both sides (so the ordinary suite misses the regression). We measure
whether Counterproof's local reproduction catches what the baseline suite does
not — plus one CLEAN control specimen to measure false positives.

This is methodology at honest small scale, NOT a significance claim. Numbers are
computed, never manufactured. Usage:

    python benchmark/run_benchmark.py <workdir> <out_dir>
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT))

from counterproof.pipeline import run_gate  # noqa: E402


@dataclass
class Specimen:
    name: str
    mutation_class: str
    invariant_ref: str
    invariant_kind: str
    base_files: dict[str, str]
    head_files: dict[str, str]
    suite: str  # repo's own test (passes on BOTH sides)
    counterexample: str  # the purchased-style counterexample pytest
    expect_counterproof: str  # "REJECT" for mutated, "MERGE" for clean control
    touches: list[str] = field(default_factory=list)


def _git(repo: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.decode('utf-8', 'replace')}")
    return p.stdout.decode().strip()


def _write(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        fp = repo / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")


def build_specimen_repo(spec: Specimen, dest: Path) -> dict[str, str]:
    dest.mkdir(parents=True, exist_ok=True)
    _git(dest, "init", "-q")
    inv = (
        "properties:\n"
        f"  {spec.invariant_ref}:\n"
        f"    kind: {spec.invariant_kind}\n"
        f"    description: benchmark invariant for {spec.name}\n"
    )
    base = {
        **spec.base_files,
        "tests/test_suite.py": spec.suite,
        ".counterproof/invariants.yaml": inv,
        "conftest.py": "",
    }
    _write(dest, base)
    _git(dest, "add", "-A")
    _git(dest, "-c", "user.name=b", "-c", "user.email=b@b.b", "commit", "-q", "-m", "base")
    base_sha = _git(dest, "rev-parse", "HEAD")
    _write(dest, spec.head_files)
    _git(dest, "add", "-A")
    _git(dest, "-c", "user.name=b", "-c", "user.email=b@b.b", "commit", "-q", "-m", "head")
    head_sha = _git(dest, "rev-parse", "HEAD")
    return {"base": base_sha, "head": head_sha}


def run_specimen(spec: Specimen, workdir: Path, out_dir: Path) -> dict:
    repo = workdir / spec.name
    shas = build_specimen_repo(spec, repo)

    # write the counterexample as a mock candidate fixture
    fixtures = workdir / f"{spec.name}-fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    (fixtures / "ce.py").write_text(spec.counterexample, encoding="utf-8")
    fix = {
        "candidate_id": f"bench-{spec.name}",
        "artifact_type": "PYTEST_FILE",
        "payload_file": "ce.py",
        "claimed_property": {
            "ref": spec.invariant_ref,
            "kind": f"{spec.invariant_kind}_REF"
            if spec.invariant_kind != "BEHAVIORAL_EXPECTATION"
            else "BEHAVIORAL_EXPECTATION",
        },
        "expected_behavior": {"on_base": "PASS", "on_head": "FAIL"},
        "target_scope": {"test_nodeids": [], "touches_paths": spec.touches},
        "source": {"provider_label": "benchmark-fixture"},
    }
    (fixtures / "ce.json").write_text(json.dumps(fix), encoding="utf-8")

    result = run_gate(
        str(repo),
        shas["base"],
        shas["head"],
        str(REPO_ROOT / "policies" / "default-v1.yaml"),
        candidate_fixtures=[str(fixtures / "ce.json")],
        out_root=str(workdir / "runs"),  # ephemeral; large + contains absolute paths
    )
    by_tool = {c["tool"]: c for c in result.local_checks["checks"]}
    baseline_head = by_tool.get("pytest", {}).get("status")
    repro = result.reproductions[0]["classification"] if result.reproductions else "NONE"
    return {
        "name": spec.name,
        "mutation_class": spec.mutation_class,
        "base": shas["base"],
        "head": shas["head"],
        "patch_hash": result.manifest["patch_hash"],
        "baseline_suite_status_at_head": baseline_head,
        "baseline_detected": baseline_head in ("FAIL", "FAIL_PREEXISTING"),
        "counterproof_classification": repro,
        "counterproof_verdict": result.verdict["verdict"],
        "expected_counterproof": spec.expect_counterproof,
        "counterproof_detected": result.verdict["verdict"] == "REJECT",
        "evidence_bundle": Path(result.bundle_path).name,  # basename only; no absolute paths
    }


def summarize(rows: list[dict]) -> dict:
    mutated = [r for r in rows if r["expected_counterproof"] == "REJECT"]
    clean = [r for r in rows if r["expected_counterproof"] != "REJECT"]
    n_mut = len(mutated)
    baseline_detected = sum(1 for r in mutated if r["baseline_detected"])
    cp_detected = sum(1 for r in mutated if r["counterproof_detected"])
    false_pos = sum(1 for r in clean if r["counterproof_detected"])

    def rate(num: int, den: int):
        return round(num / den, 4) if den else None

    return {
        "specimen_count": len(rows),
        "mutated_count": n_mut,
        "clean_control_count": len(clean),
        "BASELINE_DETECTION_RATE": rate(baseline_detected, n_mut),
        "COUNTERPROOF_DETECTION_RATE": rate(cp_detected, n_mut),
        "INCREMENTAL_DETECTION": rate(cp_detected - baseline_detected, n_mut),
        "FALSE_POSITIVE_RATE": rate(false_pos, len(clean)),
        "UNRESOLVED_RATE": rate(
            sum(1 for r in mutated if r["counterproof_classification"] in ("FLAKY", "NONE")), n_mut
        ),
        "significance_note": (
            "SMALL N: these counts are illustrative of methodology only; the sample is "
            "far too small for any statistical-significance claim. Specimens are curated "
            "to be baseline-evading (the ordinary suite passes on both sides), so a "
            "baseline detection rate near 0 is expected and is the scenario Counterproof targets."
        ),
    }


def main(argv: list[str]) -> int:
    from benchmark.specimens import SPECIMENS

    workdir = Path(argv[1]) if len(argv) > 1 else Path(tempfile.mkdtemp(prefix="cp_bench_"))
    out_dir = Path(argv[2]) if len(argv) > 2 else (REPO_ROOT / "benchmark")
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = [run_specimen(s, workdir, out_dir) for s in SPECIMENS]
    summary = summarize(rows)
    report = {"schema": "cp-benchmark-1", "summary": summary, "specimens": rows}
    (out_dir / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out_dir / "BENCHMARK.md").write_text(render_md(report), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def render_md(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Counterproof mutation benchmark",
        "",
        "Honest small-N methodology benchmark. Numbers are computed by",
        "`benchmark/run_benchmark.py`, never manufactured.",
        "",
        "## Summary",
        "",
        f"- specimens: {s['specimen_count']} ({s['mutated_count']} mutated, {s['clean_control_count']} clean control)",
        f"- BASELINE_DETECTION_RATE: {s['BASELINE_DETECTION_RATE']}",
        f"- COUNTERPROOF_DETECTION_RATE: {s['COUNTERPROOF_DETECTION_RATE']}",
        f"- INCREMENTAL_DETECTION: {s['INCREMENTAL_DETECTION']}",
        f"- FALSE_POSITIVE_RATE: {s['FALSE_POSITIVE_RATE']}",
        f"- UNRESOLVED_RATE: {s['UNRESOLVED_RATE']}",
        "",
        f"> {s['significance_note']}",
        "",
        "## Specimens",
        "",
        "| name | mutation class | baseline@head | baseline caught | counterproof | detected |",
        "|------|----------------|---------------|-----------------|--------------|----------|",
    ]
    for r in report["specimens"]:
        lines.append(
            f"| {r['name']} | {r['mutation_class']} | {r['baseline_suite_status_at_head']} | "
            f"{r['baseline_detected']} | {r['counterproof_verdict']} ({r['counterproof_classification']}) | "
            f"{r['counterproof_detected']} |"
        )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
