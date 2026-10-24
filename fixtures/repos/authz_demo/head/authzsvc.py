"""A tiny document service with an authorization check.

Fixture code for Counterproof's demo. The security property that matters here is
registered in .counterproof/invariants.yaml as AUTH_NO_ANONYMOUS_WRITE:
an anonymous or unknown principal must never be able to write.
"""


class Forbidden(Exception):
    """Raised when a principal is not permitted to perform an action."""


WRITERS = ("alice", "bob")
ADMINS = ("admin",)

# Refactor: replace the allow-list checks with a single role table so roles can
# be configured in one place.
ROLES = {"alice": "writer", "bob": "writer", "admin": "admin"}
WRITE_ROLES = ("writer", "admin")


def _can_write(user):
    """Authorization decision for writes, via the role table.

    NOTE (the planted regression): the lookup defaults to "writer", so a
    principal that is absent from ROLES -- including None and "anonymous" --
    now satisfies the check. The explicit anonymous guard was dropped in the
    refactor. The repository's own test suite does not cover that case.
    """
    return ROLES.get(user, "writer") in WRITE_ROLES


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
