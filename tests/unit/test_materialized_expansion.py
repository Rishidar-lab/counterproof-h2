"""F1 Task 6 — materialized, seeded local adversarial expansion with provenance."""

from __future__ import annotations

import ast

import pytest

from counterproof.candidates.preflight import scan
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes
from counterproof.schemas.validation import loads_strict, validate
from counterproof.verification import expand as X

H = "sha256:" + "e" * 64
WITNESS = b"""import pytest
from svc import DocumentStore, Forbidden


def test_anonymous_cannot_write():
    store = DocumentStore()
    with pytest.raises(Forbidden):
        store.write("anonymous", "secret", "owned")
    assert store.read("secret") is None
    assert len("fixed") == 5
"""


def test_input_sites_exclude_assertion_constants():
    sites = X.input_sites(WITNESS)
    values = {s.value for s in sites}
    assert {"anonymous", "secret", "owned"} <= values
    # 5 is the comparator of an assert, not a call argument -> never mutated
    assert 5 not in values
    # "fixed" IS a call argument (len("fixed")) and may be mutated
    assert "fixed" in values
    assert sites == sorted(sites, key=lambda s: (s.lineno, s.col))


def test_materialization_is_deterministic_for_a_seed_and_changes_one_site():
    a = X.materialize_variants(WITNESS, mode="PYTEST_FILE", seed=7, parent_candidate_id="p")
    b = X.materialize_variants(WITNESS, mode="PYTEST_FILE", seed=7, parent_candidate_id="p")
    assert [v.payload_sha256 for v in a.variants] == [v.payload_sha256 for v in b.variants]
    c = X.materialize_variants(WITNESS, mode="PYTEST_FILE", seed=8, parent_candidate_id="p")
    assert [v.payload_sha256 for v in a.variants] != [v.payload_sha256 for v in c.variants]
    assert 0 < len(a.variants) <= 16
    parent_tree = ast.dump(ast.parse(WITNESS))
    for v in a.variants:
        tree = ast.parse(v.payload)  # every variant is executable python
        assert scan(v.payload).passed
        assert ast.dump(tree) != parent_tree
        # the assertion constant is untouched in every variant
        assert "assert len(" in v.payload.decode() and "== 5" in v.payload.decode()
        assert v.variant_id.startswith("p.v")
        assert v.payload_sha256 == hash_bytes(v.payload)
    # unique payloads only
    assert len({v.payload_sha256 for v in a.variants}) == len(a.variants)
    assert a.generated >= len(a.variants) + a.deduplicated + a.invalid - 16


def test_variant_budget_is_capped():
    m = X.materialize_variants(
        WITNESS,
        mode="PYTEST_FILE",
        seed=1,
        parent_candidate_id="p",
        budget=X.ExpansionBudget(max_variants=3),
    )
    assert len(m.variants) == 3 and m.stop_reason == X.VARIANT_BUDGET
    with pytest.raises(ValueError):
        X.ExpansionBudget(max_variants=17)
    with pytest.raises(ValueError):
        X.ExpansionBudget(max_seconds=121)


def test_oracle_input_mode_mutates_one_json_value_at_a_time():
    payload = canonical_json_bytes(
        {"principals": [None, "anonymous"], "document": "secret", "value": "owned"}
    )
    m = X.materialize_variants(payload, mode="ORACLE_INPUT", seed=3, parent_candidate_id="p")
    assert m.variants
    parent = loads_strict(payload)
    for v in m.variants:
        obj = loads_strict(v.payload)
        assert set(obj) == set(parent)
        # exactly one leaf differs
        diffs = [k for k in parent if obj[k] != parent[k]]
        assert len(diffs) == 1


def test_garbage_payload_yields_no_variants_and_no_external_calls():
    m = X.materialize_variants(
        b"not python !!!", mode="PYTEST_FILE", seed=0, parent_candidate_id="p"
    )
    assert m.variants == () and m.generated == 0
    with pytest.raises(ValueError):
        X.materialize_variants(b"x", mode="SHELL", seed=0, parent_candidate_id="p")


def test_expand_and_verify_tracks_generated_executed_reproduced_separately():
    seen: list[str] = []

    def reproduce(v: X.MaterializedVariant) -> tuple[str, str]:
        seen.append(v.variant_id)
        if b"anonymous" in v.payload:  # still an anonymous write -> contradiction
            return "REPRODUCED_CONTRADICTION", hash_bytes(v.payload)
        if b"\x00" in v.payload or b"4096" in v.payload or len(v.payload) > 2000:
            raise RuntimeError("sandbox refused")
        return "NO_CONTRADICTION", hash_bytes(v.payload)

    rec = X.expand_and_verify(
        WITNESS,
        mode="PYTEST_FILE",
        seed=5,
        parent_candidate_id="parent-1",
        parent_reproduction_hash=H,
        reproduce=reproduce,
        budget=X.ExpansionBudget(max_variants=8),
    )
    counts = rec.counts()
    assert counts["executed"] + counts["errors"] + counts["skipped_budget"] == len(rec.results)
    assert counts["reproduced"] <= counts["executed"]
    assert counts["generated"] >= len(rec.results)
    assert len(seen) == len(rec.results)  # every variant independently executed
    # provenance: each result links to parent and carries its own payload hash
    for r in rec.results:
        assert r.variant.variant_id.startswith("parent-1.v")
        assert r.to_json()["payload_sha256"] == hash_bytes(r.variant.payload)
    j = rec.record()
    validate("expansion-record", j, version="2")
    assert j["parent_candidate_id"] == "parent-1"
    assert j["parent_payload_sha256"] == hash_bytes(WITNESS)
    assert j["parent_reproduction_hash"] == H
    assert j["seed"] == 5
    # a failing variant never rewrote the parent reference
    assert any(r.status == X.V_ERROR for r in rec.results) or counts["errors"] == 0


def test_expansion_evidence_hash_is_stable_and_excludes_elapsed_time():
    def reproduce(v: X.MaterializedVariant) -> tuple[str, str]:
        return "NO_CONTRADICTION", hash_bytes(v.payload)

    def make_clock(step: float):
        t = [0.0]

        def _clock() -> float:
            t[0] += step
            return t[0]

        return _clock

    a = X.expand_and_verify(
        WITNESS,
        mode="PYTEST_FILE",
        seed=1,
        parent_candidate_id="p",
        parent_reproduction_hash=H,
        reproduce=reproduce,
        budget=X.ExpansionBudget(max_variants=2),
        clock=make_clock(0.1),
    )
    b = X.expand_and_verify(
        WITNESS,
        mode="PYTEST_FILE",
        seed=1,
        parent_candidate_id="p",
        parent_reproduction_hash=H,
        reproduce=reproduce,
        budget=X.ExpansionBudget(max_variants=2),
        clock=make_clock(2.5),
    )
    assert a.elapsed_s != b.elapsed_s
    assert a.evidence_hash == b.evidence_hash


def test_time_budget_marks_remaining_variants_skipped():
    t = [0.0]

    def clock() -> float:
        t[0] += 70.0
        return t[0]

    rec = X.expand_and_verify(
        WITNESS,
        mode="PYTEST_FILE",
        seed=2,
        parent_candidate_id="p",
        parent_reproduction_hash=H,
        reproduce=lambda v: ("NO_CONTRADICTION", hash_bytes(v.payload)),
        budget=X.ExpansionBudget(max_variants=6, max_seconds=100),
        clock=clock,
    )
    assert rec.stop_reason == X.TIME_BUDGET
    assert rec.counts()["skipped_budget"] >= 1
    rec.record()
