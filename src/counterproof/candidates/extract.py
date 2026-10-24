"""Extract a Candidate from a mock fixture (spec §8).

A fixture is a JSON descriptor plus a sibling pytest payload file. The payload
bytes are read raw and hashed; nothing about them is normalized.
"""

from __future__ import annotations

import json
from pathlib import Path

from counterproof.candidates.model import Candidate
from counterproof.evidence.hashing import hash_bytes

MEDIA_TYPE = "text/x-python"


class FixtureError(ValueError):
    pass


def extract_from_fixture(fixture_path: str | Path) -> Candidate:
    fp = Path(fixture_path)
    with open(fp, encoding="utf-8") as fh:
        desc = json.load(fh)

    for key in (
        "candidate_id",
        "claimed_property",
        "payload_file",
        "expected_behavior",
        "target_scope",
    ):
        if key not in desc:
            raise FixtureError(f"fixture {fp} missing key: {key}")

    payload_path = (fp.parent / desc["payload_file"]).resolve()
    if not payload_path.is_file():
        raise FixtureError(f"payload file not found: {payload_path}")
    payload_bytes = payload_path.read_bytes()

    # Phase 1: force the mock adapter and clearly-synthetic, receipt-free source.
    src = desc.get("source", {})
    source = {
        "purchase_id": str(src.get("purchase_id", f"mock-purchase-{desc['candidate_id']}")),
        "attempt_id": src.get("attempt_id"),
        "provider_label": str(src.get("provider_label", "mock-provider")),
        "provider_diverse": bool(src.get("provider_diverse", True)),
        "synthetic": True,
        "receipt": None,
    }

    return Candidate(
        candidate_id=str(desc["candidate_id"]),
        adapter="mock",
        source=source,
        extraction={"method": "fixture", "source_fixture": str(fp)},
        claimed_property={
            "ref": str(desc["claimed_property"]["ref"]),
            "kind": str(desc["claimed_property"]["kind"]),
        },
        artifact_type=str(desc.get("artifact_type", "PYTEST_FILE")),
        payload_meta={
            "filename": payload_path.name,
            "media_type": MEDIA_TYPE,
            "size": len(payload_bytes),
            "bytes_hash": hash_bytes(payload_bytes),
        },
        expected_behavior={
            "on_base": str(desc["expected_behavior"]["on_base"]),
            "on_head": str(desc["expected_behavior"]["on_head"]),
        },
        target_scope={
            "test_nodeids": list(desc["target_scope"].get("test_nodeids", [])),
            "touches_paths": list(desc["target_scope"].get("touches_paths", [])),
        },
        payload_bytes=payload_bytes,
    )
