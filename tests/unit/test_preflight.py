"""Candidate preflight (spec §9, Amendment 3).

Preflight is a conservative static filter, NOT a security boundary. These tests
pin the detections AND document explicitly that an obfuscated payload can pass
preflight — containment is the sandbox's job, which is asserted in
tests/adversarial/test_sandbox_isolation.py.
"""

from __future__ import annotations

import pytest

from counterproof.candidates.preflight import scan

CLEAN = b"""
import pytest
from authzsvc import DocumentStore, Forbidden

def test_anonymous_cannot_write():
    store = DocumentStore()
    with pytest.raises(Forbidden):
        store.write(None, "d", "x")
"""


def _constructs(payload: bytes) -> set[str]:
    return {f["construct"] for f in scan(payload).findings}


def test_clean_candidate_passes():
    result = scan(CLEAN)
    assert result.passed is True
    assert result.findings == []


@pytest.mark.parametrize(
    ("payload", "construct"),
    [
        (b"import subprocess\n", "import"),
        (b"import socket\n", "import"),
        (b"import ctypes\n", "import"),
        (b"import multiprocessing\n", "import"),
        (b"import urllib.request\n", "import"),
        (b"import requests\n", "import"),
        (b"from subprocess import run\n", "import_from"),
        (b"from socket import socket\n", "import_from"),
        (b"import os\nos.system('id')\n", "os_call"),
        (b"import os\nos.popen('id')\n", "os_call"),
        (b"import os\nos.fork()\n", "os_call"),
        (b"import subprocess\nsubprocess.run(['id'])\n", "subprocess_call"),
        (b"eval('1+1')\n", "call"),
        (b"exec('x=1')\n", "call"),
        (b"__import__('os')\n", "call"),
        (b"compile('1','<s>','eval')\n", "call"),
        (b"open('/etc/passwd','w')\n", "write_open"),
        (b"open('f', mode='a')\n", "write_open"),
        (b"open('f','r+')\n", "write_open"),
    ],
)
def test_forbidden_constructs_are_detected(payload, construct):
    result = scan(payload)
    assert result.passed is False
    assert construct in _constructs(payload)


def test_read_only_open_is_not_flagged():
    assert scan(b"open('data.txt')\nopen('x','r')\n").passed is True


def test_syntax_error_fails_closed():
    result = scan(b"def broken(:\n")
    assert result.passed is False
    assert "syntax_error" in _constructs(b"def broken(:\n")


def test_findings_carry_a_detail_with_line_number():
    result = scan(b"\n\nimport socket\n")
    assert result.findings
    assert "line 3" in result.findings[0]["detail"]


def test_preflight_is_not_a_security_boundary_obfuscation_passes():
    """DOCUMENTED LIMITATION, asserted so it cannot be forgotten.

    These payloads reach the OS/eval surface without tripping any static rule.
    Preflight returning passed=True here is correct behaviour for a preflight;
    the sandbox is what actually contains them.
    """
    obfuscated = [
        b"m = __builtins__\ngetattr(m, 'ev' + 'al')('1+1')\n",
        b"import importlib\nimportlib.import_module('sub' + 'process')\n",
        b"o = vars()['__builtins__']\n",
    ]
    for payload in obfuscated:
        assert scan(payload).passed is True, "preflight unexpectedly caught an obfuscated payload"
