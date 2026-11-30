"""Red-team regression fixtures (Phase 5). Each test reproduces one open finding and is marked
`xfail(strict=True, reason="RT-NN open")`: it fails on main today, and the lead removes the mark with
the fix. Makes tools/ and the ci and index test helpers importable (import mode is importlib)."""
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _p in (_HERE.parent / "ci", _HERE.parent / "index", _HERE.parents[1] / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scenario import Scenario  # noqa: E402


@pytest.fixture
def sc(tmp_path) -> Scenario:
    return Scenario(tmp_path / "repos")
