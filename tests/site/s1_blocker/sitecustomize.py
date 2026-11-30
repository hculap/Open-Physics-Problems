"""S1 harness, loaded through PYTHONPATH into the interpreter that `uv run` starts.

Makes the judges unavailable and records every process the build starts:
- a meta-path finder refuses `judge_numeric`, `judge_lean` and every other `judge*` module;
- an audit hook appends each process start (subprocess, exec, spawn, system) to $OPP_S1_LOG
  as one JSON line, and the first line says the harness is active in this process.
Nothing here is imported by build_site.py; tests/site/test_s1_build.py reads the log.
"""
import importlib.abc
import json
import os
import sys

_LOG = os.environ.get("OPP_S1_LOG")


def _write(event: dict) -> None:
    if not _LOG:
        return
    with open(_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, default=repr) + "\n")


class _JudgeBlocker(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        top = name.partition(".")[0]
        if top.startswith("judge"):
            _write({"event": "blocked-import", "module": name})
            raise ImportError(f"S1 blocker: {name} is unavailable in this build")
        return None


def _hook(event, args):
    if event == "subprocess.Popen":
        _write({"event": event, "executable": args[0], "argv": args[1]})
    elif event in ("os.exec", "os.posix_spawn", "os.spawn"):
        _write({"event": event, "executable": args[0], "argv": args[1]})
    elif event == "os.system":
        _write({"event": event, "command": args[0]})


sys.meta_path.insert(0, _JudgeBlocker())
sys.addaudithook(_hook)
_write({"event": "harness-active", "pid": os.getpid(), "argv": sys.argv, "executable": sys.executable})
