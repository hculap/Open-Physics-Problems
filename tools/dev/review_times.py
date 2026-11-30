# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""Review times of merged solution PRs (R-E-167; PRD Risks: review bottleneck).

    uv run tools/dev/review_times.py --repo OWNER/NAME [--json] [--api URL]

Reads every closed pull request of the repository through the GitHub REST API. It keeps the merged
ones whose only change is one added file at a solution path: `solution_patterns` in
contracts/path-policy.yaml, read from this checkout. For each it prints when the PR was opened,
first reviewed and merged, and the time from opening to the first review and to the merge.

The first review is the earliest submitted review by someone other than the PR's author. A pending
review has no submission time and does not count. A PR merged without such a review shows `none`.
Every figure comes from the API's own timestamps, so a second run gives the same numbers. `--json`
prints them as a list, durations in whole seconds, to be stored.

Token: GH_TOKEN or GITHUB_TOKEN when set. It is needed while the repository is private, is sent only
to the API host and is never printed. PR fields are contributor-controlled: the tool prints only
PR numbers, the author's login when it matches the login pattern, and timestamps of the form
YYYY-MM-DDTHH:MM:SSZ. It never reads titles or bodies.

Exit status: 0 on success, 1 on an API error or an answer it cannot read, 2 on a usage error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

API = "https://api.github.com"
REPO_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")   # fullmatch
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")                         # fullmatch
PER_PAGE = 100
MAX_PAGES = 100                       # 10 000 pull requests, then the tool stops with an error
MAX_BYTES = 20_000_000
TIMEOUT_S = 30

Fetch = Callable[[str], Any]


class ApiError(Exception):
    pass


def http_fetch(api: str, token: str | None) -> Fetch:
    """GET `api`/<path> and parse the JSON answer."""
    def fetch(path: str) -> Any:
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "opp-review-times"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{api}/{path}", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                body = r.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as e:
            raise ApiError(f"GET {path}: HTTP {e.code}") from None
        except (urllib.error.URLError, OSError) as e:
            raise ApiError(f"GET {path}: {type(e).__name__}") from None
        if len(body) > MAX_BYTES:
            raise ApiError(f"GET {path}: the answer is larger than {MAX_BYTES} bytes")
        try:
            return json.loads(body)
        except ValueError:
            raise ApiError(f"GET {path}: the answer is not JSON") from None
    return fetch


def _pages(fetch: Fetch, path: str) -> list[dict]:
    out: list[dict] = []
    sep = "&" if "?" in path else "?"
    for page in range(1, MAX_PAGES + 1):
        batch = fetch(f"{path}{sep}per_page={PER_PAGE}&page={page}")
        if not isinstance(batch, list) or not all(isinstance(x, dict) for x in batch):
            raise ApiError(f"GET {path}: expected a list of objects")
        out += batch
        if len(batch) < PER_PAGE:
            return out
    raise ApiError(f"GET {path}: more than {MAX_PAGES} pages")


def _stamp(value: Any, what: str) -> _dt.datetime:
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ApiError(f"{what}: not a timestamp of the form YYYY-MM-DDTHH:MM:SSZ")
    return _dt.datetime.fromisoformat(value)       # Python 3.11+ reads the Z


def _login(user: Any, policy: dict) -> str | None:
    login = user.get("login") if isinstance(user, dict) else None
    return login if isinstance(login, str) and re.fullmatch(policy["login_pattern"], login) else None


def is_solution_pr(files: list[dict], policy: dict) -> bool:
    """One added file at a solution path, and nothing else (RULES 6, path-policy.yaml)."""
    if len(files) != 1:
        return False
    f = files[0]
    return (f.get("status") == "added" and isinstance(f.get("filename"), str)
            and o.parse_solution_path(f["filename"], policy) is not None)


