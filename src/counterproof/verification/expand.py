"""Local adversarial expansion (Phase 3D).

One paid claim can seed many FREE local probes. Given the literal string/int/list
values a reproduced counterexample used, derive nearby adversarial variants
(boundary, off-by-one, empty, whitespace, None, Unicode, very long, duplicated,
reordered, cased, …). The generator is deterministic and seeded; the seed is
recorded. It uses NO external/paid model.

This module only PROPOSES variant values. Executing them (as derived local tests)
is the caller's job, inside the sandbox — a variant is admissible evidence only if
it reproduces locally, exactly like a purchased claim.
"""

from __future__ import annotations

import ast
import random
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Variant:
    kind: str  # e.g. "boundary", "off_by_one", "empty", "unicode"
    origin_value: Any  # the seed literal this was derived from
    value: Any


def _int_variants(v: int) -> list[Variant]:
    out = [
        Variant("off_by_one", v, v + 1),
        Variant("off_by_one", v, v - 1),
        Variant("zero", v, 0),
        Variant("negative", v, -abs(v) - 1),
        Variant("boundary_i32", v, 2**31 - 1),
        Variant("boundary_i64", v, 2**63 - 1),
        Variant("boundary_neg", v, -(2**31)),
    ]
    return out


def _str_variants(v: str) -> list[Variant]:
    return [
        Variant("empty", v, ""),
        Variant("whitespace", v, "   "),
        Variant("leading_trailing_ws", v, f"  {v}  "),
        Variant("newline", v, f"{v}\n"),
        Variant("upper", v, v.upper()),
        Variant("lower", v, v.lower()),
        Variant("unicode", v, f"{v}​é\U0001f600"),
        Variant("very_long", v, v * 4096 if v else "A" * 4096),
        Variant("null_byte", v, f"{v}\x00"),
        Variant("duplicated", v, v + v),
    ]


def _list_variants(v: list[Any]) -> list[Variant]:
    out: list[Variant] = [Variant("empty", v, [])]
    if v:
        out.append(Variant("duplicated", v, v + v))
        out.append(Variant("reversed", v, list(reversed(v))))
        out.append(Variant("single", v, [v[0]]))
    return out


def literals_in(payload: bytes) -> list[Any]:
    """Extract literal int/str/list constants from a pytest witness via AST."""
    try:
        tree = ast.parse(payload)
    except SyntaxError:
        return []
    found: list[Any] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, int | str)
            and not isinstance(node.value, bool)
        ):
            found.append(node.value)
        elif isinstance(node, ast.List):
            try:
                found.append(ast.literal_eval(node))
            except (ValueError, SyntaxError):
                pass
    return found


@dataclass(frozen=True)
class ExpansionResult:
    seed: int
    paid_claims: int
    derived_local_cases: int
    variants: list[Variant] = field(default_factory=list)

    def intelligence_amplification(self) -> float:
        return self.derived_local_cases / self.paid_claims if self.paid_claims else 0.0


def expand(
    payload: bytes, *, seed: int = 0, max_variants: int = 64, paid_claims: int = 1
) -> ExpansionResult:
    """Deterministically derive adversarial variants from a witness's literals."""
    rng = random.Random(seed)
    variants: list[Variant] = []
    for lit in literals_in(payload):
        if isinstance(lit, bool):
            continue
        if isinstance(lit, int):
            variants.extend(_int_variants(lit))
        elif isinstance(lit, str):
            variants.extend(_str_variants(lit))
        elif isinstance(lit, list):
            variants.extend(_list_variants(lit))
    # Deterministic shuffle + cap, so a recorded seed fully reproduces the set.
    rng.shuffle(variants)
    variants = variants[:max_variants]
    return ExpansionResult(
        seed=seed,
        paid_claims=paid_claims,
        derived_local_cases=len(variants),
        variants=variants,
    )
