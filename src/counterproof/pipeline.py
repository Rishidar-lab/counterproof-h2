"""Run orchestration: repo+base+head -> evidence bundle + verdict (spec §1-§17).

Ordering is forced by the integrity chain:

  1. produce every evidence artifact and hash it
  2. build EVIDENCE_INDEX over those artifacts and hash the index
  3. compute the verdict from the structured inputs and reference the index hash
  4. pack the bundle

VERDICT.json / VERDICT.md are written after (and are not indexed) — they are
secured by the verifier recomputing them, not by self-reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from counterproof import PHASE
from counterproof.evidence.bundle import bundle_name, write_bundle
from counterproof.evidence.index import TRUSTED, UNTRUSTED, EvidenceIndexBuilder
from counterproof.evidence.writer import write_json_artifact, write_raw, write_text
from counterproof.identity.patch import compute_patch_identity
from counterproof.identity.run import build_manifest, new_run_id, utc_now_iso
from counterproof.local.registry import SandboxSuiteRunner, run_local_checks
from counterproof.policy.loader import load_policy
from counterproof.policy.verdict import (
    BUNDLE_LOCAL_TEST,
    build_inputs,
    compute_verdict,
    derive_evidence_complete,
    render_verdict_md,
    verdict_artifact,
)
from counterproof.procurement.base import NoProcurement, ProcurementOutcome
from counterproof.procurement.mock import NOT_LIVE_README, MockFixtureProcurement
from counterproof.properties import load_registry_at
from counterproof.reproduction.engine import ReproductionEngine
from counterproof.risk.engine import classify
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import select_backend


@dataclass
class RunResult:
    run_id: str
    out_dir: Path
    bundle_path: Path
    backend_name: str
    manifest: dict[str, Any]
    risk: dict[str, Any]
    local_checks: dict[str, Any]
    reproductions: list[dict[str, Any]]
    index: dict[str, Any]
    verdict: dict[str, Any]


def run_gate(
    repo: str,
    base: str,
    head: str,
    policy_path: str,
    *,
    candidate_fixtures: list[str] | None = None,
    sandbox_pref: str = "auto",
    out_root: str | None = None,
    limits: SandboxLimits | None = None,
) -> RunResult:
    started = utc_now_iso()
    run_id = new_run_id()
    log: list[str] = [f"{started} run {run_id} start repo={repo} base={base} head={head}"]
    limits = limits or SandboxLimits()

    # ---- 1. identity + policy + risk (all deterministic, no execution)
    patch = compute_patch_identity(repo, base, head)
    policy = load_policy(policy_path)
    changed = [p for _s, p in patch.changed_paths]
    risk = classify(policy, changed)
    log.append(
        f"patch_hash={patch.patch_hash} tier={risk['tier']} gate_modified={risk['gate_modified']}"
    )

    # ---- 2. sandbox (fail closed if unusable)
    backend = select_backend(sandbox_pref)
    log.append(f"sandbox backend={backend.name} descriptor={backend.descriptor()}")

    out_dir = Path(out_root or Path.cwd() / "out") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = EvidenceIndexBuilder()

    # ---- 3. local deterministic checks (repo's own suite, in the sandbox)
    suite_runner = SandboxSuiteRunner(backend, limits, repo)
    try:
        local_checks, local_logs = run_local_checks(
            policy, repo, patch.base_sha, patch.head_sha, suite_runner
        )
    finally:
        suite_runner.cleanup()
    log.append(
        "local_checks=" + ", ".join(f"{c['tool']}:{c['status']}" for c in local_checks["checks"])
    )

    # ---- 4. procurement (Phase 1: mock fixtures or nothing)
    procurement: Any = (
        MockFixtureProcurement(candidate_fixtures) if candidate_fixtures else NoProcurement()
    )
    outcome: ProcurementOutcome = procurement.procure()
    telegraph_adapter = outcome.adapter if outcome.adapter in ("none", "mock") else "none"
    log.append(
        f"procurement adapter={outcome.adapter} live={outcome.live} "
        f"candidates={len(outcome.candidates)} provider_diversity={outcome.provider_diversity}"
    )

    # ---- 5. base/head reproduction per candidate
    # Pinned to the head commit, not the working tree, and captured in the bundle.
    registry, registry_bytes = load_registry_at(repo, patch.head_sha)
    reproductions: list[dict[str, Any]] = []
    repro_logs: list[tuple[str, bytes]] = []
    if outcome.candidates:
        engine = ReproductionEngine(backend, limits, repo, patch.base_sha, patch.head_sha, registry)
        try:
            for cand in outcome.candidates:
                try:
                    res = engine.run(cand)
                except Exception as exc:  # never let infra failure look like patch evidence
                    log.append(f"ERROR reproduction candidate={cand.candidate_id}: {exc!r}")
                    continue
                reproductions.append(res.artifact)
                repro_logs.extend(res.raw_logs)
                log.append(f"candidate {cand.candidate_id} -> {res.artifact['classification']}")
        finally:
            engine.cleanup()

    # ---- 6. write evidence artifacts + index entries
    finished = utc_now_iso()
    manifest = build_manifest(
        run_id=run_id,
        repository=str(repo),
        patch=patch,
        policy=policy,
        sandbox_backend=backend.name,
        telegraph_enabled=False,  # Phase 1: never
        telegraph_adapter=telegraph_adapter,
        started=started,
        finished=finished,
    )

    h = write_json_artifact(out_dir / "RUN_MANIFEST.json", "run-manifest", manifest)
    idx.add(
        "RUN_MANIFEST.json",
        type="run-manifest",
        schema="run-manifest.schema.json",
        hash=h,
        trust=TRUSTED,
        stage="identity",
    )

    h = write_json_artifact(out_dir / "RISK_DECISION.json", "risk-decision", risk)
    idx.add(
        "RISK_DECISION.json",
        type="risk-decision",
        schema="risk-decision.schema.json",
        hash=h,
        trust=TRUSTED,
        stage="risk",
    )

    policy_rel = f"policy/{policy.name}-{policy.version}.yaml"
    h = write_raw(out_dir / policy_rel, Path(policy_path).read_bytes())
    idx.add(policy_rel, type="policy", schema=None, hash=h, trust=TRUSTED, stage="policy")

    if registry_bytes is not None:
        rel = "evidence/registry/invariants.yaml"
        h = write_raw(out_dir / rel, registry_bytes)
        idx.add(rel, type="property-registry", schema=None, hash=h, trust=TRUSTED, stage="policy")

    h = write_raw(out_dir / "patch/patch.diff", patch.patch_bytes)
    idx.add(
        "patch/patch.diff", type="patch", schema=None, hash=h, trust=UNTRUSTED, stage="identity"
    )

    h = write_json_artifact(
        out_dir / "evidence/local/LOCAL_CHECKS.json", "local-check", local_checks
    )
    idx.add(
        "evidence/local/LOCAL_CHECKS.json",
        type="local-check",
        schema="local-check.schema.json",
        hash=h,
        trust=TRUSTED,
        stage="local_check",
    )

    for rel, data in local_logs:
        p = f"untrusted/{rel}"
        h = write_raw(out_dir / p, data)
        idx.add(p, type="raw-stream", schema=None, hash=h, trust=UNTRUSTED, stage="local_check")

    for cand in outcome.candidates:
        rel = f"candidates/{cand.candidate_id}.json"
        h = write_json_artifact(out_dir / rel, "candidate", cand.to_artifact())
        idx.add(
            rel,
            type="candidate",
            schema="candidate.schema.json",
            hash=h,
            trust=UNTRUSTED,
            stage="procurement",
        )
        prel = f"untrusted/candidates/{cand.candidate_id}/{cand.payload_meta['filename']}"
        h = write_raw(out_dir / prel, cand.payload_bytes)
        idx.add(
            prel,
            type="candidate-payload",
            schema=None,
            hash=h,
            trust=UNTRUSTED,
            stage="procurement",
        )

    if outcome.provenance:
        h = write_text(out_dir / "purchases/README.NOT-LIVE.txt", NOT_LIVE_README)
        idx.add(
            "purchases/README.NOT-LIVE.txt",
            type="notice",
            schema=None,
            hash=h,
            trust=TRUSTED,
            stage="procurement",
        )
        for cid, record in outcome.provenance:
            rel = f"purchases/{cid}.json"
            h = write_json_artifact(out_dir / rel, None, record)
            idx.add(
                rel,
                type="purchase-record",
                schema=None,
                hash=h,
                trust=UNTRUSTED,
                stage="procurement",
            )

    for repro in reproductions:
        rel = f"reproductions/{repro['candidate_id']}.json"
        h = write_json_artifact(out_dir / rel, "reproduction", repro)
        idx.add(
            rel,
            type="reproduction",
            schema="reproduction.schema.json",
            hash=h,
            trust=TRUSTED,
            stage="reproduction",
        )

    for rel, data in repro_logs:
        p = f"untrusted/{rel}"
        h = write_raw(out_dir / p, data)
        idx.add(p, type="raw-stream", schema=None, hash=h, trust=UNTRUSTED, stage="reproduction")

    h = write_text(out_dir / "logs/run.log", "\n".join(log) + "\n")
    idx.add("logs/run.log", type="log", schema=None, hash=h, trust=TRUSTED, stage="logs")

    # ---- 7. index, then verdict referencing the index hash
    index = idx.build(run_id)
    index_hash = write_json_artifact(out_dir / "EVIDENCE_INDEX.json", "evidence-index", index)

    inputs = build_inputs(
        risk=risk,
        local_checks=local_checks,
        reproductions=reproductions,
        procurement_observed=outcome.observed(),
        policy=policy,
        evidence_complete=derive_evidence_complete(len(outcome.candidates), len(reproductions)),
        telegraph_enabled=False,
        phase=PHASE,
    )
    result = compute_verdict(inputs)
    verdict = verdict_artifact(
        inputs=inputs,
        result=result,
        policy=policy,
        evidence_index_hash=index_hash,
        phase=PHASE,
        bundle_class=BUNDLE_LOCAL_TEST,
    )
    write_json_artifact(out_dir / "VERDICT.json", "verdict", verdict)
    write_text(out_dir / "VERDICT.md", render_verdict_md(manifest, risk, verdict))

    # ---- 8. bundle
    bundle_path = out_dir.parent / bundle_name(run_id)
    write_bundle(out_dir, bundle_path)

    return RunResult(
        run_id=run_id,
        out_dir=out_dir,
        bundle_path=bundle_path,
        backend_name=backend.name,
        manifest=manifest,
        risk=risk,
        local_checks=local_checks,
        reproductions=reproductions,
        index=index,
        verdict=verdict,
    )
