# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Requirement trace: every requirement row whose acceptance column names a
`unit:` test must be covered by at least one collected test marked
`@pytest.mark.req("<row id>")`. Rows mapped only to brief checks (N1..S5) or
HUMAN gates are covered by accept.py and HANDOVER.md respectively.

    uv run tools/dev/trace.py                 # summary per owning slice
    uv run tools/dev/trace.py --slice index   # list uncovered unit rows of one slice
    uv run tools/dev/trace.py --list          # every row: id, slice, status, check, marking tests
    uv run tools/dev/trace.py --strict        # exit 1 on any unmarked unit row or bad mark

A mark counts only where pytest collects it: in a file under the pyproject
`testpaths` whose name matches `python_files`, as a decorator of a `test*`
function or a `Test*` class, in a module-level `pytestmark`, or in the `marks=`
of a `pytest.param` inside such a decorator. The file is parsed, not grepped, so
a mark in a comment, a string or a helper file (for example a hosted-runner
script that pytest never collects locally) covers nothing.

Statuses in --list: `marked` (unit row with a marking test), `UNMARKED` (unit
row without one), `no-unit` (row mapped only to brief checks, HUMAN gates or
decisions). --strict also fails on a mark that names no row and on a mark whose
arguments are not literal row ids.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import re
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROW = re.compile(r"^\| (R-[A-F]-\d+) \|(.*)\|\s*$")
ID = re.compile(r"R-[A-F]-\d+")


@dataclass
class Row:
    id: str
    check: str
    slice: str
    person: str
    file: str

    @property
    def unit(self) -> bool:
        return "unit:" in self.check


@dataclass
class Marks:
    by_id: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    problems: list[str] = field(default_factory=list)   # malformed marks, as "path:line: why"


def rows(repo: Path = REPO) -> list[Row]:
    out = []
    for f in sorted((repo / "docs/build/requirements").glob("R-*.md")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = ROW.match(line)
            if not m:
                continue
            cells = [c.strip() for c in m.group(2).split("|")]
            if len(cells) < 6:
                continue
            out.append(Row(m.group(1), cells[-3], cells[-2], cells[-1], f.name))
    return out


def collected_files(repo: Path = REPO) -> list[Path]:
    """The files pytest collects, from the pyproject `testpaths` and `python_files`."""
    conf = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pytest"]["ini_options"]
    patterns = conf.get("python_files", ["test_*.py", "*_test.py"])
    patterns = patterns.split() if isinstance(patterns, str) else patterns
    out = []
    for base in conf.get("testpaths", ["."]):
        for f in sorted((repo / base).rglob("*.py")):
            if any(part.startswith(".") or part == "__pycache__" for part in f.relative_to(repo).parts):
                continue
            if any(fnmatch.fnmatch(f.name, p) for p in patterns):
                out.append(f)
    return out


def _is_req(node: ast.AST) -> bool:
    """`pytest.mark.req(...)`."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "req"
            and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "mark"
            and isinstance(node.func.value.value, ast.Name) and node.func.value.value.id == "pytest")


def _param_marks(node: ast.AST) -> list[ast.Call]:
    """`pytest.mark.req` calls in the `marks=` of every `pytest.param` under node."""
    found = []
    for sub in ast.walk(node):
        if (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "param"
                and isinstance(sub.func.value, ast.Name) and sub.func.value.id == "pytest"):
            for kw in sub.keywords:
                if kw.arg == "marks":
                    found += [c for c in ast.walk(kw.value) if _is_req(c)]
    return found


def _record(call: ast.Call, where: str, rel: str, marks: Marks) -> None:
    if call.keywords:
        marks.problems.append(f"{rel}:{call.lineno}: keyword arguments in a req mark")
    for arg in call.args:
        if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str) and ID.fullmatch(arg.value)):
            marks.problems.append(f"{rel}:{call.lineno}: a req argument that is not a literal row id")
            continue
        marks.by_id[arg.value].append(where)


def scan_file(path: Path, repo: Path, marks: Marks) -> None:
    rel = path.relative_to(repo).as_posix()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    except (SyntaxError, UnicodeDecodeError) as exc:
        marks.problems.append(f"{rel}: cannot be parsed ({exc.__class__.__name__})")
        return

    def decorated(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test"):
                where = f"{rel}::{prefix}{child.name}"
                for dec in child.decorator_list:
                    calls = ([dec] if _is_req(dec) else []) + _param_marks(dec)
                    for call in calls:
                        _record(call, where, rel, marks)
            elif isinstance(child, ast.ClassDef) and child.name.startswith("Test"):
                where = f"{rel}::{prefix}{child.name}"
                for dec in child.decorator_list:
                    if _is_req(dec):
                        _record(dec, where, rel, marks)
                decorated(child, f"{prefix}{child.name}::")

    for stmt in tree.body:
        targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target] if isinstance(stmt, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets) and stmt.value is not None:
            for call in (c for c in ast.walk(stmt.value) if _is_req(c)):
                _record(call, f"{rel}::<module>", rel, marks)
    decorated(tree, "")


def scan(repo: Path = REPO) -> Marks:
    marks = Marks()
    for f in collected_files(repo):
        scan_file(f, repo, marks)
    return marks


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--slice", help="list the uncovered unit rows of this owning slice")
    ap.add_argument("--list", action="store_true", help="print every row with its check and status")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any unmarked unit row or bad mark")
    a = ap.parse_args(argv)
    all_rows = rows()
    marks = scan()
    known = {r.id for r in all_rows}
    unknown = sorted(set(marks.by_id) - known, key=lambda i: (i[:3], int(i[4:])))
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    missing = []
    for r in all_rows:
        if not r.unit:
            continue
        per[r.slice][0] += 1
        if r.id in marks.by_id:
            per[r.slice][1] += 1
        else:
            missing.append(r)
    if a.list:
        for r in all_rows:
            status = ("marked" if r.id in marks.by_id else "UNMARKED") if r.unit else "no-unit"
            tests = ", ".join(sorted(set(marks.by_id.get(r.id, []))))
            print(f"{r.id}\t{r.slice}\t{status}\t{r.check}\t{tests}")
    elif a.slice:
        for r in missing:
            if r.slice == a.slice:
                print(f"{r.id}\t{r.check}")
    else:
        for s, (n, c) in sorted(per.items()):
            print(f"{s:16} {c:4}/{n:<4} unit rows covered")
        print(f"TOTAL {sum(c for _, c in per.values())}/{sum(n for n, _ in per.values())}")
    for rid in unknown:
        print(f"mark names no requirement row: {rid} ({', '.join(sorted(set(marks.by_id[rid])))})", file=sys.stderr)
    for p in marks.problems:
        print(f"bad mark: {p}", file=sys.stderr)
    return 1 if (a.strict and (missing or unknown or marks.problems)) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:          # `--list | head` closed the pipe: no traceback, and never a success code
        sys.stderr.close()
        sys.exit(141)
