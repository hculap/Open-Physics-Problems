"""Make tools/ and the scenario helper importable (pytest runs with --import-mode=importlib)."""
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parents[1] / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from scenario import Scenario  # noqa: E402


@pytest.fixture
def sc(tmp_path) -> Scenario:
    return Scenario(tmp_path / "repos")
