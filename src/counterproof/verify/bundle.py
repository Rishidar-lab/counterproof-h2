"""Offline bundle verifier (spec §18).

Independently validates archive safety, schemas, canonical form, every artifact
hash, the evidence index, the policy hash, the patch hash, candidate payload
hashes, reproduction relationships (including re-deriving each run's
outcome/origin from its stored exit code + report), and finally RECOMPUTES the
verdict and compares it to the claim.

Classification is deliberately restricted: Phase 1 can emit only
"VALID LOCAL/TEST BUNDLE" or "INVALID BUNDLE". A bundle asserting live Telegraph
usage or carrying any receipt fails closed, because live call-to-payment binding
(U3) is unresolved and receipt verification is unimplemented — never simulated.
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.evidence.bundle import UnsafeArchive, safe_extract
from counterproof.evidence.hashing import hash_bytes, hash_file, hash_json
from counterproof.policy.loader import load_policy
from counterproof.properties import load_registry_from_bytes
from counterproof.properties import resolve as resolve_property
from counterproof.reproduction.engine import REPEATS
from counterproof.sandbox.classify_origin import INFRASTRUCTURE, classify_from_report
from counterproof.schemas.validation import iter_errors
from counterproof.verify.verdict import compare_verdict, recompute

VALID_LOCAL_TEST = "VALID LOCAL/TEST BUNDLE"
VALID_LIVE = "VALID LIVE TELEGRAPH BUNDLE"  # never emitted in Phase 1
INVALID = "INVALID BUNDLE"

ERROR = "ERROR"
WARN = "WARN"

REQUIRED_FILES = (
    "RUN_MANIFEST.json",
    "RISK_DECISION.json",
    "EVIDENCE_INDEX.json",
    "VERDICT.json",
    "VERDICT.md",
)
# Derived outputs that are intentionally not indexed (see evidence/index.py).
UNINDEXED_ALLOWED = {"EVIDENCE_INDEX.json", "VERDICT.json", "VERDICT.md"}


@dataclass
class Finding:
    level: str
    code: str
    detail: str


@dataclass
class VerifyReport:
    classification: str = INVALID
    findings: list[Finding] = field(default_factory=list)
    run_id: str | None = None
    claimed_verdict: str | None = None
    recomputed_verdict: str | None = None
    checked: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(f.level == ERROR for f in self.findings)

    def add(self, level: str, code: str, detail: str) -> None:
        self.findings.append(Finding(level, code, detail))


def _load_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_bytes().decode("utf-8"))
    except Exception:
        return None


def verify_bundle(bundle_path: str | Path, *, repo: str | None = None) -> VerifyReport:
    report = VerifyReport()
    with tempfile.TemporaryDirectory(prefix="cp_verify_") as tmp:
        root = Path(tmp) / "bundle"
        try:
            safe_extract(bundle_path, root)
        except UnsafeArchive as exc:
            report.add(ERROR, "UNSAFE_ARCHIVE", str(exc))
            return report
        except Exception as exc:
            report.add(ERROR, "UNREADABLE_ARCHIVE", f"{type(exc).__name__}: {exc}")
            return report
        _verify_tree(root, report, repo=repo)
    return report


def _verify_tree(root: Path, report: VerifyReport, *, repo: str | None) -> None:
    # ---- required files
    for rel in REQUIRED_FILES:
        if not (root / rel).is_file():
            report.add(ERROR, "MISSING_REQUIRED_FILE", f"bundle lacks {rel}")
    if not report.ok:
        return

    # ---- evidence index: schema, canonical form, hash
    index_bytes = (root / "EVIDENCE_INDEX.json").read_bytes()
    index = _load_json(root / "EVIDENCE_INDEX.json")
    if index is None:
        report.add(ERROR, "INDEX_UNPARSEABLE", "EVIDENCE_INDEX.json is not valid JSON")
        return
    for err in iter_errors("evidence-index", index):
        report.add(ERROR, "INDEX_SCHEMA_INVALID", err)
    index_hash = hash_bytes(index_bytes)
    if hash_json(index) != index_hash:
        report.add(
            ERROR,
            "INDEX_NOT_CANONICAL",
            "EVIDENCE_INDEX.json bytes are not RFC 8785 canonical form",
        )
    report.run_id = str(index.get("run_id"))

    # ---- every indexed artifact: present, hash-matched, schema-valid, canonical
    indexed: set[str] = set()
    for entry in index.get("entries", []):
        rel = str(entry.get("path"))
        indexed.add(rel)
        p = root / rel
        if not p.is_file():
            report.add(
                ERROR, "INDEXED_FILE_MISSING", f"{rel} is indexed but absent from the bundle"
            )
            continue
        actual = hash_file(p)
        if actual != entry.get("hash"):
            report.add(
                ERROR, "HASH_MISMATCH", f"{rel}: indexed {entry.get('hash')} != actual {actual}"
            )
        schema_file = entry.get("schema")
        if schema_file:
            name = str(schema_file).replace(".schema.json", "")
            doc = _load_json(p)
            if doc is None:
                report.add(ERROR, "ARTIFACT_UNPARSEABLE", f"{rel} is not valid JSON")
                continue
            for err in iter_errors(name, doc):
                report.add(ERROR, "ARTIFACT_SCHEMA_INVALID", f"{rel}: {err}")
            if hash_json(doc) != actual:
                report.add(
                    ERROR, "ARTIFACT_NOT_CANONICAL", f"{rel} bytes are not RFC 8785 canonical form"
                )

    # ---- nothing silently added alongside the indexed set
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(root))
        if rel not in indexed and rel not in UNINDEXED_ALLOWED:
            report.add(
                ERROR,
                "UNINDEXED_ARTIFACT",
                f"{rel} is present but not accounted for in EVIDENCE_INDEX.json",
            )

    manifest = _load_json(root / "RUN_MANIFEST.json") or {}
    risk = _load_json(root / "RISK_DECISION.json") or {}
    stored_verdict = _load_json(root / "VERDICT.json") or {}
    local_checks = _load_json(root / "evidence/local/LOCAL_CHECKS.json") or {
        "schema_version": "1",
        "checks": [],
    }
    report.claimed_verdict = str(stored_verdict.get("verdict"))

    # ---- verdict must reference THIS index
    if stored_verdict.get("evidence_index_hash") != index_hash:
        report.add(
            ERROR,
            "INDEX_HASH_MISMATCH",
            f"verdict references evidence_index_hash={stored_verdict.get('evidence_index_hash')} "
            f"but the bundled index hashes to {index_hash}",
        )

    # ---- policy: locate the copy the MANIFEST declares, reparse it, recompute
    #      its semantic hash. Resolving by declared name/version (rather than
    #      globbing) keeps "the policy" unambiguous.
    policy = None
    policy_ref = manifest.get("policy") or {}
    policy_rel = f"policy/{policy_ref.get('name')}-{policy_ref.get('version')}.yaml"
    policy_path = root / policy_rel
    if not policy_path.is_file():
        report.add(
            ERROR, "POLICY_MISSING", f"bundle lacks the policy its manifest declares: {policy_rel}"
        )
    else:
        try:
            policy = load_policy(policy_path)
        except Exception as exc:
            # Deliberately broad: a bundled policy is untrusted input and may be
            # malformed YAML, a non-mapping, or structurally invalid (PolicyError).
            # Any of those must fail the bundle, never crash the verifier.
            report.add(ERROR, "POLICY_UNPARSEABLE", f"{policy_rel}: {exc}")
    if policy is not None:
        for label, ref in (
            ("manifest", manifest.get("policy")),
            ("verdict", stored_verdict.get("policy")),
        ):
            if ref and ref.get("hash") != policy.semantic_hash:
                report.add(
                    ERROR,
                    "POLICY_HASH_MISMATCH",
                    f"{label} records policy hash {ref.get('hash')} but the bundled policy hashes to "
                    f"{policy.semantic_hash} (policy altered after the run)",
                )

    # ---- patch: the bundled diff must hash to the manifest's patch_hash
    patch_file = root / "patch/patch.diff"
    if patch_file.is_file():
        actual = hash_file(patch_file)
        if actual != manifest.get("patch_hash"):
            report.add(
                ERROR,
                "PATCH_HASH_MISMATCH",
                f"patch/patch.diff hashes to {actual}, manifest says {manifest.get('patch_hash')}",
            )
    else:
        report.add(ERROR, "PATCH_MISSING", "bundle contains no patch/patch.diff")

    if repo:
        _verify_patch_against_repo(repo, manifest, report)

    # ---- candidates + purchase records
    candidates: list[dict[str, Any]] = []
    if (root / "candidates").is_dir():
        for p in sorted((root / "candidates").glob("*.json")):
            doc = _load_json(p)
            if doc is None:
                continue
            candidates.append(doc)
            payload = (
                root
                / "untrusted/candidates"
                / str(doc.get("candidate_id"))
                / str(doc.get("payload", {}).get("filename"))
            )
            if not payload.is_file():
                report.add(
                    ERROR,
                    "CANDIDATE_PAYLOAD_MISSING",
                    f"payload for candidate {doc.get('candidate_id')} absent",
                )
            else:
                actual = hash_file(payload)
                if actual != doc.get("payload", {}).get("bytes_hash"):
                    report.add(
                        ERROR,
                        "CANDIDATE_PAYLOAD_HASH_MISMATCH",
                        f"candidate {doc.get('candidate_id')}: payload hash differs from the candidate record",
                    )

    purchase_records: list[dict[str, Any]] = []
    if (root / "purchases").is_dir():
        for p in sorted((root / "purchases").glob("*.json")):
            doc = _load_json(p)
            if doc is not None:
                purchase_records.append(doc)

    # ---- fail closed on any live/receipt assertion (U3 unresolved)
    if bool(manifest.get("telegraph_enabled")):
        report.add(
            ERROR,
            "LIVE_UNSUPPORTED",
            "manifest asserts telegraph_enabled=true; live verification is unimplemented in this phase (U3) — failing closed",
        )
    for r in purchase_records:
        if r.get("receipt") is not None:
            report.add(
                ERROR,
                "RECEIPT_UNVERIFIABLE",
                f"purchase {r.get('purchase_id')} carries a receipt; receipt verification is unimplemented — failing closed",
            )
        if bool(r.get("live")):
            report.add(
                ERROR,
                "LIVE_PURCHASE_UNVERIFIABLE",
                f"purchase {r.get('purchase_id')} claims live=true; cannot be verified in this phase",
            )

    # ---- the trusted property registry, as captured from the head commit
    registry_path = root / "evidence" / "registry" / "invariants.yaml"
    registry: dict[str, Any] | None = None
    if registry_path.is_file():
        try:
            registry = load_registry_from_bytes(registry_path.read_bytes())
        except Exception as exc:
            report.add(ERROR, "REGISTRY_UNPARSEABLE", f"policy/invariants.yaml: {exc}")

    # ---- reproductions: relationships + independent re-derivation of each run
    reproductions: list[dict[str, Any]] = []
    cand_ids = {str(c.get("candidate_id")) for c in candidates}
    if (root / "reproductions").is_dir():
        for p in sorted((root / "reproductions").glob("*.json")):
            doc = _load_json(p)
            if doc is None:
                continue
            reproductions.append(doc)
            cid = str(doc.get("candidate_id"))
            if cid not in cand_ids:
                report.add(
                    ERROR, "ORPHAN_REPRODUCTION", f"reproduction references unknown candidate {cid}"
                )
            _verify_runs(root, doc, report)
            _verify_property_resolution(doc, registry, report)

    if len(reproductions) != len(candidates):
        report.add(
            WARN,
            "INCOMPLETE_REPRODUCTIONS",
            f"{len(candidates)} candidate(s) but {len(reproductions)} reproduction(s); evidence treated as incomplete",
        )

    report.checked = {
        "indexed_artifacts": len(indexed),
        "candidates": len(candidates),
        "reproductions": len(reproductions),
        "purchase_records": len(purchase_records),
    }

    # ---- recompute the verdict and compare
    if policy is not None:
        inputs, result = recompute(
            manifest=manifest,
            risk=risk,
            local_checks=local_checks,
            reproductions=reproductions,
            candidates=candidates,
            purchase_records=purchase_records,
            policy=policy,
        )
        report.recomputed_verdict = result.verdict
        for code, detail in compare_verdict(stored_verdict, inputs, result):
            report.add(ERROR, code, detail)

    # ---- classification (restricted in Phase 1)
    if not report.ok:
        report.classification = INVALID
        return
    adapter = str(manifest.get("telegraph_adapter", "none"))
    if (
        not bool(manifest.get("telegraph_enabled"))
        and adapter in ("none", "mock")
        and stored_verdict.get("bundle_class") == "LOCAL_TEST"
    ):
        report.classification = VALID_LOCAL_TEST
    else:
        report.add(
            ERROR, "UNCLASSIFIABLE", f"cannot classify bundle (adapter={adapter}); failing closed"
        )
        report.classification = INVALID


def _verify_property_resolution(
    repro: dict[str, Any], registry: dict[str, Any] | None, report: VerifyReport
) -> None:
    """Re-resolve the claimed property against the bundled registry.

    This is what stops a forged downgrade: marking a genuinely registered blocking
    property as ``blocking: false`` would turn a REJECT into a HOLD, and the
    verdict recomputation alone could not see it because it consumes the stored
    classification.
    """
    cid = str(repro.get("candidate_id"))
    stored = repro.get("property_resolution", {})
    if registry is None:
        if stored.get("source") == "REGISTRY":
            report.add(
                ERROR,
                "REGISTRY_MISSING",
                f"{cid}: property resolved from a REGISTRY, but the bundle carries no "
                "policy/invariants.yaml to check it against",
            )
        return

    derived = resolve_property(registry, str(stored.get("ref")), str(stored.get("requested_kind")))
    actual = (derived.resolved_kind, derived.blocking, derived.source)
    claimed = (stored.get("resolved_kind"), stored.get("blocking"), stored.get("source"))
    if actual != claimed:
        report.add(
            ERROR,
            "PROPERTY_RESOLUTION_MISMATCH",
            f"{cid}: records {claimed} but the bundled registry resolves "
            f"{stored.get('ref')!r} to {actual}",
        )

    # A blocking classification requires a property the registry actually blocks on.
    if str(repro.get("classification")) == "REPRODUCED_BLOCKING" and not derived.blocking:
        report.add(
            ERROR,
            "BLOCKING_WITHOUT_BLOCKING_PROPERTY",
            f"{cid}: classified REPRODUCED_BLOCKING but {stored.get('ref')!r} is not a "
            "blocking property in the bundled registry",
        )


def _verify_runs(root: Path, repro: dict[str, Any], report: VerifyReport) -> None:
    """Re-derive each run's outcome/origin and re-check its stream hashes."""
    cid = str(repro.get("candidate_id"))
    cls = str(repro.get("classification"))

    for side in ("base", "head"):
        runs = repro.get(f"{side}_runs", [])
        if cls.startswith("REPRODUCED_") and len(runs) != REPEATS:
            report.add(
                ERROR,
                "REPEAT_COUNT_INVALID",
                f"{cid}: {cls} requires {REPEATS} {side} runs, found {len(runs)}",
            )
        for run in runs:
            i = run.get("index")
            base_rel = f"untrusted/reproductions/{cid}/{side}-{i}"
            for stream, key in (("stdout", "stdout_hash"), ("stderr", "stderr_hash")):
                p = root / f"{base_rel}.{stream}"
                if not p.is_file():
                    report.add(ERROR, "RUN_STREAM_MISSING", f"{cid}: {side}-{i} {stream} absent")
                elif hash_file(p) != run.get(key):
                    report.add(
                        ERROR,
                        "RUN_STREAM_HASH_MISMATCH",
                        f"{cid}: {side}-{i} {stream} hash differs from the reproduction record",
                    )

            report_path = root / f"{base_rel}.report.xml"
            junit: bytes | None = None
            if run.get("report_hash") is not None:
                if not report_path.is_file():
                    report.add(
                        ERROR,
                        "RUN_REPORT_MISSING",
                        f"{cid}: {side}-{i} report absent but report_hash recorded",
                    )
                else:
                    if hash_file(report_path) != run.get("report_hash"):
                        report.add(
                            ERROR,
                            "RUN_REPORT_HASH_MISMATCH",
                            f"{cid}: {side}-{i} report hash differs",
                        )
                    junit = report_path.read_bytes()

            # Independent re-derivation of the classification of this run.
            exit_code = run.get("exit_code")
            if exit_code is None:
                if run.get("origin") != INFRASTRUCTURE:
                    report.add(
                        ERROR,
                        "RUN_ORIGIN_UNJUSTIFIED",
                        f"{cid}: {side}-{i} has no tool exit code, so origin must be INFRASTRUCTURE, "
                        f"not {run.get('origin')}",
                    )
                continue
            derived = classify_from_report(int(exit_code), junit)
            if (derived.outcome, derived.origin) != (run.get("outcome"), run.get("origin")):
                report.add(
                    ERROR,
                    "RUN_CLASSIFICATION_MISMATCH",
                    f"{cid}: {side}-{i} records {run.get('outcome')}/{run.get('origin')} but exit_code="
                    f"{exit_code} + report re-derive to {derived.outcome}/{derived.origin}",
                )


def _verify_patch_against_repo(repo: str, manifest: dict[str, Any], report: VerifyReport) -> None:
    from counterproof.identity.patch import GitError, compute_patch_identity

    try:
        patch = compute_patch_identity(
            repo, str(manifest.get("base_sha")), str(manifest.get("head_sha"))
        )
    except GitError as exc:
        report.add(
            WARN, "REPO_PATCH_UNCHECKED", f"could not recompute the patch from {repo}: {exc}"
        )
        return
    if patch.patch_hash != manifest.get("patch_hash"):
        report.add(
            ERROR,
            "REPO_PATCH_HASH_MISMATCH",
            f"recomputed patch from {repo} hashes to {patch.patch_hash}, manifest says {manifest.get('patch_hash')}",
        )
