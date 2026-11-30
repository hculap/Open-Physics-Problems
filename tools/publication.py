"""D-040 (b), RULES 1.3: whether a `published_by` record holds on a checkout of the repository.

The schema checks its shape. This checks what the schema cannot see, on the given checkout (the
base commit when a route runs it, SR3-04):
- `login` holds the roster role `maintainer` in contracts/roster.yaml;
- `decision` is an entry heading in docs/build/DECISIONS.md;
- `agent_check` is a regular file in the repository (not a symlink, not outside it).

`agent_check_problems` then reads that check (D-040 c, d): it names the item once, its verdict is
not `fail`, and its gaps are the item's `known_gaps`. No other check in
docs/build/evidence/content-check/ may fail the item, unless the decision is Szymon's own word for
it (a DECISIONS entry other than D-040 that names the item's path).

`route_problems` runs both on a problem.yaml or catalog entry as a PR's head holds it, against the
PR's base checkout, so a PR can never add the roster role, the DECISIONS entry or the check file that
would back its own publication. tools/ci.py runs it in the problem and catalog routes; the repository
guard tests/contracts/test_no_agent_reviewed.py runs the same functions over main (it imports them
through tests/contracts/published_by.py).

A module, not a script: its callers declare its dependencies (pyyaml, jsonschema, referencing) in
their PEP 723 headers, as for oppcore.py.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
import oppcore as o  # noqa: E402

DECISION_HEADING = re.compile(r"^## (D-\d{3})\b", re.MULTILINE)


def _shape_errors(pb) -> list[str]:
    from jsonschema import Draft202012Validator

    v = Draft202012Validator(o.schema("problem")["properties"]["published_by"], registry=o._registry())
    return [f"{'/'.join(map(str, e.absolute_path)) or 'published_by'}: {e.message}" for e in v.iter_errors(pb)]


def problems(repo: Path, pb) -> list[str]:
    """Why `pb` is not a valid `published_by` on the checkout at `repo`; [] when it is."""
    if pb is None:
        return ["there is no `published_by` (D-040 b)"]
    errs = _shape_errors(pb)
    if errs:
        return errs
    roster = o.load_yaml(repo / "contracts" / "roster.yaml")
    roles = {str(p.get("login", "")).casefold(): set(p.get("roles") or []) for p in roster.get("people") or []}
    if "maintainer" not in roles.get(pb["login"].casefold(), set()):
        errs.append(f"`{pb['login']}` does not hold the role `maintainer` in contracts/roster.yaml")
    decisions = repo / "docs" / "build" / "DECISIONS.md"
    headings = set(DECISION_HEADING.findall(decisions.read_text(encoding="utf-8"))) if decisions.is_file() else set()
    if pb["decision"] not in headings:
        errs.append(f"{pb['decision']} is not an entry in docs/build/DECISIONS.md")
    check = repo / pb["agent_check"]
    inside = repo.resolve() in check.resolve().parents
    if not inside or check.is_symlink() or not check.is_file():
        errs.append(f"the agent check {pb['agent_check']} is not a file in the repository")
    return errs


def holds(repo: Path, pb) -> bool:
    return not problems(repo, pb)


# ---------------------------------------------------------------------------
# D-040 (c) and (d): what the agent check says about the item
# ---------------------------------------------------------------------------

PUBLISHABLE_VERDICTS = ("pass", "gaps")
CHECK_DIR = "docs/build/evidence/content-check"
CHECK_SUFFIXES = (".yaml", ".yml", ".json")     # notes and logs there (.md, .txt) are not checks


class CheckError(ValueError):
    """An agent check file that is not a report in the format of docs/build/evidence/content-check/."""


def agent_check_item(rel: str) -> str | None:
    """The name the agent checks give the item held in `rel`: `problems/<family>` for a family's
    problem.yaml, `catalog/<id>.yaml` for a catalog entry; None for any other file."""
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "problems" and parts[2] == "problem.yaml":
        return f"problems/{parts[1]}"
    if len(parts) == 2 and parts[0] == "catalog" and parts[1].endswith(".yaml"):
        return rel
    return None


def _check_doc(repo: Path, check: str):
    try:
        return o.load_yaml(repo / check)
    except (o.ContractError, UnicodeDecodeError, OSError) as exc:
        raise CheckError(f"{check} cannot be read ({exc})") from None


def check_report(repo: Path, check: str) -> list[dict]:
    """The report entries of an agent check: the file itself when it is a list (catalog.yaml,
    catalog-recheck.yaml), its `report` when it is a mapping (families.yaml)."""
    doc = _check_doc(repo, check)
    report = doc.get("report") if isinstance(doc, dict) else doc
    if not isinstance(report, list) or not all(isinstance(e, dict) for e in report):
        raise CheckError(f"{check} is not an agent check report (a list of items, or a `report` list)")
    return report


def lead_notes(repo: Path, check: str) -> list[str]:
    """The lead's notes stored in the agent check file (`lead_notes`); [] when it has none."""
    doc = _check_doc(repo, check)
    notes = doc.get("lead_notes") if isinstance(doc, dict) else None
    return [n for n in notes if isinstance(n, str)] if isinstance(notes, list) else []


