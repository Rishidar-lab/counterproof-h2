"""Shared test fixtures."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "fixtures"
POLICY_PATH = REPO_ROOT / "policies" / "default-v1.yaml"


def candidate_fixture(name: str) -> str:
    return str(FIXTURES / "candidates" / name)


def sandbox_probe(backend, script: str, limits=None, src_dir: str | None = None):
    """Execute a Python probe script INSIDE the sandbox and return its RawResult.

    Used by the adversarial tests to observe what the boundary actually enforces.
    """
    from counterproof.sandbox.limits import SandboxLimits
    from counterproof.sandbox.tmp import sandbox_mkdtemp

    payload = sandbox_mkdtemp("cp_probe_")
    try:
        (Path(payload) / "_probe.py").write_text(script, encoding="utf-8")
        return backend.run(payload, "_probe.py", [], limits or SandboxLimits(), src_dir=src_dir)
    finally:
        shutil.rmtree(payload, ignore_errors=True)


def _load_builder():
    spec = importlib.util.spec_from_file_location("make_demo_repo", FIXTURES / "make_demo_repo.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def demo_repo(tmp_path_factory) -> dict[str, str]:
    """A real git repo: base (guarded) -> head (regression) -> docs (docs-only)."""
    d = tmp_path_factory.mktemp("authz_demo")
    shas = _load_builder().build(d)
    return {"path": str(d), **shas}


@pytest.fixture(scope="session")
def policy():
    from counterproof.policy.loader import load_policy

    return load_policy(POLICY_PATH)


@pytest.fixture(scope="session")
def sandbox_backend():
    from counterproof.sandbox.runner import SandboxUnavailable, select_backend

    try:
        return select_backend("auto")
    except SandboxUnavailable as exc:
        pytest.skip(f"no usable sandbox backend: {exc}")


@pytest.fixture(scope="session")
def docker_backend():
    from counterproof.sandbox.runner import DockerBackend

    b = DockerBackend()
    ok, why = b.available()
    if not ok:
        pytest.skip(f"docker backend unavailable: {why}")
    return b


@pytest.fixture(scope="session")
def bwrap_backend():
    from counterproof.sandbox.runner import BubblewrapBackend

    b = BubblewrapBackend()
    ok, why = b.available()
    if not ok:
        pytest.skip(f"bubblewrap backend unavailable: {why}")
    return b
