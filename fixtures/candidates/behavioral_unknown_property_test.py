"""Candidate that reproduces a real differential but names an UNREGISTERED property.

The repository has not declared the ref this candidate claims, so Counterproof
must downgrade it to BEHAVIORAL_EXPECTATION: a provider cannot mint a blocking
invariant merely by naming one. Expected classification:
REPRODUCED_BEHAVIORAL -> HOLD (never REJECT).
"""

import pytest
from authzsvc import DocumentStore, Forbidden


def test_unknown_principal_is_rejected():
    store = DocumentStore()
    with pytest.raises(Forbidden):
        store.write("definitely-not-a-user", "doc", "x")
