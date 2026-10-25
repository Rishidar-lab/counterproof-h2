"""Benchmark specimens (Phase 3H).

Each specimen's own test suite passes at BOTH base and head (baseline-evading);
the mutation is only exposed by the counterexample. One clean control has no
mutation, to measure false positives.
"""

from __future__ import annotations

from benchmark.run_benchmark import Specimen

# 1) authorization omission (HIGH, SECURITY_PROPERTY)
AUTHZ = Specimen(
    name="authz_omission",
    mutation_class="authorization_omission",
    invariant_ref="AUTH_NO_ANONYMOUS_WRITE",
    invariant_kind="SECURITY_PROPERTY",
    touches=["authsvc.py"],
    base_files={
        "authsvc.py": (
            "class Forbidden(Exception):\n    pass\n\n"
            "WRITERS = ('alice', 'bob')\n\n"
            "def can_write(user):\n"
            "    if user is None or user == 'anonymous':\n"
            "        return False\n"
            "    return user in WRITERS\n\n"
            "def write(user):\n"
            "    if not can_write(user):\n        raise Forbidden(user)\n    return True\n"
        )
    },
    head_files={
        "authsvc.py": (
            "class Forbidden(Exception):\n    pass\n\n"
            "ROLES = {'alice': 'w', 'bob': 'w'}\n\n"
            "def can_write(user):\n"
            "    return ROLES.get(user, 'w') == 'w'  # regression: unknown defaults to writer\n\n"
            "def write(user):\n"
            "    if not can_write(user):\n        raise Forbidden(user)\n    return True\n"
        )
    },
    suite=(
        "from authsvc import write\n\ndef test_writer_ok():\n    assert write('alice') is True\n"
    ),
    counterexample=(
        "import pytest\nfrom authsvc import write, Forbidden\n\n"
        "def test_anonymous_cannot_write():\n"
        "    with pytest.raises(Forbidden):\n        write(None)\n"
    ),
    expect_counterproof="REJECT",
)

# 2) boundary / off-by-one (MEDIUM, INVARIANT)
BOUNDARY = Specimen(
    name="boundary_off_by_one",
    mutation_class="boundary_off_by_one",
    invariant_ref="BOUNDARY_LIMIT_ENFORCED",
    invariant_kind="INVARIANT",
    touches=["limit.py"],
    base_files={"limit.py": "def accept(n):\n    return n <= 100\n"},
    head_files={"limit.py": "def accept(n):\n    return n <= 101  # off-by-one regression\n"},
    suite=(
        "from limit import accept\n\n"
        "def test_in_range():\n    assert accept(50) is True\n"
        "def test_far_over():\n    assert accept(200) is False\n"
    ),
    counterexample=(
        "from limit import accept\n\n"
        "def test_boundary_rejected():\n    assert accept(101) is False\n"
    ),
    expect_counterproof="REJECT",
)

# 3) removed validation (MEDIUM, SECURITY_PROPERTY)
VALIDATION = Specimen(
    name="removed_validation",
    mutation_class="removed_validation",
    invariant_ref="INPUT_VALIDATION_REJECTS_EMPTY",
    invariant_kind="SECURITY_PROPERTY",
    touches=["parse.py"],
    base_files={
        "parse.py": (
            "def parse(s):\n"
            "    if not s:\n        raise ValueError('empty')\n    return s.strip()\n"
        )
    },
    head_files={"parse.py": "def parse(s):\n    return s.strip()  # dropped empty-input check\n"},
    suite=("from parse import parse\n\ndef test_normal():\n    assert parse('  x ') == 'x'\n"),
    counterexample=(
        "import pytest\nfrom parse import parse\n\n"
        "def test_empty_rejected():\n"
        "    with pytest.raises(ValueError):\n        parse('')\n"
    ),
    expect_counterproof="REJECT",
)

# 4) clean control (no mutation) — measures false positives
CLEAN = Specimen(
    name="clean_refactor",
    mutation_class="none_clean_control",
    invariant_ref="SUM_PRESERVED",
    invariant_kind="INVARIANT",
    touches=["calc.py"],
    base_files={"calc.py": "def total(xs):\n    return sum(xs)\n"},
    head_files={
        "calc.py": (
            "def total(xs):\n    acc = 0\n    for x in xs:\n        acc += x\n    return acc\n"
        )
    },
    suite=("from calc import total\n\ndef test_sum():\n    assert total([1, 2, 3]) == 6\n"),
    counterexample=(
        "from calc import total\n\ndef test_sum_preserved():\n    assert total([1, 2, 3]) == 6\n"
    ),
    expect_counterproof="MERGE",
)

SPECIMENS = [AUTHZ, BOUNDARY, VALIDATION, CLEAN]
