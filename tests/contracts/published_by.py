"""D-040 (b), RULES 1.3: whether a `published_by` record holds on a checkout of the repository.

The schema checks its shape. This checks what the schema cannot see, on the given checkout (the
base commit when a route runs it):
- `login` holds the roster role `maintainer` in contracts/roster.yaml;
- `decision` is an entry heading in docs/build/DECISIONS.md;
- `agent_check` is a regular file in the repository (not a symlink, not outside it).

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
