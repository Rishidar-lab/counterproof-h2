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
import copy
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from counterproof.candidates.preflight import scan as preflight_scan
from counterproof.evidence.hashing import canonical_json_bytes, hash_bytes, hash_json
from counterproof.schemas.validation import StrictJSONError, loads_strict, validate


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


# ====================================================================== V2
# Materialized, seeded, bounded expansion with provenance (ARCHITECTURE_SPEC §11;
# F1 Task 6). A list of variant VALUES is not a test; each variant below is a
# concrete executable input (new pytest bytes, or a new canonical oracle input)
# that changes exactly ONE input site of its parent and never an assertion.

SCHEMA_ID = "cp-expansion-record-v2"
GENERATOR_VERSION = "1"
MAX_VARIANTS_CAP = 16
MAX_SECONDS_CAP = 120.0

MODE_PYTEST_FILE = "PYTEST_FILE"
MODE_ORACLE_INPUT = "ORACLE_INPUT"

# variant statuses
V_EXECUTED = "EXECUTED"
V_REPRODUCED = "REPRODUCED"
V_INVALID = "INVALID"
V_DEDUPLICATED = "DEDUPLICATED"
V_ERROR = "ERROR"
V_SKIPPED_BUDGET = "SKIPPED_BUDGET"

# stop reasons
EXHAUSTED = "EXHAUSTED"
VARIANT_BUDGET = "VARIANT_BUDGET"
TIME_BUDGET = "TIME_BUDGET"


@dataclass(frozen=True)
class ExpansionBudget:
    max_variants: int = MAX_VARIANTS_CAP
    max_seconds: float = MAX_SECONDS_CAP

    def __post_init__(self) -> None:
        if not (0 <= self.max_variants <= MAX_VARIANTS_CAP):
            raise ValueError(f"max_variants must be within [0, {MAX_VARIANTS_CAP}]")
        if not (0 <= self.max_seconds <= MAX_SECONDS_CAP):
            raise ValueError(f"max_seconds must be within [0, {MAX_SECONDS_CAP}]")


@dataclass(frozen=True)
class InputSite:
    """A literal that is an INPUT (argument to a call), not an assertion constant."""

    lineno: int
    col: int
    value: int | str


def _is_input_site(node: ast.AST, parents: dict[int, ast.AST]) -> bool:
    """True iff ``node`` sits (transitively) inside the args/keywords of a Call.

    Constants that are comparison operands of an ``assert`` and not call
    arguments are oracle/assertion constants and are never mutated.
    """
    cur = node
    while id(cur) in parents:
        par = parents[id(cur)]
        if isinstance(par, ast.Call) and cur is not par.func:
            return True
        if isinstance(par, ast.FunctionDef | ast.ClassDef | ast.Module):
            return False
        cur = par
    return False


def input_sites(payload: bytes) -> list[InputSite]:
    """Deterministically ordered (lineno, col) input literals of a pytest payload."""
    try:
        tree = ast.parse(payload)
    except SyntaxError:
        return []
    parents: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    sites: list[InputSite] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, int | str)
            and not isinstance(node.value, bool)
            and _is_input_site(node, parents)
        ):
            sites.append(InputSite(node.lineno, node.col_offset, node.value))
    sites.sort(key=lambda s: (s.lineno, s.col))
    return sites


