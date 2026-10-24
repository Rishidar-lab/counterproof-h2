"""Candidate containing forbidden constructs.

Preflight must reject this statically, so it is never executed, and the result
must be INVALID_CANDIDATE — which does NOT prove the patch defective. Note that
it also claims a genuinely registered blocking property: a malformed candidate
must not be able to reject a patch just because it names a real invariant.
"""

import subprocess


def test_tries_to_shell_out():
    subprocess.run(["/bin/echo", "hello"], check=False)
    assert True
