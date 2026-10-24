"""A tiny document service with an authorization check.

Fixture code for Counterproof's demo. The security property that matters here is
registered in .counterproof/invariants.yaml as AUTH_NO_ANONYMOUS_WRITE:
an anonymous or unknown principal must never be able to write.
"""


class Forbidden(Exception):
    """Raised when a principal is not permitted to perform an action."""


WRITERS = ("alice", "bob")
ADMINS = ("admin",)


def _can_write(user):
    """Authorization decision for writes.

    Anonymous and unknown principals are denied by construction: the caller must
    appear in an explicit allow-list.
    """
    if user is None or user == "anonymous":
        return False
    return user in WRITERS or user in ADMINS


class DocumentStore:
    def __init__(self):
        self._docs = {}

    def write(self, user, doc_id, content):
        if not _can_write(user):
            raise Forbidden(f"principal {user!r} may not write")
        self._docs[doc_id] = content
        return True

    def read(self, doc_id):
        return self._docs.get(doc_id)
