"""Phase 2.5/e2e — purchased prose reproduced in the real sandbox (no money).

Control cases: a genuine blocking counterexample reproduces to a contradiction
that may reject; a claim that passes both sides is inadmissible (no effect) —
the Phase-2.5 fix so a non-reproducible paid claim can no longer force REJECT.
"""

from __future__ import annotations

import pytest

from counterproof.procurement.telegraph.mapping import extract_counterclaim
from counterproof.procurement.telegraph.reproduce import (
    EFFECT_NONE,
    EFFECT_REJECT,
    REPRODUCED_CONTRADICTION,
    UNREPRODUCED_CLAIM,
    purchased_disposition,
    reproduce_locally,
)
from counterproof.properties import load_registry_at
from counterproof.sandbox.limits import SandboxLimits

pytestmark = pytest.mark.sandbox

LIMITS = SandboxLimits(wall_timeout_s=90, cpu_time_s=45)

# SYNTHETIC miner-901-shaped responses. NOT live captures (no payment occurred).
BLOCKING = {
    "output": (
        "Counterexample:\n```python\nimport pytest\nfrom authzsvc import DocumentStore, Forbidden\n\n"
        "def test_anonymous_cannot_write():\n    store = DocumentStore()\n"
        "    with pytest.raises(Forbidden):\n        store.write(None, 'secret', 'owned')\n```\n"
    ),
}
PASSES_BOTH = {
    "output": (
        "```python\nfrom authzsvc import DocumentStore\n\n"
        "def test_writer_can_write():\n    assert DocumentStore().write('alice','d','v') is True\n```\n"
    ),
}


def _reproduce(demo_repo, backend, response, ref, kind):
    ex = extract_counterclaim(response)
    registry, _raw = load_registry_at(demo_repo["path"], demo_repo["head"])
    rc, _logs = reproduce_locally(
        backend=backend,
        limits=LIMITS,
        repo=demo_repo["path"],
        base_sha=demo_repo["base"],
        head_sha=demo_repo["head"],
        pytest_bytes=ex.pytest_bytes,
        claimed_ref=ref,
        claimed_kind=kind,
        registry=registry,
    )
    return ex, rc


def test_blocking_prose_reproduces_to_a_rejecting_contradiction(demo_repo, sandbox_backend):
    ex, rc = _reproduce(
        demo_repo, sandbox_backend, BLOCKING, "AUTH_NO_ANONYMOUS_WRITE", "SECURITY_PROPERTY_REF"
    )
    assert rc.classification == "REPRODUCED_BLOCKING"
    d = purchased_disposition(ex, rc)
    assert d.outcome_class == REPRODUCED_CONTRADICTION
    assert d.candidate_effect == EFFECT_REJECT


def test_claim_that_passes_both_sides_is_inadmissible_not_reject(demo_repo, sandbox_backend):
    ex, rc = _reproduce(
        demo_repo, sandbox_backend, PASSES_BOTH, "DOC_READ_AFTER_WRITE", "INVARIANT_REF"
    )
    assert rc.classification == "NON_REPRODUCED"
    d = purchased_disposition(ex, rc)
    assert d.outcome_class == UNREPRODUCED_CLAIM
    assert d.candidate_effect == EFFECT_NONE  # the Phase-2.5 fix: no longer REJECT
