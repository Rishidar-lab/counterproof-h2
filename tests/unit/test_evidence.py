"""Artifact writing, the evidence index, and archive safety (spec §16-§18)."""

from __future__ import annotations

import io
import json
import tarfile

import pytest

from counterproof.evidence.bundle import UnsafeArchive, bundle_name, safe_extract, write_bundle
from counterproof.evidence.hashing import hash_bytes, hash_file, hash_json
from counterproof.evidence.index import TRUSTED, UNTRUSTED, EvidenceIndexBuilder
from counterproof.evidence.writer import write_json_artifact, write_raw, write_text
from counterproof.schemas.validation import SchemaValidationError

H = "sha256:" + "0" * 64


# ---------------------------------------------------------------- writer


def test_json_artifacts_are_written_as_canonical_bytes(tmp_path):
    """A file's raw hash IS its canonical JSON hash — one unambiguous hash."""
    obj = {"b": 1, "a": {"z": 2, "y": 3}}
    p = tmp_path / "a.json"
    returned = write_json_artifact(p, None, obj)
    assert returned == hash_file(p) == hash_json(obj)
    assert p.read_bytes() == b'{"a":{"y":3,"z":2},"b":1}'


def test_writer_validates_before_writing(tmp_path):
    p = tmp_path / "bad.json"
    with pytest.raises(SchemaValidationError):
        write_json_artifact(p, "verdict", {"schema_version": "1"})
    assert not p.exists(), "an invalid artifact must never reach disk"


def test_write_raw_preserves_bytes_exactly(tmp_path):
    data = b"\x00\x01binary\xff\n\n"
    p = tmp_path / "sub" / "raw.bin"
    assert write_raw(p, data) == hash_bytes(data)
    assert p.read_bytes() == data


def test_write_text_is_utf8(tmp_path):
    p = tmp_path / "t.txt"
    assert write_text(p, "héllo") == hash_bytes("héllo".encode())


# ----------------------------------------------------------------- index


def test_index_sorts_entries_and_counts_trust():
    b = EvidenceIndexBuilder()
    b.add("z.json", type="t", schema=None, hash=H, trust=UNTRUSTED, stage="logs")
    b.add("a.json", type="t", schema=None, hash=H, trust=TRUSTED, stage="identity")
    b.add("m.json", type="t", schema=None, hash=H, trust=UNTRUSTED, stage="reproduction")
    index = b.build("cp-x")
    assert [e["path"] for e in index["entries"]] == ["a.json", "m.json", "z.json"]
    assert index["counts"] == {"trusted": 1, "untrusted": 2, "total": 3}


def test_index_rejects_unknown_trust_or_stage():
    b = EvidenceIndexBuilder()
    with pytest.raises(ValueError):
        b.add("a", type="t", schema=None, hash=H, trust="SORT_OF", stage="identity")
    with pytest.raises(ValueError):
        b.add("a", type="t", schema=None, hash=H, trust=TRUSTED, stage="vibes")


def test_index_is_schema_valid_and_hashable():
    b = EvidenceIndexBuilder()
    b.add("a", type="t", schema="run-manifest.schema.json", hash=H, trust=TRUSTED, stage="identity")
    index = b.build("cp-x")
    assert hash_json(index).startswith("sha256:")


# ---------------------------------------------------------------- bundle


def test_bundle_name_includes_run_id():
    assert bundle_name("cp-1") == "counterproof-evidence-cp-1.tar.gz"


def test_write_then_safe_extract_roundtrips(tmp_path):
    src = tmp_path / "out"
    (src / "nested").mkdir(parents=True)
    (src / "A.json").write_bytes(b'{"a":1}')
    (src / "nested" / "b.txt").write_bytes(b"hello")
    bundle = write_bundle(src, tmp_path / "b.tar.gz")

    dest = tmp_path / "x"
    names = safe_extract(bundle, dest)
    assert set(names) == {"A.json", "nested/b.txt"}
    assert (dest / "nested" / "b.txt").read_bytes() == b"hello"


def _tar_with(tmp_path, build) -> str:
    path = tmp_path / "evil.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        build(tar)
    return str(path)


def _add_bytes(tar, name, data=b"x", **kw):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    for k, v in kw.items():
        setattr(info, k, v)
    tar.addfile(info, io.BytesIO(data))


def test_absolute_path_member_is_rejected(tmp_path):
    bundle = _tar_with(tmp_path, lambda t: _add_bytes(t, "/etc/passwd"))
    with pytest.raises(UnsafeArchive, match="absolute path"):
        safe_extract(bundle, tmp_path / "d")


def test_path_traversal_member_is_rejected(tmp_path):
    bundle = _tar_with(tmp_path, lambda t: _add_bytes(t, "../../escaped.txt"))
    with pytest.raises(UnsafeArchive, match="traversal"):
        safe_extract(bundle, tmp_path / "d")


def test_nested_traversal_member_is_rejected(tmp_path):
    bundle = _tar_with(tmp_path, lambda t: _add_bytes(t, "a/b/../../../out.txt"))
    with pytest.raises(UnsafeArchive, match="traversal"):
        safe_extract(bundle, tmp_path / "d")


def test_symlink_member_is_rejected(tmp_path):
    def build(tar):
        info = tarfile.TarInfo("link")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        tar.addfile(info)

    with pytest.raises(UnsafeArchive, match="link member"):
        safe_extract(_tar_with(tmp_path, build), tmp_path / "d")


def test_hardlink_member_is_rejected(tmp_path):
    def build(tar):
        _add_bytes(tar, "real.txt")
        info = tarfile.TarInfo("hard")
        info.type = tarfile.LNKTYPE
        info.linkname = "real.txt"
        tar.addfile(info)

    with pytest.raises(UnsafeArchive, match="link member"):
        safe_extract(_tar_with(tmp_path, build), tmp_path / "d")


def test_device_member_is_rejected(tmp_path):
    def build(tar):
        info = tarfile.TarInfo("dev")
        info.type = tarfile.CHRTYPE
        info.devmajor, info.devminor = 1, 3
        tar.addfile(info)

    with pytest.raises(UnsafeArchive, match="non-regular"):
        safe_extract(_tar_with(tmp_path, build), tmp_path / "d")


def test_extraction_does_not_write_outside_destination(tmp_path):
    bundle = _tar_with(tmp_path, lambda t: _add_bytes(t, "../sneaky.txt"))
    dest = tmp_path / "dest"
    with pytest.raises(UnsafeArchive):
        safe_extract(bundle, dest)
    assert not (tmp_path / "sneaky.txt").exists()


def test_json_in_bundle_survives_roundtrip_bitwise(tmp_path):
    src = tmp_path / "out"
    src.mkdir()
    obj = {"x": [1, 2, 3], "y": "ü"}
    h = write_json_artifact(src / "a.json", None, obj)
    bundle = write_bundle(src, tmp_path / "b.tar.gz")
    dest = tmp_path / "d"
    safe_extract(bundle, dest)
    assert hash_file(dest / "a.json") == h
    assert json.loads((dest / "a.json").read_text()) == obj
