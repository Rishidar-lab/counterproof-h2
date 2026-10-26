"""Differential verifier: strict BASE-versus-HEAD reproduction (F1 Task 3).

For one canonical candidate bound to a trusted oracle, run exactly three fresh
executions on BASE and three on HEAD, pair them by repeat index, classify with
``aggregate_strict`` and emit a ``ReproductionRecordV2`` whose evidence hash is
computed over the normalized canonical view. The record binds to the exact
context (``context_hash``) and SHAs it was computed against.

Dispositions (ARCHITECTURE_SPEC §10 table):

    REPRODUCED_CONTRADICTION + blocking BASE oracle  -> REPRODUCED_BLOCKING
    REPRODUCED_CONTRADICTION otherwise               -> REPRODUCED_BEHAVIORAL (HOLD)
    NO_CONTRADICTION                                 -> NOT_CONTRADICTED (no safety evidence)
    NON_SPECIFIC_FAILURE                             -> NON_SPECIFIC (no rejection)
    SUPPORTIVE_PATCH_EVIDENCE                        -> SUPPORTIVE (never alone authorizes MERGE)
    anything unstable/incomplete/errored             -> UNRESOLVED (HOLD)

The label alone never decides the verdict; the decision engine re-derives the
verdict contribution from classification + oracle binding + completeness.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from counterproof.candidates.canonical import CanonicalCandidate
from counterproof.evidence.hashing import hash_json
from counterproof.schemas.validation import validate
from counterproof.verification.context import RunContext
from counterproof.verification.differential import (
    NO_CONTRADICTION,
    NON_SPECIFIC_FAILURE,
    REPRODUCED_CONTRADICTION,
    SUPPORTIVE_PATCH_EVIDENCE,
    V2_REPEATS,
    StrictDifferential,
    aggregate_strict,
)
from counterproof.verification.execution import (
    ExecutionRecord,
    Executor,
    ReproductionSpec,
    build_spec,
)
from counterproof.verification.oracles import SOURCE_REGISTRY_BASE, OracleBinding

SCHEMA_ID = "cp-reproduction-record-v2"

REPRODUCED_BLOCKING = "REPRODUCED_BLOCKING"
REPRODUCED_BEHAVIORAL = "REPRODUCED_BEHAVIORAL"
NOT_CONTRADICTED = "NOT_CONTRADICTED"
SUPPORTIVE = "SUPPORTIVE"
NON_SPECIFIC = "NON_SPECIFIC"
UNRESOLVED = "UNRESOLVED"

R_CONTEXT_MISMATCH = "CANDIDATE_CONTEXT_MISMATCH"
R_EXECUTOR_EXCEPTION = "EXECUTOR_EXCEPTION"


class ReproductionError(RuntimeError):
    pass


def disposition_for(diff: StrictDifferential, binding: OracleBinding) -> str:
    if not diff.stable or not diff.complete:
        return UNRESOLVED
    if diff.outcome == REPRODUCED_CONTRADICTION:
        if binding.blocking and binding.source == SOURCE_REGISTRY_BASE:
            return REPRODUCED_BLOCKING
        return REPRODUCED_BEHAVIORAL
    if diff.outcome == NO_CONTRADICTION:
        return NOT_CONTRADICTED
    if diff.outcome == SUPPORTIVE_PATCH_EVIDENCE:
        return SUPPORTIVE
    if diff.outcome == NON_SPECIFIC_FAILURE:
        return NON_SPECIFIC
    return UNRESOLVED


@dataclass(frozen=True)
class ReproductionRecord:
    candidate: CanonicalCandidate
    context_hash: str
    binding: OracleBinding
    spec: ReproductionSpec
    executions: tuple[ExecutionRecord, ...]
    differential: StrictDifferential
    disposition: str

    @property
    def candidate_id(self) -> str:
        return self.candidate.candidate_id

    @property
    def classification(self) -> str:
        return self.differential.outcome

    def _hash_view(self) -> dict[str, Any]:
        return {
            "schema_id": SCHEMA_ID,
            "candidate_id": self.candidate.candidate_id,
            "candidate_hash": self.candidate.candidate_hash,
            "context_hash": self.context_hash,
            "base_sha": self.candidate.base_sha,
            "head_sha": self.candidate.head_sha,
            "oracle": self.binding.record(),
            "spec": self.spec.record(),
            "repeats": V2_REPEATS,
            "executions": [e.evidence_hash for e in self.executions],
            "pairs": self.differential.pairs,
            "differential": self.differential.to_json(),
            "classification": self.classification,
            "disposition": self.disposition,
        }

    @property
    def evidence_hash(self) -> str:
        return hash_json(self._hash_view())

    def record(self) -> dict[str, Any]:
        rec: dict[str, Any] = {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "candidate_id": self.candidate.candidate_id,
            "candidate_hash": self.candidate.candidate_hash,
            "context_hash": self.context_hash,
            "base_sha": self.candidate.base_sha,
            "head_sha": self.candidate.head_sha,
            "oracle": self.binding.record(),
            "spec": self.spec.record(),
            "repeats": V2_REPEATS,
            "executions": [e.record() for e in self.executions],
            "pairs": self.differential.pairs,
            "differential": self.differential.to_json(),
            "classification": self.classification,
            "disposition": self.disposition,
            "evidence_hash": self.evidence_hash,
        }
        validate("reproduction-record", rec, version="2")
        return rec

    def raw_logs(self) -> list[tuple[str, bytes]]:
        out: list[tuple[str, bytes]] = []
        for e in self.executions:
            out.extend(e.raw_logs(f"reproductions/{self.candidate_id}/{e.side}-{e.repeat}"))
        return out


class DifferentialVerifier:
    """Runs the six-execution strict differential for one candidate."""

    def __init__(self, executor: Executor, context: RunContext) -> None:
        self.executor = executor
        self.context = context

    def reproduce(
        self, candidate: CanonicalCandidate, binding: OracleBinding
    ) -> ReproductionRecord:
        if (
            candidate.base_sha != self.context.base_sha
            or candidate.head_sha != self.context.head_sha
        ):
            raise ReproductionError(
                f"{R_CONTEXT_MISMATCH}: candidate targets {candidate.base_sha[:12]}..{candidate.head_sha[:12]} "
                f"but context is {self.context.base_sha[:12]}..{self.context.head_sha[:12]}"
            )
        spec = build_spec(candidate, binding)  # raises SpecError -> MALFORMED upstream
        return self.reproduce_spec(candidate, binding, spec)

    def reproduce_spec(
        self, candidate: CanonicalCandidate, binding: OracleBinding, spec: ReproductionSpec
    ) -> ReproductionRecord:
        executions: list[ExecutionRecord] = []
        for side, sha in (("base", self.context.base_sha), ("head", self.context.head_sha)):
            for i in range(V2_REPEATS):
                executions.append(self.executor.run(spec, sha, side, i))
        base = [e.status for e in executions if e.side == "base"]
        head = [e.status for e in executions if e.side == "head"]
        diff = aggregate_strict(base, head, repeats=V2_REPEATS)
        return ReproductionRecord(
            candidate=candidate,
            context_hash=self.context.context_hash,
            binding=binding,
            spec=spec,
            executions=tuple(executions),
            differential=diff,
            disposition=disposition_for(diff, binding),
        )
