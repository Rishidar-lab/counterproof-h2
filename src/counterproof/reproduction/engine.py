"""Base/head reproduction engine (spec §11).

For a valid candidate: snapshot base and head via ``git archive`` (clean, no
working-tree bleed), inject the candidate test, and run it REPEATS times on each
side in the sandbox. Everything observed is recorded with raw-byte hashes and a
stable environment digest; the classifier decides what it means.
"""

from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from counterproof.candidates.model import Candidate
from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.candidates.validate import validate_candidate
from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.properties import resolve as resolve_property
from counterproof.reproduction.classifier import classify as classify_repro
from counterproof.sandbox.classify_origin import RunOutcome, classify_run
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxBackend
from counterproof.sandbox.workspace import git_snapshot, make_harness_dir, parse_harness
from counterproof.schemas.validation import validate

CANDIDATE_TEST_NAME = "cp_candidate_test.py"
REPEATS = 3


@dataclass
class ReproArtifact:
    artifact: dict[str, Any]
    raw_logs: list[tuple[str, bytes]]  # (relpath under untrusted/, raw bytes)


class ReproductionEngine:
    def __init__(
        self,
        backend: SandboxBackend,
        limits: SandboxLimits,
        repo: str,
        base_sha: str,
        head_sha: str,
        registry: dict[str, dict[str, Any]],
    ) -> None:
        self.backend = backend
        self.limits = limits
        self.repo = repo
        self.base_sha = base_sha
        self.head_sha = head_sha
        self.registry = registry
        self.env_digest = hash_json({**backend.descriptor(), "limits": asdict(limits)})
        self._harness_dir = make_harness_dir()

    def cleanup(self) -> None:
        shutil.rmtree(self._harness_dir, ignore_errors=True)

    def _run_side(
        self, sha: str, candidate: Candidate, side: str
    ) -> tuple[list[RunOutcome], list[dict[str, Any]], list[tuple[str, bytes]]]:
        outcomes: list[RunOutcome] = []
        results: list[dict[str, Any]] = []
        logs: list[tuple[str, bytes]] = []
        for i in range(REPEATS):
            from counterproof.sandbox.tmp import sandbox_mkdtemp

            snap = sandbox_mkdtemp(f"cp_snap_{side}_")
            try:
                git_snapshot(self.repo, sha, snap)
                (Path(snap) / CANDIDATE_TEST_NAME).write_bytes(candidate.payload_bytes)
                raw = self.backend.run(
                    self._harness_dir,
                    "_entry.py",
                    ["pytest", "/src", "/work", CANDIDATE_TEST_NAME],
                    self.limits,
                    src_dir=snap,
                )
            finally:
                shutil.rmtree(snap, ignore_errors=True)

            outcome = classify_run(raw)
            parsed = parse_harness(raw.stdout)
            pout = parsed["pstdout"] if parsed else raw.stdout
            perr = parsed["pstderr"] if parsed else raw.stderr
            junit = parsed["junit"] if parsed else None

            results.append(
                {
                    "index": i,
                    "outcome": outcome.outcome,
                    "origin": outcome.origin,
                    # The TOOL's exit code (not the sandbox process's), so the offline
                    # verifier can re-derive outcome/origin from exit_code + report.
                    "exit_code": parsed["pexit"] if parsed else None,
                    "duration_s": round(raw.duration_s, 4),
                    "stdout_hash": hash_bytes(pout),
                    "stderr_hash": hash_bytes(perr),
                    "report_hash": hash_bytes(junit) if junit is not None else None,
                    "truncated": raw.stdout_truncated or raw.stderr_truncated,
                    "memory_kb": raw.memory_kb,
                    "env_digest": self.env_digest,
                }
            )
            outcomes.append(outcome)
            rel = f"reproductions/{candidate.candidate_id}/{side}-{i}"
            logs.append((f"{rel}.stdout", pout))
            logs.append((f"{rel}.stderr", perr))
            if junit is not None:
                logs.append((f"{rel}.report.xml", junit))
        return outcomes, results, logs

    def run(self, candidate: Candidate) -> ReproArtifact:
        pre = preflight_scan(candidate.payload_bytes, candidate.payload_meta["filename"])
        val = validate_candidate(candidate)
        prop = resolve_property(
            self.registry, candidate.claimed_property["ref"], candidate.claimed_property["kind"]
        )
        validation_ok = val.schema_valid and val.in_scope

        logs: list[tuple[str, bytes]] = []
        base_out: list[RunOutcome] = []
        head_out: list[RunOutcome] = []
        base_results: list[dict[str, Any]] = []
        head_results: list[dict[str, Any]] = []

        if pre.passed and validation_ok:
            base_out, base_results, blogs = self._run_side(self.base_sha, candidate, "base")
            head_out, head_results, hlogs = self._run_side(self.head_sha, candidate, "head")
            logs = blogs + hlogs

        rc = classify_repro(pre.passed, validation_ok, base_out, head_out, prop)
        artifact = {
            "schema_version": "1",
            "candidate_id": candidate.candidate_id,
            "classification": rc.classification,
            "preflight": {"passed": pre.passed, "findings": pre.findings},
            "validation": {
                "schema_valid": val.schema_valid,
                "in_scope": val.in_scope,
                "notes": val.notes,
            },
            "base_runs": base_results,
            "head_runs": head_results,
            "differential": rc.differential,
            "origin": rc.origin,
            "property_resolution": {
                "ref": prop.ref,
                "requested_kind": prop.requested_kind,
                "resolved_kind": prop.resolved_kind,
                "blocking": prop.blocking,
                "source": prop.source,
            },
        }
        validate("reproduction", artifact)
        return ReproArtifact(artifact=artifact, raw_logs=logs)
