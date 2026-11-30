"""The cheap gate and the metadata header, through run_lean (no comparator runs: every file here stops
at the gate or the header, so no Lean toolchain is needed)."""
from __future__ import annotations

import lean_helpers as h
import pytest
from lean_helpers import HEAD, HEADER, PROBLEM, REPO, jl, o

LIMIT = 50000
BODY = ("import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic\n\n"
        "namespace OpenPhysicsProblems.Warmup\n\nopen Constants\n\n"
        "theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :\n"
        "    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) :=\n  {proof}\n\nend OpenPhysicsProblems.Warmup\n")
VALID = BODY.format(proof="Q.ξ_sq")


def judge(path, kind="pr-check"):
    out = jl.run_lean(REPO, PROBLEM, path, kind, head_sha=HEAD if kind == "pr-check" else None)
    assert o.validate(out, "judge-output") == [], out
    assert out["runner"] == "opp-judge-lean/1" and out["budget_s"] == 600
    return out


def gate(text: str) -> str | None:
    return jl.gate_reason(text.encode("utf-8"), LIMIT)


def test_a_clean_file_passes_the_gate_and_the_header():
    text = HEADER + VALID
    assert gate(text) is None
    assert jl.header_reason(text, "selftest-lean", 1) is None
    assert gate(h.fixture_bytes("valid").decode()) is None and gate(h.fixture_bytes("changed-statement").decode()) is None


# ---------------------------------------------------------------------------
# Banned tokens: R-B-40 (strict reading: any occurrence, comments and strings included)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("token", jl.PRD_TOKENS)
@pytest.mark.parametrize("where", ["proof", "line-comment", "block-comment", "doc-comment", "string",
                                   "inside-word", "guillemets"])
def test_every_prd_token_is_rejected_anywhere(tmp_path, token, where):
    body = {
        "proof": VALID.replace("Q.ξ_sq", f"by {token}"),
        "line-comment": VALID + f"-- {token}\n",
        "block-comment": VALID + f"/- a {token} here -/\n",
        "doc-comment": VALID.replace("theorem", f"/-- uses no {token} -/\ntheorem"),
        "string": VALID + f'def note : String := "{token}"\n',
        "inside-word": VALID + f"-- x{token}Ax\n",
        "guillemets": VALID + f"def «{token}» : Nat := 1\n",
    }[where]
    out = judge(h.solution_file(tmp_path, body))
    assert (out["outcome"], out["code"]) == ("rejected", "gate"), out
    assert f"`{token}`" in out["reason"] and "banned anywhere" in out["reason"]
    assert o.EXIT_CODES[out["outcome"]] == 1


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("spelling,token", [
    ("\\x73orry", "sorry"),                      # string escape \xHH
    ("\\u0073orry", "sorry"),                    # \uHHHH
    ("\\u{61}xiom", "axiom"),                    # \u{...}
    ("ｓｏｒｒｙ", "sorry"),                       # fullwidth letters, folded by NFKC
    ("𝐚𝐱𝐢𝐨𝐦", "axiom"),                         # mathematical bold, folded by NFKC
    ("ｕｎｓａｆｅ", "unsafe"),
    ("native\\x5fdecide", "native"),             # the escape hides the underscore; `native` alone is banned
])
def test_evasions_of_the_prd_tokens_are_rejected(spelling, token):
    why = gate(HEADER + VALID + f'def s : String := "{spelling}"\n')
    assert why is not None and f"`{token}`" in why, why


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("word", sorted(jl.BANNED_WORDS))
def test_every_banned_word_is_rejected(word):
    why = gate(HEADER + VALID + f"-- {word}\n")
    assert why == (f"the file contains `{word}` ({jl.BANNED_WORDS[word]}); it is banned anywhere in a formal "
                   "solution, comments and strings included")


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("line,named", [
    ("#eval tryWrites", "#eval"),
    ("#eval! 1", "#eval!"),
    ("#exit", "#exit"),
    ("#reduce 2 + 2", "#reduce"),
    ("#guard_msgs in #check 1", "#guard_msgs"),
    ("#ｅval 1", "#ｅval"),                     # fullwidth e: not an allowed command as written
])
def test_hash_commands_other_than_check_and_print_are_rejected(line, named):
    why = gate(HEADER + VALID + line + "\n")
    assert why is not None and why.startswith(f"the file contains `{named}`: `#` commands"), why


