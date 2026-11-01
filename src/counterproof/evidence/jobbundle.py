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
        manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode()
        (self.root / MANIFEST).write_bytes(manifest_bytes)

        # `hashes.sha256` exists so a reviewer can run `sha256sum -c` on it, so every
        # line must carry the digest of the file AS WRITTEN. `manifest_sha256` is a
        # *self*-hash, taken over the manifest BEFORE that field is inserted, so it is
        # deliberately not the digest of the finished file. Writing it here made
        # `sha256sum -c` report `manifest.json: FAILED` on every bundle this writer
        # ever sealed — indistinguishable, to a reviewer, from tampering. The manifest
        # self-hash is still checked, by `verify_job_bundle`, which pops the field and
        # recomputes it the same way it was made.
        lines = [f"{e['sha256']}  {e['path']}" for e in entries]
        lines.append(f"{sha256_hex(manifest_bytes)}  {MANIFEST}")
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
    if not verification_ran and disposition not in (MALFORMED_CLAIM, REPRODUCTION_ERROR):
        return (
            "INCONCLUSIVE",
            f"disposition {disposition!r} is recorded but local verification did not run",
        )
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
    unlisted: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "job_id": self.job_id,
            "checked_artifacts": self.checked,
            "stored_verdict": self.stored_verdict,
            "recomputed_verdict": self.recomputed_verdict,
            "findings": list(self.findings),
            "unlisted_files": list(self.unlisted),
        }


def _resolve_artifact(root: Path, rel: Any) -> tuple[Path, str | None]:
    """Resolve a manifest path, reporting an escape from the bundle root.

    A hostile bundle can name `../../../../etc/hostname` or an absolute path; both
    were previously read without comment.
    """
    if not isinstance(rel, str) or not rel:
        return root, "an artifact entry has an empty path"
    p = Path(rel)
    if p.is_absolute():
        return p, f"artifact path {rel!r} is absolute, outside the bundle"
    target = root / p
    try:
        root_r, res = root.resolve(), target.resolve()
    except OSError:  # pragma: no cover - unresolvable path
        return target, None
    if res != root_r and root_r not in res.parents:
        return target, f"artifact path {rel!r} escapes the bundle root"
    return target, None


def _check_hash_listing(
    d: Path, entries: list[dict[str, Any]], manifest: dict[str, Any]
) -> list[str]:
    """`hashes.sha256` must agree with the manifest, both ways.

    The manifest line carries either the digest of the finished file (the current
    writer) or the manifest self-hash (older bundles). Both are accepted; anything
    else is a finding.
    """
    findings: list[str] = []
    hp = d / HASHES
    if not hp.is_file():
        return [f"no {HASHES} listing, so `sha256sum -c` is not possible"]
    try:
        listing = hp.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover - unreadable listing
        return [f"{HASHES} is unreadable: {exc}"]
    seen: dict[str, str] = {}
    for line in listing.splitlines():
        line = line.strip()
        if not line:
            continue
        digest, _, rel = line.partition("  ")
        seen[rel.strip()] = digest.strip()
    want = {str(e["path"]): str(e["sha256"]) for e in entries if isinstance(e, dict)}
    for rel, digest in sorted(seen.items()):
        if rel == MANIFEST:
            continue
        if rel not in want:
            findings.append(f"{HASHES} lists {rel}, which the manifest does not")
        elif want[rel] != digest:
            findings.append(f"{HASHES} digest for {rel} disagrees with the manifest")
    for rel in sorted(want):
        if rel not in seen:
            findings.append(f"{HASHES} does not list {rel}, so `sha256sum -c` misses it")
    manifest_line = seen.get(MANIFEST)
    if manifest_line is not None:
        file_digest = sha256_hex((d / MANIFEST).read_bytes())
        if manifest_line not in (file_digest, str(manifest.get("manifest_sha256"))):
            findings.append(
                f"{HASHES} line for {MANIFEST} is neither its file digest nor its self-hash"
            )
    return findings


def _check_result_consistency(d: Path, res: dict[str, Any]) -> list[str]:
    """A claimed execution must be supported by the streams and the differential."""
    from counterproof.procurement.telegraph.reproduce import (
        MALFORMED_CLAIM,
        REPRODUCED_CONTRADICTION,
        REPRODUCTION_ERROR,
        UNREPRODUCED_CLAIM,
    )

    findings: list[str] = []
    ran, disposition = res.get("ran"), res.get("disposition")
    if ran and disposition is None:
        findings.append(f"{RESULT} claims ran=true but records no disposition")
    if (
        disposition is not None
        and ran is False
        and disposition
        not in (
            MALFORMED_CLAIM,
            REPRODUCTION_ERROR,
        )
    ):
        findings.append(
            f"{RESULT} records disposition {disposition} while ran is false (nothing executed it)"
        )
    diff = res.get("differential")
    if ran and isinstance(diff, dict):
        if disposition == REPRODUCED_CONTRADICTION and not (
            diff.get("reproduced") is True
            and diff.get("base_all_pass") is True
            and diff.get("head_all_fail") is True
        ):
            findings.append("differential contradicts a REPRODUCED_CONTRADICTION disposition")
        if disposition == UNREPRODUCED_CLAIM and diff.get("reproduced") is True:
            findings.append("differential contradicts an UNREPRODUCED_CLAIM disposition")
    if ran and res.get("action_kind") == "RUN_PYTEST_FILE":
        runs = d / "verification" / "purchased"
        for side in ("base", "head"):
            if not sorted(runs.glob(f"{side}-*.stdout")):
                findings.append(
                    f"{RESULT} claims an executed pytest but seals no {side}-*.stdout run"
                )
    return findings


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
    raw_entries = manifest.get("artifacts", [])
    entries = [e for e in raw_entries if isinstance(e, dict) and "path" in e]
    if len(entries) != len(raw_entries):
        findings.append("a manifest artifact entry is not an object with a path")

    declared = manifest.get("artifact_count")
    if declared != len(entries):
        findings.append(f"manifest artifact_count {declared!r} != {len(entries)} listed artifacts")

    checked = 0
    listed: set[str] = set()
    for entry in entries:
        rel = entry.get("path")
        listed.add(str(rel))
        p, escape = _resolve_artifact(d, rel)
        if escape:
            findings.append(escape)
        if not p.is_file():
            findings.append(f"missing artifact {rel}")
            continue
        h = sha256_hex(p.read_bytes())
        checked += 1
        if h != entry.get("sha256"):
            findings.append(f"hash mismatch {rel}: {h} != {entry.get('sha256')}")

    # Unlisted files: `verify/bundle.py` has this check; the job verifier did not.
    # They are reported but not fatal — a post-seal recovery note or boundary record
    # is legitimately written after the manifest and cannot change the verdict.
    unlisted: list[str] = []
    for p in sorted(d.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(d).as_posix()
        if rel not in listed and rel not in (MANIFEST, HASHES):
            unlisted.append(rel)

    m = dict(manifest)
    stored_manifest_hash = m.pop("manifest_sha256", None)
    recomputed_manifest = sha256_hex(json.dumps(m, indent=2, sort_keys=True).encode())
    if stored_manifest_hash != recomputed_manifest:
        findings.append("manifest self-hash mismatch (manifest was edited)")

    findings.extend(_check_hash_listing(d, entries, manifest))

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
            findings.extend(_check_result_consistency(d, res))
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
        unlisted=unlisted,
    )