def first_review(reviews: list[dict], author: str | None, policy: dict) -> _dt.datetime | None:
    times = []
    for r in reviews:
        if r.get("submitted_at") is None or r.get("state") == "PENDING":
            continue
        who = _login(r.get("user"), policy)
        if who is None or (author is not None and who.casefold() == author.casefold()):
            continue
        times.append(_stamp(r["submitted_at"], "review submitted_at"))
    return min(times, default=None)


def review_times(fetch: Fetch, repo: str, policy: dict) -> list[dict]:
    """One row per merged solution PR, oldest merge first."""
    rows = []
    for pr in _pages(fetch, f"repos/{repo}/pulls?state=closed"):
        if pr.get("merged_at") is None:
            continue
        number = pr.get("number")
        if type(number) is not int or number < 1:
            raise ApiError("a pull request without a number")
        files = fetch(f"repos/{repo}/pulls/{number}/files?per_page={PER_PAGE}")
        if not isinstance(files, list) or not is_solution_pr([f for f in files if isinstance(f, dict)], policy):
            continue
        author = _login(pr.get("user"), policy)
        opened = _stamp(pr.get("created_at"), f"#{number} created_at")
        merged = _stamp(pr.get("merged_at"), f"#{number} merged_at")
        reviewed = first_review(_pages(fetch, f"repos/{repo}/pulls/{number}/reviews"), author, policy)
        rows.append({
            "number": number, "author": author,
            "opened": opened.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "first_review": reviewed.strftime("%Y-%m-%dT%H:%M:%SZ") if reviewed else None,
            "merged": merged.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "seconds_to_first_review": int((reviewed - opened).total_seconds()) if reviewed else None,
            "seconds_to_merge": int((merged - opened).total_seconds()),
        })
    return sorted(rows, key=lambda r: (r["merged"], r["number"]))


def duration(seconds: int | None) -> str:
    if seconds is None:
        return "-"
    sign, s = ("-" if seconds < 0 else ""), abs(seconds)
    return f"{sign}{s // 3600}h{s % 3600 // 60:02d}m{s % 60:02d}s"


def render(rows: list[dict]) -> str:
    head = ("pr", "author", "opened", "first review", "merged", "to first review", "to merge")
    table = [head] + [(f"#{r['number']}", r["author"] or "(not a login)", r["opened"], r["first_review"] or "none",
                       r["merged"], duration(r["seconds_to_first_review"]), duration(r["seconds_to_merge"]))
                      for r in rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(head))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip() for row in table]
    reviewed = [r["seconds_to_first_review"] for r in rows if r["seconds_to_first_review"] is not None]
    merge = [r["seconds_to_merge"] for r in rows]
    lines.append(f"{len(rows)} merged solution PRs; {len(reviewed)} reviewed before the merge by someone "
                 "other than the author")
    if reviewed:
        lines.append(f"median time to first review: {duration(int(statistics.median(reviewed)))}")
    if merge:
        lines.append(f"median time to merge: {duration(int(statistics.median(merge)))}")
    return "\n".join(lines)


def main(argv: list[str] | None = None, fetch: Fetch | None = None) -> int:
    ap = argparse.ArgumentParser(prog="review_times.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, help="OWNER/NAME on GitHub")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON")
    ap.add_argument("--api", default=API, help="the REST API base URL (https)")
    a = ap.parse_args(argv)
    if not REPO_NAME.fullmatch(a.repo):
        print("review_times.py: --repo must be OWNER/NAME", file=sys.stderr)
        return 2
    api = urllib.parse.urlsplit(a.api)
    if api.scheme != "https" or not api.hostname or api.query or api.fragment:
        print("review_times.py: --api must be an https URL", file=sys.stderr)
        return 2
    if fetch is None:
        fetch = http_fetch(a.api.rstrip("/"), os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    try:
        rows = review_times(fetch, a.repo, o.load_path_policy(REPO))
    except ApiError as e:
        print(f"review_times.py: {e}", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2) if a.json else render(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
