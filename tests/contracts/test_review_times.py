"""R-E-167: tools/dev/review_times.py measures opened → first review → merge for merged solution PRs.

review_times/ holds GitHub API answers recorded on 2026-11-30 for hculap/Open-Physics-Problems with
`gh api`, cut down to the fields the tool reads (number, author login, timestamps, file names and
statuses, review states). That repository had 38 closed PRs, 5 merged. Three of the merged PRs add
one self-test solution each, and none has a review. The case with reviews is hand-written below,
because no recorded PR has one yet."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parent / "review_times"
TOOL = REPO / "tools" / "dev" / "review_times.py"
NAME = "hculap/Open-Physics-Problems"

_spec = importlib.util.spec_from_file_location("opp_dev_review_times", TOOL)
rt = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rt
_spec.loader.exec_module(rt)
POLICY = rt.o.load_path_policy(REPO)


def recorded() -> rt.Fetch:
    pulls = json.loads((DATA / "pulls.json").read_text(encoding="utf-8"))
    files = json.loads((DATA / "files.json").read_text(encoding="utf-8"))
    reviews = json.loads((DATA / "reviews.json").read_text(encoding="utf-8"))
    answers = {f"repos/{NAME}/pulls?state=closed&per_page=100&page=1": pulls}
    for n, f in files.items():
        answers[f"repos/{NAME}/pulls/{n}/files?per_page=100"] = f
    for n, r in reviews.items():
        answers[f"repos/{NAME}/pulls/{n}/reviews?per_page=100&page=1"] = r
    asked = []

    def fetch(path: str):
        asked.append(path)
        return answers[path]                     # an unrecorded request fails the test
    fetch.asked = asked
    return fetch


@pytest.mark.req("R-E-167")
def test_the_recorded_merged_solution_prs_and_their_times():
    fetch = recorded()
    rows = rt.review_times(fetch, NAME, POLICY)
    assert rows == [
        {"number": 3, "author": "hculap", "opened": "2026-11-30T02:30:05Z", "first_review": None,
         "merged": "2026-11-30T02:31:12Z", "seconds_to_first_review": None, "seconds_to_merge": 67},
        {"number": 19, "author": "hculap", "opened": "2026-11-30T02:55:25Z", "first_review": None,
         "merged": "2026-11-30T02:56:31Z", "seconds_to_first_review": None, "seconds_to_merge": 66},
        {"number": 24, "author": "hculap", "opened": "2026-11-30T03:05:17Z", "first_review": None,
         "merged": "2026-11-30T03:06:24Z", "seconds_to_first_review": None, "seconds_to_merge": 67},
    ]
    # #4 and #22 were merged too, but each modified problems/selftest/problem.yaml: not solution PRs,
    # so their reviews are never requested
    assert not any("/pulls/4/reviews" in p or "/pulls/22/reviews" in p for p in fetch.asked)


@pytest.mark.req("R-E-167")
def test_main_prints_the_table_and_the_json(capsys):
    assert rt.main(["--repo", NAME], fetch=recorded()) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].split() == ["pr", "author", "opened", "first", "review", "merged", "to", "first", "review", "to",
                              "merge"]
    assert out[1].split() == ["#3", "hculap", "2026-11-30T02:30:05Z", "none", "2026-11-30T02:31:12Z", "-",
                              "0h01m07s"]
    assert out[-2] == "3 merged solution PRs; 0 reviewed before the merge by someone other than the author"
    assert out[-1] == "median time to merge: 0h01m07s"
    assert rt.main(["--repo", NAME, "--json"], fetch=recorded()) == 0
    assert [r["number"] for r in json.loads(capsys.readouterr().out)] == [3, 19, 24]


def test_the_first_review_is_the_earliest_submitted_one_by_someone_else():
    # hand-written: no recorded PR has a review yet
    pulls = [{"number": 7, "user": {"login": "alice"}, "created_at": "2026-12-01T10:00:00Z",
              "merged_at": "2026-12-02T12:30:00Z"}]
    files = [{"filename": "problems/thomson/solutions/n-0100/alice/2026-12-01-abcdef0.json", "status": "added"}]
    reviews = [
        {"user": {"login": "alice"}, "state": "COMMENTED", "submitted_at": "2026-12-01T10:05:00Z"},   # the author
        {"user": {"login": "bob"}, "state": "PENDING", "submitted_at": None},                       # not submitted
        {"user": {"login": "carol"}, "state": "APPROVED", "submitted_at": "2026-12-02T09:00:00Z"},
        {"user": {"login": "bob"}, "state": "CHANGES_REQUESTED", "submitted_at": "2026-12-01T18:15:30Z"},
        {"user": {"login": "not a login"}, "state": "APPROVED", "submitted_at": "2026-12-01T11:00:00Z"},
    ]
    answers = {"repos/o/r/pulls?state=closed&per_page=100&page=1": pulls,
               "repos/o/r/pulls/7/files?per_page=100": files,
               "repos/o/r/pulls/7/reviews?per_page=100&page=1": reviews}
    [row] = rt.review_times(answers.__getitem__, "o/r", POLICY)
    assert row["first_review"] == "2026-12-01T18:15:30Z"
    assert row["seconds_to_first_review"] == 8 * 3600 + 15 * 60 + 30
    assert row["seconds_to_merge"] == 26 * 3600 + 30 * 60
    assert rt.duration(row["seconds_to_first_review"]) == "8h15m30s"


@pytest.mark.parametrize("files", [
    [],
    [{"filename": "problems/thomson/solutions/n-0100/alice/2026-12-01-abcdef0.json", "status": "modified"}],
    [{"filename": "problems/thomson/solutions/n-0100/alice/2026-12-01-abcdef0.json", "status": "added"},
     {"filename": "README.md", "status": "modified"}],
    [{"filename": "problems/thomson/solutions/README.md", "status": "added"}],
    [{"filename": "decisions/thomson/n-0100/instance.yaml", "status": "added"}],
])
def test_only_a_single_added_solution_file_is_a_solution_pr(files):
    assert not rt.is_solution_pr(files, POLICY)


@pytest.mark.parametrize("change", [{"created_at": "yesterday"}, {"merged_at": "2026-12-02 12:30:00"},
                                    {"created_at": "2026-12-01T10:00:00Z\u001b[2J"}, {"number": "7"}])
def test_an_answer_it_cannot_read_is_an_error_not_a_row(change, capsys):
    pr = dict({"number": 7, "user": {"login": "alice"}, "created_at": "2026-12-01T10:00:00Z",
               "merged_at": "2026-12-02T12:30:00Z"}, **change)
    answers = {"repos/o/r/pulls?state=closed&per_page=100&page=1": [pr],
               "repos/o/r/pulls/7/files?per_page=100":
                   [{"filename": "problems/thomson/solutions/n-0100/alice/2026-12-01-abcdef0.json",
                     "status": "added"}],
               "repos/o/r/pulls/7/reviews?per_page=100&page=1": []}
    assert rt.main(["--repo", "o/r"], fetch=answers.__getitem__) == 1
    err = capsys.readouterr().err
    assert err.startswith("review_times.py: ") and "\u001b" not in err


def test_usage_errors_and_the_script_header():
    for argv in (["--repo", "not a repo"], ["--repo", "o/r", "--api", "http://api.github.com"]):
        assert rt.main(argv, fetch=lambda p: []) == 2
    text = TOOL.read_text(encoding="utf-8")
    assert text.startswith("# /// script\n") and 'requires-python = ">=3.12"' in text
    run = subprocess.run(["uv", "run", "--quiet", str(TOOL), "--help"], capture_output=True, text=True, timeout=300,
                         check=False)
    assert run.returncode == 0 and "--repo" in run.stdout, run.stderr
