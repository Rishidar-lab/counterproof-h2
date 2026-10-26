"""Counterexample minimization via ddmin (Phase 3C).

Given an oversized reproduction that satisfies BASE=PASS / HEAD=FAIL, reduce it to
the smallest witness that still preserves that differential. The reduction is a
deterministic delta-debugging (ddmin) over a sequence of removable units
(statement lines, by default). It performs NO blind source surgery: a candidate
reduction is kept only if it still parses AND a caller-supplied oracle confirms
it still reproduces the contradiction.
"""

from __future__ import annotations

import ast
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.schemas.validation import validate

# Oracle: given a candidate witness (bytes), return True iff it still reproduces
# BASE=PASS / HEAD=FAIL. The oracle owns all execution; the minimizer never runs
# untrusted code itself.
Oracle = Callable[[bytes], bool]

# V2 bounded oracle (F1 Task 5): returns (still_reproduces_same_relationship,
# evidence hash of the reproduction that established it, or None). Raising is
# allowed and is recorded as an ERROR trial.
BoundedOracle = Callable[[bytes], tuple[bool, str | None]]
# Validator: a candidate reduction is only worth executing if it is a valid
# candidate at all (parses, passes preflight). Invalid reductions are counted,
# never executed, never accepted.
Validator = Callable[[bytes], bool]

SCHEMA_ID = "cp-reduction-record-v2"
ALGORITHM = "ddmin-lines"
ALGORITHM_VERSION = "1"
MAX_TRIALS_CAP = 32
MAX_SECONDS_CAP = 120.0

# trial results
T_REPRODUCED = "REPRODUCED"
T_NOT_REPRODUCED = "NOT_REPRODUCED"
T_INVALID = "INVALID"
T_ERROR = "ERROR"

# stop reasons
ONE_MINIMAL = "ONE_MINIMAL"
NO_REDUCTION = "NO_REDUCTION"
TRIAL_BUDGET = "TRIAL_BUDGET"
TIME_BUDGET = "TIME_BUDGET"
ORIGINAL_NOT_REPRODUCED = "ORIGINAL_NOT_REPRODUCED"
CONFIRMATION_FAILED = "CONFIRMATION_FAILED"
ORACLE_CHANGED = "ORACLE_CHANGED"


@dataclass(frozen=True)
class MinimizationResult:
    original_size: int  # units (lines) in the original witness
    minimal_size: int
    reduction_ratio: float  # 1 - minimal/original
    reproduction_count: int  # number of oracle calls
    minimal_witness: bytes
    original_sha256: str
    minimal_sha256: str


def _units(payload: bytes) -> list[str]:
    text = payload.decode("utf-8", "replace")
    return text.splitlines()


def _assemble(units: list[str]) -> bytes:
    return ("\n".join(units) + "\n").encode("utf-8")


def _parses(units: list[str]) -> bool:
    try:
        ast.parse(_assemble(units))
        return True
    except SyntaxError:
        return False