def check_files(repo: Path) -> list[str]:
    """Every data file under docs/build/evidence/content-check/, at any depth: the agent checks."""
    root = repo / CHECK_DIR
    if not root.is_dir():
        return []
    return sorted(p.relative_to(repo).as_posix() for p in root.rglob("*")
                  if p.suffix in CHECK_SUFFIXES and (p.is_file() or p.is_symlink()))


def decision_entry(repo: Path, decision: str) -> str:
    """The text of `decision`'s entry in docs/build/DECISIONS.md, from its `## D-NNN` heading to the
    next `## ` heading (the first entry when the heading repeats); '' when there is none."""
    path = repo / "docs" / "build" / "DECISIONS.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    m = re.search(rf"^## {re.escape(decision)}\b.*?(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return m.group(0) if m else ""


def names_path(text: str, path: str) -> bool:
    """`text` names `path` whole: not as part of a longer path (`problems/fam` in `problems/fam2`,
    `x.yaml` in `x.yaml.bak`, `catalog/x.yaml` in `xcatalog/x.yaml`). A family's path followed by
    `/problem.yaml` names it."""
    return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w-]|\.\w)", text) is not None


def own_word(repo: Path, doc: dict, item: str) -> bool:
    """D-040 (d): only Szymon's own word lifts an agent check's `fail`. That is a
    `published_by.decision` other than D-040 whose DECISIONS entry names the item's path."""
    decision = doc["published_by"]["decision"]
    return decision != "D-040" and names_path(decision_entry(repo, decision), item)


