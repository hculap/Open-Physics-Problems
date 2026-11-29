# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "mpmath==1.3.0",
#   "python-flint==0.7.1",
# ]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Step 0 fixture verifier stub, version 1 (tests/fixtures/step0/README.md).

Never executed: only its bytes are hashed into spec_id. Run anyway, it prints
nothing and exits 2, which the numeric runner reads as `error`.
"""
import sys

FIXTURE_VERIFIER_VERSION = 1


def verify(params: dict, payload: dict) -> dict:
    raise RuntimeError("Step 0 fixture stub: not a verifier")


if __name__ == "__main__":
    sys.exit(2)
