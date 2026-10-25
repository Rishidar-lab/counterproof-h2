"""Phase 2B/e2e — purchased prose actually reproduces in the sandbox (no money).

Uses a SYNTHETIC miner response (clearly not a live capture) containing the known
anonymous-write counterexample, and proves the boundary turns it into a locally
reproduced REJECT against the demo repo. This exercises the real sandbox.
"""

from __future__ import annotations

import pytest

from counterproof.procurement.telegraph.mapping import extract_counterclaim
from counterproof.procurement.telegraph.reproduce import (
    REJECT,
    purchased_disposition,
    reproduce_locally,
)
from counterproof.properties import load_registry_at
from counterproof.sandbox.limits import SandboxLimits

pytestmark = pytest.mark.sandbox

# A synthetic miner-901-shaped response. NOT a live capture (no payment occurred).
SYNTHETIC_BLOCKING = {
    "output": (
        "The head refactor drops the anonymous guard. Counterexample:\n\n"
        "```python\n"
        "import pytest\n"
        "from authzsvc import DocumentStore, Forbidden\n\n"
        "def test_anonymous_cannot_write():\n"
        "    store = DocumentStore()\n"
        "    with pytest.raises(Forbidden):\n"
        "        store.write(None, 'secret', 'owned')\n"
        "```\n"
    ),
    "confidence": 0.8,
    "reason": "unknown principals default to writer",
}

SYNTHETIC_NONREPRO = {
    "output": (
        "Here is a check that holds on both sides:\n\n"
        "```python\n"
        "from authzsvc import DocumentStore\n\n"
        "def test_writer_can_write():\n"
        "    assert DocumentStore().write('alice', 'd', 'v') is True\n"
        "```\n"
    ),
    "confidence": 0.4,
    "reason": "writer path unchanged",
}


def test_purchased_blocking_prose_reproduces_and_rejects(demo_repo, sandbox_backend):
    ex = extract_counterclaim(SYNTHETIC_BLOCKING)
    assert ex.has_test and ex.pytest_bytes is not None

    registry, _raw = load_registry_at(demo_repo["path"], demo_repo["head"])
    rc, logs = reproduce_locally(
        backend=sandbox_backend,
        limits=SandboxLimits(wall_timeout_s=90, cpu_time_s=45),
        repo=demo_repo["path"],
        base_sha=demo_repo["base"],
        head_sha=demo_repo["head"],
        pytest_bytes=ex.pytest_bytes,
        claimed_ref="AUTH_NO_ANONYMOUS_WRITE",
        claimed_kind="SECURITY_PROPERTY_REF",
        registry=registry,
    )
    assert rc.classification == "REPRODUCED_BLOCKING"
    assert rc.differential["reproduced"] is True
    assert purchased_disposition(ex, rc).disposition == REJECT
    assert logs  # raw per-run stdout captured


def test_purchased_prose_that_passes_both_sides_does_not_clear_the_patch(
    demo_repo, sandbox_backend
):
    ex = extract_counterclaim(SYNTHETIC_NONREPRO)
    registry, _raw = load_registry_at(demo_repo["path"], demo_repo["head"])
    rc, _logs = reproduce_locally(
        backend=sandbox_backend,
        limits=SandboxLimits(wall_timeout_s=90, cpu_time_s=45),
        repo=demo_repo["path"],
        base_sha=demo_repo["base"],
        head_sha=demo_repo["head"],
        pytest_bytes=ex.pytest_bytes,
        claimed_ref="DOC_READ_AFTER_WRITE",
        claimed_kind="INVARIANT_REF",
        registry=registry,
    )
    assert rc.classification == "NON_REPRODUCED"
    # a paid claim that does not reproduce a differential must not yield MERGE
    assert purchased_disposition(ex, rc).disposition == REJECT