def agent_check_problems(repo: Path, rel: str, doc: dict, changes: dict) -> list[str]:
    """Why the agent check that `doc`'s valid `published_by` names does not back its publication;
    [] when it does (D-040 c, d). The check must name the item exactly once with the verdict `pass`
    or `gaps` (an item that fails stays draft), and the item's `known_gaps` must equal the check's
    `gaps` for it, in order. `changes` maps (check file, item, gap as checked) to (gap as published,
    or None when dropped; the words of the check's `lead_notes` entry that records it). A change
    applies only while that note is in the file, so no gap is edited without its record.

    No other agent check may give the item the verdict `fail` either (CONF2-06): a later check that
    finds only gaps does not outvote an earlier `fail`. Every data file in the check directory is
    read; one that is not a report refuses, so a `fail` cannot be hidden by breaking its file. The
    only exception is `own_word`. It lifts the `fail` of another check, never that of the check the
    item cites: the check that backs a publication has to find it publishable."""
    item = agent_check_item(rel)
    check = doc["published_by"]["agent_check"]
    try:
        entries = [e for e in check_report(repo, check) if e.get("item") == item]
        notes = lead_notes(repo, check)
    except CheckError as exc:
        return [str(exc)]
    if not entries:
        return [f"{check} does not name {item}"]
    if len(entries) > 1:
        return [f"{check} names {item} {len(entries)} times"]
    entry = entries[0]
    verdict = entry.get("verdict")
    if verdict == "fail":
        return [f"{check} gives {item} the verdict 'fail'; an item that fails stays draft"]
    if verdict not in PUBLISHABLE_VERDICTS:
        return [f"{check} gives {item} the verdict {verdict!r}, not pass or gaps"]
    failed = []
    for other in (f for f in check_files(repo) if f != check):
        try:
            report = check_report(repo, other)
        except CheckError as exc:
            return [str(exc)]
        if any(e.get("item") == item and e.get("verdict") == "fail" for e in report):
            failed.append(other)
    if failed and not own_word(repo, doc, item):
        return [f"{other} gives {item} the verdict 'fail'; an item that fails stays draft unless its "
                f"`published_by.decision` is a DECISIONS entry other than D-040 that names {item}" for other in failed]
    gaps = entry.get("gaps")
    if not isinstance(gaps, list) or not all(isinstance(g, str) for g in gaps):
        return [f"{check} has no list of gap texts for {item}"]
    expected = []
    for gap in gaps:
        published, note = changes.get((check, item, gap), (gap, None))
        if note is not None and not any(note in n for n in notes):
            published = gap                     # the change is not recorded in this check's lead_notes
        if published is not None:
            expected.append(published)
    if (doc.get("known_gaps") or []) != expected:
        return [f"its known_gaps are not the gaps {check} gives {item}; gaps are shown as the check found them "
                "and never filled in"]
    return []


def draft_or_published(repo: Path, doc: dict) -> list[str]:
    """Why `doc` (a problem.yaml or a catalog entry an agent wrote) is neither a draft nor published
    with a valid `published_by`; [] when it is one of the two. `reviewed` never passes here: it needs
    a person's decision (RULES 1.3, D-040)."""
    state = doc.get("state")
    if state == "draft":
        return ["a draft carries no `published_by` (RULES 1.3)"] if "published_by" in doc else []
    if state == "published":
        return problems(repo, doc.get("published_by"))
    return [f"the state is {state!r}; only draft, or published with `published_by` (D-040), is open to this content"]


# ---------------------------------------------------------------------------
# D-040 (c): the recorded changes between a check's gaps and the published known_gaps
# ---------------------------------------------------------------------------

CONTENT_CHECKS = CHECK_DIR + "/"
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


# ---------------------------------------------------------------------------
# SR3-04: the routes run the guard on a PR's head files against its base checkout
# ---------------------------------------------------------------------------

def route_problems(base: Path, rel: str, doc) -> list[str]:
    """Why a problem.yaml or catalog entry, as the PR's head holds it at `rel`, does not stand as
    published on the PR's base checkout `base`; [] when it publishes nothing or stands. A family's or
    an instance's `state: published` needs a `published_by` valid on the base (roster, DECISIONS, the
    check file); a family's or an entry's own `state: published` also needs that check, as the base
    holds it, to back the publication (D-040 c, d). Everything but the document itself is read from
    the base, so a PR cannot add the decision or the check that backs its own publication."""
    if not isinstance(doc, dict):
        return []
    own = doc.get("state") == "published"
    instances = doc.get("instances") if isinstance(doc.get("instances"), list) else []
    of_instance = any(isinstance(i, dict) and i.get("state") == "published" for i in instances)
    if not own and not of_instance:
        return []
    why = problems(base, doc.get("published_by"))
    if why:
        return [f"{rel}: `published` without a `published_by` that holds on the base commit (RULES 1.3, D-040 b): {w}"
                for w in why]
    if own and agent_check_item(rel) is not None:
        return [f"{rel}: `published` against its agent check on the base commit (D-040 c, d): {w}"
                for w in agent_check_problems(base, rel, doc, GAP_CHANGES)]
    return []
