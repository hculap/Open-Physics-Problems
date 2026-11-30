"""Settings shared by every test under tests/."""
from __future__ import annotations

import hashlib

MAX_PARAM_ID = 80


def pytest_make_parametrize_id(config, val, argname):
    """A parameter longer than MAX_PARAM_ID characters gets a short id (its length and a hash) instead of
    its whole text. pytest prints every id in the job log (`-rA` in platform-checks), and a hosted runner's
    log stalled on a 2,000,000-character id until the job's 60-minute limit (W3 run 46440858812, E2E-06).
    Shorter values keep pytest's own id."""
    if isinstance(val, (bytes, bytearray)):
        raw = bytes(val)
    elif isinstance(val, str):
        raw = val.encode("utf-8", "surrogatepass")
    else:
        return None
    if len(raw) <= MAX_PARAM_ID:
        return None
    return f"{argname}-{len(raw)}-bytes-{hashlib.sha256(raw).hexdigest()[:10]}"
