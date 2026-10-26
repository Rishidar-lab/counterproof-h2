"""Deterministic verification pipeline (F1 primary goal).

    candidate hypothesis -> canonical candidate -> exact BASE state -> exact HEAD
    state -> deterministic reproduction -> differential classification ->
    counterexample minimization -> local adversarial expansion -> evidence hashing
    -> evidence DAG -> verdict

This module only wires the typed components together; every rule lives in the
component it belongs to. It never performs procurement or payment: the
procurement plan (required slots, verified settled slots) is an INPUT supplied
by the operator/payment layer, and with no settled slots any required slot
stays unresolved (HOLD).

Sealing order (ARCHITECTURE_SPEC §12):

1. content-addressed stage artifacts are written to a write-once store;
2. the decision is computed from evidence READ BACK from the graph and store
   (hash-verified), producing ``decision-core.json`` which becomes the DECISION
   node's content;
3. the DAG is sealed over all nodes including the decision core.

Nothing in the DAG references the DAG file or a verdict wrapper.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.candidates.canonical import (
    MODE_ORACLE_INPUT,
    MODE_PYTEST_FILE,
    CandidateError,
    CanonicalCandidate,
    build_candidate,
)
from counterproof.evidence import nodes as N
from counterproof.evidence.dag import (
    STRUCTURE_ONLY,
    VERIFIED,
    DagVerification,
    EvidenceGraphV2,
    verify_graph_v2,
)
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes, hash_json
from counterproof.evidence.store import ArtifactStore
from counterproof.identity.patch import compute_patch_identity
from counterproof.identity.revision import RevisionIdentity, check_binding
from counterproof.policy.decision import (
    Decision,
    DecisionInputs,
    DispositionInput,
    LocalCheckInput,
    VerifiedReproduction,
    compute_decision,
)
from counterproof.schemas.validation import (
    SchemaValidationError,
    StrictJSONError,
    iter_errors,
    loads_strict,
)
from counterproof.verification.context import RunContext, utc_now
from counterproof.verification.execution import Executor, SpecError, build_spec
from counterproof.verification.expand import (
    ExpansionBudget,
    ExpansionRecord,
    MaterializedVariant,
    expand_and_verify,
)
from counterproof.verification.minimize import (
    BoundedMinimization,
    ReductionBudget,
    json_validator,
    make_json_reducer,
    minimize_bounded,
)
from counterproof.verification.oracles import (
    BaseRegistry,
    OracleBinding,
    OracleError,
    bind,
    load_base_registry,
)
from counterproof.verification.reproducer import (
    REPRODUCED_BEHAVIORAL,
    REPRODUCED_BLOCKING,
    DifferentialVerifier,
    ReproductionError,
    ReproductionRecord,
)

DISPOSITION_SCHEMA_ID = "cp-disposition-v2"
MALFORMED = "MALFORMED"
REPRODUCTION_ERROR_STATE = "REPRODUCTION_ERROR"
REPRODUCED_STATE = "REPRODUCED"

DECISION_CORE_PATH = "v2/decision-core.json"
DAG_PATH = "EVIDENCE_DAG.json"


def _nid(prefix: str, *parts: Any) -> str:
    return f"{prefix}:{hash_json(list(parts))[7:23]}"


def _h16(digest: str) -> str:
    return digest[7:23]


# ------------------------------------------------------------- frozen inputs


@dataclass(frozen=True)
class FrozenInputs:
    context: RunContext
    patch_bytes: bytes
    registry: BaseRegistry
    policy_bytes: bytes | None


def freeze_inputs(
    repo: str | Path,
    identity: RevisionIdentity,
    *,
    executor: Executor,
    run_id: str,
    policy_bytes: bytes | None = None,
    started_at: str | None = None,
) -> FrozenInputs:
    """Build the RunContext from an identity: patch bytes, BASE registry, environment digest."""
    patch = compute_patch_identity(repo, identity.base_sha, identity.head_sha)
    registry = load_base_registry(repo, identity.base_sha)
    env_digest = hash_json(executor.descriptor())
    ctx = RunContext(
        run_id=run_id,
        identity=identity,
        patch_sha256=patch.patch_hash,
        policy_sha256=hash_bytes(policy_bytes) if policy_bytes is not None else None,
        registry_sha256=registry.registry_sha256,
        environment_digest=env_digest,
        started_at=started_at or utc_now(),
    )
    return FrozenInputs(ctx, patch.patch_bytes, registry, policy_bytes)


# -------------------------------------------------------------------- plan


@dataclass(frozen=True)
class VerificationPlan:
    required_slots: int = 0
    settled_slots: tuple[str, ...] = ()  # supplied by the payment layer; none in this run
    gate_modified: bool = False
    local_checks: tuple[LocalCheckInput, ...] = ()
    minimize: bool = True
    expand: bool = True
    reduction_budget: ReductionBudget = field(default_factory=ReductionBudget)
    expansion_budget: ExpansionBudget = field(default_factory=ExpansionBudget)
    expansion_seed: int = 0


# ------------------------------------------------------------------ result


@dataclass
class VerificationResult:
    context: RunContext
    binding_findings: list[str]
    graph: dict[str, Any]
    store: ArtifactStore
    reproductions: list[ReproductionRecord]
    dispositions: list[dict[str, Any]]
    reductions: list[BoundedMinimization]
    expansions: list[ExpansionRecord]
    pre_decision_dag: DagVerification
    inputs: DecisionInputs
    decision: Decision

    @property
    def verdict(self) -> str:
        return self.decision.decision

    def write(self, out_dir: str | Path) -> Path:
        root = Path(out_dir)
        self.store.write_to(root)
        dag_path = root / DAG_PATH
        data = canonical_json_bytes(self.graph)
        if dag_path.exists() and dag_path.read_bytes() != data:
            raise FileExistsError(f"{dag_path} exists with different content")
        dag_path.parent.mkdir(parents=True, exist_ok=True)
        dag_path.write_bytes(data)
        return root


# ------------------------------------------------------------- orchestrator


class Verifier:
    def __init__(
        self,
        repo: str | Path,
        frozen: FrozenInputs,
        executor: Executor,
        plan: VerificationPlan | None = None,
        *,
        clock: Callable[[], str] = utc_now,
    ) -> None:
        self.repo = str(repo)
        self.frozen = frozen
        self.ctx = frozen.context
        self.executor = executor
        self.plan = plan or VerificationPlan()
        self.clock = clock
        self.store = ArtifactStore()
        self.graph = EvidenceGraphV2(self.ctx.run_id, self.ctx.context_hash)
        self._verifier = DifferentialVerifier(executor, self.ctx)
        self._oracle_nodes: dict[str, str] = {}

    # ----------------------------------------------------------- helpers
    def _node(
        self,
        node_id: str,
        *,
        type: str,
        trust: str,
        content: bytes,
        path: str | None,
        parents: list[str],
        payload: dict[str, Any] | None = None,
    ) -> N.EvidenceNodeV2:
        if path is not None:
            self.store.put(path, content)
        node = N.make_node(
            node_id,
            type=type,
            trust=trust,
            context_hash=self.ctx.context_hash,
            captured_at=self.clock(),
            content=content,
            path=path,
            parents=parents,
            payload=payload or {},
        )
        return self.graph.add(node)

    def _oracle_node(self, binding: OracleBinding, registry_nid: str | None) -> str:
        key = binding.binding_hash
        if key in self._oracle_nodes:
            return self._oracle_nodes[key]
        nid = _nid("oracle", key)
        parents = ["ctx"] + ([registry_nid] if registry_nid else [])
        if binding.oracle_bytes is not None:
            content, path = binding.oracle_bytes, f"v2/oracles/{_h16(key)}.py"
        else:
            content, path = canonical_json_bytes(binding.record()), f"v2/oracles/{_h16(key)}.json"
        self._node(
            nid,
            type=N.TRUSTED_ORACLE,
            trust=N.TRUSTED,
            content=content,
            path=path,
            parents=parents,
            payload={**binding.record(), "binding_hash": key},
        )
        self._oracle_nodes[key] = nid
        return nid

    def _disposition(
        self,
        claim_nid: str,
        cand: CanonicalCandidate,
        *,
        state: str,
        reasons: list[str],
        repro: ReproductionRecord | None,
        repro_nid: str | None,
    ) -> dict[str, Any]:
        rec = {
            "schema_version": "2",
            "schema_id": DISPOSITION_SCHEMA_ID,
            "candidate_id": cand.candidate_id,
            "candidate_hash": cand.candidate_hash,
            "state": state,
            "classification": repro.classification if repro else None,
            "disposition": repro.disposition if repro else None,
            "reason_codes": reasons,
            "reproduction_hash": repro.evidence_hash if repro else None,
        }
        errors = iter_errors("disposition", rec, version="2")
        if errors:
            raise SchemaValidationError("; ".join(errors))
        content = canonical_json_bytes(rec)
        parents = [claim_nid] + ([repro_nid] if repro_nid else [])
        self._node(
            _nid("disp", cand.candidate_hash),
            type=N.DISPOSITION,
            trust=N.TRUSTED,
            content=content,
            path=f"v2/dispositions/{_h16(cand.candidate_hash)}.json",
            parents=parents,
            payload={
                "candidate_id": cand.candidate_id,
                "state": state,
                "slot_id": cand.slot_id,
                "reproduction_hash": rec["reproduction_hash"],
            },
        )
        return rec

    def _reproduction_nodes(
        self, repro: ReproductionRecord, *, claim_nid: str, oracle_nid: str, derived: bool
    ) -> str:
        rh = repro.evidence_hash
        exec_nids: list[str] = []
        for e in repro.executions:
            tag = f"{e.side}-{e.repeat}"
            base_rel = f"v2/untrusted/executions/{_h16(rh)}/{tag}"
            for rel, data in e.raw_logs(base_rel):
                self.store.put(rel, data)
            content = canonical_json_bytes(e.record())
            enid = _nid("exec", rh, tag)
            self._node(
                enid,
                type=N.EXECUTION,
                trust=N.UNTRUSTED,
                content=content,
                path=f"v2/executions/{_h16(rh)}/{tag}.json",
                parents=[claim_nid, oracle_nid],
                payload={
                    "side": e.side,
                    "repeat": e.repeat,
                    "sha": e.sha,
                    "status": e.status,
                    "reason_code": e.reason_code,
                    "evidence_hash": e.evidence_hash,
                    "raw": {
                        "stdout": f"{base_rel}.stdout",
                        "stderr": f"{base_rel}.stderr",
                        "report": f"{base_rel}.report.xml" if e.junit is not None else None,
                    },
                },
            )
            exec_nids.append(enid)
        rnid = _nid("repro", rh)
        witness_key = hash_json(
            {
                "payload_sha256": repro.candidate.payload_sha256,
                "binding_hash": repro.binding.binding_hash,
                "spec": repro.spec.record(),
            }
        )
        self._node(
            rnid,
            type=N.REPRODUCTION,
            trust=N.TRUSTED,
            content=canonical_json_bytes(repro.record()),
            path=f"v2/reproductions/{_h16(rh)}.json",
            parents=[claim_nid, "ctx", oracle_nid, *exec_nids],
            payload={
                "candidate_id": repro.candidate_id,
                "candidate_hash": repro.candidate.candidate_hash,
                "classification": repro.classification,
                "disposition": repro.disposition,
                "complete": repro.differential.complete,
                "stable": repro.differential.stable,
                "oracle_blocking": repro.binding.blocking,
                "oracle_source": repro.binding.source,
                "evidence_hash": rh,
                "witness_key": witness_key,
                "slot_id": repro.candidate.slot_id,
                "derived": derived,
            },
        )
        return rnid

    def _derived_candidate(
        self, parent: CanonicalCandidate, payload: bytes, *, suffix: str
    ) -> CanonicalCandidate:
        if parent.mode == MODE_PYTEST_FILE:
            return build_candidate(
                candidate_id=f"{parent.candidate_id[:96]}.{suffix}",
                source_type="LOCAL_DERIVED",
                raw_payload=payload,
                extraction_method="local-derivation",
                extraction_version="1",
                claimed_ref=parent.claimed_ref,
                claimed_kind=parent.claimed_kind,
                base_sha=parent.base_sha,
                head_sha=parent.head_sha,
                mode=MODE_PYTEST_FILE,
                payload=payload,
                filename=parent.filename,
                parent_candidate_id=parent.candidate_id,
                synthetic=True,
                live=False,
                paid_verified=False,
            )
        obj = loads_strict(payload)
        if not isinstance(obj, dict):
            raise CandidateError("derived oracle input must be an object")
        return build_candidate(
            candidate_id=f"{parent.candidate_id[:96]}.{suffix}",
            source_type="LOCAL_DERIVED",
            raw_payload=payload,
            extraction_method="local-derivation",
            extraction_version="1",
            claimed_ref=parent.claimed_ref,
            claimed_kind=parent.claimed_kind,
            base_sha=parent.base_sha,
            head_sha=parent.head_sha,
            mode=MODE_ORACLE_INPUT,
            oracle_ref=parent.oracle_ref,
            oracle_input=obj,
            parent_candidate_id=parent.candidate_id,
            synthetic=True,
            live=False,
            paid_verified=False,
        )

    # ----------------------------------------------------------- stages
    def _minimize(
        self,
        cand: CanonicalCandidate,
        binding: OracleBinding,
        repro: ReproductionRecord,
        repro_nid: str,
    ) -> tuple[BoundedMinimization, str]:
        trial_records: list[ReproductionRecord] = []

        def oracle(payload: bytes) -> tuple[bool, str | None]:
            derived = self._derived_candidate(cand, payload, suffix=f"r{len(trial_records):02d}")
            spec = build_spec(derived, binding)
            rec = self._verifier.reproduce_spec(derived, binding, spec)
            trial_records.append(rec)
            same = (
                rec.classification == repro.classification and rec.disposition == repro.disposition
            )
            return same, rec.evidence_hash

        kwargs: dict[str, Any] = {}
        if cand.mode == MODE_ORACLE_INPUT:
            required = frozenset(
                str(k) for k in ((binding.input_schema or {}).get("required") or [])
            )
            units, assemble = make_json_reducer(cand.payload_bytes, required_keys=required)
            kwargs = {"units": units, "assemble": assemble, "validator": json_validator(required)}
        red = minimize_bounded(
            cand.payload_bytes,
            oracle,
            candidate_id=cand.candidate_id,
            parent_reproduction_hash=repro.evidence_hash,
            budget=self.plan.reduction_budget,
            **kwargs,
        )
        trial_nids: list[str] = []
        by_hash = {r.evidence_hash: r for r in trial_records}
        for t in red.trials:
            rec = by_hash.get(t.reproduction_hash or "")
            content = (
                canonical_json_bytes(rec.record())
                if rec is not None
                else canonical_json_bytes(t.to_json())
            )
            tnid = _nid("trial", repro.evidence_hash, t.index)
            self._node(
                tnid,
                type=N.REDUCTION_TRIAL,
                trust=N.TRUSTED,
                content=content,
                path=f"v2/reductions/{_h16(repro.evidence_hash)}/trial-{t.index:02d}.json",
                parents=[repro_nid],
                payload=t.to_json(),
            )
            trial_nids.append(tnid)
        if red.accepted and red.minimized_payload is not None:
            ext = "py" if cand.mode == MODE_PYTEST_FILE else "json"
            self.store.put(
                f"v2/untrusted/reductions/{_h16(repro.evidence_hash)}/minimized.{ext}",
                red.minimized_payload,
            )
        mnid = _nid("minimized", repro.evidence_hash)
        self._node(
            mnid,
            type=N.MINIMIZED_WITNESS,
            trust=N.TRUSTED,
            content=canonical_json_bytes(red.record()),
            path=f"v2/reductions/{_h16(repro.evidence_hash)}.json",
            parents=[repro_nid, *trial_nids],
            payload={
                "candidate_id": cand.candidate_id,
                "accepted": red.accepted,
                "stop_reason": red.stop_reason,
                "original_sha256": red.original_sha256,
                "minimized_sha256": red.minimized_sha256,
                "evidence_hash": red.evidence_hash,
            },
        )
        return red, mnid

    def _expand(
        self,
        cand: CanonicalCandidate,
        binding: OracleBinding,
        repro: ReproductionRecord,
        witness_nid: str,
        oracle_nid: str,
    ) -> tuple[ExpansionRecord, str]:
        transform = {
            "generator_version": "1",
            "seed": self.plan.expansion_seed,
            "mode": cand.mode,
            "parent_candidate_id": cand.candidate_id,
            "parent_payload_sha256": cand.payload_sha256,
            "max_variants": self.plan.expansion_budget.max_variants,
        }
        tnid = _nid("transform", repro.evidence_hash, transform)
        self._node(
            tnid,
            type=N.TRANSFORM,
            trust=N.TRUSTED,
            content=canonical_json_bytes(transform),
            path=f"v2/expansions/{_h16(repro.evidence_hash)}/transform.json",
            parents=[witness_nid],
            payload=transform,
        )
        derived_repro_nids: list[str] = []

        def reproduce(v: MaterializedVariant) -> tuple[str, str]:
            derived = self._derived_candidate(cand, v.payload, suffix=f"x{v.variant_id[-12:]}")
            spec = build_spec(derived, binding)
            rec = self._verifier.reproduce_spec(derived, binding, spec)
            dnid = _nid("derived", v.payload_sha256, derived.candidate_hash)
            ext = cand.filename if cand.mode == MODE_PYTEST_FILE else "input.json"
            self.store.put(f"v2/untrusted/derived/{_h16(v.payload_sha256)}/{ext}", v.payload)
            self._node(
                dnid,
                type=N.DERIVED_TEST,
                trust=N.UNTRUSTED,
                content=derived.canonical_bytes(),
                path=f"v2/derived/{_h16(derived.candidate_hash)}.json",
                parents=[witness_nid, tnid],
                payload={
                    "variant_id": v.variant_id,
                    "kind": v.kind,
                    "parent_candidate_id": cand.candidate_id,
                    "payload_sha256": v.payload_sha256,
                    "seed": self.plan.expansion_seed,
                },
            )
            rnid = self._reproduction_nodes(
                rec, claim_nid=dnid, oracle_nid=oracle_nid, derived=True
            )
            derived_repro_nids.append(rnid)
            return rec.classification, rec.evidence_hash

        exp = expand_and_verify(
            cand.payload_bytes,
            mode=cand.mode,
            seed=self.plan.expansion_seed,
            parent_candidate_id=cand.candidate_id,
            parent_reproduction_hash=repro.evidence_hash,
            reproduce=reproduce,
            budget=self.plan.expansion_budget,
        )
        enid = _nid("expansion", repro.evidence_hash)
        self._node(
            enid,
            type=N.EXPANSION,
            trust=N.TRUSTED,
            content=canonical_json_bytes(exp.record()),
            path=f"v2/expansions/{_h16(repro.evidence_hash)}.json",
            parents=[tnid, *derived_repro_nids],
            payload={
                "parent_candidate_id": cand.candidate_id,
                **exp.counts(),
                "evidence_hash": exp.evidence_hash,
            },
        )
        return exp, enid

    # -------------------------------------------------------------- run
    def run(self, candidates: list[CanonicalCandidate]) -> VerificationResult:
        ctx = self.ctx
        binding_findings = check_binding(self.repo, ctx.identity)

        self._node(
            "ctx",
            type=N.RUN_CONTEXT,
            trust=N.TRUSTED,
            content=canonical_json_bytes(ctx.record()),
            path="v2/RUN_CONTEXT.json",
            parents=[],
            payload={"run_id": ctx.run_id, "base_sha": ctx.base_sha, "head_sha": ctx.head_sha},
        )
        self._node(
            "patch",
            type=N.PATCH,
            trust=N.UNTRUSTED,
            content=self.frozen.patch_bytes,
            path="patch/patch.diff",
            parents=["ctx"],
            payload={"patch_sha256": ctx.patch_sha256},
        )
        registry_nid: str | None = None
        if self.frozen.registry.raw is not None:
            registry_nid = "registry"
            self._node(
                registry_nid,
                type=N.REGISTRY,
                trust=N.TRUSTED,
                content=self.frozen.registry.raw,
                path="v2/registry/invariants.yaml",
                parents=["ctx"],
                payload={"pinned_sha": self.frozen.registry.pinned_sha},
            )
        if self.frozen.policy_bytes is not None:
            self._node(
                "policy",
                type=N.POLICY,
                trust=N.TRUSTED,
                content=self.frozen.policy_bytes,
                path="v2/policy/policy.yaml",
                parents=["ctx"],
                payload={"policy_sha256": ctx.policy_sha256},
            )

        reproductions: list[ReproductionRecord] = []
        dispositions: list[dict[str, Any]] = []
        reductions: list[BoundedMinimization] = []
        expansions: list[ExpansionRecord] = []
        decision_parents: list[str] = ["ctx"]

        for cand in sorted(candidates, key=lambda c: (c.candidate_id, c.candidate_hash)):
            claim_nid = _nid("claim", cand.candidate_hash)
            payload_name = cand.filename if cand.mode == MODE_PYTEST_FILE else "input.json"
            self.store.put(
                f"v2/untrusted/claims/{_h16(cand.candidate_hash)}/{payload_name}",
                cand.payload_bytes,
            )
            self._node(
                claim_nid,
                type=N.NORMALIZED_CLAIM,
                trust=N.UNTRUSTED,
                content=cand.canonical_bytes(),
                path=f"v2/claims/{_h16(cand.candidate_hash)}.json",
                parents=["ctx"],
                payload={
                    "candidate_id": cand.candidate_id,
                    "candidate_hash": cand.candidate_hash,
                    "mode": cand.mode,
                    "source_type": cand.source_type,
                    "slot_id": cand.slot_id,
                },
            )

            reasons: list[str] = []
            if cand.base_sha != ctx.base_sha or cand.head_sha != ctx.head_sha:
                reasons.append("CANDIDATE_CONTEXT_MISMATCH")
            try:
                binding = bind(
                    self.repo,
                    self.frozen.registry,
                    claimed_ref=cand.claimed_ref,
                    claimed_kind=cand.claimed_kind,
                    mode=cand.mode,
                    oracle_ref=cand.oracle_ref,
                )
            except OracleError:
                reasons.append("ORACLE_BINDING_FAILED")
                binding = None
            if binding is not None and not reasons:
                try:
                    build_spec(cand, binding)
                except SpecError:
                    reasons.append("SPEC_REJECTED")
            if reasons or binding is None:
                dispositions.append(
                    self._disposition(
                        claim_nid,
                        cand,
                        state=MALFORMED,
                        reasons=reasons,
                        repro=None,
                        repro_nid=None,
                    )
                )
                decision_parents.append(_nid("disp", cand.candidate_hash))
                continue

            oracle_nid = self._oracle_node(binding, registry_nid)
            try:
                repro = self._verifier.reproduce(cand, binding)
            except (ReproductionError, SpecError, OracleError, OSError, RuntimeError) as exc:
                dispositions.append(
                    self._disposition(
                        claim_nid,
                        cand,
                        state=REPRODUCTION_ERROR_STATE,
                        reasons=["EXECUTOR_EXCEPTION", type(exc).__name__.upper()[:40]],
                        repro=None,
                        repro_nid=None,
                    )
                )
                decision_parents.append(_nid("disp", cand.candidate_hash))
                continue

            reproductions.append(repro)
            repro_nid = self._reproduction_nodes(
                repro, claim_nid=claim_nid, oracle_nid=oracle_nid, derived=False
            )
            dispositions.append(
                self._disposition(
                    claim_nid,
                    cand,
                    state=REPRODUCED_STATE,
                    reasons=list(repro.differential.reason_codes),
                    repro=repro,
                    repro_nid=repro_nid,
                )
            )
            decision_parents.append(_nid("disp", cand.candidate_hash))

            # Enrichment only after a valid, stable contradiction (spec §11).
            if repro.disposition in (REPRODUCED_BLOCKING, REPRODUCED_BEHAVIORAL):
                witness_nid = repro_nid
                if self.plan.minimize:
                    red, mnid = self._minimize(cand, binding, repro, repro_nid)
                    reductions.append(red)
                    decision_parents.append(mnid)
                    if red.accepted:
                        witness_nid = mnid
                if self.plan.expand:
                    exp, enid = self._expand(cand, binding, repro, witness_nid, oracle_nid)
                    expansions.append(exp)
                    decision_parents.append(enid)

        # The decision references every context root and every trusted oracle it
        # relied on, so no evidence is orphaned from the verdict.
        decision_parents.append("patch")
        if registry_nid is not None:
            decision_parents.append(registry_nid)
        if self.frozen.policy_bytes is not None:
            decision_parents.append("policy")
        decision_parents.extend(self._oracle_nodes.values())

        # ---- decision from READ-BACK verified evidence
        pre = verify_graph_v2(
            self.graph.unsealed_json(), self.store.resolver, require_decision=False
        )
        inputs = derive_decision_inputs(
            self.graph.unsealed_json(),
            self.store.resolver,
            plan=self.plan,
            binding_findings=binding_findings,
            dag_status=pre.status,
        )
        decision = compute_decision(inputs)
        core = decision.core()
        self._node(
            "decision",
            type=N.DECISION,
            trust=N.TRUSTED,
            content=canonical_json_bytes(core),
            path=DECISION_CORE_PATH,
            parents=sorted(set(decision_parents)),
            payload={
                "decision": decision.decision,
                "inputs_digest": decision.inputs_digest,
                "dag_status_at_decision": pre.status,
            },
        )
        sealed = self.graph.seal(self.clock())
        return VerificationResult(
            context=ctx,
            binding_findings=binding_findings,
            graph=sealed,
            store=self.store,
            reproductions=reproductions,
            dispositions=dispositions,
            reductions=reductions,
            expansions=expansions,
            pre_decision_dag=pre,
            inputs=inputs,
            decision=decision,
        )


# ---------------------------------------------------------- read-back


def _record_for(
    node: dict[str, Any], resolver: Callable[[dict[str, Any]], bytes | None], schema: str
) -> dict[str, Any] | None:
    """Resolve a node's bytes, verify hash+schema, return the parsed record (or None)."""
    data = resolver(node)
    if data is None or hash_bytes(data) != node.get("content_sha256"):
        return None
    try:
        rec = loads_strict(data)
    except StrictJSONError:
        return None
    if not isinstance(rec, dict) or iter_errors(schema, rec, version="2"):
        return None
    return rec


