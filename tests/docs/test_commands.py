"""Every command the documents show exists, parses, and (for AGENTS.md) runs against this repository."""
from __future__ import annotations

import argparse
import re

import pytest

from docs_helpers import (DOCS, OPP_PREFIX, PLACEHOLDER, REPO, Command, commands, expected_pattern, flags,
                          h2_sections, help_text, inline_opp_mentions, make_clone, minimal_env, opp_parser,
                          read, repository_slug, require_committed, run, tool_path)

# Values for the placeholders a command may use. A placeholder not listed here fails the tests.
PARSE_VALUES = {
    "<login>": "example-solver",
    "<agent name>": "Example Agent",
    "<model id>": "example-model",
    "<file>": "problems/thomson/solutions/n-0010/example-solver/2026-01-01-0000000.json",
    "<dir>": "opp-get-out",
    "<id>": "thomson/n-0010",
}
# Exit codes each documented opp command may end with when it runs. Every AGENTS.md example is
# an accepted case, so `verify` must exit 0; `check-pr` passes or fails depending on whether the
# problem is open (contracts/RULES.md 6), and either is a real run of the gate.
RUN_EXITS = {"list": {0}, "show": {0}, "get": {0}, "setup": {0}, "new": {0}, "verify": {0}, "check-pr": {0, 1}}
# `submit` needs a signed-in gh and the network, so the run test only parses it (test below).
PARSE_ONLY = {"submit"}
LOOP = ("list", "show", "new", "verify", "submit")


def substitute(token: str, values: dict[str, str], where: str) -> str:
    def repl(m: re.Match) -> str:
        if m.group(0) not in values:
            pytest.fail(f"{where}: placeholder {m.group(0)} has no test value; add it to the docs tests")
        return values[m.group(0)]
    return PLACEHOLDER.sub(repl, token)


def opp_commands(name: str) -> list[Command]:
    return [c for c in commands(name) if tuple(c.argv()[:3]) == OPP_PREFIX]


