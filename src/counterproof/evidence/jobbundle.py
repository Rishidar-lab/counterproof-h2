"""Job evidence bundle: write, hash, and independently re-verify (Phases 13/24).

The bundle is the deliverable. It is written once, is content-addressed by a
manifest, and can be re-verified offline by a stranger who trusts nothing:

    counterproof verify-job evidence/<job_id>

Verification recomputes every artifact hash **and recomputes the verdict from the
recorded verification result** instead of trusting the stored one. A verdict that
disagrees with its own evidence is a finding, not a curiosity.

Nothing here is a secret. A usable EIP-3009 signature is deliberately absent; only
the header digest and the non-secret authorization fields are kept.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.identity.run import utc_now_iso

MANIFEST = "manifest.json"
HASHES = "hashes.sha256"
VERDICT = "verdict.json"
RESULT = "verification/result.json"
SCHEMA = "cp-job-evidence-manifest-v1"

TRUSTED = "TRUSTED"
UNTRUSTED = "UNTRUSTED"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class Artifact:
    path: str
    data: bytes
    role: str
    trust: str = TRUSTED


@dataclass
class JobBundleWriter:
    root: Path
    job_id: str
    git_commit: str = "unknown"
    git_dirty: bool | None = None
    _artifacts: dict[str, Artifact] = field(default_factory=dict)

    def add(self, path: str, data: bytes, *, role: str, trust: str = TRUSTED) -> str:
        if path in self._artifacts:
            raise ValueError(f"artifact {path} already added")
        self._artifacts[path] = Artifact(path=path, data=data, role=role, trust=trust)
        return "sha256:" + sha256_hex(data)

    def add_json(self, path: str, obj: Any, *, role: str, trust: str = TRUSTED) -> str:
        return self.add(
            path, json.dumps(obj, indent=2, sort_keys=True).encode(), role=role, trust=trust
        )

    def flush(self) -> dict[str, Any]:
        self.root.mkdir(parents=True, exist_ok=True)
        entries: list[dict[str, Any]] = []
        for art in sorted(self._artifacts.values(), key=lambda a: a.path):
            p = self.root / art.path
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists() and p.read_bytes() != art.data and art.path != MANIFEST:
                raise ValueError(f"refusing to overwrite {art.path} with different bytes")
            p.write_bytes(art.data)
            entries.append(
                {
                    "path": art.path,
                    "sha256": sha256_hex(art.data),
                    "size": len(art.data),
                    "role": art.role,
                    "trust": art.trust,
                }
            )
        manifest = {
            "schema": SCHEMA,
            "job_id": self.job_id,
            "written_at": utc_now_iso(),
            "git_commit": self.git_commit,
            "git_dirty": self.git_dirty,
            "artifact_count": len(entries),
            "artifacts": entries,
        }
        mh = sha256_hex(json.dumps(manifest, indent=2, sort_keys=True).encode())
        manifest["manifest_sha256"] = mh
        (self.root / MANIFEST).write_text(
            json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
        )

        lines = [f"{e['sha256']}  {e['path']}" for e in entries]
        lines.append(f"{mh}  {MANIFEST}")
        (self.root / HASHES).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return manifest


# ------------------------------------------------------------------- verdict

VERDICT_ORDER = ("CONFIRMED", "REJECTED", "INCONCLUSIVE", "ERROR")


def derive_verdict(disposition: str | None, *, verification_ran: bool) -> tuple[str, str]:
    """Pure, deterministic mapping disposition -> verdict. This is the definition.

    Returns ``(verdict, reason)``. A provider's own words never appear here: only
    the *locally reproduced* disposition is consulted.
    """
    from counterproof.procurement.telegraph.reproduce import (
        IRRELEVANT_CLAIM,
        MALFORMED_CLAIM,
        REPRODUCED_CONTRADICTION,
        REPRODUCTION_ERROR,
        UNREPRODUCED_CLAIM,
    )

    if disposition is None:
        return ("INCONCLUSIVE", "no disposition recorded")
    if disposition == REPRODUCED_CONTRADICTION:
        return ("CONFIRMED", "purchased counterexample reproduced locally")
    if disposition == UNREPRODUCED_CLAIM:
        return ("REJECTED", "the proposed counterexample does not distinguish BASE from HEAD")
    if disposition == IRRELEVANT_CLAIM:
        return ("REJECTED", "the proposed failure is pre-existing; unrelated to the change")
    if disposition == MALFORMED_CLAIM:
        return ("INCONCLUSIVE", "purchased intelligence was not executable")
    if disposition == REPRODUCTION_ERROR:
        return ("ERROR", "local reproduction infrastructure failed")
    return ("INCONCLUSIVE", f"unknown disposition {disposition!r}")


def patch_effect(disposition: str | None, *, blocking: bool) -> str:
    """Normalised patch effect vocabulary: REJECT | HOLD | NO_EFFECT."""
    from counterproof.procurement.telegraph.reproduce import REPRODUCED_CONTRADICTION

    if disposition == REPRODUCED_CONTRADICTION:
        return "REJECT" if blocking else "HOLD"
    return "NO_EFFECT"


# ---------------------------------------------------------------- verification


@dataclass
class VerifyReport:
    ok: bool
    job_id: str | None
    findings: list[str] = field(default_factory=list)
    checked: int = 0
    stored_verdict: str | None = None
    recomputed_verdict: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "job_id": self.job_id,
            "checked_artifacts": self.checked,
            "stored_verdict": self.stored_verdict,
            "recomputed_verdict": self.recomputed_verdict,
            "findings": list(self.findings),
        }


def verify_job_bundle(root: str | Path) -> VerifyReport:
    d = Path(root)
    findings: list[str] = []
    manifest_path = d / MANIFEST
    if not manifest_path.is_file():
        return VerifyReport(False, None, [f"no {MANIFEST} in {d}"])
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return VerifyReport(False, None, [f"{MANIFEST} is not JSON: {exc}"])

    job_id = manifest.get("job_id")
    checked = 0
    for entry in manifest.get("artifacts", []):
        p = d / entry["path"]
        if not p.is_file():
            findings.append(f"missing artifact {entry['path']}")
            continue
        h = sha256_hex(p.read_bytes())
        checked += 1
        if h != entry["sha256"]:
            findings.append(f"hash mismatch {entry['path']}: {h} != {entry['sha256']}")

    m = dict(manifest)
    stored_manifest_hash = m.pop("manifest_sha256", None)
    recomputed_manifest = sha256_hex(json.dumps(m, indent=2, sort_keys=True).encode())
    if stored_manifest_hash != recomputed_manifest:
        findings.append("manifest self-hash mismatch (manifest was edited)")

    stored_verdict = None
    vp = d / VERDICT
    if vp.is_file():
        try:
            stored_verdict = json.loads(vp.read_text(encoding="utf-8")).get("verdict")
        except json.JSONDecodeError:
            findings.append(f"{VERDICT} is not JSON")

    recomputed = None
    rp = d / RESULT
    if rp.is_file():
        try:
            res = json.loads(rp.read_text(encoding="utf-8"))
            recomputed, _reason = derive_verdict(
                res.get("disposition"), verification_ran=bool(res.get("ran"))
            )
        except json.JSONDecodeError:
            findings.append(f"{RESULT} is not JSON")
    if stored_verdict != recomputed:
        findings.append(
            f"verdict mismatch: stored {stored_verdict!r} != recomputed {recomputed!r} from evidence"
        )

    return VerifyReport(
        ok=not findings,
        job_id=job_id,
        findings=findings,
        checked=checked,
        stored_verdict=stored_verdict,
        recomputed_verdict=recomputed,
    )
