"""Conservative candidate preflight (spec §9, Amendment 3).

This is a STATIC, best-effort filter for obviously-prohibited constructs in a
candidate payload. It is NOT a security boundary — the sandbox is. A payload may
pass preflight and still be hostile; containment does not depend on this check.
A payload that FAILS preflight is marked INVALID_CANDIDATE and is never executed
(defense in depth), but that is a convenience, not the guarantee.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

FORBIDDEN_IMPORTS = frozenset(
    {
        "subprocess",
        "socket",
        "ctypes",
        "multiprocessing",
        "resource",
        "mmap",
        "fcntl",
        "pty",
        "asyncio",
        "ssl",
        "http",
        "urllib",
        "ftplib",
        "telnetlib",
        "smtplib",
        "requests",
    }
)
FORBIDDEN_CALL_NAMES = frozenset({"eval", "exec", "compile", "__import__", "breakpoint"})
FORBIDDEN_OS_ATTRS = frozenset(
    {
        "system",
        "popen",
        "fork",
        "forkpty",
        "spawn",
        "spawnl",
        "spawnv",
        "spawnve",
        "execv",
        "execve",
        "execvp",
        "execl",
        "execlp",
        "putenv",
        "setuid",
        "setgid",
    }
)
WRITE_MODE_CHARS = frozenset("wax+")


@dataclass(frozen=True)
class PreflightResult:
    passed: bool
    findings: list[dict[str, str]]


def _finding(construct: str, detail: str) -> dict[str, str]:
    return {"construct": construct, "detail": detail}


def scan(payload: bytes, filename: str = "<candidate>") -> PreflightResult:
    findings: list[dict[str, str]] = []
    try:
        tree = ast.parse(payload, filename=filename)
    except SyntaxError as exc:
        return PreflightResult(False, [_finding("syntax_error", f"{exc}")])

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in FORBIDDEN_IMPORTS:
                    findings.append(_finding("import", f"import {alias.name} (line {node.lineno})"))
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if top in FORBIDDEN_IMPORTS:
                findings.append(
                    _finding("import_from", f"from {node.module} import ... (line {node.lineno})")
                )
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in FORBIDDEN_CALL_NAMES:
                findings.append(_finding("call", f"{func.id}(...) (line {node.lineno})"))
            if isinstance(func, ast.Attribute):
                if (
                    isinstance(func.value, ast.Name)
                    and func.value.id == "os"
                    and func.attr in FORBIDDEN_OS_ATTRS
                ):
                    findings.append(
                        _finding("os_call", f"os.{func.attr}(...) (line {node.lineno})")
                    )
                if isinstance(func.value, ast.Name) and func.value.id == "subprocess":
                    findings.append(
                        _finding(
                            "subprocess_call", f"subprocess.{func.attr}(...) (line {node.lineno})"
                        )
                    )
            if isinstance(func, ast.Name) and func.id == "open":
                mode = _open_mode(node)
                if mode and any(c in WRITE_MODE_CHARS for c in mode):
                    findings.append(
                        _finding("write_open", f"open(..., mode={mode!r}) (line {node.lineno})")
                    )

    return PreflightResult(passed=not findings, findings=findings)


def _open_mode(call: ast.Call) -> str | None:
    if (
        len(call.args) >= 2
        and isinstance(call.args[1], ast.Constant)
        and isinstance(call.args[1].value, str)
    ):
        return call.args[1].value
    for kw in call.keywords:
        if (
            kw.arg == "mode"
            and isinstance(kw.value, ast.Constant)
            and isinstance(kw.value.value, str)
        ):
            return kw.value.value
    return None
