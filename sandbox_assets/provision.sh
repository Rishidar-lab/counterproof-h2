#!/usr/bin/env bash
# Provision Counterproof's sandbox backends (one-time, needs network).
#   - docker image  counterproof-sandbox:py3.12-pytest8.3.4  (for the docker backend)
#   - .venv-sandbox  python3.12 + pytest==8.3.4              (for the bubblewrap backend)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
IMAGE="${COUNTERPROOF_SANDBOX_IMAGE:-counterproof-sandbox:py3.12-pytest8.3.4}"

echo "== docker sandbox image: $IMAGE =="
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  docker build -t "$IMAGE" -f "$HERE/Dockerfile" "$HERE"
  echo "built $IMAGE"
else
  echo "docker daemon unavailable; skipping image (bubblewrap backend will be used)"
fi

echo "== bubblewrap sandbox venv: $REPO/.venv-sandbox =="
if command -v uv >/dev/null 2>&1; then
  uv venv "$REPO/.venv-sandbox" --python 3.12
  uv pip install --python "$REPO/.venv-sandbox/bin/python" "pytest==8.3.4"
else
  python3 -m venv "$REPO/.venv-sandbox"
  "$REPO/.venv-sandbox/bin/pip" install "pytest==8.3.4"
fi
echo "provisioned sandbox venv"
