# Counterproof sandbox image (Phase 1).
# Minimal: Python 3.12 + pinned pytest. No network is granted at run time
# (`--network none`); the image exists only to provide a deterministic
# interpreter + test runner inside the isolation boundary.
FROM python:3.12-slim

# Pin pytest to the exact version used by Counterproof's dev env.
RUN pip install --no-cache-dir pytest==8.3.4

# Runtime still passes --user 65534:65534 / --read-only / --cap-drop ALL.
LABEL org.counterproof.image="sandbox" \
      org.counterproof.python="3.12" \
      org.counterproof.pytest="8.3.4"
