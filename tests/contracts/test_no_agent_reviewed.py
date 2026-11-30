"""D-013 (c), D-040, RULES 1.2-1.4, brief section 8 gates 3, 4 and 8: no agent publishes on its own,
and no agent reviews or resolves.

`published` stands only with a valid `published_by` in the same file (RULES 1.3, D-040 b): on a
family's `state` (it covers the family's instances with `state: published`) or a catalog entry's
`state`. Valid means the schema's shape, a `login` that holds the roster role `maintainer`, a
`decision` that is an entry in docs/build/DECISIONS.md, and an `agent_check` file that exists
(tests/contracts/published_by.py). That check must also name the family or entry exactly once, with
a verdict other than `fail` (D-040 d), and give the gaps that are its `known_gaps`, word for word
and in order (D-040 c); the only differences allowed are the changes in GAP_CHANGES, each recorded
in that check file's `lead_notes`. No other check under docs/build/evidence/content-check/ may give
the item the verdict `fail`, unless `published_by.decision` is an entry other than D-040 that names
the item's path (D-040 d, CONF2-06). A `published` value anywhere else is never exempt.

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
                elif path == "$.state":         # the family or the catalog entry the agent check names
                    why = published_by.agent_check_problems(repo, rel, doc, GAP_CHANGES)
                    if why:
                        out.append(f"{rel}: {path} is {value!r} {AGAINST_CHECK}" + "; ".join(why))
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
    # an agent check in the format of docs/build/evidence/content-check/catalog.yaml, naming both items
    _plant(tmp_path, CHECK, json.dumps([{"item": "problems/fam", "verdict": "pass", "checked": [], "gaps": [],
                                         "problems": []},
                                        {"item": "catalog/entry.yaml", "verdict": "gaps", "checked": [], "gaps": [],
                                         "problems": []}]))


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


# ---------------------------------------------------------------------------
# D-040 (c) and (d): the agent check names every published item, did not fail it, and its gaps
# are the item's known_gaps, never filled in (CONF2-06)
# ---------------------------------------------------------------------------

CONTENT_CHECKS = "docs/build/evidence/content-check/"
FAMILIES_CHECK = CONTENT_CHECKS + "families.yaml"
# Every change of a gap between the agent check and the published file, one line each, keyed by
# (agent check file, item, the gap as the check gives it) -> (the gap as published, None when it was
# dropped; words of that check file's `lead_notes` entry that records the change).
NOTE_REFERENCE = "The published Thomson gaps drop 'no instance has a recomputed reference'."   # lead_notes[2]
NOTE_BUILD = "So the published gap text drops 'no build is recorded'"                         # lead_notes[0]
GAP_CHANGES = {
    (FAMILIES_CHECK, "problems/thomson",
     "No instance has a recomputed reference yet (recomputed: null in every baseline). Until the record workflow's "
     "reference job runs on the pinned runner and a maintainer copies its result into the baseline, results are "
     "recorded as valid but none sets a platform record and no literature claim is made."): (None, NOTE_REFERENCE),
    (FAMILIES_CHECK, "problems/lorentz-restricted-connected",
     "Challenge.lean has not been built in this repository; no build log is recorded here. Its signature is "
     "Physlib's, which Physlib type-checks at the pinned commit."): (None, NOTE_BUILD),
    (FAMILIES_CHECK, "problems/solid-sphere-inertia-tensor",
     "The statement comes from a Physlib doc string. Physlib never type-checks those, and no build of Challenge.lean "
     "is recorded in this repository. The shortlist says it elaborates at the pinned commit, but no log backs that."):
        ("The statement comes from a Physlib doc string. Physlib never type-checks those.", NOTE_BUILD),
    (FAMILIES_CHECK, "problems/qho-hamiltonian-essentially-self-adjoint",
     "Physlib gives no formal statement for this item; the Lean statement was written by an agent. No build of "
     "Challenge.lean is recorded in this repository, and nothing in the repository says it elaborates."):
        ("Physlib gives no formal statement for this item; the Lean statement was written by an agent.", NOTE_BUILD),
    (FAMILIES_CHECK, "problems/qho-number-operators-essentially-self-adjoint",
     "Physlib's to-do item has no formal statement; the Lean statement was written by an agent. No build of "
     "Challenge.lean is recorded in this repository, and nothing in the repository says it elaborates."):
        ("Physlib's to-do item has no formal statement; the Lean statement was written by an agent.", NOTE_BUILD),
}
AGAINST_CHECK = "against its agent check (D-040 c, d): "


def published_items(repo: Path) -> dict[str, tuple[str, dict]]:
    """item name as the agent checks write it -> (file, document), for every `state: published`
    family and catalog entry tracked in `repo`."""
    out = {}
    for rel in tracked_files(repo):
        item = published_by.agent_check_item(rel)
        if item is not None:
            doc = load(repo, rel)
            if isinstance(doc, dict) and doc.get("state") == "published":
                out[item] = (rel, doc)
    return out


@pytest.mark.req("R-A-83", "R-B-143")
def test_every_published_item_is_named_by_a_check_that_did_not_fail_it_with_its_gaps():
    items = published_items(REPO)
    # not vacuous: the five families and the 23 catalog entries D-040 published
    assert sum(i.startswith("problems/") for i in items) >= 5 and sum(i.startswith("catalog/") for i in items) >= 23
    for item, (rel, doc) in sorted(items.items()):
        assert published_by.agent_check_problems(REPO, rel, doc, GAP_CHANGES) == [], item


def test_every_gap_change_is_used_and_cited_in_the_check_s_lead_notes():
    items = published_items(REPO)
    for (check, item, original), (published, note) in GAP_CHANGES.items():
        assert any(note in n for n in published_by.lead_notes(REPO, check)), (check, note)
        [entry] = [e for e in published_by.check_report(REPO, check) if e.get("item") == item]
        assert original in entry["gaps"], (item, original)
        _rel, doc = items[item]
        assert doc["published_by"]["agent_check"] == check, item
        assert original not in doc["known_gaps"], item
        assert published is None or published in doc["known_gaps"], item


def _real_publication_repo(tmp_path: Path) -> None:
    """The roster, DECISIONS.md and agent checks of this repository, copied byte for byte."""
    for rel in ["contracts/roster.yaml", "docs/build/DECISIONS.md"] + \
            [f for f in tracked_files(REPO) if f.startswith(CONTENT_CHECKS) and f.endswith(published_by.CHECK_SUFFIXES)]:
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((REPO / rel).read_bytes())


def test_publishing_an_entry_the_agent_check_failed_is_named(tmp_path):
    """catalog.yaml fails kochen-specker-3d-minimum; it stays draft (D-040 d), whatever its gaps say."""
    rel = "catalog/kochen-specker-3d-minimum.yaml"
    check = CONTENT_CHECKS + "catalog.yaml"
    [entry] = [e for e in published_by.check_report(REPO, check) if e.get("item") == rel]
    assert entry["verdict"] == "fail"
    _real_publication_repo(tmp_path)
    doc = load(REPO, rel)
    assert doc["state"] == "draft"
    doc.update(state="published", known_gaps=entry["gaps"],
               published_by={"login": "hculap", "decision": "D-040", "read_by_person": False, "agent_check": check})
    _plant(tmp_path, rel, json.dumps(doc))
    [msg] = violations(tmp_path, [rel])
    assert msg == (f"{rel}: $.state is 'published' {AGAINST_CHECK}{check} gives {rel} the verdict 'fail'; "
                   "an item that fails stays draft"), msg


GAPPED = sorted(i for i, (_r, d) in published_items(REPO).items() if d.get("known_gaps"))


def _one_character(gaps: list[str]) -> list[str]:
    g = list(gaps)
    g[-1] = g[-1][:-1] + ("!" if g[-1][-1] != "!" else ".")
    return g


@pytest.mark.parametrize("edit", [_one_character, lambda g: g[:-1], lambda g: g + ["An invented gap."],
                                  lambda g: g[::-1] if len(g) > 1 else g + g, lambda g: []],
                         ids=["one-character", "dropped", "invented", "reordered", "emptied"])
@pytest.mark.parametrize("item", GAPPED)
def test_a_known_gap_that_is_not_the_check_s_is_named(tmp_path, item, edit):
    assert len(GAPPED) >= 13, GAPPED            # Thomson, the four formal families, 8 catalog entries
    rel, doc = published_items(REPO)[item]
    _real_publication_repo(tmp_path)
    _plant(tmp_path, rel, json.dumps(dict(doc, known_gaps=edit(doc["known_gaps"]))))
    assert violations(tmp_path, [rel]) == [f"{rel}: $.state is 'published' {AGAINST_CHECK}its known_gaps are not "
                                           f"the gaps {doc['published_by']['agent_check']} gives {item}; gaps are "
                                           "shown as the check found them and never filled in"]


def test_a_gap_change_stands_only_with_its_lead_note(tmp_path):
    rel = "problems/thomson/problem.yaml"
    _real_publication_repo(tmp_path)
    _plant(tmp_path, rel, (REPO / rel).read_text(encoding="utf-8"))
    assert violations(tmp_path, [rel]) == []
    checks = o.load_yaml(REPO / FAMILIES_CHECK)
    checks["lead_notes"] = [n for n in checks["lead_notes"] if NOTE_REFERENCE not in n]
    _plant(tmp_path, FAMILIES_CHECK, json.dumps(checks))
    [msg] = violations(tmp_path, [rel])
    assert "its known_gaps are not the gaps" in msg, msg


@pytest.mark.parametrize("check, says", [
    ([{"item": "catalog/other.yaml", "verdict": "pass", "gaps": []}], "does not name catalog/entry.yaml"),
    ([{"item": "catalog/entry.yaml", "verdict": "pass", "gaps": []}] * 2, "names catalog/entry.yaml 2 times"),
    ([{"item": "catalog/entry.yaml", "verdict": "fail", "gaps": []}], "gives catalog/entry.yaml the verdict 'fail'"),
    ([{"item": "catalog/entry.yaml", "verdict": "unsure", "gaps": []}], "the verdict 'unsure', not pass or gaps"),
    ([{"item": "catalog/entry.yaml", "verdict": "pass"}], "has no list of gap texts for catalog/entry.yaml"),
    ([{"item": "catalog/entry.yaml", "verdict": "pass", "gaps": [1]}], "has no list of gap texts for"),
    ({"checked_at": "2026-11-30"}, "is not an agent check report"),
    ("checked: true", "is not an agent check report"),
], ids=["not-named", "named-twice", "failed", "unknown-verdict", "no-gaps", "gap-not-text", "no-report", "not-yaml-report"])
def test_an_agent_check_that_does_not_back_the_item_is_named(tmp_path, check, says):
    _publication_repo(tmp_path)
    _plant(tmp_path, CHECK, check if isinstance(check, str) else json.dumps(check))
    _published(tmp_path, "catalog/entry.yaml", {"id": "entry", "state": "published", "status": "open",
                                                "published_by": PUBLISHED_BY})
    [msg] = violations(tmp_path, ["catalog/entry.yaml"])
    assert msg.startswith(f"catalog/entry.yaml: $.state is 'published' {AGAINST_CHECK}{CHECK} ") and says in msg, msg


# ---------------------------------------------------------------------------
# D-040 (d): an item that any agent check fails stays draft, whichever check its published_by names.
# The only exception is Szymon's own word for that item: a `published_by.decision` other than
# D-040 whose DECISIONS entry names the item's path (CONF2-06).
# ---------------------------------------------------------------------------

KOCHEN = "catalog/kochen-specker-3d-minimum.yaml"
RECHECK = CONTENT_CHECKS + "catalog-recheck.yaml"


def _fails_unless(check: str, item: str) -> str:
    return (f"{check} gives {item} the verdict 'fail'; an item that fails stays draft unless its "
            f"`published_by.decision` is a DECISIONS entry other than D-040 that names {item}")


def _kochen_against_the_recheck(tmp_path: Path, decision: str = "D-040", decisions: str = "") -> str:
    """Kochen-Specker published on the real checks with the recheck (verdict `gaps`) as its agent
    check and its gaps word for word; `decisions` is appended to the real DECISIONS.md."""
    _real_publication_repo(tmp_path)
    if decisions:
        with (tmp_path / "docs/build/DECISIONS.md").open("a", encoding="utf-8") as f:
            f.write(decisions)
    [entry] = [e for e in published_by.check_report(REPO, RECHECK) if e.get("item") == KOCHEN]
    assert entry["verdict"] == "gaps"
    doc = dict(load(REPO, KOCHEN), state="published", known_gaps=entry["gaps"],
               published_by={"login": "hculap", "decision": decision, "read_by_person": False,
                             "agent_check": RECHECK})
    _plant(tmp_path, KOCHEN, json.dumps(doc))
    return KOCHEN


@pytest.mark.req("R-A-83", "R-B-143")
def test_an_item_another_check_failed_is_refused_against_a_check_that_did_not(tmp_path):
    """catalog.yaml fails kochen-specker-3d-minimum and catalog-recheck.yaml gives it `gaps`: citing
    the recheck under D-040 does not publish it."""
    [failed] = [e for e in published_by.check_report(REPO, CONTENT_CHECKS + "catalog.yaml") if e.get("item") == KOCHEN]
    assert failed["verdict"] == "fail"
    rel = _kochen_against_the_recheck(tmp_path)
    assert violations(tmp_path, [rel]) == [
        f"{rel}: $.state is 'published' {AGAINST_CHECK}{_fails_unless(CONTENT_CHECKS + 'catalog.yaml', KOCHEN)}"]


OWN_WORD = ("\n## D-999 Szymon publishes the Kochen-Specker entry over the first check's fail\n"
            "- He read `catalog/kochen-specker-3d-minimum.yaml` and its recheck and publishes it.\n")


def test_a_decision_other_than_d040_that_names_the_item_s_path_lifts_another_check_s_fail(tmp_path):
    rel = _kochen_against_the_recheck(tmp_path, "D-999", OWN_WORD)
    assert violations(tmp_path, [rel]) == []


@pytest.mark.parametrize("decision, decisions", [
    ("D-040", OWN_WORD),
    ("D-040", "\n## D-040 A second D-040 heading that names catalog/kochen-specker-3d-minimum.yaml\n"),
    ("D-999", "\n## D-999 Szymon publishes an entry\n- It names no path.\n"
              "\n## D-998 Another entry\n- It names catalog/kochen-specker-3d-minimum.yaml.\n"),
    ("D-999", "\n## D-999 Szymon publishes catalog/kochen-specker-3d-minimum.yaml.bak\n"),
    ("D-999", "\n## D-999 Szymon publishes xcatalog/kochen-specker-3d-minimum.yaml\n"),
], ids=["d040-cited", "d040-names-it", "named-in-another-entry", "longer-path", "prefixed-path"])
def test_only_a_non_d040_entry_that_names_the_item_s_path_lifts_the_fail(tmp_path, decision, decisions):
    rel = _kochen_against_the_recheck(tmp_path, decision, decisions)
    assert violations(tmp_path, [rel]) == [
        f"{rel}: $.state is 'published' {AGAINST_CHECK}{_fails_unless(CONTENT_CHECKS + 'catalog.yaml', KOCHEN)}"]


@pytest.mark.parametrize("decision, names, lifted", [
    ("D-041", "problems/fam", True), ("D-041", "`problems/fam/problem.yaml`", True),
    ("D-041", "problems/fam2", False), ("D-041", "problems/family", False), ("D-041", "catalog/entry.yaml", False),
    ("D-040", "problems/fam", False),          # D-040 is the agents' publication, never Szymon's word for one item
])
def test_a_family_s_path_is_matched_whole(tmp_path, decision, names, lifted):
    _publication_repo(tmp_path)
    other = CONTENT_CHECKS + "other.yaml"
    _plant(tmp_path, other, json.dumps([{"item": "problems/fam", "verdict": "fail", "gaps": []}]))
    _plant(tmp_path, "docs/build/DECISIONS.md", f"# Decisions\n\n## D-040 A maintainer publishes\n- It is {names}.\n\n"
                                                f"## D-041 Szymon publishes one family\n- It is {names}.\n")
    rel = "problems/fam/problem.yaml"
    _published(tmp_path, rel, {"id": "fam", "state": "published", "published_by": dict(PUBLISHED_BY, decision=decision)})
    assert violations(tmp_path, [rel]) == ([] if lifted else
                                           [f"{rel}: $.state is 'published' {AGAINST_CHECK}"
                                            f"{_fails_unless(other, 'problems/fam')}"])


@pytest.mark.parametrize("name, text, says", [
    ("broken.yaml", "checked: true", "broken.yaml is not an agent check report"),
    ("broken.yaml", "- item: [unclosed", "broken.yaml cannot be read"),
    ("nested/deeper.yml", json.dumps([{"item": "catalog/entry.yaml", "verdict": "fail", "gaps": []}]),
     "nested/deeper.yml gives catalog/entry.yaml the verdict 'fail'"),
    ("other.json", json.dumps([{"item": "catalog/entry.yaml", "verdict": "fail", "gaps": []}]),
     "other.json gives catalog/entry.yaml the verdict 'fail'"),
], ids=["not-a-report", "unreadable", "nested-yml", "json"])
def test_every_data_file_among_the_checks_is_read_and_a_broken_one_refuses(tmp_path, name, text, says):
    """A `fail` cannot be hidden by breaking its file, nesting it or giving it another data suffix;
    notes and logs (.md, .txt) are not checks."""
    _publication_repo(tmp_path)
    _plant(tmp_path, CONTENT_CHECKS + "notes.md", "- item: catalog/entry.yaml\n  verdict: fail\n")
    _plant(tmp_path, CONTENT_CHECKS + "build.txt", "verdict: fail\n")
    rel = "catalog/entry.yaml"
    _published(tmp_path, rel, {"id": "entry", "state": "published", "status": "open", "published_by": PUBLISHED_BY})
    assert violations(tmp_path, [rel]) == []
    _plant(tmp_path, CONTENT_CHECKS + name, text)
    [msg] = violations(tmp_path, [rel])
    assert msg.startswith(f"{rel}: $.state is 'published' {AGAINST_CHECK}{CONTENT_CHECKS}") and says in msg, msg
