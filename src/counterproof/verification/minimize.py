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
from collections.abc import Callable
from dataclasses import dataclass

# Oracle: given a candidate witness (bytes), return True iff it still reproduces
# BASE=PASS / HEAD=FAIL. The oracle owns all execution; the minimizer never runs
# untrusted code itself.
Oracle = Callable[[bytes], bool]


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