def reproduction_evidence_hash(rec: dict[str, Any]) -> str:
    """Recompute a reproduction record's evidence hash from its own fields."""
    view = {
        "schema_id": "cp-reproduction-record-v2",
        "candidate_id": rec["candidate_id"],
        "candidate_hash": rec["candidate_hash"],
        "context_hash": rec["context_hash"],
        "base_sha": rec["base_sha"],
        "head_sha": rec["head_sha"],
        "oracle": rec["oracle"],
        "spec": rec["spec"],
        "repeats": rec["repeats"],
        "executions": [e["evidence_hash"] for e in rec["executions"]],
        "pairs": rec["pairs"],
        "differential": rec["differential"],
        "classification": rec["classification"],
        "disposition": rec["disposition"],
    }
    return hash_json(view)


def derive_decision_inputs(
    graph: dict[str, Any],
    resolver: Callable[[dict[str, Any]], bytes | None],
    *,
    plan: VerificationPlan,
    binding_findings: list[str],
    dag_status: str,
) -> DecisionInputs:
    """Build DecisionInputs ONLY from graph nodes whose bytes resolve and hash-verify."""
    ctx_hash = str(graph["context_hash"])
    nodes = [n for n in graph["nodes"] if isinstance(n, dict)]
    ctx_nodes = [n for n in nodes if n.get("type") == N.RUN_CONTEXT]
    base_sha = head_sha = ""
    if len(ctx_nodes) == 1:
        rec = _record_for(ctx_nodes[0], resolver, "run-context")
        if rec is not None and rec.get("context_hash") == ctx_hash:
            base_sha, head_sha = str(rec["base_sha"]), str(rec["head_sha"])

    reproductions: list[VerifiedReproduction] = []
    verified_hashes: set[str] = set()
    for n in nodes:
        if n.get("type") != N.REPRODUCTION:
            continue
        rec = _record_for(n, resolver, "reproduction-record")
        if rec is None or reproduction_evidence_hash(rec) != rec.get("evidence_hash"):
            continue
        payload = n.get("payload", {})
        verified_hashes.add(str(rec["evidence_hash"]))
        reproductions.append(
            VerifiedReproduction(
                candidate_id=str(rec["candidate_id"]),
                candidate_hash=str(rec["candidate_hash"]),
                context_hash=str(rec["context_hash"]),
                base_sha=str(rec["base_sha"]),
                head_sha=str(rec["head_sha"]),
                classification=str(rec["classification"]),
                complete=bool(rec["differential"]["complete"]),
                stable=bool(rec["differential"]["stable"]),
                oracle_blocking=bool(rec["oracle"]["blocking"]),
                oracle_source=str(rec["oracle"]["source"]),
                evidence_hash=str(rec["evidence_hash"]),
                slot_id=(str(payload["slot_id"]) if payload.get("slot_id") is not None else None),
                derived=bool(payload.get("derived", False)),
            )
        )

    claims = [n for n in nodes if n.get("type") == N.NORMALIZED_CLAIM]
    dispositions: list[DispositionInput] = []
    complete = True
    for n in nodes:
        if n.get("type") != N.DISPOSITION:
            continue
        rec = _record_for(n, resolver, "disposition")
        if rec is None:
            complete = False
            continue
        payload = n.get("payload", {})
        dispositions.append(
            DispositionInput(
                candidate_id=str(rec["candidate_id"]),
                state=str(rec["state"]),
                slot_id=(str(payload["slot_id"]) if payload.get("slot_id") is not None else None),
            )
        )
        if rec["state"] == REPRODUCED_STATE and rec.get("reproduction_hash") not in verified_hashes:
            complete = False
    if len(dispositions) != len(claims):
        complete = False

    return DecisionInputs(
        context_hash=ctx_hash,
        base_sha=base_sha,
        head_sha=head_sha,
        binding_findings=tuple(sorted(binding_findings)),
        dag_status=dag_status,
        gate_modified=plan.gate_modified,
        required_slots=plan.required_slots,
        settled_slots=tuple(sorted(plan.settled_slots)),
        local_checks=tuple(plan.local_checks),
        reproductions=tuple(reproductions),
        dispositions=tuple(dispositions),
        evidence_complete=complete,
    )


