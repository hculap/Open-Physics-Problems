"""D-013 (c), D-040, RULES 1.2-1.4, brief section 8 gates 3, 4 and 8: no agent publishes on its own,
and no agent reviews or resolves.

`published` stands only with a valid `published_by` in the same file (RULES 1.3, D-040 b): on a
family's `state` (it covers the family's instances with `state: published`) or a catalog entry's
`state`. Valid means the schema's shape, a `login` that holds the roster role `maintainer`, a
`decision` that is an entry in docs/build/DECISIONS.md, and an `agent_check` file that exists
(tests/contracts/published_by.py). A `published` value anywhere else is never exempt.

`reviewed`, a Lean statement's `review: reviewed` and `resolved` stay person-only. Such a value is
exempt only together with a person's decision for exactly that target (RULES 1.2-1.4, 3.3), valid
against the decision schema, whose path matches its content, and whose reviewer holds the entry's
role in contracts/roster.yaml (`people`) and, where `decision_roles` names the kind, that role:
- a family's `state` and an instance's `state`: a `reviewed` entry in `decisions/<family>/family.yaml`
  with `instance` null (the family) or that instance's id;
- a Lean statement's `review: reviewed`: a `statement-reviewed` entry there naming the current
  `statement.version`;
- a catalog entry's `state: reviewed` and its `status: resolved`: a `reviewed` / `resolved` entry in
  `decisions/catalog/<entry>.yaml`;
- a family's `scientific_status: resolved`: a `resolved` entry in a file under `decisions/<family>/<instance>/`.
Nothing else is exempt, and a decision for one target never exempts another.

The scan reads the raw files from `git ls-files`, not through `oppcore.instances()`, which defaults a
missing instance state to `published` and hard-codes formal instances as published.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o  # noqa: E402
import published_by  # noqa: E402  (tests/contracts/published_by.py)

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


def _load_roster(repo: Path) -> tuple[dict[str, set[str]], dict[str, str]]:
    roster = o.load_yaml(repo / "contracts" / "roster.yaml")
    people = {str(p["login"]).casefold(): set(p.get("roles") or []) for p in roster.get("people") or []}
    return people, dict(roster.get("decision_roles") or {})


def _holds_role(repo: Path, entry: dict) -> bool:
    """The entry's reviewer holds the role the entry is made in, on the roster in `repo`."""
    people, decision_roles = _load_roster(repo)
    role = entry.get("role") or decision_roles.get(entry["kind"])
    if role is None or decision_roles.get(entry["kind"], role) != role:
        return False
    return role in people.get(entry["reviewer"].casefold(), set())


def _person_entries(repo: Path, rel: str, problem: str) -> list[dict]:
    """Entries of the decision file `rel` by a reviewer who holds their role, when the file validates
    and names `problem` with no submission; [] otherwise."""
    f = repo / rel
    if f.is_symlink() or not f.is_file():
        return []
    doc = o.load_yaml(f)
    if o.validate(doc, "decision") or doc["problem"] != problem or doc["submission_sha256"] is not None:
        return []
    return [e for e in doc["entries"] if _holds_role(repo, e)]


def resolved_by_a_person(repo: Path, family: str) -> bool:
    """RULES 1.2: a decisions/<family>/<instance>/ file with a `resolved` entry by a roster reviewer."""
    folder = repo / "decisions" / family
    if not folder.is_dir():
        return False
    for f in sorted(folder.glob("*/*.yaml")):
        doc = o.load_yaml(f)
        if o.validate(doc, "decision") or doc["problem"] != f"{family}/{f.parent.name}":
            continue
        if any(e["kind"] == "resolved" and _holds_role(repo, e) for e in doc["entries"]):
            return True
    return False


INSTANCE_STATE = re.compile(r"\$\.instances\[(\d+)\]\.state")


def decided_by_a_person(repo: Path, rel: str, doc, path: str, value) -> bool:
    """True only when a person's decision exempts exactly this value at this path of this file."""
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "problems" and parts[2] == "problem.yaml" and isinstance(doc, dict):
        family = parts[1]
        if path == "$.scientific_status":
            return resolved_by_a_person(repo, family)
        entries = _person_entries(repo, f"decisions/{family}/family.yaml", family)
        if path == "$.state":
            return any(e["kind"] == value and e.get("instance") is None for e in entries)
        m = INSTANCE_STATE.fullmatch(path)
        if m:
            inst = (doc.get("instances") or [])[int(m.group(1))]
            iid = inst.get("id") if isinstance(inst, dict) else None
            return iid is not None and any(e["kind"] == value and e.get("instance") == iid for e in entries)
        if path == "$.statement.review":
            version = (doc.get("statement") or {}).get("version")
            return any(e["kind"] == "statement-reviewed" and e["statement_version"] == version for e in entries)
        return False
    if len(parts) == 2 and parts[0] == "catalog" and parts[1].endswith(".yaml") and isinstance(doc, dict):
        entry = parts[1][:-len(".yaml")]
        if doc.get("id") != entry or path not in ("$.state", "$.status"):
            return False
        entries = _person_entries(repo, f"decisions/catalog/{entry}.yaml", f"catalog/{entry}")
        return any(e["kind"] == value for e in entries)
    return False


