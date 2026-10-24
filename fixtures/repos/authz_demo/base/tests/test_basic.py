"""The repository's own test suite.

Deliberately blind to the anonymous-write case: every test here passes at BOTH
base and head. That is the point of the demo — a local-only gate sees no
regression, because the suite only ever exercises principals the refactor still
handles correctly.
"""

from authzsvc import DocumentStore


def test_writer_can_write():
    store = DocumentStore()
    assert store.write("alice", "d1", "hello") is True
    assert store.read("d1") == "hello"


def test_admin_can_write():
    store = DocumentStore()
    assert store.write("admin", "d2", "payload") is True
    assert store.read("d2") == "payload"


def test_read_missing_document_returns_none():
    store = DocumentStore()
    assert store.read("absent") is None


def test_read_after_write_returns_written_content():
    store = DocumentStore()
    store.write("bob", "d3", "content-v1")
    store.write("bob", "d3", "content-v2")
    assert store.read("d3") == "content-v2"
