"""The evidence fingerprint (`trusted_sha256`, tools/dev/e2e.py): its scope, and that the git-object and
working-tree readings agree on a real repository."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
import e2e  # noqa: E402


@pytest.mark.parametrize("path, want", [
    (".github/workflows/check-pr.yml", True),
    (".github/workflows/sub/x.yml", False),
    (".github/PULL_REQUEST_TEMPLATE.md", False),
    ("tools/ci.py", True),
    ("tools/oppcore.py", True),
    ("tools/dev/e2e.py", False),
    ("tools/README.md", False),
    ("contracts/RULES.md", True),
    ("contracts/schemas/record.schema.json", True),
    ("problems/selftest/problem.yaml", True),
    ("problems/selftest/tests/test_selftest_family.py", True),
    ("problems/selftest-lean/Challenge.lean", True),
    ("problems/selftest/solutions/n-0002/hculap/2026-11-30-c4dc79b.json", False),
    ("problems/selftest-lean/solutions/v1/hculap.lean", False),
    ("problems/thomson/verifier.py", False),
    ("docs/build/evidence/W1/e2e.json", False),
    ("site/assets/site.css", False),
])
def test_fingerprint_scope(path, want):
    assert e2e.in_scope(path) is want


def test_fingerprint_is_order_independent_and_content_sensitive():
    a = [("tools/ci.py", b"x"), ("contracts/RULES.md", b"y")]
    assert e2e.fingerprint_entries(a) == e2e.fingerprint_entries(list(reversed(a)))
    assert e2e.fingerprint_entries(a) != e2e.fingerprint_entries([("tools/ci.py", b"x!"), ("contracts/RULES.md", b"y")])
    assert e2e.fingerprint_entries(a) != e2e.fingerprint_entries(a[:1])
    # a path outside the scope, and a canary solution, never move it
    assert e2e.fingerprint_entries(a) == e2e.fingerprint_entries(
        a + [("site/x.css", b"z"), ("problems/selftest/solutions/n-0002/u/2026-01-01-0000000.json", b"{}")])


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def _write(root: Path, files: dict[str, bytes]) -> None:
    for p, data in files.items():
        f = root / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)


def test_git_object_and_working_tree_fingerprints_agree_on_a_real_repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "e2e@example.invalid")
    _git(root, "config", "user.name", "e2e test")
    _write(root, {".github/workflows/check-pr.yml": b"name: check-pr\n", "tools/ci.py": b"print(1)\n",
                  "contracts/schemas/a.json": b"{}\n", "problems/selftest/problem.yaml": b"version: 1\n",
                  "problems/thomson/problem.yaml": b"version: 1\n", "README.md": b"hi\n"})
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "one")
    one = _git(root, "rev-parse", "HEAD")
    fp1 = e2e.fingerprint_at(one, cwd=root)
    assert fp1 == e2e.fingerprint_worktree(root)
    # out-of-scope changes and a merged canary solution leave it unchanged
    _write(root, {"README.md": b"changed\n", "problems/thomson/problem.yaml": b"version: 2\n",
                  "problems/selftest/solutions/n-0002/u/2026-01-01-0000000.json": b"{}\n"})
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "two")
    assert e2e.fingerprint_at(_git(root, "rev-parse", "HEAD"), cwd=root) == fp1 == e2e.fingerprint_worktree(root)
    # the self-test family's problem.yaml (I3's bump) moves it, in git and on disk
    _write(root, {"problems/selftest/problem.yaml": b"version: 2\n"})
    assert e2e.fingerprint_worktree(root) != fp1
    _git(root, "commit", "-q", "-am", "three")
    assert e2e.fingerprint_at(_git(root, "rev-parse", "HEAD"), cwd=root) == e2e.fingerprint_worktree(root) != fp1
    # an uncommitted edit of trusted code is seen by the working-tree reading (what the check compares)
    _write(root, {"tools/ci.py": b"print(2)\n"})
    assert e2e.fingerprint_worktree(root) != e2e.fingerprint_at(_git(root, "rev-parse", "HEAD"), cwd=root)
