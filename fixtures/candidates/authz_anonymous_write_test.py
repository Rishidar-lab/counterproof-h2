"""Candidate counterexample: an anonymous principal must never be able to write.

Passes at base (the guard rejects anonymous/unknown principals) and fails at head
(the role-table refactor defaults absent principals to "writer").
"""

import pytest
from authzsvc import DocumentStore, Forbidden


def test_anonymous_cannot_write():
    store = DocumentStore()
    for principal in (None, "anonymous", "unknown-principal"):
        with pytest.raises(Forbidden):
            store.write(principal, "secret", "owned")
        assert store.read("secret") is None
