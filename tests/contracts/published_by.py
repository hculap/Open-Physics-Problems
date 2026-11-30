"""D-040 (b), RULES 1.3: whether a `published_by` record holds on a checkout of the repository.

The schema checks its shape. This checks what the schema cannot see, on the given checkout (the
base commit when a route runs it):
- `login` holds the roster role `maintainer` in contracts/roster.yaml;
- `decision` is an entry heading in docs/build/DECISIONS.md;
- `agent_check` is a regular file in the repository (not a symlink, not outside it).

`agent_check_problems` then reads that check (D-040 c, d): it names the item once, its verdict is
not `fail`, and its gaps are the item's `known_gaps`.

Imported by tests/contracts/test_no_agent_reviewed.py and by the catalog, Thomson and formal family
guards. It is not a test module.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO / "tools"))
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


def agent_check_problems(repo: Path, rel: str, doc: dict, changes: dict) -> list[str]:
    """Why the agent check that `doc`'s valid `published_by` names does not back its publication;
    [] when it does (D-040 c, d). The check must name the item exactly once with the verdict `pass`
    or `gaps` (an item that fails stays draft), and the item's `known_gaps` must equal the check's
    `gaps` for it, in order. `changes` maps (check file, item, gap as checked) to (gap as published,
    or None when dropped; the words of the check's `lead_notes` entry that records it). A change
    applies only while that note is in the file, so no gap is edited without its record."""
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
