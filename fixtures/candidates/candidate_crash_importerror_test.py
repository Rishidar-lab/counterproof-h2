"""A candidate that cannot execute at all: it imports a module that does not exist.

It passes static preflight (the module name is not on any denylist) and then
fails at collection inside the sandbox, on BOTH base and head. The failure is
CANDIDATE-origin, so it must classify as INVALID_CANDIDATE and must never be
read as the project being defective.
"""

from this_module_does_not_exist_anywhere import thing


def test_never_runs():
    assert thing