def subcommands() -> dict[str, argparse.ArgumentParser]:
    action = next(a for a in opp_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return dict(action.choices)


def has_flag(help_out: str, flag: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", help_out) is not None


@pytest.mark.req("R-D-171")
def test_agents_md_shows_opp_commands():
    found = opp_commands("AGENTS.md")
    assert len(found) >= 15, f"AGENTS.md shows only {len(found)} opp commands; the parsing below would prove little"
    subs = {c.argv()[3] for c in found}
    assert {"list", "show", "get", "setup", "new", "verify", "check-pr", "submit"} <= subs, sorted(subs)


@pytest.mark.req("R-D-171")
@pytest.mark.parametrize("name", DOCS)
def test_every_opp_command_parses(name, tmp_path):
    """`--help` of the subcommand succeeds, every flag used is in it, and the real parser accepts the line."""
    env = minimal_env(tmp_path)
    known = subcommands()
    for cmd in opp_commands(name):
        where = f"{name}:{cmd.line}: {cmd.text}"
        argv = [substitute(t, PARSE_VALUES, where) for t in cmd.argv()]
        assert len(argv) > 3 and argv[3] in known, f"{where}: no such opp subcommand"
        help_out = help_text(OPP_PREFIX + (argv[3],), REPO, env)
        for flag in flags(argv[4:]):
            assert has_flag(help_out, flag), f"{where}: `opp {argv[3]}` has no flag {flag}"
        try:
            opp_parser().parse_args(argv[3:])
        except SystemExit as exc:
            pytest.fail(f"{where}: tools/opp.py's parser rejects this command (exit {exc.code})")


@pytest.mark.req("R-D-171")
@pytest.mark.parametrize("name", DOCS)
def test_inline_opp_mentions_are_real(name, tmp_path):
    """A code span such as `opp verify --unsandboxed` names a real subcommand and real flags."""
    env = minimal_env(tmp_path)
    known = subcommands()
    for line, tokens in inline_opp_mentions(name):
        where = f"{name}:{line}: opp {' '.join(tokens)}"
        if not tokens:
            continue
        assert tokens[0] in known, f"{where}: no such opp subcommand"
        help_out = help_text(OPP_PREFIX + (tokens[0],), REPO, env)
        for flag in flags(tokens[1:]):
            assert has_flag(help_out, flag), f"{where}: `opp {tokens[0]}` has no flag {flag}"


@pytest.mark.parametrize("name", DOCS)
def test_other_tool_commands_use_real_flags(name, tmp_path):
    """`uv run [<dir>/]tools/<tool>.py ...` lines: the tool exists, its --help succeeds, every flag used is
    in it, and every option its usage line marks as required is given."""
    env = minimal_env(tmp_path)
    for cmd in commands(name):
        argv = cmd.argv()
        if argv[:2] != ["uv", "run"] or len(argv) < 3:
            continue
        m = re.fullmatch(r"(?:[a-z0-9-]+/)?(tools/[a-z_]+\.py)", argv[2])
        if not m or m.group(1) == "tools/opp.py":
            continue
        where = f"{name}:{cmd.line}: {cmd.text}"
        assert (REPO / m.group(1)).is_file(), f"{where}: {m.group(1)} does not exist"
        help_out = help_text(("uv", "run", m.group(1)), REPO, env)
        for flag in flags(argv[3:]):
            assert has_flag(help_out, flag), f"{where}: {m.group(1)} has no flag {flag}"
        usage = help_out.split("\n\n", 1)[0]
        required = re.findall(r"(?<![\[\w-])(--[a-z][a-z-]*) [A-Z_]+(?![^\[]*\])", usage)
        for flag in required:
            assert flag in flags(argv[3:]), f"{where}: {m.group(1)} requires {flag}"


@pytest.mark.req("R-D-171")
def test_work_loop_is_in_prd_order():
    """Item 6 names the loop list, show, new, work, verify, submit, and its commands come in that order."""
    loop = next(s for s in h2_sections(read("AGENTS.md")) if s.title.startswith("6."))
    assert "`list`, `show`, `new`, work, `verify`, `submit`" in loop.text
    order = [c.argv()[3] for c in opp_commands("AGENTS.md") if c.section == loop.title]
    positions = []
    for verb in LOOP:
        assert verb in order, f"section 6 shows no `opp {verb}` command"
        positions.append(order.index(verb))
    assert positions == sorted(positions), f"section 6 shows the loop out of order: {order}"


@pytest.mark.req("R-D-171")
def test_agents_md_commands_run_in_a_fresh_clone(tmp_path):
    """Run every command AGENTS.md shows, in document order, in a fresh clone, the way an agent would, and
    check each exit code and every sample output line. Only `submit` is not run (see PARSE_ONLY)."""
    require_committed()
    text = read("AGENTS.md")
    slug = repository_slug(text)
    clone = make_clone(tmp_path / slug.split("/")[1])
    env = minimal_env(tmp_path)
    values = {k: v for k, v in PARSE_VALUES.items() if k not in ("<file>", "<id>")}
    values["<dir>"] = str(tmp_path / "opp-get-out")
    uv = tool_path("uv")
    ran: list[str] = []
    for cmd in commands("AGENTS.md"):
        where = f"AGENTS.md:{cmd.line}: {cmd.text}"
        argv = cmd.argv()
        if argv[:2] == ["git", "clone"]:
            assert argv[2:] == [f"https://github.com/{slug}.git"], f"{where}: clone the REPOSITORY line's URL"
            continue
        if argv[0] == "cd":
            assert argv[1:] == [clone.name], f"{where}: cd into the clone's directory"
            continue
        argv = [substitute(t, values, where) for t in argv]
        if argv[:2] == ["mkdir", "-p"] and len(argv) == 3:
            target = (clone / argv[2]).resolve()
            assert clone.resolve() in target.parents, f"{where}: mkdir outside the clone"
            target.mkdir(parents=True, exist_ok=True)
            continue
        if tuple(argv[:3]) == OPP_PREFIX:
            sub = argv[3]
            if sub in PARSE_ONLY:
                continue
            assert sub in RUN_EXITS, f"{where}: the docs test has no expected exit codes for `opp {sub}`"
            allowed = {0, 2} if sub == "setup" and "--lean" in argv else RUN_EXITS[sub]
        elif argv[:2] == ["uv", "run"] and re.fullmatch(r"problems/[a-z0-9-]+/starter/[a-z0-9_]+\.py", argv[2]):
            sub, allowed = argv[2], {0}
        else:
            pytest.fail(f"{where}: the docs test does not know how to run this command; teach it or drop it")
        r = run([uv, "run", "--quiet", *argv[2:]], clone, env)
        out = [line.rstrip() for line in (r.stdout + "\n" + r.stderr).splitlines()]
        tail = f"\n--- stdout ---\n{r.stdout[-3000:]}\n--- stderr ---\n{r.stderr[-3000:]}"
        assert r.returncode in allowed, f"{where}: exit {r.returncode}, expected one of {sorted(allowed)}{tail}"
        for exp in cmd.expected:
            if exp.strip() == "...":
                continue
            pattern = expected_pattern(exp)
            assert any(pattern.fullmatch(line) for line in out), \
                f"{where}: no output line matches the sample line {exp!r}{tail}"
        if sub == "new":
            created = r.stdout.strip().splitlines()[-1]
            assert (clone / created).is_file(), f"{where}: `opp new` printed {created!r}, which does not exist"
            values["<file>"] = created
        ran.append(sub)
    for sub in ("list", "show", "get", "setup", "new", "verify", "check-pr"):
        assert sub in ran, f"AGENTS.md no longer shows a runnable `opp {sub}` command"
