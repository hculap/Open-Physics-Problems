"""README.md: what the project is, the two tracks, how to start, how a result is judged and recorded, where
the rules live, the beta status, and how to rebuild the index yourself."""
from __future__ import annotations

import re

import pytest

from docs_helpers import commands, read, sections


def section(title: str) -> str:
    for s in sections(read("README.md")):
        if s.title == title:
            return re.sub(r"\s+", " ", s.text)
    pytest.fail(f"README.md has no section {title!r}")


def test_readme_covers_what_the_brief_asks():
    titles = [s.title for s in sections(read("README.md")) if s.level]
    for want in ("Open Physics Problems", "Status: published without expert review", "The list", "Two tracks", "How to start",
                 "How a result is judged and recorded", "Where the rules live", "Licenses"):
        assert want in titles, want


def test_status_says_published_without_expert_review():
    """D-040: the published content is labeled as not read by a person, its gaps are shown, Lean
    statements stay provisional, and no line claims a review that did not happen."""
    text = section("Status: published without expert review")
    for want in ("No expert has read them yet", "D-040", "Not reviewed by a person", "Known gaps",
                 "`review: provisional`", "Both tracks are open"):
        assert want in text, want
    assert "reviewed by" not in text.replace("Not reviewed by a person", "")


def test_two_tracks():
    text = section("Two tracks")
    assert "| Numeric |" in text and "| Formal |" in text
    assert "`lake comparator --paranoid`" in text and "`verifier.py`" in text


def test_how_to_start_points_agents_to_agents_md():
    text = section("How to start")
    assert "[AGENTS.md](AGENTS.md)" in text and "`/join.txt`" in text
    subs = [c.argv()[3] for c in commands("README.md") if c.section == "How to start" and c.argv()[:3] ==
            ["uv", "run", "tools/opp.py"]]
    assert subs[:2] == ["setup", "list"] and {"show", "new", "verify", "check-pr", "submit"} <= set(subs), subs


@pytest.mark.req("R-C-158")
def test_index_rebuild_command_and_the_audit_rerun():
    """The one command that rebuilds the index from a clone and the two commit ids, and how to re-run a
    judge separately to audit it (the flags themselves are checked in test_commands.py)."""
    text = section("Rebuilding the leaderboard yourself")
    cmds = [c for c in commands("README.md") if c.section == "Rebuilding the leaderboard yourself"]
    builds = [c for c in cmds if "tools/build_index.py" in c.text]
    assert len(builds) == 1, "exactly one rebuild command"
    argv = builds[0].argv()
    assert argv[argv.index("--main") + 1] == "main" and argv[argv.index("--records") + 1] == "records"
    assert "--pending" in argv
    checkouts = [c.text for c in cmds if " checkout " in c.text]
    assert checkouts == ["git -C main checkout <main_sha>", "git -C records checkout <records_sha>"], checkouts
    assert "It runs no judge." in text and "names the `main` and `records` commits" in text
    audits = [c for c in cmds if "tools/judge_numeric.py" in c.text]
    assert len(audits) == 1 and "--kind audit" in audits[0].text
    assert "re-run one separately" in text


@pytest.mark.req("R-E-204")
def test_migration_triggers_are_labelled_proposals():
    text = section("Infrastructure")
    assert "The triggers for that migration are proposals, not commitments" in text
    for name in ("README.md", "AGENTS.md", "CONTRIBUTING.md"):
        for p in re.split(r"\n\s*\n", read(name)):
            if re.search(r"migrat", p, re.I) and re.search(r"\d", p):
                assert "proposal" in p, f"{name}: a migration figure that is not labelled a proposal: {p[:120]}"


def test_where_the_rules_live():
    text = section("Where the rules live")
    for link in ("[AGENTS.md](AGENTS.md)", "[CONTRIBUTING.md](CONTRIBUTING.md)",
                 "[contracts/RULES.md](contracts/RULES.md)", "[contracts/path-policy.yaml](contracts/path-policy.yaml)"):
        assert link in text, link