def publishable(rel: str, doc, path: str, value) -> bool:
    """A value D-040 lets a maintainer publish: `state: published` of a family, of one of its
    instances, or of a catalog entry whose `id` is its file name."""
    if value != "published" or not isinstance(doc, dict):
        return False
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "problems" and parts[2] == "problem.yaml":
        return path == "$.state" or INSTANCE_STATE.fullmatch(path) is not None
    if len(parts) == 2 and parts[0] == "catalog" and parts[1].endswith(".yaml"):
        return path == "$.state" and doc.get("id") == parts[1][:-len(".yaml")]
    return False


def violations(repo: Path, files: list[str]) -> list[str]:
    out = []
    for rel in scanned(files):
        try:
            doc = load(repo, rel)
        except (o.ContractError, UnicodeDecodeError, OSError) as exc:
            out.append(f"{rel}: cannot be read, so it cannot be shown free of published/reviewed/resolved ({exc})")
            continue
        for path, key, value in marks(doc):
            if publishable(rel, doc, path, value):
                why = published_by.problems(repo, doc.get("published_by"))
                if why:
                    out.append(f"{rel}: {path} is {value!r} without a valid `published_by` (RULES 1.3, D-040 b): "
                               + "; ".join(why))
                continue
            if decided_by_a_person(repo, rel, doc, path, value):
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


NEEDS_PUBLISHED_BY = "without a valid `published_by` (RULES 1.3, D-040 b): there is no `published_by`"
PERSON_ONLY = "; only a person may set it"


@pytest.mark.req("R-A-83", "R-B-143")
@pytest.mark.parametrize("rel, text, where, says", [
    ("problems/fam/problem.yaml", "id: fam\nstate: published\n", "$.state is 'published'", NEEDS_PUBLISHED_BY),
    ("problems/fam/problem.yaml", "id: fam\nstate: reviewed\n", "$.state is 'reviewed'", PERSON_ONLY),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\ninstances:\n  - id: n-1\n    state: published\n",
     "$.instances[0].state is 'published'", NEEDS_PUBLISHED_BY),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\nstatement:\n  version: 1\n  review: reviewed\n",
     "$.statement.review is 'reviewed'", PERSON_ONLY),
    ("problems/fam/problem.yaml", "id: fam\nstate: draft\nscientific_status: resolved\n",
     "$.scientific_status is 'resolved'", PERSON_ONLY),
    ("catalog/entry.yaml", "id: entry\nstate: published\nstatus: open\n", "$.state is 'published'", NEEDS_PUBLISHED_BY),
    ("catalog/entry.yaml", "id: entry\nstate: draft\nstatus: resolved\n", "$.status is 'resolved'", PERSON_ONLY),
    ("formal/SHORTLIST.yaml", "candidates:\n  - id: x\n    state: reviewed\n", "$.candidates[0].state is 'reviewed'",
     PERSON_ONLY),
    # `published` outside a problem.yaml or catalog entry has no published_by to stand on
    ("site/data.json", '{"items": [{"state": "published"}]}', "$.items[0].state is 'published'", PERSON_ONLY),
    ("formal/SHORTLIST.yaml", "candidates:\n  - id: x\n    state: published\n", "$.candidates[0].state is 'published'",
     PERSON_ONLY),
])
def test_a_planted_human_only_value_is_named(tmp_path, rel, text, where, says):
    _plant(tmp_path, rel, text)
    _roster(tmp_path, "  - login: hculap\n    roles: [maintainer]\n")
    [msg] = violations(tmp_path, [rel])
    assert msg.startswith(f"{rel}: {where}"), msg
    assert msg[len(f"{rel}: {where}"):].lstrip().startswith(says.lstrip()), msg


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


# ---------------------------------------------------------------------------
# Publication by a maintainer's recorded instruction (RULES 1.3, D-040 b)
# ---------------------------------------------------------------------------

