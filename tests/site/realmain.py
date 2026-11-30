"""A `main` checkout made of real repository files, for the site tests that must see what the real
files give (the AGENTS.md sections of the submission guide, a real formal family's bundle): AGENTS.md,
the path policy, the pinned formal/ environment and problems/selftest-lean, without its solutions
and tests. The e2e slice merges canary solutions into the self-test families on main, so nothing
here depends on their versions or on whether they have solutions: solutions are never copied."""
from __future__ import annotations

import shutil
from pathlib import Path

import fixture_data  # noqa: F401  (puts tests/fixtures/step0 on sys.path)
import oppcore as o
import repos  # tests/fixtures/step0/repos.py

REPO = Path(__file__).resolve().parents[2]
FAMILY = "selftest-lean"
COMMITTED = "2026-11-25T12:00:00Z"


def make_real_main(tmp: Path) -> Path:
    main = Path(tmp) / "main"
    main.mkdir(parents=True)
    repos.git(main, "init", "-q", "--template=", "--object-format=sha1", "-b", "main")
    for rel in ("AGENTS.md", "contracts/path-policy.yaml", *o.FORMAL_ENV_FILES):
        dest = main / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((REPO / rel).read_bytes())
    shutil.copytree(REPO / "problems" / FAMILY, main / "problems" / FAMILY,
                    ignore=shutil.ignore_patterns("solutions", "tests", "__pycache__", ".*"))
    repos.git(main, "add", "-A")
    repos.git(main, "commit", "-q", "--no-verify", "-m", "test: real files for the site tests", when=COMMITTED)
    return main
