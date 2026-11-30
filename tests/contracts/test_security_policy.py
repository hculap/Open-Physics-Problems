"""R-D-253: the private channel for a bug that lets a wrong result be accepted is named in
SECURITY.md, and CONTRIBUTING.md points to it instead of saying that none exists."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SECURITY = (REPO / "SECURITY.md").read_text(encoding="utf-8")
CONTRIBUTING = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
# D-041 (a): the repository stays at hculap/Open-Physics-Problems
ADVISORY = "https://github.com/hculap/Open-Physics-Problems/security/advisories/new"


def _section(text: str, heading: str) -> str:
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


@pytest.mark.req("R-D-253")
def test_security_md_names_the_private_channel_and_when_it_is_enabled():
    channel = _section(SECURITY, "The private channel")
    assert "GitHub private vulnerability reporting" in channel
    assert ADVISORY in channel, "the report form of this repository"
    assert "enables private vulnerability reporting at lock-down" in channel
    report = _section(SECURITY, "What to report privately")
    assert "never in a public Issue" in report and "forged record" in report
    # no e-mail address is offered in place of the channel
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", SECURITY)
    # the promise holds: the lock-down turns the channel on and reports a gap when it is off
    lockdown = (REPO / "tools" / "dev" / "lockdown.py").read_text(encoding="utf-8")
    assert '("PUT", "/private-vulnerability-reporting", None)' in lockdown
    assert "private vulnerability reporting is" in lockdown and "wanted True (R-D-253)" in lockdown


@pytest.mark.req("R-D-253")
def test_contributing_points_to_the_channel_and_no_longer_says_there_is_none():
    para = CONTRIBUTING.split("A bug that lets a wrong result be accepted", 1)[1].split("\n\n", 1)[0]
    assert "GitHub private vulnerability reporting" in para and "`SECURITY.md`" in para
    assert "at lock-down" in para
    assert "Never post the details" in para
    assert "No private channel is configured yet" not in CONTRIBUTING