CHECK = "docs/build/evidence/content-check/fam.yaml"
PUBLISHED_BY = {"login": "maint", "decision": "D-040", "read_by_person": False, "agent_check": CHECK}
PEOPLE = ("  - login: maint\n    roles: [maintainer]\n  - login: physicist\n    roles: [scientific]\n"
          "  - login: leanist\n    roles: [lean]\n")


def _publication_repo(tmp_path: Path) -> None:
    _roster(tmp_path, PEOPLE)
    _plant(tmp_path, "docs/build/DECISIONS.md", "# Decisions\n\n## D-040 A maintainer publishes\n- text\n")
    _plant(tmp_path, CHECK, "checked: true\n")


def _published(tmp_path: Path, rel: str, doc: dict) -> None:
    _plant(tmp_path, rel, json.dumps(doc))


@pytest.mark.req("R-A-83", "R-B-143")
def test_published_stands_with_a_valid_published_by_on_its_family_or_catalog_entry(tmp_path):
    _publication_repo(tmp_path)
    fam = {"id": "fam", "state": "published", "published_by": PUBLISHED_BY,
           "instances": [{"id": "n-1", "state": "published"}, {"id": "n-2", "state": "draft"}]}
    _published(tmp_path, "problems/fam/problem.yaml", fam)
    assert violations(tmp_path, ["problems/fam/problem.yaml"]) == []
    entry = {"id": "entry", "state": "published", "status": "open", "published_by": PUBLISHED_BY}
    _published(tmp_path, "catalog/entry.yaml", entry)
    assert violations(tmp_path, ["catalog/entry.yaml"]) == []
    # published_by never stands in for a person's review or resolution
    _published(tmp_path, "problems/fam/problem.yaml", dict(fam, state="reviewed", statement={"version": 1,
                                                                                            "review": "reviewed"}))
    assert _paths(violations(tmp_path, ["problems/fam/problem.yaml"])) == {"$.state", "$.statement.review"}
    _published(tmp_path, "catalog/entry.yaml", dict(entry, status="resolved"))
    assert _paths(violations(tmp_path, ["catalog/entry.yaml"])) == {"$.status"}
    _published(tmp_path, "problems/fam/problem.yaml", dict(fam, scientific_status="resolved"))
    assert _paths(violations(tmp_path, ["problems/fam/problem.yaml"])) == {"$.scientific_status"}


@pytest.mark.parametrize("change, why", [
    ({"login": "physicist"}, "does not hold the role `maintainer`"),
    ({"login": "stranger"}, "does not hold the role `maintainer`"),
    ({"login": "Some One"}, "login: 'Some One' does not match"),
    ({"decision": "D-999"}, "D-999 is not an entry"),
    ({"decision": "D-40"}, "decision: 'D-40' does not match"),
    ({"decision": "decision D-040"}, "decision: 'decision D-040' does not match"),
    ({"agent_check": "docs/build/evidence/content-check/missing.yaml"}, "is not a file in the repository"),
    ({"agent_check": "docs/build/evidence/content-check/../../../../etc/passwd.yaml"}, "agent_check: "),
    ({"agent_check": "/etc/passwd"}, "agent_check: '/etc/passwd' does not match"),
    ({"agent_check": "docs/build/DECISIONS.md"}, "agent_check: 'docs/build/DECISIONS.md' does not match"),
    ({"read_by_person": "no"}, "read_by_person: 'no' is not of type 'boolean'"),
    ({"read_by_person": None}, "'read_by_person' is a required property"),
    ({"reviewed_by": "maint"}, "Additional properties are not allowed"),
])
def test_an_invalid_published_by_is_named(tmp_path, change, why):
    _publication_repo(tmp_path)
    pb = {k: v for k, v in dict(PUBLISHED_BY, **change).items() if v is not None}     # None: the key is missing
    _published(tmp_path, "problems/fam/problem.yaml", {"id": "fam", "state": "published", "published_by": pb})
    [msg] = violations(tmp_path, ["problems/fam/problem.yaml"])
    assert "without a valid `published_by`" in msg and why in msg, msg


