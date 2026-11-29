# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Requirement trace: every requirement row whose acceptance column names a
`unit:` test must be covered by at least one test marked
`@pytest.mark.req("<row id>")`. Rows mapped only to brief checks (N1..S5) or
HUMAN gates are covered by accept.py and HANDOVER.md respectively.

    uv run tools/dev/trace.py                 # summary per owning slice
    uv run tools/dev/trace.py --slice index   # list uncovered rows of one slice
    uv run tools/dev/trace.py --strict        # exit 1 if any unit row is uncovered
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROW = re.compile(r"^\| (R-[A-F]-\d+) \|(.*)\|\s*$")
MARK = re.compile(r"""req\(([^)]*)\)""")
ID = re.compile(r"R-[A-F]-\d+")


def rows() -> list[dict]:
    out = []
    for f in sorted((REPO / "docs/build/requirements").glob("R-*.md")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = ROW.match(line)
            if not m:
                continue
            cells = [c.strip() for c in m.group(2).split("|")]
            if len(cells) < 6:
                continue
            out.append({"id": m.group(1), "check": cells[-3], "slice": cells[-2], "person": cells[-1]})
    return out


def covered() -> dict[str, list[str]]:
    seen: dict[str, list[str]] = defaultdict(list)
    for base in ("tests", "problems"):
        for f in (REPO / base).rglob("*.py"):
            text = f.read_text(encoding="utf-8", errors="replace")
            for m in MARK.finditer(text):
                for rid in ID.findall(m.group(1)):
                    seen[rid].append(str(f.relative_to(REPO)))
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    cov = covered()
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    missing = []
    for r in rows():
        if "unit:" not in r["check"]:
            continue
        per[r["slice"]][0] += 1
        if r["id"] in cov:
            per[r["slice"]][1] += 1
        else:
            missing.append(r)
    if a.slice:
        for r in missing:
            if r["slice"] == a.slice:
                print(f"{r['id']}\t{r['check']}")
    else:
        for s, (n, c) in sorted(per.items()):
            print(f"{s:16} {c:4}/{n:<4} unit rows covered")
        print(f"TOTAL {sum(c for _, c in per.values())}/{sum(n for n, _ in per.values())}")
    return 1 if (a.strict and missing) else 0


if __name__ == "__main__":
    sys.exit(main())