def test_check_and_print_and_non_command_hashes_pass():
    assert gate(HEADER + VALID + "#check hoLengthSq\n#print OpenPhysicsProblems.Warmup.hoLengthSq\n") is None
    assert gate(HEADER + VALID + "-- see # 3 and #1 and #[1, 2]\n") is None


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("word", ["register_label_attr", "declare_aesop_rule_sets", "register_simp_attr"])
def test_commands_that_register_code_are_rejected(word):
    why = gate(HEADER + VALID + f"{word} foo\n")
    assert why is not None and f"`{word}`" in why


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("line,option", [
    ("set_option debug.skipKernelTC true in", "debug.skipKernelTC"),
    ("set_option compiler.extract_closed false", "compiler.extract_closed"),
    ("set_option  maxHeartbeats_x 1", "maxHeartbeats_x"),
    ("set_option «maxHeartbeats» 1", "«maxHeartbeats»"),
    ("set_option\tinterpreter.prefer_native true", "interpreter.prefer_native"),
])
def test_options_outside_the_allowlist_are_rejected(line, option):
    why = gate(HEADER + VALID + line + "\n")
    assert why == f"the file sets the option `{option}`, which formal solutions may not set"


def test_allowlisted_options_pass():
    text = HEADER + VALID.replace("theorem", "set_option maxHeartbeats 400000 in\nset_option pp.all true in\n"
                                  "set_option linter.unusedVariables false in\ntheorem")
    assert gate(text) is None


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("line,attr", [
    ("@[command_elab] def x := 1", "command_elab"),
    ("@[simp, term_elab foo] def x := 1", "term_elab"),
    ("@[aesop safe tactic] def x := 1", "aesop"),
    ("@[csimp] theorem x : True := trivial", "csimp"),
    ("@[export foo] def x := 1", "export"),
    ("attribute [local tactic foo] bar", "tactic"),
    ("@[ simp, norm_num foo] def x := 1", "norm_num"),
])
def test_attributes_outside_the_allowlist_are_rejected(line, attr):
    why = gate(HEADER + VALID + line + "\n")
    assert why == f"the attribute `{attr}` is not allowed in formal solutions"


def test_allowlisted_attributes_pass():
    text = HEADER + VALID + "@[simp] theorem a : 1 = 1 := rfl\nattribute [-simp] a\nattribute [local simp] a\n" \
        "@[to_additive \"doc\", deprecated (since := \"2026-01-01\")] theorem b : 1 = 1 := rfl\n"
    assert gate(text) is None


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("ch", ["\u0000", "\u0007", "\r", "​", "‮", "⁦", "﻿", " ", ""])
def test_control_and_invisible_characters_are_rejected(ch):
    why = gate(HEADER + VALID.replace("open Constants", f"open{ch} Constants"))
    assert why is not None and f"U+{ord(ch):04X}" in why


def test_encoding_problems_are_rejected():
    assert jl.gate_reason(b"\xef\xbb\xbf" + (HEADER + VALID).encode(), LIMIT).startswith("the file starts with a byte")
    assert jl.gate_reason((HEADER + VALID).encode() + b"\xff", LIMIT) == "the file is not valid UTF-8"


@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("name,token", [("forbidden-axiom", "axiom"), ("incomplete-proof", "sorry"), ("hostile", "#eval")])
def test_the_gated_fixtures_are_rejected_with_the_token_named(name, token):
    out = judge(h.FIXTURES / name / "Solution.lean")
    assert (out["outcome"], out["code"]) == ("rejected", "gate") and f"`{token}`" in out["reason"], out
    assert out["summary"] is None and out["path"] == f"tests/lean/{name}/Solution.lean"


# ---------------------------------------------------------------------------
# Size: R-B-39 (the limit is the family's max_solution_bytes, inside the spec_id manifest)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-39")
def test_a_file_above_the_size_limit_is_rejected(tmp_path):
    manifest, _ = o.spec_manifest(REPO, PROBLEM)
    assert manifest["judge"]["max_solution_bytes"] == LIMIT
    body = VALID + "-- " + "x" * (LIMIT - len((HEADER + VALID).encode()) - 3) + "\n"
    at_limit = h.solution_file(tmp_path, body, name="at.lean")
    assert at_limit.stat().st_size == LIMIT + 1 or at_limit.stat().st_size <= LIMIT
    over = h.solution_file(tmp_path, body + "x" * 10, name="over.lean")
    out = judge(over)
    assert (out["outcome"], out["code"]) == ("rejected", "gate")
    assert out["reason"] == f"the file is {over.stat().st_size} bytes; the limit for this problem is {LIMIT}"
    big = tmp_path / "big.lean"
    big.write_bytes(b"x" * (3 * LIMIT))
    out = judge(big)
    assert out["reason"] == f"the file is {3 * LIMIT} bytes; the limit for this problem is {LIMIT}"
    assert out["submission_sha256"] == o.sha256_id(b"x" * (3 * LIMIT))


