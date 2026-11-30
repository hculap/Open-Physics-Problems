"""Positive control for the S1 harness: under the same `uv run` and PYTHONPATH as the build,
importing a judge module that exists on disk is refused by the harness, not by a missing file."""
import sys
from pathlib import Path

tools = Path(sys.argv[1])
print("judge_numeric.py on disk:", (tools / "judge_numeric.py").is_file())
sys.path.insert(0, str(tools))
try:
    import judge_numeric  # noqa: F401
except ImportError as exc:
    print("refused:", exc)
    sys.exit(3)
print("imported judge_numeric")
