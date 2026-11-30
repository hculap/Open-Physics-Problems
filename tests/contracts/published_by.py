"""D-040 (b), RULES 1.3: the publication guard, re-exported for the tests that import `published_by`.

The guard lives in tools/publication.py (SR3-04): the problem and catalog routes run it on a PR's
head files against the base checkout, and the repository guards (tests/contracts/test_no_agent_reviewed.py
and the catalog, Thomson and formal family guards) run the same functions over main. It is not a test
module.
"""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from publication import (  # noqa: E402, F401
    CHECK_DIR,
    CHECK_SUFFIXES,
    DECISION_HEADING,
    GAP_CHANGES,
    PUBLISHABLE_VERDICTS,
    CheckError,
    agent_check_item,
    agent_check_problems,
    check_files,
    check_report,
    decision_entry,
    draft_or_published,
    holds,
    lead_notes,
    names_path,
    own_word,
    problems,
    route_problems,
)