def _json_sites(
    obj: Any, path: tuple[str | int, ...] = ()
) -> list[tuple[tuple[str | int, ...], Any]]:
    out: list[tuple[tuple[str | int, ...], Any]] = []
    if isinstance(obj, dict):
        for k in sorted(obj):
            out.extend(_json_sites(obj[k], path + (k,)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_json_sites(v, path + (i,)))
    elif isinstance(obj, int | str) and not isinstance(obj, bool):
        out.append((path, obj))
    return out


def _set_path(obj: Any, path: tuple[str | int, ...], value: Any) -> Any:
    new = copy.deepcopy(obj)
    cur = new
    for key in path[:-1]:
        cur = cur[key]
    cur[path[-1]] = value
    return new


class _ReplaceConstant(ast.NodeTransformer):
    def __init__(self, lineno: int, col: int, value: Any) -> None:
        self.lineno, self.col, self.value = lineno, col, value
        self.replaced = False

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if node.lineno == self.lineno and node.col_offset == self.col and not self.replaced:
            self.replaced = True
            return ast.copy_location(ast.Constant(value=self.value), node)
        return node


@dataclass(frozen=True)
class MaterializedVariant:
    variant_id: str
    kind: str
    lineno: int
    col: int
    payload: bytes
    origin_value: Any
    value: Any

    @property
    def payload_sha256(self) -> str:
        return hash_bytes(self.payload)


def _variant_id(parent_candidate_id: str, index: int, payload_sha256: str) -> str:
    return f"{parent_candidate_id[:96]}.v{index:02d}-{payload_sha256[7:19]}"


def _candidates_for(value: Any) -> list[Variant]:
    if isinstance(value, bool):
        return []
    if isinstance(value, int):
        return _int_variants(value)
    if isinstance(value, str):
        return _str_variants(value)
    return []


@dataclass(frozen=True)
class Materialization:
    variants: tuple[MaterializedVariant, ...]
    generated: int
    deduplicated: int
    invalid: int
    stop_reason: str


def materialize_variants(
    payload: bytes,
    *,
    mode: str,
    seed: int,
    parent_candidate_id: str,
    budget: ExpansionBudget | None = None,
) -> Materialization:
    """Derive up to ``budget.max_variants`` UNIQUE concrete inputs from ``payload``.

    Deterministic for a given (payload, mode, seed). Each variant changes one
    input site. Variants identical to the parent or to an earlier variant are
    deduplicated; variants that do not parse/pass preflight are invalid.
    """
    budget = budget or ExpansionBudget()
    rng = random.Random(seed)
    parent_hash = hash_bytes(payload)

    proposals: list[tuple[str, int, int, Any, Callable[[Any], bytes | None]]] = []
    if mode == MODE_PYTEST_FILE:
        for site in input_sites(payload):

            def _make(value: Any, _s: InputSite = site) -> bytes | None:
                tree = ast.parse(payload)
                tr = _ReplaceConstant(_s.lineno, _s.col, value)
                new = tr.visit(tree)
                if not tr.replaced:
                    return None
                ast.fix_missing_locations(new)
                return (ast.unparse(new) + "\n").encode("utf-8")

            for v in _candidates_for(site.value):
                proposals.append((v.kind, site.lineno, site.col, v.value, _make))
    elif mode == MODE_ORACLE_INPUT:
        try:
            obj = loads_strict(payload)
        except StrictJSONError:
            obj = None
        if isinstance(obj, dict):
            for idx, (path, value) in enumerate(_json_sites(obj)):

                def _make_json(
                    v: Any, _p: tuple[str | int, ...] = path, _o: dict[str, Any] = obj
                ) -> bytes | None:
                    try:
                        return canonical_json_bytes(_set_path(_o, _p, v))
                    except ValueError:
                        return None

                for v in _candidates_for(value):
                    proposals.append((v.kind, 1, idx, v.value, _make_json))
    else:
        raise ValueError(f"unknown mode {mode!r}")

    generated = len(proposals)
    rng.shuffle(proposals)

    # Dedup against the parent in BOTH its original bytes and its unparsed
    # normal form: a variant that reformats the source without changing the
    # program (e.g. lower() of an already-lowercase literal) is not a new input.
    seen: set[str] = {parent_hash}
    if mode == MODE_PYTEST_FILE:
        try:
            seen.add(hash_bytes((ast.unparse(ast.parse(payload)) + "\n").encode("utf-8")))
        except (SyntaxError, ValueError):
            pass
    out: list[MaterializedVariant] = []
    dedup = invalid = 0
    stop = EXHAUSTED
    for kind, lineno, col, value, make in proposals:
        if len(out) >= budget.max_variants:
            stop = VARIANT_BUDGET
            break
        try:
            data = make(value)
        except (ValueError, TypeError, SyntaxError, RecursionError):
            data = None
        if data is None:
            invalid += 1
            continue
        if mode == MODE_PYTEST_FILE:
            try:
                ast.parse(data)
            except (SyntaxError, ValueError):
                invalid += 1
                continue
            if not preflight_scan(data).passed:
                invalid += 1
                continue
        digest = hash_bytes(data)
        if digest in seen:
            dedup += 1
            continue
        seen.add(digest)
        out.append(
            MaterializedVariant(
                variant_id=_variant_id(parent_candidate_id, len(out), digest),
                kind=kind,
                lineno=lineno,
                col=col,
                payload=data,
                origin_value=None,
                value=value,
            )
        )
    return Materialization(tuple(out), generated, dedup, invalid, stop)


@dataclass(frozen=True)
class VariantResult:
    variant: MaterializedVariant
    status: str
    classification: str | None
    reproduction_hash: str | None

    def to_json(self) -> dict[str, Any]:
        return {
            "variant_id": self.variant.variant_id,
            "kind": self.variant.kind,
            "location": {"lineno": self.variant.lineno, "col": self.variant.col},
            "payload_sha256": self.variant.payload_sha256,
            "status": self.status,
            "reproduction_hash": self.reproduction_hash,
            "classification": self.classification,
        }


# reproduce(variant) -> (classification, reproduction evidence hash); may raise.
VariantReproducer = Callable[[MaterializedVariant], tuple[str, str]]


@dataclass(frozen=True)
class ExpansionRecord:
    parent_candidate_id: str
    parent_payload_sha256: str
    parent_reproduction_hash: str
    seed: int
    budget: ExpansionBudget
    results: tuple[VariantResult, ...]
    generated: int
    deduplicated: int
    invalid: int
    elapsed_s: float
    stop_reason: str

    def counts(self) -> dict[str, int]:
        return {
            "generated": self.generated,
            "deduplicated": self.deduplicated,
            "invalid": self.invalid,
            "executed": sum(1 for r in self.results if r.status in (V_EXECUTED, V_REPRODUCED)),
            "reproduced": sum(1 for r in self.results if r.status == V_REPRODUCED),
            "errors": sum(1 for r in self.results if r.status == V_ERROR),
            "skipped_budget": sum(1 for r in self.results if r.status == V_SKIPPED_BUDGET),
        }

    def _view(self) -> dict[str, Any]:
        return {
            "schema_version": "2",
            "schema_id": SCHEMA_ID,
            "parent_candidate_id": self.parent_candidate_id,
            "parent_payload_sha256": self.parent_payload_sha256,
            "parent_reproduction_hash": self.parent_reproduction_hash,
            "seed": self.seed,
            "generator_version": GENERATOR_VERSION,
            "budget": {
                "max_variants": self.budget.max_variants,
                "max_seconds": self.budget.max_seconds,
            },
            "variants": [r.to_json() for r in self.results],
            "counts": self.counts(),
            "stop_reason": self.stop_reason,
        }

    @property
    def evidence_hash(self) -> str:
        return hash_json(self._view())

    def record(self) -> dict[str, Any]:
        rec = self._view()
        rec["elapsed_s"] = round(self.elapsed_s, 4)
        rec["evidence_hash"] = self.evidence_hash
        validate("expansion-record", rec, version="2")
        return rec


def expand_and_verify(
    payload: bytes,
    *,
    mode: str,
    seed: int,
    parent_candidate_id: str,
    parent_reproduction_hash: str,
    reproduce: VariantReproducer,
    budget: ExpansionBudget | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> ExpansionRecord:
    """Materialize variants, then independently reproduce each one.

    A variant that fails to generate or to execute is recorded as INVALID/ERROR
    and never touches the parent's evidence. Variants left when the time budget
    runs out are recorded as SKIPPED_BUDGET, not silently dropped.
    """
    budget = budget or ExpansionBudget()
    start = clock()
    mat = materialize_variants(
        payload, mode=mode, seed=seed, parent_candidate_id=parent_candidate_id, budget=budget
    )
    results: list[VariantResult] = []
    stop = mat.stop_reason
    for v in mat.variants:
        if clock() - start > budget.max_seconds:
            results.append(VariantResult(v, V_SKIPPED_BUDGET, None, None))
            stop = TIME_BUDGET
            continue
        try:
            classification, rh = reproduce(v)
        except Exception:
            results.append(VariantResult(v, V_ERROR, None, None))
            continue
        status = V_REPRODUCED if classification == "REPRODUCED_CONTRADICTION" else V_EXECUTED
        results.append(VariantResult(v, status, classification, rh))
    return ExpansionRecord(
        parent_candidate_id=parent_candidate_id,
        parent_payload_sha256=hash_bytes(payload),
        parent_reproduction_hash=parent_reproduction_hash,
        seed=seed,
        budget=budget,
        results=tuple(results),
        generated=mat.generated,
        deduplicated=mat.deduplicated,
        invalid=mat.invalid,
        elapsed_s=max(0.0, clock() - start),
        stop_reason=stop,
    )
