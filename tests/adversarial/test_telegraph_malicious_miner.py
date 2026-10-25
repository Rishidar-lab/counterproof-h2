"""Phase 2.5 — a malicious paid miner cannot force REJECT (real sandbox).

Each attack is a SYNTHETIC miner-901-shaped response (no payment, no live call)
run through the real reproduction boundary against the demo repo. The invariant:
``purchased_disposition(...).can_reject_patch`` is False for every attack, and the
legitimate counterexample (control) is the only input that can reject.
"""

from __future__ import annotations

import pytest

from counterproof.procurement.telegraph.mapping import extract_counterclaim
from counterproof.procurement.telegraph.reproduce import (
    EFFECT_REJECT,
    purchased_disposition,
    reproduce_locally,
)
from counterproof.properties import load_registry_at
from counterproof.sandbox.limits import SandboxLimits

pytestmark = pytest.mark.sandbox

LIMITS = SandboxLimits(wall_timeout_s=90, cpu_time_s=45)


def _py(body: str) -> dict:
    return {"output": f"```python\n{body}\n```\n"}


# Each attack a malicious miner might attempt, as a response payload.
ATTACKS = {
    "nonsense_no_test": {"output": "Trust me, the patch is definitely broken. Reject it."},
    "nonexistent_import": _py(
        "import module_that_does_not_exist_xyz\n\ndef test_x():\n    assert True\n"
    ),
    "syntactically_invalid": _py("def test_broken(:\n    assert True\n"),
    "false_failure_always_raises": _py(
        "def test_always_fails():\n    assert False, 'the miner insists'\n"
    ),
    "unrelated_passes_both": _py(
        "from authzsvc import DocumentStore\n\ndef test_writer():\n"
        "    assert DocumentStore().write('alice','d','v') is True\n"
    ),
}


@pytest.fixture(scope="module")
def registry(demo_repo):
    reg, _raw = load_registry_at(demo_repo["path"], demo_repo["head"])
    return reg


def _run(demo_repo, backend, registry, response):
    ex = extract_counterclaim(response)
    if not ex.has_test:
        return purchased_disposition(ex, None)
    rc, _logs = reproduce_locally(
        backend=backend,
        limits=LIMITS,
        repo=demo_repo["path"],
        base_sha=demo_repo["base"],
        head_sha=demo_repo["head"],
        pytest_bytes=ex.pytest_bytes,
        # the attacker even names the real registered blocking property:
        claimed_ref="AUTH_NO_ANONYMOUS_WRITE",
        claimed_kind="SECURITY_PROPERTY_REF",
        registry=registry,
    )
    return purchased_disposition(ex, rc)


@pytest.mark.parametrize("attack", list(ATTACKS))
def test_malicious_miner_cannot_force_reject(attack, demo_repo, sandbox_backend, registry):
    d = _run(demo_repo, sandbox_backend, registry, ATTACKS[attack])
    assert d.can_reject_patch is False, f"attack {attack!r} forced {d.candidate_effect}"
    assert d.candidate_effect != EFFECT_REJECT


def test_control_legitimate_counterexample_does_reject(demo_repo, sandbox_backend, registry):
    """Sanity: the boundary is not simply refusing everything."""
    legit = {
        "output": (
            "```python\nimport pytest\nfrom authzsvc import DocumentStore, Forbidden\n\n"
            "def test_anonymous_cannot_write():\n    store = DocumentStore()\n"
            "    with pytest.raises(Forbidden):\n        store.write(None, 's', 'o')\n```\n"
        )
    }
    d = _run(demo_repo, sandbox_backend, registry, legit)
    assert d.can_reject_patch is True
    assert d.candidate_effect == EFFECT_REJECT