def test_published_by_must_be_in_the_same_file_and_the_check_must_be_a_regular_file(tmp_path):
    _publication_repo(tmp_path)
    # an instance's `published` stands on its own family's published_by only
    _published(tmp_path, "problems/fam/problem.yaml",
               {"id": "fam", "state": "draft", "instances": [{"id": "n-1", "state": "published"}]})
    _published(tmp_path, "problems/other/problem.yaml", {"id": "other", "state": "published", "published_by": PUBLISHED_BY})
    assert _paths(violations(tmp_path, ["problems/fam/problem.yaml"])) == {"$.instances[0].state"}
    # a catalog entry whose id is not its file name is not that entry
    _published(tmp_path, "catalog/entry.yaml", {"id": "else", "state": "published", "published_by": PUBLISHED_BY})
    assert violations(tmp_path, ["catalog/entry.yaml"])[0].endswith(
        "only a person may set it (brief section 8 gates 3, 4 and 8, DECISIONS D-013 c), and no decision file "
        "records a named human reviewer for it")
    # a symlinked agent check does not count
    (tmp_path / CHECK).unlink()
    (tmp_path / CHECK).symlink_to(tmp_path / "docs/build/DECISIONS.md")
    _published(tmp_path, "catalog/entry.yaml", {"id": "entry", "state": "published", "published_by": PUBLISHED_BY})
    [msg] = violations(tmp_path, ["catalog/entry.yaml"])
    assert "is not a file in the repository" in msg


# ---------------------------------------------------------------------------
# A person's review decisions (RULES 1.3, 1.4, 3.3; question 9)
# ---------------------------------------------------------------------------

REVIEWER_OF = {"reviewed": ("physicist", "scientific"), "statement-reviewed": ("leanist", "lean"),
               "resolved": ("physicist", "scientific")}
FAMILY = ("id: fam\nstate: {state}\nstatement:\n  version: 2\n  review: {review}\n"
          "instances:\n  - id: n-1\n    state: {s1}\n  - id: n-2\n    state: draft\n")
EVERY = {"$.state", "$.statement.review", "$.instances[0].state"}


def _entry(kind: str, reviewer: str | None = None, **extra) -> dict:
    login, role = REVIEWER_OF[kind]
    e = {"kind": kind, "date": "2026-12-01", "reviewer": reviewer or login, "role": role,
         "reason": "I read the sources and the wording"}
    e.update(extra)
    return e


def _decision_file(tmp_path: Path, rel: str, problem: str, *entries: dict) -> None:
    _plant(tmp_path, rel, json.dumps({"problem": problem, "submission_sha256": None, "entries": list(entries)}))


def _paths(found: list[str]) -> set[str]:
    """The json paths named in violation messages `<file>: <path> is <value>...`."""
    return {m.split(": ", 1)[1].split(" is ", 1)[0] for m in found}


@pytest.mark.req("R-A-83", "R-B-143")
@pytest.mark.parametrize("state, review, s1, entry, cleared", [
    ("reviewed", "provisional", "draft", _entry("reviewed"), "$.state"),
    ("reviewed", "provisional", "draft", _entry("reviewed", instance=None), "$.state"),
    ("draft", "provisional", "reviewed", _entry("reviewed", instance="n-1"), "$.instances[0].state"),
    ("draft", "reviewed", "draft", _entry("statement-reviewed", statement_version=2), "$.statement.review"),
])
def test_a_person_s_decision_exempts_exactly_its_target(tmp_path, state, review, s1, entry, cleared):
    rel = "problems/fam/problem.yaml"
    _roster(tmp_path, PEOPLE)
    # every person-only value at once: the decision clears its own target and nothing else
    _plant(tmp_path, rel, FAMILY.format(state="reviewed", review="reviewed", s1="reviewed"))
    assert _paths(violations(tmp_path, [rel])) == EVERY
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", entry)
    assert _paths(violations(tmp_path, [rel])) == EVERY - {cleared}
    # the target alone: nothing is left
    _plant(tmp_path, rel, FAMILY.format(state=state, review=review, s1=s1))
    assert violations(tmp_path, [rel]) == []
    # the same entry in another family's file exempts nothing here
    (tmp_path / "decisions/fam/family.yaml").unlink()
    _decision_file(tmp_path, "decisions/other/family.yaml", "other", entry)
    assert _paths(violations(tmp_path, [rel])) == {cleared}


@pytest.mark.parametrize("entry, why", [
    (_entry("reviewed", instance="n-2"), "names an instance, not the family"),
    (_entry("reviewed", instance="n-1"), "names an instance, not the family"),
    (_entry("statement-reviewed", statement_version=2), "a statement review is not the family's review"),
    (_entry("reviewed", reviewer="maint"), "the reviewer is not a scientific reviewer"),
    (_entry("reviewed", reviewer="stranger"), "the reviewer is not on the roster"),
    (dict(_entry("reviewed"), role="lean"), "the role does not fit the kind: the file does not validate"),
    (_entry("reviewed", reviewer="Some One"), "the reviewer is not a login: the file does not validate"),
    (dict(_entry("reviewed"), kind="published", role="maintainer"), "`published` is not a decision kind (D-040)"),
])
def test_a_family_state_is_not_exempted_by_any_other_decision(tmp_path, entry, why):
    rel = "problems/fam/problem.yaml"
    _roster(tmp_path, PEOPLE)
    _plant(tmp_path, rel, FAMILY.format(state="reviewed", review="provisional", s1="draft"))
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", entry)
    assert _paths(violations(tmp_path, [rel])) == {"$.state"}, why


