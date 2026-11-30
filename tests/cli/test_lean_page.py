"""The Lean track page of the real built site (`lean/index.html`) against the Lean judge itself
(R-D-146, R-D-147, R-D-158; conformance findings CONF-05 and CONF-06).

The page's banned constructs must be exactly the cheap gate's lists in tools/judge_lean.py, its
error table must name exactly the (outcome, code) pairs the judge emits, and every example reason
it quotes must be what the judge's own functions return for that case."""
from __future__ import annotations

import html.parser
import re

import pytest
from cli_helpers import TOOLS

import judge_lean as jl


class Page(html.parser.HTMLParser):
    """Text of every element carrying one of the data attributes below, and the error rows."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, dict]] = []
        self.found: dict[str, list[str]] = {}
        self.examples: dict[str, str] = {}
        self.rows: list[tuple[str, str]] = []
        self.words: list[list[str]] = []
        self.text: dict[str, str] = {}
        self._buf: dict[int, list[str]] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.stack.append((tag, a))
        self._buf[len(self.stack)] = []
        if tag == "tr" and "data-code" in a:
            self.rows.append((a["data-outcome"], a["data-code"]))

    def handle_endtag(self, tag):
        while self.stack:
            t, a = self.stack.pop()
            text = "".join(self._buf.pop(len(self.stack) + 1, []))
            for k in a:
                if k.startswith("data-gate-"):
                    self.found.setdefault(k, []).append(text)
            if "data-judge-example" in a:
                self.examples[a["data-judge-example"]] = text
            if "id" in a:
                self.text[a["id"]] = text
            if t == tag:
                break

    def handle_data(self, data):
        for level in self._buf:
            self._buf[level].append(data)


@pytest.fixture(scope="module")
def page(real_site):
    text = (real_site[1] / "lean" / "index.html").read_text(encoding="utf-8")
    p = Page()
    p.feed(text)
    return p, text


def emitted_codes() -> set[tuple[str, str]]:
    """Every (outcome, code) pair tools/judge_lean.py can end a run with, read from its source."""
    src = (TOOLS / "judge_lean.py").read_text(encoding="utf-8")
    pairs = set(re.findall(r'_Finished\("(\w+)", "([\w-]+)"', src))
    pairs |= set(re.findall(r'"outcome": "(\w+)", "code": "([\w-]+)"', src))
    pairs |= {("error", "sandbox"), ("error", "environment")}      # outcome_from's `kind` variable
    assert {c for _, c in pairs} >= {"gate", "comparator", "budget", "environment", "sandbox"}, pairs
    return pairs


@pytest.mark.req("R-D-146")
def test_the_page_lists_exactly_the_gates_banned_constructs(page):
    p, text = page
    assert p.found["data-gate-substring"] == list(jl.PRD_TOKENS)
    assert sorted(p.found["data-gate-word"]) == sorted(jl.BANNED_WORDS)
    assert len(p.found["data-gate-word"]) == len(set(p.found["data-gate-word"]))
    for word in jl.BANNED_WORDS:            # each row gives the judge's own reason
        assert f"<code data-gate-word>{word}</code></td><td>{jl.BANNED_WORDS[word]}</td>" in text, word
    assert p.found["data-gate-prefix"] == list(jl.BANNED_PREFIXES)
    assert set(p.found["data-gate-hash"]) == set(jl.ALLOWED_HASH_COMMANDS)
    assert set(p.found["data-gate-option"]) == set(jl.ALLOWED_OPTIONS)
    assert p.found["data-gate-option-prefix"] == list(jl.ALLOWED_OPTION_PREFIXES)
    assert sorted(p.found["data-gate-attribute"]) == sorted(jl.ALLOWED_ATTRIBUTES)
    # And the gate really refuses each listed word, prefix and substring.
    for token in [*jl.PRD_TOKENS, *jl.BANNED_WORDS, *(f"{x}thing" for x in jl.BANNED_PREFIXES)]:
        assert jl.gate_reason(f"-- {token}\n".encode(), 10_000) is not None, token


def judge_examples() -> dict[str, tuple[str, str, str]]:
    """example id -> (outcome, code, the reason the judge itself gives)."""
    run = {"memory_exceeded": False, "timed_out": False, "exit": 1, "stderr": b"", "seen": b""}

    def outcome(**changes):
        r = jl.outcome_from(dict(run, **changes), "Solution", None, 600)
        return r["outcome"], r["code"], r["reason"]

    src = (TOOLS / "judge_lean.py").read_text(encoding="utf-8")

    def literal(outcome_, code, reason):
        assert f'_Finished("{outcome_}", "{code}", "{reason}")' in src, reason
        return outcome_, code, reason

    return {
        "gate-sorry": ("rejected", "gate", jl.gate_reason(b"theorem t : True := by sorry\n", 10_000)),
        "gate-option": ("rejected", "gate", jl.gate_reason(b"set_option debug.skipKernelTC true\n", 10_000)),
        "header-missing": ("rejected", "header", jl.header_reason("theorem t : True := trivial\n", "selftest-lean", 1)),
        "comparator-failed": outcome(stderr=b"error: Child exited with 1\n", seen=b"Building Solution"),
        "budget-time": outcome(timed_out=True),
        "budget-memory": outcome(memory_exceeded=True),
        "environment-lake": literal("error", "environment",
                                    "lake was not found (install the toolchain from formal/lean-toolchain)"),
        "sandbox-missing": literal("error", "sandbox", "bubblewrap (bwrap) was not found; the sandbox cannot start"),
        "sandbox-restricted": ("error", "sandbox", "bubblewrap cannot start here (user namespaces unavailable or "
                                                   "restricted)"),
        "infrastructure-signal": outcome(exit=-9),
    }


@pytest.mark.req("R-D-147")
def test_the_page_lists_the_judges_error_codes_with_its_own_reasons(page):
    p, text = page
    assert set(p.rows) == emitted_codes() and len(p.rows) == len(set(p.rows))
    expected = judge_examples()
    assert set(p.examples) == set(expected), "every example on the page must be checked here"
    src = (TOOLS / "judge_lean.py").read_text(encoding="utf-8")
    assert src.count('"bubblewrap cannot start here (user namespaces unavailable or restricted)"') == 2
    rows_html = text[text.index('id="judge-error-codes"'):]
    for key, (outcome, code, reason) in expected.items():
        assert p.examples[key] == reason, key
        row = rows_html[rows_html.index(f'data-code="{code}" data-outcome="{outcome}"'):]
        row = row[:row.index("</tr>")]
        assert f'data-judge-example="{key}"' in row, f"{key} is shown under the wrong code"


@pytest.mark.req("R-D-158")
def test_the_lean_track_page_states_elan_and_the_approximate_disk_need(page):
    """The page names elan and about 10 GB of disk, labelled approximate."""
    p, text = page
    req = p.text["lean-requirements"]
    assert "elan" in req and "<code>elan</code>" in text
    assert "about 10 GB of free disk" in req and "approximate" in req


@pytest.mark.req("R-D-145")
def test_the_page_lists_the_three_permitted_axioms(page):
    _p, text = page
    section = text[text.index('<section id="axioms">'):]
    section = section[:section.index("</section>")]
    assert sorted(re.findall(r"<li><code>([^<]+)</code></li>", section)) == ["Classical.choice", "Quot.sound",
                                                                            "propext"]


@pytest.mark.req("R-D-144")
def test_the_setup_text_says_what_setup_does(page):
    """CONF-05: plain `setup --lean` changes nothing; only `--yes` installs (tests/cli/test_setup_lean.py
    shows both)."""
    p, text = page
    assert "<code>opp setup --lean</code> checks and changes nothing." in text
    assert "<code>opp setup --lean --yes</code> installs what is missing, in three steps" in text
    for step in ("downloaded over https, checked against the SHA-256 that <code>tools/judge_lean.py</code> pins",
                 "The trusted prefetch (<code>tools/judge_lean.py prefetch</code>)",
                 "<code>tools/judge_lean.py check-env</code>"):
        assert step in text, step
