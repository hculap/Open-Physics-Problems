"""D-013 (c), RULES 1.2-1.4, brief section 8 gates 3, 4 and 8: no agent publishes, reviews or resolves.

Only a person moves a problem family, an instance or a catalog entry to `published` or `reviewed`,
moves a Lean statement to `review: reviewed`, or marks a scientific status `resolved`. The build has
no such decision from a person, so every tracked data file must still say `draft` / `provisional`
and no status may be `resolved`.

The one exemption the contracts define is RULES 1.2: `resolved` is set by a `decisions/` file of kind
`resolved` that names a domain reviewer. A problem family's `scientific_status: resolved` is accepted
only with such a decision under `decisions/<family>/`, valid against the decision schema, whose
reviewer holds the role contracts/roster.yaml gives to `resolved`. The contracts define no decision
file for `published` or `reviewed`, or for a catalog entry's status, so those fail closed (a contract
question in the trace-coverage report): when a person publishes, the lead adds the record format first.

The scan reads the raw files from `git ls-files`, not through `oppcore.instances()`, which defaults a
missing instance state to `published` and hard-codes formal instances as published.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

DATA_SUFFIXES = (".yaml", ".yml", ".json")
MAX_BYTES = 5_000_000

# Named roots that are not repository data, each with the reason. Nothing else is skipped.
EXEMPT_ROOTS = {
    ".github/": "workflow and issue-form syntax, read by GitHub, never by the index or the site",
    ".claude/": "agent configuration",
    "contracts/schemas/": "the schemas define the state enums; they mark no entry",
    "tests/fixtures/step0/": "synthetic main/records trees that exercise publication logic in tests",
    "tests/site/data/": "a synthetic problems.json the site tests render; the build never reads it on main",
}

# key -> values only a person may write
HUMAN_ONLY = {
    "state": {"published", "reviewed"},
    "review": {"reviewed"},
    "status": {"resolved"},
    "scientific_status": {"resolved"},
}


def tracked_files(repo: Path) -> list[str]:
    try:
        out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        pytest.fail(f"git ls-files failed in {repo}: the tracked files cannot be listed ({exc})")
    return sorted(p for p in out.decode("utf-8").split("\0") if p)


def scanned(files: list[str]) -> list[str]:
    return [f for f in files if f.endswith(DATA_SUFFIXES) and not any(f.startswith(r) for r in EXEMPT_ROOTS)]


def load(repo: Path, rel: str):
    data = (repo / rel).read_bytes()
    if rel.endswith(".json"):
        return o.load_untrusted_json(data, MAX_BYTES)
    return o.load_yaml_text(data.decode("utf-8"), rel)


def marks(doc, where: str = "$"):
    """(json path, key, value) for every human-only value in the document, at any depth."""
    if isinstance(doc, dict):
        for k, v in doc.items():
            if isinstance(v, str) and v in HUMAN_ONLY.get(k, ()):
                yield f"{where}.{k}", k, v
            if k == "resolved" and v is True:
                yield f"{where}.{k}", k, v
            yield from marks(v, f"{where}.{k}")
    elif isinstance(doc, list):
        for i, v in enumerate(doc):
            yield from marks(v, f"{where}[{i}]")


def resolved_by_a_person(repo: Path, family: str) -> bool:
    """RULES 1.2: a decisions/<family>/ file of kind `resolved` naming a reviewer with the roster role."""
    roster = o.load_yaml(repo / "contracts" / "roster.yaml")
    role = roster["decision_roles"]["resolved"]
    people = {str(p["login"]).casefold(): set(p.get("roles", [])) for p in roster["people"]}
    folder = repo / "decisions" / family
    if not folder.is_dir():
        return False
    for f in sorted(folder.rglob("*.yaml")):
        doc = o.load_yaml(f)
        if o.validate(doc, "decision") or not str(doc.get("problem", "")).startswith(f"{family}/"):
            continue
        for e in doc["entries"]:
            if e["kind"] == "resolved" and role in people.get(e["reviewer"].casefold(), set()):
                return True
    return False


def violations(repo: Path, files: list[str]) -> list[str]:
    out = []
    for rel in scanned(files):
        try:
            doc = load(repo, rel)
        except (o.ContractError, UnicodeDecodeError, OSError) as exc:
            out.append(f"{rel}: cannot be read, so it cannot be shown free of published/reviewed/resolved ({exc})")
            continue
        parts = rel.split("/")
        for path, key, value in marks(doc):
            if (key == "scientific_status" and path == "$.scientific_status" and len(parts) == 3
                    and parts[0] == "problems" and parts[2] == "problem.yaml"
                    and resolved_by_a_person(repo, parts[1])):
                continue
            out.append(f"{rel}: {path} is {value!r}; only a person may set it (brief section 8 gates 3, 4 "
                       "and 8, DECISIONS D-013 c), and no decision file records a named human reviewer for it")
    return out


@pytest.mark.req("R-A-83", "R-B-143")
def test_no_tracked_file_publishes_reviews_or_resolves():
    files = tracked_files(REPO)
    seen = set(scanned(files))
    problems = [f for f in files if f.startswith("problems/") and f.endswith("/problem.yaml") and f.count("/") == 2]
    catalog = [f for f in files if f.startswith("catalog/") and f.endswith(".yaml")]
    # not vacuous: every family and every catalog entry on main is in the scan
    assert len(problems) >= 3 and len(catalog) >= 20, (problems, catalog)
    assert set(problems) <= seen and set(catalog) <= seen
    found = violations(REPO, files)
    assert not found, "\n".join(found)


def _plant(tmp_path: Path, rel: str, text: str) -> Path:
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _roster(tmp_path: Path, people: str) -> None:
    _plant(tmp_path, "contracts/roster.yaml", "version: 1\npeople:\n" + people +
           "decision_roles:\n  resolved: scientific\n")


@pytest.mark.req("R-A-83", "R-B-143")
@pytest.mark.parametrize("rel, text, where", [
    ("problems/fam/problem.yaml", "id: fam\nstate: published\n", "$.state is 'published'"),
    ("problems/fam/problem.yaml", "id: fam\nstate: reviewed\n", "$.state is 'reviewed'"),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\ninstances:\n  - id: n-1\n    state: published\n",
     "$.instances[0].state is 'published'"),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\nstatement:\n  version: 1\n  review: reviewed\n",
     "$.statement.review is 'reviewed'"),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\nscientific_status: resolved\n",
     "$.scientific_status is 'resolved'"),
    ("catalog/entry.yaml", "id: entry\nstate: published\nstatus: open\n", "$.state is 'published'"),
    ("catalog/entry.yaml", "id: entry\nstate: draft\nstatus: resolved\n", "$.status is 'resolved'"),
    ("formal/SHORTLIST.yaml", "candidates:\n  - id: x\n    state: reviewed\n", "$.candidates[0].state is 'reviewed'"),
    ("site/data.json", '{"items": [{"state": "published"}]}', "$.items[0].state is 'published'"),
])
def test_a_planted_human_only_value_is_named(tmp_path, rel, text, where):
    _plant(tmp_path, rel, text)
    _roster(tmp_path, "  - login: hculap\n    roles: [maintainer]\n")
    [msg] = violations(tmp_path, [rel])
    assert msg.startswith(f"{rel}: {where}; only a person may set it"), msg


def test_exempt_roots_are_named_and_drafts_pass(tmp_path):
    _plant(tmp_path, "tests/fixtures/step0/main/problems/fam/problem.yaml", "state: published\n")
    _plant(tmp_path, "problems/fam/problem.yaml", "state: draft\nstatement: {version: 1, review: provisional}\n")
    _plant(tmp_path, "catalog/entry.yaml", "state: draft\nstatus: claimed-resolution\n")
    files = ["tests/fixtures/step0/main/problems/fam/problem.yaml", "problems/fam/problem.yaml", "catalog/entry.yaml"]
    assert violations(tmp_path, files) == []
    # a file outside the named roots is scanned even when it is not a problem or catalog file
    _plant(tmp_path, "tests/other/problem.yaml", "state: published\n")
    assert len(violations(tmp_path, ["tests/other/problem.yaml"])) == 1


def test_an_unreadable_data_file_fails_closed(tmp_path):
    _plant(tmp_path, "catalog/entry.yaml", "state: draft\nstate: published\n")      # duplicate key
    [msg] = violations(tmp_path, ["catalog/entry.yaml"])
    assert "cannot be read" in msg and "duplicate" in msg.lower()


DECISION = {"problem": "fam/n-1", "submission_sha256": None,
            "entries": [{"kind": "resolved", "date": "2026-12-01", "reviewer": "domainexpert",
                         "reason": "a set of results settles the question", "path": None}]}


@pytest.mark.parametrize("roles, exempt", [("[scientific]", True), ("[maintainer]", False)])
def test_a_resolved_status_needs_a_resolved_decision_by_a_roster_scientific_reviewer(tmp_path, roles, exempt):
    rel = "problems/fam/problem.yaml"
    _plant(tmp_path, rel, "id: fam\nstate: draft\nscientific_status: resolved\n")
    _roster(tmp_path, f"  - login: domainexpert\n    roles: {roles}\n")
    _plant(tmp_path, "decisions/fam/n-1/instance.yaml", json.dumps(DECISION))
    assert (violations(tmp_path, [rel]) == []) is exempt
    # the same decision never exempts a publication state or a catalog status
    _plant(tmp_path, rel, "id: fam\nstate: published\n")
    assert len(violations(tmp_path, [rel])) == 1