@dataclass(frozen=True)
class Recomputation:
    dag: DagVerification
    stored_decision: str | None
    recomputed: Decision
    mismatches: list[str]

    @property
    def authorizes(self) -> bool:
        """True only if the DAG verified fully AND the stored decision core equals recomputation."""
        return self.dag.status == VERIFIED and not self.mismatches


def recompute_decision(
    graph: dict[str, Any],
    resolver: Callable[[dict[str, Any]], bytes | None],
    *,
    plan: VerificationPlan,
    binding_findings: list[str],
) -> Recomputation:
    """Offline check: verify the sealed DAG, rebuild inputs, recompute and compare."""
    dag = verify_graph_v2(graph, resolver, require_decision=True)
    inputs = derive_decision_inputs(
        graph, resolver, plan=plan, binding_findings=binding_findings, dag_status=dag.status
    )
    recomputed = compute_decision(inputs)
    mismatches: list[str] = []
    stored: str | None = None
    decisions = [n for n in graph.get("nodes", []) if n.get("type") == N.DECISION]
    if len(decisions) != 1:
        mismatches.append("DECISION_NODE_COUNT")
    else:
        core = _record_for(decisions[0], resolver, "decision-core")
        if core is None:
            mismatches.append("DECISION_CORE_UNRESOLVED")
        else:
            stored = str(core.get("decision"))
            if core.get("decision") != recomputed.decision:
                mismatches.append("DECISION_MISMATCH")
            if core.get("inputs_digest") != recomputed.inputs_digest:
                mismatches.append("INPUTS_DIGEST_MISMATCH")
            if core.get("reasons") != recomputed.reasons:
                mismatches.append("REASONS_MISMATCH")
            if core.get("statement") != recomputed.statement:
                mismatches.append("STATEMENT_MISMATCH")
    if dag.status != VERIFIED:
        mismatches.append(f"DAG_{dag.status}")
    return Recomputation(dag, stored, recomputed, mismatches)


__all__ = [
    "DAG_PATH",
    "DECISION_CORE_PATH",
    "FrozenInputs",
    "Recomputation",
    "VerificationPlan",
    "VerificationResult",
    "Verifier",
    "derive_decision_inputs",
    "freeze_inputs",
    "recompute_decision",
    "reproduction_evidence_hash",
    "STRUCTURE_ONLY",
]
