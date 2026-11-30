"""tools/dev/trace.py counts a row as covered only by a req mark on a test pytest collects (CONF-11, CONF-20)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("opp_dev_trace", REPO / "tools" / "dev" / "trace.py")
trace = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = trace
_spec.loader.exec_module(trace)

PYPROJECT = '[tool.pytest.ini_options]\ntestpaths = ["tests"]\npython_files = ["test_*.py"]\n'
REQUIREMENTS = "\n".join([
    "# R-A",
    "| id | source | requirement | kind | check | slice | person |",
    "| --- | --- | --- | --- | --- | --- | --- |",
    "| R-A-01 | x | decorated | contract | unit:a | contracts | no |",
    "| R-A-02 | x | in a comment only | contract | unit:b | contracts | no |",
    "| R-A-03 | x | in a helper file only | contract | unit:c | contracts | no |",
    "| R-A-04 | x | in a pytest.param | contract | unit:d | contracts | no |",
    "| R-A-05 | x | module pytestmark | contract | unit:e | contracts | no |",
    "| R-A-06 | x | a Test class | contract | unit:f | contracts | no |",
    "| R-A-07 | x | in a string only | contract | unit:g | contracts | no |",
    "| R-A-08 | x | a person's gate | contract | HUMAN-4 | catalog | yes |",
    "",
])
TEST_FILE = '''
import pytest

pytestmark = [pytest.mark.req("R-A-05")]

# @pytest.mark.req("R-A-02")
DOC = '@pytest.mark.req("R-A-07")'


@pytest.mark.req("R-A-01", "R-F-999")
def test_one():
    pass


@pytest.mark.parametrize("x", [pytest.param(1, marks=pytest.mark.req("R-A-04")), 2])
def test_two(x):
    pass


@pytest.mark.req("R-A-06")
class TestThree:
    def test_inner(self):
        pass


@pytest.mark.req(ROW)
def test_bad():
    pass


@pytest.mark.req("R-A-01")
def helper_not_a_test():
    pass
'''
HELPER = 'import pytest\n\n\n@pytest.mark.req("R-A-03")\ndef test_in_a_helper():\n    pass\n'


def make(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    (tmp_path / "docs/build/requirements").mkdir(parents=True)
    (tmp_path / "docs/build/requirements/R-A.md").write_text(REQUIREMENTS)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_sample.py").write_text(TEST_FILE)
    (tmp_path / "tests/helpers.py").write_text(HELPER)               # not collected: no test_ prefix
    (tmp_path / "other").mkdir()
    (tmp_path / "other/test_outside.py").write_text(HELPER)          # not under testpaths
    return tmp_path


def test_only_collected_marks_on_tests_count(tmp_path):
    repo = make(tmp_path)
    assert [p.relative_to(repo).as_posix() for p in trace.collected_files(repo)] == ["tests/test_sample.py"]
    marks = trace.scan(repo)
    assert sorted(marks.by_id) == ["R-A-01", "R-A-04", "R-A-05", "R-A-06", "R-F-999"]
    assert marks.by_id["R-A-01"] == ["tests/test_sample.py::test_one"]      # the helper's mark is not counted
    assert marks.by_id["R-A-04"] == ["tests/test_sample.py::test_two"]
    assert marks.by_id["R-A-06"] == ["tests/test_sample.py::TestThree"]
    assert marks.by_id["R-A-05"] == ["tests/test_sample.py::<module>"]
    line = TEST_FILE.splitlines().index("@pytest.mark.req(ROW)") + 1
    assert marks.problems == [f"tests/test_sample.py:{line}: a req argument that is not a literal row id"]
    assert set(marks.by_id) - {r.id for r in trace.rows(repo)} == {"R-F-999"}    # what --strict names


def test_rows_and_the_unit_flag(tmp_path):
    rows = {r.id: r for r in trace.rows(make(tmp_path))}
    assert len(rows) == 8
    assert rows["R-A-01"].check == "unit:a" and rows["R-A-01"].unit and rows["R-A-01"].slice == "contracts"
    assert not rows["R-A-08"].unit and rows["R-A-08"].person == "yes"


def test_strict_fails_on_this_repository_state_or_passes_with_nothing_missing(capsys):
    code = trace.main(["--strict"])
    out = capsys.readouterr()
    missing = [line for line in out.err.splitlines() if line.startswith(("bad mark", "mark names"))]
    assert not missing, missing          # every mark in the real suite is a literal, known row id
    assert code in (0, 1)
    assert out.out.splitlines()[-1].startswith("TOTAL ")


def test_list_prints_five_tab_separated_columns(capsys):
    assert trace.main(["--list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1220
    for line in lines:
        rid, slice_, status, check, tests = line.split("\t")
        assert trace.ID.fullmatch(rid) and status in ("marked", "UNMARKED", "no-unit")
        if status == "marked":
            assert tests, rid
        if status == "UNMARKED":
            assert not tests, rid          # a no-unit row may still carry marks (a W check's unit half)
