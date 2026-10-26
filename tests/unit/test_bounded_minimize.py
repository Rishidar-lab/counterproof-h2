"""F1 Task 5 — bounded local counterexample minimization (ARCHITECTURE_SPEC §11)."""

from __future__ import annotations

import pytest

from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes
from counterproof.schemas.validation import validate
from counterproof.verification import minimize as M

H = "sha256:" + "f" * 64

REDUCIBLE = (
    "\n".join([f"x{i} = {i}" for i in range(12)] + ["assert False  # MARKER"]) + "\n"
).encode()


def marker_oracle(counter: list[int] | None = None) -> M.BoundedOracle:
    def _o(payload: bytes) -> tuple[bool, str | None]:
        if counter is not None:
            counter.append(1)
        ok = b"MARKER" in payload
        return ok, (hash_bytes(payload) if ok else None)

    return _o


def mk(payload: bytes, oracle: M.BoundedOracle, **kw) -> M.BoundedMinimization:
    kw.setdefault("candidate_id", "cand-1")
    kw.setdefault("parent_reproduction_hash", H)
    return M.minimize_bounded(payload, oracle, **kw)


def test_reducible_candidate_is_reduced_confirmed_and_original_preserved():
    calls: list[int] = []
    res = mk(REDUCIBLE, marker_oracle(calls))
    assert res.accepted and res.confirmed
    assert res.minimized_payload is not None and b"MARKER" in res.minimized_payload
    assert res.unit_count(res.minimized_payload) < res.unit_count(REDUCIBLE)
    # original preserved verbatim, minimized form separate
    assert res.original_payload == REDUCIBLE
    assert res.original_sha256 == hash_bytes(REDUCIBLE)
    assert res.minimized_sha256 != res.original_sha256
    # the final confirmation is an explicit extra trial carrying the reproduction hash
    last = res.trials[-1]
    assert last.result == M.T_REPRODUCED and last.payload_sha256 == res.minimized_sha256
    assert res.confirmation_reproduction_hash == last.reproduction_hash
    assert res.stop_reason == M.ONE_MINIMAL
    assert len(calls) == res.trials_executed  # every oracle call is a recorded trial
    rec = res.record()
    validate("reduction-record", rec, version="2")
    assert rec["algorithm"] == "ddmin-lines"


def test_minimization_is_deterministic():
    a = mk(REDUCIBLE, marker_oracle())
    b = mk(REDUCIBLE, marker_oracle())
    assert a.evidence_hash == b.evidence_hash
    assert [t.payload_sha256 for t in a.trials] == [t.payload_sha256 for t in b.trials]


def test_irreducible_candidate_is_kept_as_is():
    payload = b"def test_x():\n    assert False  # MARKER\n"
    res = mk(payload, marker_oracle())
    assert res.accepted is False and res.minimized_payload is None
    assert res.stop_reason == M.NO_REDUCTION
    assert res.original_payload == payload
    res.record()


def test_invalid_reductions_are_counted_and_never_executed():
    # every single-line subset of this witness fails to parse or loses the marker
    payload = b"def test_x():\n    assert False  # MARKER\n"
    calls: list[int] = []
    res = mk(payload, marker_oracle(calls))
    assert res.invalid_trials >= 1
    assert len(calls) == res.trials_executed  # invalid subsets never reached the oracle
    assert all(t.result != M.T_INVALID for t in res.trials)


def test_preflight_failing_reduction_is_invalid():
    # a reduction that drops the guard line would leave a forbidden construct alone
    payload = b"import os\nx = 1\nassert False  # MARKER\n"

    def oracle(p: bytes) -> tuple[bool, str | None]:
        return b"MARKER" in p, H

    res = mk(payload, oracle)
    assert res.minimized_payload is not None
    assert b"import os" not in res.minimized_payload or res.accepted is False
    # the default validator (parse + preflight) would reject e.g. "os.system" alone
    assert M.default_validator(b"import subprocess\n") is False
    assert M.default_validator(b"") is False
    assert M.default_validator(b"x = (\n") is False


def test_trial_budget_is_enforced_and_recorded():
    budget = M.ReductionBudget(max_trials=2, max_seconds=120)
    res = mk(REDUCIBLE, marker_oracle(), budget=budget)
    assert res.trials_executed <= 2 + 1  # trials + one final confirmation
    executed_before_confirmation = [
        t for t in res.trials if t.result in (M.T_REPRODUCED, M.T_NOT_REPRODUCED)
    ]
    assert len(executed_before_confirmation) <= 3
    assert res.stop_reason in (M.TRIAL_BUDGET, M.ONE_MINIMAL)
    if res.stop_reason == M.TRIAL_BUDGET:
        # budget hit: whatever was confirmed so far is still confirmed by a final run
        assert res.confirmed is res.accepted
    res.record()