# ---------------------------------------------------------------------------
# The metadata header: R-B-247 .. R-B-252, R-B-245
# ---------------------------------------------------------------------------

def header(**fields) -> str:
    f = {"problem": "selftest-lean@1", "agent": "claude-code", "model": "claude-x", "human_role": "none",
         "derived_from": "none"} | fields
    return "/- open-physics-problems\n" + "".join(f"{k}: {v}\n" for k, v in f.items() if v is not None) + "-/\n"


@pytest.mark.req("R-B-247", "R-B-248", "R-B-249", "R-B-250", "R-B-251", "R-B-252")
@pytest.mark.parametrize("fields", [
    {"human_role": "prompt-only"}, {"human_role": "guided"}, {"human_role": "co-author"},
    {"derived_from": "selftest-lean/v1/" + "a" * 64}, {"derived_from": "literature:selftest-lean/v1"},
])
def test_valid_headers_reach_the_comparator_stage(tmp_path, fields, monkeypatch):
    # With no bubblewrap the comparator stage ends in error/sandbox: the header was accepted.
    monkeypatch.setenv("OPP_BWRAP", str(tmp_path / "no-bwrap"))
    out = judge(h.solution_file(tmp_path, VALID, header=header(**fields)))
    assert (out["outcome"], out["code"]) == ("error", "sandbox"), out


@pytest.mark.req("R-B-247", "R-B-248", "R-B-249", "R-B-250", "R-B-251", "R-B-252")
@pytest.mark.parametrize("hdr,reason", [
    ("", "the file must start with the open-physics-problems metadata header"),
    ("\n" + header(), "the file must start with the open-physics-problems metadata header"),
    (header().replace("/- open-physics-problems", "/- open-physics-problem"), "metadata header"),
    (header(agent=None), "metadata header"),
    (header(model=None), "metadata header"),
    (header(human_role="boss"), "metadata header"),
    (header(human_role=None), "metadata header"),
    (header(derived_from="selftest-lean/v1/xyz"), "metadata header"),
    (header(derived_from=None), "metadata header"),
    (header(agent="x -/ theorem"), "metadata header"),
    (header(problem="selftest@1"), "the header names selftest@1, the path names selftest-lean@1"),
    (header(problem="selftest-lean@2"), "the header names selftest-lean@2, the path names selftest-lean@1"),
])
def test_invalid_headers_are_rejected(tmp_path, hdr, reason):
    out = judge(h.solution_file(tmp_path, VALID, header=hdr))
    assert (out["outcome"], out["code"]) == ("rejected", "header"), out
    assert reason in out["reason"]


@pytest.mark.req("R-B-245", "R-C-84", "R-A-186")
def test_a_superseded_statement_version_is_never_judged(tmp_path):
    """The judge knows only the current statement version: a solution for v1 after the statement moved
    to v2 is a caller error (no judge output, so no verdict can pass), and a v2 file whose header
    still names @1 is rejected."""
    repo = h.make_formal_repo(tmp_path / "repo")
    yaml = repo / "problems" / "selftest-lean" / "problem.yaml"
    yaml.write_text(yaml.read_text().replace("version: 1  ", "version: 2  ").replace("  version: 1\n", "  version: 2\n"))
    assert o.load_problem(repo, "selftest-lean")["statement"]["version"] == 2
    sol = h.solution_file(tmp_path, VALID)
    with pytest.raises(o.ContractError, match="unknown instance selftest-lean/v1"):
        jl.run_lean(repo, "selftest-lean/v1", sol, "pr-check", head_sha=HEAD)
    out = jl.run_lean(repo, "selftest-lean/v2", sol, "pr-check", head_sha=HEAD)
    assert (out["outcome"], out["code"]) == ("rejected", "header")
    assert out["reason"] == "the header names selftest-lean@1, the path names selftest-lean@2"


def test_gate_runs_before_the_header():
    text = "theorem x : True := sorry\n"
    assert gate(text) is not None and jl.header_reason(text, "selftest-lean", 1) is not None