def ddmin(payload: bytes, oracle: Oracle) -> MinimizationResult:
    """Deterministic ddmin over lines; keeps only parseable, still-reproducing subsets."""
    from counterproof.evidence.hashing import hash_bytes

    units = _units(payload)
    original_size = len(units)
    calls = 0

    def still_reproduces(candidate: list[str]) -> bool:
        nonlocal calls
        if not candidate or not _parses(candidate):
            return False
        calls += 1
        return oracle(_assemble(candidate))

    # Confirm the full witness reproduces before reducing; if not, return it as-is.
    if not still_reproduces(units):
        data = _assemble(units)
        h = hash_bytes(data)
        return MinimizationResult(original_size, original_size, 0.0, calls, data, h, h)

    current = units
    n = 2
    while len(current) >= 2:
        chunk = max(1, len(current) // n)
        subsets = [current[i : i + chunk] for i in range(0, len(current), chunk)]
        reduced = False
        # try removing each complement (ddmin "increase granularity" strategy)
        for i in range(len(subsets)):
            complement = [u for j, s in enumerate(subsets) if j != i for u in s]
            if complement and still_reproduces(complement):
                current = complement
                n = max(n - 1, 2)
                reduced = True
                break
        if not reduced:
            if n >= len(current):
                break
            n = min(len(current), n * 2)

    data = _assemble(current)
    minimal_size = len(current)
    ratio = 0.0 if original_size == 0 else 1.0 - (minimal_size / original_size)
    return MinimizationResult(
        original_size=original_size,
        minimal_size=minimal_size,
        reduction_ratio=round(ratio, 4),
        reproduction_count=calls,
        minimal_witness=data,
        original_sha256=hash_bytes(payload),
        minimal_sha256=hash_bytes(data),
    )


# ====================================================================== V2
# Bounded, evidence-producing minimization (ARCHITECTURE_SPEC §11; F1 Task 5).


@dataclass(frozen=True)
class ReductionBudget:
    max_trials: int = MAX_TRIALS_CAP
    max_seconds: float = MAX_SECONDS_CAP

    def __post_init__(self) -> None:
        if not (0 <= self.max_trials <= MAX_TRIALS_CAP):
            raise ValueError(f"max_trials must be within [0, {MAX_TRIALS_CAP}]")
        if not (0 <= self.max_seconds <= MAX_SECONDS_CAP):
            raise ValueError(f"max_seconds must be within [0, {MAX_SECONDS_CAP}]")


@dataclass(frozen=True)
class Trial:
    index: int
    payload_sha256: str
    size_units: int
    result: str
    reproduction_hash: str | None

    def to_json(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "payload_sha256": self.payload_sha256,
            "size_units": self.size_units,
            "result": self.result,
            "reproduction_hash": self.reproduction_hash,
        }


@dataclass(frozen=True)
class BoundedMinimization:
    """Original witness is ALWAYS preserved; the minimized form is separate and
    is ``accepted`` only after an explicit final confirmation reproduced it."""

    candidate_id: str
    parent_reproduction_hash: str
    original_payload: bytes
    budget: ReductionBudget
    trials: tuple[Trial, ...]
    invalid_trials: int
    elapsed_s: float
    stop_reason: str
    minimized_payload: bytes | None
    confirmed: bool
    confirmation_reproduction_hash: str | None
    accepted: bool
    unit_count: Callable[[bytes], int] = field(default=lambda b: len(_units(b)), repr=False)

    @property
    def original_sha256(self) -> str:
        return hash_bytes(self.original_payload)

    @property
    def minimized_sha256(self) -> str | None:
        return hash_bytes(self.minimized_payload) if self.minimized_payload is not None else None

    @property
    def trials_executed(self) -> int:
        return sum(1 for t in self.trials if t.result != T_INVALID)

    def _view(self) -> dict[str, Any]:
        return {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "candidate_id": self.candidate_id,
            "parent_reproduction_hash": self.parent_reproduction_hash,
            "original_sha256": self.original_sha256,
            "original_size_units": self.unit_count(self.original_payload),
            "algorithm": ALGORITHM,
            "algorithm_version": ALGORITHM_VERSION,
            "budget": {
                "max_trials": self.budget.max_trials,
                "max_seconds": self.budget.max_seconds,
            },
            "trials": [t.to_json() for t in self.trials],
            "trials_executed": self.trials_executed,
            "invalid_trials": self.invalid_trials,
            "stop_reason": self.stop_reason,
            "minimized_sha256": self.minimized_sha256,
            "minimized_size_units": (
                self.unit_count(self.minimized_payload)
                if self.minimized_payload is not None
                else None
            ),
            "confirmed": self.confirmed,
            "confirmation_reproduction_hash": self.confirmation_reproduction_hash,
            "accepted": self.accepted,
        }

    @property
    def evidence_hash(self) -> str:
        return hash_json(self._view())  # elapsed time deliberately excluded

    def record(self) -> dict[str, Any]:
        rec = self._view()
        rec["elapsed_s"] = round(self.elapsed_s, 4)
        rec["evidence_hash"] = self.evidence_hash
        validate("reduction-record", rec, version="2")
        return rec


def default_validator(payload: bytes) -> bool:
    """A reduction is a valid candidate iff it is non-empty, parses and passes preflight."""
    if not payload.strip():
        return False
    try:
        ast.parse(payload)
    except SyntaxError:
        return False
    return preflight_scan(payload).passed


class _BudgetExhausted(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class _OracleChanged(Exception):
    pass


def minimize_bounded(
    payload: bytes,
    oracle: BoundedOracle,
    *,
    candidate_id: str,
    parent_reproduction_hash: str,
    budget: ReductionBudget | None = None,
    validator: Validator = default_validator,
    clock: Callable[[], float] = time.monotonic,
    units: Callable[[bytes], list[str]] | None = None,
    assemble: Callable[[list[str]], bytes] | None = None,
) -> BoundedMinimization:
    """Bounded ddmin over removable units with an explicit trial/time budget.

    * every executed trial is recorded with its payload hash and result;
    * invalid reductions are counted and never executed;
    * the search stops at the budget, recording which bound was hit;
    * a smaller form is accepted ONLY after one final confirmation reproduces it;
    * a contradictory oracle answer for a payload already tried (the reproduction
      relationship changed under us) aborts with ``ORACLE_CHANGED``;
    * the original witness is preserved unconditionally.
    """
    budget = budget or ReductionBudget()
    split = units or _units
    join = assemble or _assemble
    start = clock()
    trials: list[Trial] = []
    invalid = 0
    seen: dict[str, bool] = {}

    def count_units(data: bytes) -> int:
        return len(split(data))

    def elapsed() -> float:
        return max(0.0, clock() - start)

    def try_candidate(candidate_units: list[str]) -> bool:
        nonlocal invalid
        data = join(candidate_units)
        digest = hash_bytes(data)
        if not candidate_units or not validator(data):
            invalid += 1
            return False
        if len(trials) >= budget.max_trials:
            raise _BudgetExhausted(TRIAL_BUDGET)
        if elapsed() > budget.max_seconds:
            raise _BudgetExhausted(TIME_BUDGET)
        try:
            ok, rh = oracle(data)
            result = T_REPRODUCED if ok else T_NOT_REPRODUCED
        except Exception:
            ok, rh, result = False, None, T_ERROR
        if digest in seen and seen[digest] != ok:
            trials.append(Trial(len(trials), digest, len(candidate_units), result, rh))
            raise _OracleChanged()
        seen[digest] = ok
        trials.append(Trial(len(trials), digest, len(candidate_units), result, rh))
        return ok

    original_units = split(payload)
    current = list(original_units)
    stop = ONE_MINIMAL
    try:
        n = 2
        while len(current) >= 2:
            chunk = max(1, len(current) // n)
            subsets = [current[i : i + chunk] for i in range(0, len(current), chunk)]
            reduced = False
            for i in range(len(subsets)):
                complement = [u for j, s in enumerate(subsets) if j != i for u in s]
                if complement and try_candidate(complement):
                    current = complement
                    n = max(n - 1, 2)
                    reduced = True
                    break
            if not reduced:
                if n >= len(current):
                    break
                n = min(len(current), n * 2)
    except _BudgetExhausted as exc:
        stop = exc.reason
    except _OracleChanged:
        return BoundedMinimization(
            candidate_id=candidate_id,
            parent_reproduction_hash=parent_reproduction_hash,
            original_payload=payload,
            budget=budget,
            trials=tuple(trials),
            invalid_trials=invalid,
            elapsed_s=elapsed(),
            stop_reason=ORACLE_CHANGED,
            minimized_payload=None,
            confirmed=False,
            confirmation_reproduction_hash=None,
            accepted=False,
            unit_count=count_units,
        )

    minimized = join(current)
    if current == list(original_units) or hash_bytes(minimized) == hash_bytes(payload):
        return BoundedMinimization(
            candidate_id=candidate_id,
            parent_reproduction_hash=parent_reproduction_hash,
            original_payload=payload,
            budget=budget,
            trials=tuple(trials),
            invalid_trials=invalid,
            elapsed_s=elapsed(),
            stop_reason=NO_REDUCTION if stop == ONE_MINIMAL else stop,
            minimized_payload=None,
            confirmed=False,
            confirmation_reproduction_hash=None,
            accepted=False,
            unit_count=count_units,
        )

    # One final confirmation (outside the trial budget by contract).
    try:
        ok, rh = oracle(minimized)
        result = T_REPRODUCED if ok else T_NOT_REPRODUCED
    except Exception:
        ok, rh, result = False, None, T_ERROR
    trials.append(Trial(len(trials), hash_bytes(minimized), len(current), result, rh))
    return BoundedMinimization(
        candidate_id=candidate_id,
        parent_reproduction_hash=parent_reproduction_hash,
        original_payload=payload,
        budget=budget,
        trials=tuple(trials),
        invalid_trials=invalid,
        elapsed_s=elapsed(),
        stop_reason=stop if ok else CONFIRMATION_FAILED,
        minimized_payload=minimized,
        confirmed=ok,
        confirmation_reproduction_hash=rh if ok else None,
        accepted=ok,
        unit_count=count_units,
    )


# ------------------------------------------------- structured-input reducer
# For ORACLE_INPUT witnesses the units are not lines but removable elements of
# the structured input (ARCHITECTURE_SPEC §11): optional top-level keys and
# elements of top-level lists, in a deterministic order. The trusted assertion
# lives in the oracle, not in the input, so it can never be minimized away.


def make_json_reducer(
    payload: bytes, *, required_keys: frozenset[str]
) -> tuple[Callable[[bytes], list[str]], Callable[[list[str]], bytes]]:
    """Return (units, assemble) over the canonical JSON input in ``payload``."""
    from counterproof.evidence.hashing import canonical_json_bytes
    from counterproof.schemas.validation import loads_strict

    obj = loads_strict(payload)
    if not isinstance(obj, dict):
        raise ValueError("structured input must be a JSON object")
    tokens: list[str] = []
    for key in sorted(obj):
        if key not in required_keys:
            tokens.append(f"key:{key}")
        if isinstance(obj[key], list):
            for i in range(len(obj[key])):
                tokens.append(f"item:{key}:{i}")

    def units(_data: bytes) -> list[str]:
        return list(tokens)

    def assemble(kept: list[str]) -> bytes:
        kept_set = set(kept)
        out: dict[str, Any] = {}
        for key in sorted(obj):
            if key not in required_keys and f"key:{key}" not in kept_set:
                continue
            value = obj[key]
            if isinstance(value, list):
                value = [v for i, v in enumerate(value) if f"item:{key}:{i}" in kept_set]
            out[key] = value
        return canonical_json_bytes(out)

    return units, assemble


def json_validator(required_keys: frozenset[str]) -> Validator:
    """Validity for a reduced structured input: strict JSON object with required keys."""
    from counterproof.schemas.validation import StrictJSONError, loads_strict

    def _valid(data: bytes) -> bool:
        try:
            obj = loads_strict(data)
        except StrictJSONError:
            return False
        return isinstance(obj, dict) and required_keys <= set(obj)

    return _valid