def test_a_statement_review_is_exempt_only_for_the_version_reviewed_by_a_lean_reviewer(tmp_path):
    rel = "problems/fam/problem.yaml"
    _roster(tmp_path, PEOPLE)
    _plant(tmp_path, rel, FAMILY.format(state="draft", review="reviewed", s1="draft"))
    v1 = _entry("statement-reviewed", statement_version=1)
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", v1)
    assert _paths(violations(tmp_path, [rel])) == {"$.statement.review"}, "version 2 was never reviewed"
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", v1,
                   _entry("statement-reviewed", reviewer="maint", statement_version=2))
    assert _paths(violations(tmp_path, [rel])) == {"$.statement.review"}, "a maintainer is not a Lean reviewer"
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", v1, _entry("statement-reviewed", statement_version=2))
    assert violations(tmp_path, [rel]) == []


def test_the_role_the_roster_names_for_a_kind_wins(tmp_path):
    rel = "problems/fam/problem.yaml"
    _plant(tmp_path, "contracts/roster.yaml", "version: 1\npeople:\n" + PEOPLE +
           "decision_roles:\n  resolved: scientific\n  reviewed: lean\n")
    _plant(tmp_path, rel, FAMILY.format(state="reviewed", review="provisional", s1="draft"))
    _decision_file(tmp_path, "decisions/fam/family.yaml", "fam", _entry("reviewed"))
    assert _paths(violations(tmp_path, [rel])) == {"$.state"}


def test_a_decision_file_at_another_path_or_for_another_target_exempts_nothing(tmp_path):
    rel = "problems/fam/problem.yaml"
    _roster(tmp_path, PEOPLE)
    _plant(tmp_path, rel, FAMILY.format(state="reviewed", review="provisional", s1="draft"))
    for elsewhere in ("decisions/fam/n-1/instance.yaml", "decisions/fam/families.yaml", "decisions/catalog/fam.yaml"):
        _decision_file(tmp_path, elsewhere, "fam", _entry("reviewed"))
    assert _paths(violations(tmp_path, [rel])) == {"$.state"}
    _decision_file(tmp_path, "decisions/fam/family.yaml", "other", _entry("reviewed"))
    assert _paths(violations(tmp_path, [rel])) == {"$.state"}, "the file's problem must name its folder"


@pytest.mark.req("R-A-83", "R-B-143")
@pytest.mark.parametrize("text, entries, every, left", [
    ("id: entry\nstate: reviewed\nstatus: open\n", [_entry("reviewed")], {"$.state"}, set()),
    ("id: entry\nstate: draft\nstatus: resolved\n", [_entry("resolved")], {"$.status"}, set()),
    ("id: entry\nstate: reviewed\nstatus: resolved\n", [_entry("reviewed")], {"$.state", "$.status"}, {"$.status"}),
    ("id: entry\nstate: reviewed\nstatus: resolved\n", [_entry("resolved")], {"$.state", "$.status"}, {"$.state"}),
    ("id: entry\nstate: draft\nstatus: resolved\n", [_entry("resolved", reviewer="maint")], {"$.status"}, {"$.status"}),
    ("id: entry\nstate: draft\nstatus: resolved\n", [dict(_entry("resolved"), role="maintainer")], {"$.status"},
     {"$.status"}),
    ("id: other\nstate: reviewed\nstatus: open\n", [_entry("reviewed")], {"$.state"}, {"$.state"}),
])
def test_a_catalog_review_or_resolved_status_needs_a_person_s_decision_on_that_entry(tmp_path, text, entries, every,
                                                                                    left):
    rel = "catalog/entry.yaml"
    _roster(tmp_path, PEOPLE)
    _plant(tmp_path, rel, text)
    assert _paths(violations(tmp_path, [rel])) == every
    _decision_file(tmp_path, "decisions/catalog/entry.yaml", "catalog/entry", *entries)
    assert _paths(violations(tmp_path, [rel])) == left
    # the same entries on another catalog entry exempt nothing here
    (tmp_path / "decisions/catalog/entry.yaml").unlink()
    _decision_file(tmp_path, "decisions/catalog/else.yaml", "catalog/else", *entries)
    assert _paths(violations(tmp_path, [rel])) == every
