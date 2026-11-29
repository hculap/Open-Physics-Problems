"""Make the judge helpers, tools/ and the Thomson test cases importable (import mode is importlib)."""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for _p in (_HERE, _REPO / "tools", _REPO / "problems" / "thomson" / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