def test_zero_trial_budget_executes_nothing_and_keeps_original():
    res = mk(REDUCIBLE, marker_oracle(), budget=M.ReductionBudget(max_trials=0))
    assert res.trials_executed == 0
    assert res.accepted is False and res.minimized_payload is None
    assert res.stop_reason == M.TRIAL_BUDGET


def test_time_budget_is_enforced_with_injected_clock():
    t = [0.0]

    def clock() -> float:
        t[0] += 50.0  # every tick costs 50 "seconds"
        return t[0]

    res = mk(REDUCIBLE, marker_oracle(), budget=M.ReductionBudget(max_seconds=100), clock=clock)
    assert res.stop_reason == M.TIME_BUDGET
    # two trials fit inside the budget; the one final confirmation is outside it by contract
    search_trials = [t for t in res.trials if t.payload_sha256 != res.minimized_sha256]
    assert len(search_trials) <= 2
    assert res.trials_executed <= 3
    assert res.elapsed_s > 0
    res.record()


def test_budget_bounds_are_capped_by_the_architecture():
    with pytest.raises(ValueError):
        M.ReductionBudget(max_trials=33)
    with pytest.raises(ValueError):
        M.ReductionBudget(max_seconds=121)


def test_minimized_form_that_fails_final_confirmation_is_not_accepted():
    answered: set[str] = set()

    def drifting(payload: bytes) -> tuple[bool, str | None]:
        # The reproduction relationship changes under us: a payload that reproduced
        # once no longer reproduces when re-run (the final confirmation re-runs the
        # minimized payload, which was already tried as a search trial).
        h = hash_bytes(payload)
        if h in answered:
            return False, None
        answered.add(h)
        ok = b"MARKER" in payload
        return ok, (h if ok else None)

    res = mk(REDUCIBLE, drifting)
    assert res.accepted is False
    assert res.stop_reason == M.CONFIRMATION_FAILED
    assert res.original_payload == REDUCIBLE  # original evidence untouched
    assert res.minimized_payload is not None and res.confirmed is False
    assert res.confirmation_reproduction_hash is None
    assert res.trials[-1].result == M.T_NOT_REPRODUCED
    res.record()


def test_contradictory_oracle_answer_for_same_payload_aborts_as_oracle_changed():
    answers = {"n": 0}

    def drifting(payload: bytes) -> tuple[bool, str | None]:
        answers["n"] += 1
        # alternate answers so a re-tried identical subset contradicts the first answer
        ok = (b"MARKER" in payload) and (answers["n"] % 2 == 1)
        return ok, hash_bytes(payload) if ok else None

    # Make ddmin re-propose identical subsets: a short payload where the same
    # complement recurs after a granularity change.
    payload = b"a = 1\nb = 2\nassert False  # MARKER\n"
    res = mk(payload, drifting)
    assert res.accepted is False
    assert res.stop_reason in (M.ORACLE_CHANGED, M.CONFIRMATION_FAILED, M.NO_REDUCTION)
    assert res.original_payload == payload


def test_oracle_exception_is_an_error_trial_not_a_crash():
    def boom(payload: bytes) -> tuple[bool, str | None]:
        raise RuntimeError("sandbox down")

    res = mk(REDUCIBLE, boom)
    assert res.accepted is False
    assert all(t.result == M.T_ERROR for t in res.trials)
    assert res.stop_reason in (M.NO_REDUCTION, M.TRIAL_BUDGET)


def test_json_reducer_removes_list_items_and_optional_keys_only():
    payload = canonical_json_bytes(
        {"principals": [None, "anonymous", "unknown"], "document": "d", "value": "v", "note": "x"}
    )
    required = frozenset({"principals", "document", "value"})
    units, assemble = M.make_json_reducer(payload, required_keys=required)
    toks = units(payload)
    assert toks == ["key:note", "item:principals:0", "item:principals:1", "item:principals:2"]
    kept = assemble(["item:principals:1"])
    assert kept == canonical_json_bytes(
        {"principals": ["anonymous"], "document": "d", "value": "v"}
    )
    assert M.json_validator(required)(kept) is True
    assert M.json_validator(required)(b'{"principals": []}') is False

    def oracle(p: bytes) -> tuple[bool, str | None]:
        return b"anonymous" in p, hash_bytes(p)

    res = M.minimize_bounded(
        payload,
        oracle,
        candidate_id="c",
        parent_reproduction_hash=H,
        units=units,
        assemble=assemble,
        validator=M.json_validator(required),
    )
    assert res.accepted
    assert res.minimized_payload == canonical_json_bytes(
        {"principals": ["anonymous"], "document": "d", "value": "v"}
    )
    assert res.record()["original_size_units"] == 4
