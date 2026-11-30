"""No abbreviated options (security finding SEC-02(c)): argparse would otherwise expand `--u` or
`--unsand` to `--unsandboxed` and run a Lean file outside the sandbox without the solver ever
typing the flag. Every parser opp builds, the main one and each subcommand's, refuses a prefix."""
from __future__ import annotations

import argparse

import pytest
from cli_helpers import add_formal_family, base_env, commit_all, make_clone, opp

FAMILY = "cli-abbrev"


def parsers(ap: argparse.ArgumentParser):
    yield ap
    for action in ap._actions:
        if isinstance(action, argparse._SubParsersAction):
            for sub in action.choices.values():
                yield from parsers(sub)


def test_every_parser_refuses_abbreviated_options():
    import opp as cli
    seen = list(parsers(cli.build_parser()))
    assert [p.prog for p in seen] == ["opp"] + [f"opp {c}" for c in ("list", "show", "get", "setup", "new", "verify",
                                                                   "submit", "check-pr")]
    for p in seen:
        assert p.allow_abbrev is False, p.prog
        for action in p._actions:
            for flag in action.option_strings:
                if not flag.startswith("--") or len(flag) < 4:
                    continue
                prefix = flag[:-1]
                if any(prefix == other for a in p._actions for other in a.option_strings):
                    continue
                argv = [p.prog.split()[-1]] if p.prog != "opp" else []
                needs = {"verify": ["x.lean"], "submit": ["x.lean"], "show": ["x"], "get": ["x"], "new": ["x"]}
                argv += needs.get(argv[0], []) if argv else []
                with pytest.raises(SystemExit) as exc:
                    cli.build_parser().parse_args([*argv, prefix])
                assert exc.value.code == 2, (p.prog, prefix)


@pytest.fixture(scope="module")
def formal_clone(tmp_path_factory):
    root = tmp_path_factory.mktemp("abbrev")
    clone = make_clone(root / "clone")
    add_formal_family(clone, FAMILY, selftest=True)
    commit_all(clone, "test: add a formal fixture family")
    return clone


@pytest.mark.parametrize("flag", ["--u", "--unsand", "--unsandboxe"])
def test_an_abbreviated_unsandboxed_is_a_usage_error_and_runs_nothing(formal_clone, tmp_path, flag):
    env = base_env(tmp_path)
    r = opp(formal_clone, "new", f"{FAMILY}/v1", "--agent", "Claude Code", "--model", "test-model", "--human-role",
            "none", "--login", f"abbrev-{len(flag)}", env=env)
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    receipts = formal_clone / ".opp" / "receipts"
    before = sorted(receipts.rglob("*")) if receipts.exists() else []
    r = opp(formal_clone, "verify", rel, flag, env=env)
    assert r.returncode == 2, r.stdout + r.stderr
    assert f"opp: error: unrecognized arguments: {flag}" in r.stderr
    assert "WARNING: --unsandboxed" not in r.stderr and "unsandboxed" not in r.stdout
    assert (sorted(receipts.rglob("*")) if receipts.exists() else []) == before, "no receipt may be written"
