"""Make the docs test helpers and tools/ importable (pytest runs with --import-mode=importlib)."""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for _p in (_HERE, _REPO / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
