"""R-D-69 (PRD Pages L732): the list tables are filtered and sorted in a real browser, by the shipped
site/assets/tables.js, and stay complete plain HTML with JavaScript off. R-D-63: the Copy button
copies the agent line, which stays selectable text. tests/site/table_probe.py drives Playwright
1.64.1 headless Chromium over the built fixture site and records; this file judges. A missing
browser fails the test with the install command; it is never skipped."""
from __future__ import annotations

import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROBE = HERE / "table_probe.py"
# Only what uv and Playwright need to find their caches; nothing else reaches the subprocess.
ENV_KEEP = ("PATH", "HOME", "UV_CACHE_DIR", "XDG_CACHE_HOME", "PLAYWRIGHT_BROWSERS_PATH", "UV_PYTHON_INSTALL_DIR")
NUMBER = re.compile(r"-?\d+(\.\d+)?")
PLAIN = re.compile(r"[a-z0-9-]*")          # lowercase ids and logins: the browser's collation is plain here


@pytest.fixture(scope="module")
def probe(built, tmp_path_factory):
    out = tmp_path_factory.mktemp("tables") / "probe.json"
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    p = subprocess.run(["uv", "run", "--quiet", str(PROBE), "--site", str(built.out), "--json", str(out)],
                       cwd=REPO, env=env, capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, f"the browser probe failed (exit {p.returncode}):\n{p.stderr[-3000:]}"
    return json.loads(out.read_text(encoding="utf-8"))


def _key(text: str) -> tuple:
    """The order of tables.js's localeCompare(numeric) on PLAIN text: digit runs by value."""
    return tuple(int(x) if i % 2 else x for i, x in enumerate(re.split(r"(\d+)", text)))


def test_the_probe_ran_in_chromium_without_errors_or_outside_requests(probe):
    assert probe["browser"] and probe["errors"] == [] and probe["blocked"] == []


@pytest.mark.req("R-D-69")
def test_without_javascript_every_row_shows_and_no_control_appears(probe):
    for path, page in probe["jsoff"].items():
        rows = [r for table in page["tables"] for r in table]
        assert rows and all(r["visible"] for r in rows), path
        assert all(page["forms_hidden"]), path
        assert page["header_buttons"] == 0, path


@pytest.mark.req("R-D-69")
def test_each_filter_value_shows_exactly_the_rows_that_carry_it(probe):
    narrowed = 0
    for path, page in probe["filters"].items():
        assert page["form_hidden"] is False, path
        assert page["runs"], path
        for run in page["runs"]:
            rows = [r for table in run["rows"] for r in table]
            want = [run["value"] == "" or run["value"] in r["attrs"].get(run["key"], "").split(" ") for r in rows]
            assert [r["visible"] for r in rows] == want, (path, run["key"], run["value"])
            assert run["status"] == f"{sum(want)} of {len(rows)} shown", (path, run["key"], run["value"])
            narrowed += 0 < sum(want) < len(rows)
    assert narrowed >= 5, "the fixture gives the filters too little to tell rows apart"


@pytest.mark.req("R-D-69")
def test_each_header_sorts_its_column_up_then_down(probe):
    exact = 0
    for path, sorts in probe["sorts"].items():
        for s in sorts:
            where = (path, s["table"], s["column"])
            up, down = s["clicks"]
            assert (up["aria"], down["aria"]) == ("ascending", "descending"), where
            for click in (up, down):                                  # no row lost, none duplicated
                assert Counter(r["key"] for r in click["rows"]) == Counter(r["key"] for r in s["before"]), where
            cells = [r["cells"][s["column"]] for r in s["before"]]
            if all(NUMBER.fullmatch(c) for c in cells):
                key = lambda r: float(r["cells"][s["column"]])        # noqa: E731
            elif all(PLAIN.fullmatch(c) for c in cells):
                key = lambda r: _key(r["cells"][s["column"]])        # noqa: E731
            else:
                continue
            asc = sorted(s["before"], key=key)                        # stable, as Array.prototype.sort is
            assert [r["key"] for r in up["rows"]] == [r["key"] for r in asc], where
            desc = sorted(up["rows"], key=key, reverse=True)
            assert [r["key"] for r in down["rows"]] == [r["key"] for r in desc], where
            exact += len(set(cells)) > 1
    assert exact >= 4, "too few columns with distinct values were checked against an exact order"


@pytest.mark.req("R-D-63")
def test_the_copy_button_copies_the_line_and_the_line_stays_text_without_javascript(probe):
    c = probe["copy"]
    assert c["line"].startswith("Read https://") and c["line"].endswith(".")
    assert c["selection"] == c["line"]                               # the whole line, ready to paste
    assert (c["status"], c["button"]) in (("The agent line is on the clipboard.", "Copied"),
                                          ("Select the line and copy it.", "Copy"))
    assert c["jsoff_button_hidden"] is True and c["jsoff_line"] == c["line"]
