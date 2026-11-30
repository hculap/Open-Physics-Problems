"""Every test id stays short. pytest prints each id in the job log (`-rA` in platform-checks), and on a hosted
runner the log stalled on one 2,000,000-character id until the job's 60-minute limit (W3 run 46440858812,
job 141925333402; E2E-06)."""
from __future__ import annotations

import subprocess

from ci_helpers import REPO

MAX_ID = 300


def test_no_collected_test_id_is_longer_than_the_limit():
    p = subprocess.run(["uv", "run", "--frozen", "pytest", "--collect-only", "-p", "no:cacheprovider"], cwd=REPO,
                       capture_output=True, text=True, timeout=900, check=False)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    ids = [line.strip() for line in p.stdout.splitlines() if "::" in line]
    assert len(ids) > 1000, f"collected only {len(ids)} ids"
    long = sorted((len(i), i[:120]) for i in ids if len(i) > MAX_ID)
    assert not long, f"{len(long)} test id(s) longer than {MAX_ID} characters; give them ids=: {long[:5]}"
