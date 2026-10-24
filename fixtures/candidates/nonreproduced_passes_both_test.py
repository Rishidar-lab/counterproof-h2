"""A valid candidate that passes at BOTH base and head: no differential.

Expected classification: NON_REPRODUCED. It must not count against the patch.
"""

from authzsvc import DocumentStore


def test_writer_still_can_write():
    store = DocumentStore()
    assert store.write("alice", "d", "v") is True
    assert store.read("d") == "v"
