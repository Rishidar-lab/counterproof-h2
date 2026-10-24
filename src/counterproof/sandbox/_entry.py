"""In-sandbox harness. Runs INSIDE the sandbox; stdlib only.

Invoked as:  python -I _entry.py pytest <src_dir> <work_dir> <test_rel>

It copies the read-only source snapshot into the writable work dir, runs pytest
there (writing a JUnit XML it reads back itself), and emits exactly ONE JSON
object on stdout so the host never needs to read files back out of the sandbox.

Any unexpected failure here produces a non-JSON stdout and/or a non-zero exit,
which the host classifies as INFRASTRUCTURE (never as project-defective).
"""

import base64
import json
import os
import shutil
import subprocess
import sys


def _emit(obj: object) -> None:
    sys.stdout.write(json.dumps(obj))
    sys.stdout.flush()


def _copy_tree(src: str, work: str) -> None:
    if os.path.abspath(src) == os.path.abspath(work):
        return
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")
    for name in os.listdir(src):
        s = os.path.join(src, name)
        d = os.path.join(work, name)
        if os.path.isdir(s) and not os.path.islink(s):
            shutil.copytree(s, d, symlinks=True, ignore=ignore, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d, follow_symlinks=False)


def _pytest(src: str, work: str, test_rel: str) -> None:
    _copy_tree(src, work)
    junit = os.path.join(work, ".cp_report.xml")
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        test_rel,
        f"--junit-xml={junit}",
        "-q",
        "-p",
        "no:cacheprovider",
        "-o",
        "cache_dir=/tmp/.pcache",
    ]
    proc = subprocess.run(cmd, cwd=work, capture_output=True)
    junit_b64 = None
    try:
        with open(junit, "rb") as fh:
            junit_b64 = base64.b64encode(fh.read()).decode("ascii")
    except FileNotFoundError:
        junit_b64 = None
    _emit(
        {
            "schema": "cp-sandbox-1",
            "kind": "pytest",
            "pytest_exit": proc.returncode,
            "stdout_b64": base64.b64encode(proc.stdout).decode("ascii"),
            "stderr_b64": base64.b64encode(proc.stderr).decode("ascii"),
            "junit_b64": junit_b64,
        }
    )


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "pytest":
        if len(sys.argv) != 5:
            _emit(
                {
                    "schema": "cp-sandbox-1",
                    "kind": "error",
                    "error": "pytest mode needs src work test_rel",
                }
            )
            return 2
        _pytest(sys.argv[2], sys.argv[3], sys.argv[4])
        return 0
    _emit({"schema": "cp-sandbox-1", "kind": "error", "error": f"unknown mode {sys.argv[1:]!r}"})
    return 2


if __name__ == "__main__":
    sys.exit(main())
