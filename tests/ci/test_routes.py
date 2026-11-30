"""tools/ci.py route checks: problem, formal-env, catalog, decision and platform (RULES 3.3, 6; W3)."""
from __future__ import annotations

import re

import shutil

import pytest
import yaml
from ci_helpers import (REPO, add_formal_family, ci, gate_api, make_pr, o, outputs, pr_env, review, solution_doc,
                        solution_path, summary_text)

POLICY = o.load_path_policy()
SCI, LEAN_REV = "sci-rev", "lean-rev"


def roster_with_reviewers(origin):
    """A test roster (in the temporary repository only) with a scientific and a lean reviewer."""
    p = origin.root / "contracts" / "roster.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["people"] += [{"login": SCI, "roles": ["scientific"]}, {"login": LEAN_REV, "roles": ["lean"]}]
    p.write_text(yaml.safe_dump(doc, sort_keys=False))


def changes(pr):
    return o.git_changes(pr.head, pr.base_sha, pr.head_sha)


def problem_check(tmp_path, pr, reviews=None, run_tests=False, check_approvals=True):
    ev = ci.load_event(pr_env(tmp_path, pr))
    api = gate_api(pr, reviews=reviews or [])
    return ci.problem_route_check(pr.base, pr.head, ev, changes(pr), POLICY, api, run_tests=run_tests,
                                  check_approvals=check_approvals)


SELFTEST_YAML = (REPO / "problems" / "selftest" / "problem.yaml").read_text()
# The live self-test family moves (e2e I3 bumps its version), so the tests read its current version.
CUR_VERSION = int(re.search(r"\nversion: (\d+)\n", SELFTEST_YAML).group(1))


def bump(text: str, to: int | None = None) -> str:
    to = CUR_VERSION + 1 if to is None else to
    out = text.replace(f"\nversion: {CUR_VERSION}\n", f"\nversion: {to}\n", 1)
    assert out != text, "bump() found no version line"
    return out
VERIFIER = (REPO / "problems" / "selftest" / "verifier.py").read_text()
EXISTING = solution_doc(note="merged")
EXISTING_PATH = solution_path(EXISTING, "carol")


def with_solution(origin):
    roster_with_reviewers(origin)
    origin.write(EXISTING_PATH, EXISTING)


# ---------------------------------------------------------------------------
# problem route
# ---------------------------------------------------------------------------

@pytest.mark.W3
@pytest.mark.req("R-A-143", "R-D-259")
def test_a_verifier_change_without_a_version_bump_fails(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/verifier.py": VERIFIER + "\n# a change\n"}, prepare=with_solution)
    oks, errors, _ = problem_check(tmp_path, pr, check_approvals=False)
    assert any(f"`version` must increase (is {CUR_VERSION})" in e for e in errors), errors


@pytest.mark.W3
@pytest.mark.req("R-A-143", "R-C-62")
def test_a_versioned_verifier_change_passes_and_lists_every_result_to_reverify(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/verifier.py": VERIFIER + "\n# a change\n",
                            "problems/selftest/problem.yaml": bump(SELFTEST_YAML)}, prepare=with_solution)
    oks, errors, rv = problem_check(tmp_path, pr, check_approvals=False)
    assert errors == [], errors
    old_spec = o.spec_id(pr.base, "selftest/n-0002")
    assert {"problem": "selftest/n-0002", "path": EXISTING_PATH, "sha256": o.sha256_id(EXISTING),
            "old_spec_id": old_spec} in rv["results"]
    assert any("4 instance(s) get a new spec_id" in x for x in oks), oks


@pytest.mark.req("R-C-62")
def test_a_version_only_bump_gives_every_instance_a_new_spec_and_lists_every_result(tmp_path):
    """E2E-02: statement_version is in the hashed manifest (RULES 2.3), so bumping only `version`
    changes every spec_id of the family, and every result on it must be re-verified."""
    pr = make_pr(tmp_path, {"problems/selftest/problem.yaml": bump(SELFTEST_YAML)}, prepare=with_solution)
    oks, errors, rv = problem_check(tmp_path, pr, check_approvals=False)
    assert errors == [], errors
    old_spec = o.spec_id(pr.base, "selftest/n-0002")
    assert {"problem": "selftest/n-0002", "path": EXISTING_PATH, "sha256": o.sha256_id(EXISTING),
            "old_spec_id": old_spec} in rv["results"]
    n = len(o.instances(pr.base, "selftest"))
    assert any(f"{n} instance(s) get a new spec_id" in x for x in oks), oks
    assert not any("no hashed input changed" in x for x in oks)


def test_a_version_may_not_decrease(tmp_path):
    """Lowering `version` would bring back an earlier statement_version, so an earlier spec_id; the
    statement versions of a family only move forward (RULES 2.3, 6)."""
    assert CUR_VERSION > 1, "the self-test family is past version 1"
    pr = make_pr(tmp_path, {"problems/selftest/problem.yaml": bump(SELFTEST_YAML, CUR_VERSION - 1)},
                 prepare=with_solution)
    _, errors, _ = problem_check(tmp_path, pr, check_approvals=False)
    assert any(f"`selftest`: `version` may not decrease (was {CUR_VERSION}, is {CUR_VERSION - 1})" in e
               for e in errors), errors


@pytest.mark.req("R-C-62")
def test_a_text_only_change_keeps_the_spec_and_lists_nothing(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/statement.md": "# new wording\n"}, prepare=with_solution)
    oks, errors, rv = problem_check(tmp_path, pr, check_approvals=False)
    assert errors == [] and rv == {"results": [], "stale_references": []}
    assert any("no hashed input changed" in x for x in oks)


@pytest.mark.parametrize("files, why", [
    ({"problems/selftest/helper.py": "x = 1\n"}, "the family root may hold only"),
    ({"problems/selftest/problem.yaml": "id: selftest\n"}, "specification does not validate"),
    ({"problems/selftest/problem.yaml": SELFTEST_YAML.replace("track: numeric", "track: formal")},
     "specification does not validate"),
])
def test_problem_route_refusals(tmp_path, files, why):
    pr = make_pr(tmp_path, files, prepare=with_solution)
    _, errors, _ = problem_check(tmp_path, pr, check_approvals=False)
    assert any(why in e for e in errors), errors


def test_a_pr_may_not_remove_an_instance_or_delete_a_family(tmp_path):
    no_six = SELFTEST_YAML.replace("  - id: n-0006\n    params: {n: 6}\n    kind: record\n    baseline: baselines/n-0006.yaml\n", "")
    pr = make_pr(tmp_path, {"problems/selftest/problem.yaml": no_six}, prepare=with_solution)
    _, errors, _ = problem_check(tmp_path, pr, check_approvals=False)
    assert any("may not remove an instance (n-0006)" in e for e in errors), errors
    fam = REPO / "problems" / "selftest"
    files = {p.relative_to(REPO).as_posix(): None for p in fam.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p.relative_to(fam).parts[0] != "solutions"}
    files[EXISTING_PATH] = None
    pr = make_pr(tmp_path / "del", files, prepare=with_solution)
    _, errors, _ = problem_check(tmp_path / "del", pr, check_approvals=False)
    assert any("may not delete a family" in e for e in errors), errors


@pytest.mark.W3
@pytest.mark.req("R-C-63")
@pytest.mark.parametrize("approvers, ok", [([], False), ([SCI], True), (["hculap"], False)])
def test_a_numeric_family_change_needs_a_scientific_approval_on_the_head_commit(tmp_path, approvers, ok):
    pr = make_pr(tmp_path, {"problems/selftest/statement.md": "# new\n"}, prepare=with_solution)
    reviews = [review(u, "APPROVED", pr.head_sha) for u in approvers]
    _, errors, _ = problem_check(tmp_path, pr, reviews=reviews)
    assert (errors == []) is ok, errors
    if not ok:
        assert any("role `scientific`" in e for e in errors)


def test_an_approval_on_an_older_commit_or_a_later_change_request_does_not_count(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/statement.md": "# new\n"}, prepare=with_solution)
    _, errors, _ = problem_check(tmp_path, pr, reviews=[review(SCI, "APPROVED", pr.base_sha)])
    assert any("role `scientific`" in e for e in errors)
    _, errors, _ = problem_check(tmp_path, pr, reviews=[review(SCI, "APPROVED", pr.head_sha),
                                                         review(SCI, "CHANGES_REQUESTED", pr.head_sha)])
    assert any("role `scientific`" in e for e in errors)
    _, errors, _ = problem_check(tmp_path, pr, reviews=[review(SCI, "APPROVED", pr.head_sha),
                                                         review(SCI, "COMMENTED", pr.head_sha)])
    assert errors == []


def _formal_env(origin):
    for rel in o.FORMAL_ENV_FILES:
        origin.write(rel, f"{rel}\n")


@pytest.mark.req("R-C-63")
@pytest.mark.parametrize("approvers, ok", [([SCI], False), ([LEAN_REV], False), ([SCI, LEAN_REV], True)])
def test_a_formal_family_change_needs_scientific_and_lean_approvals(tmp_path, approvers, ok):
    def prepare(origin):
        roster_with_reviewers(origin)
        _formal_env(origin)
        add_formal_family(origin)
    pr = make_pr(tmp_path, {"problems/selftest-lean/statement.md": "# reworded\n"}, prepare=prepare)
    reviews = [review(u, "APPROVED", pr.head_sha) for u in approvers]
    _, errors, _ = problem_check(tmp_path, pr, reviews=reviews)
    assert (errors == []) is ok, errors


@pytest.mark.req("R-D-259")
def test_editing_a_published_lean_statement_needs_a_new_version(tmp_path):
    def prepare(origin):
        roster_with_reviewers(origin)
        _formal_env(origin)
        add_formal_family(origin)
    pr = make_pr(tmp_path, {"problems/selftest-lean/Challenge.lean": "theorem warmup : 1 = 1 := by sorry\n"},
                 prepare=prepare)
    _, errors, _ = problem_check(tmp_path, pr, check_approvals=False)
    assert any("`version` must increase" in e for e in errors), errors


def _tests_repo(origin, passing: bool):
    roster_with_reviewers(origin)
    shutil.copy(REPO / "pyproject.toml", origin.root / "pyproject.toml")
    shutil.copy(REPO / "uv.lock", origin.root / "uv.lock")
    src, dst = origin.root / "problems" / "selftest", origin.root / "problems" / "pubfam"
    shutil.copytree(src, dst)
    shutil.rmtree(dst / "tests")
    (dst / "problem.yaml").write_text((dst / "problem.yaml").read_text().replace("id: selftest", "id: pubfam"))


@pytest.mark.req("R-A-100")
@pytest.mark.parametrize("passing", [True, False])
def test_the_family_tests_run_and_gate_the_problem_route(tmp_path, passing):
    body = "def test_family():\n    assert True\n" if passing else "def test_family():\n    assert False\n"
    pr = make_pr(tmp_path, {"problems/pubfam/tests/test_pubfam.py": body}, prepare=lambda r: _tests_repo(r, passing))
    oks, errors, _ = problem_check(tmp_path, pr, run_tests=True, check_approvals=False)
    if passing:
        assert errors == [] and any("family tests exit 0" in x for x in oks), errors
    else:
        assert any("family tests exit 1" in e for e in errors), errors


def test_the_family_tests_stop_at_one_shared_deadline_with_a_fail_line_per_family(tmp_path, monkeypatch):
    """SR4-04: problem-tests ran each family's tests with `subprocess.run(timeout=1500)` inside a
    45-minute job, and the timeout killed only `uv`. The families now run through run_bounded under one
    deadline below the job's limit; each family it stops, or never starts, gets its own FAIL line."""
    import time
    body = "import time\n\n\ndef test_family():\n    time.sleep(20)\n"

    def prepare(origin):
        _tests_repo(origin, True)
        shutil.copytree(origin.root / "problems" / "pubfam", origin.root / "problems" / "pubfam2")
        p = origin.root / "problems" / "pubfam2" / "problem.yaml"
        p.write_text(p.read_text().replace("id: pubfam", "id: pubfam2"))
    pr = make_pr(tmp_path, {"problems/pubfam/tests/test_pubfam.py": body,
                            "problems/pubfam2/tests/test_pubfam2.py": body}, prepare=prepare)
    monkeypatch.setattr(ci, "PROBLEM_TESTS_BUDGET_S", 3, raising=False)
    env = pr_env(tmp_path, pr)
    t0 = time.monotonic()
    rc = ci.main(["problem-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(tmp_path / "o"),
                  "--no-approvals"], env=env)
    took = time.monotonic() - t0
    assert took < 3 + 30, f"problem-checks took {took:.1f} s against a 3 s budget"
    text = summary_text(env)
    assert rc == 1, text
    for fam in ("pubfam", "pubfam2"):
        assert f"- FAIL: `{fam}`: family tests stopped at the" in text, text


@pytest.mark.req("R-A-100")
def test_a_numeric_family_without_tests_fails(tmp_path):
    pr = make_pr(tmp_path, {"problems/pubfam/statement.md": "# x\n"}, prepare=lambda r: _tests_repo(r, True))
    _, errors, _ = problem_check(tmp_path, pr, run_tests=True, check_approvals=False)
    assert any("needs tests/" in e for e in errors), errors


def test_the_problem_checks_refuse_to_run_pr_tests_next_to_a_token(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/statement.md": "# new\n"}, prepare=with_solution)
    env = pr_env(tmp_path, pr, extra={"GH_TOKEN": "t"})
    rc = ci.main(["problem-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(tmp_path / "o")],
                 api=gate_api(pr), env=env)
    assert rc == 1 and "without a token" in summary_text(env)


def test_the_problem_checks_job_writes_the_reverify_list(tmp_path):
    pr = make_pr(tmp_path, {"problems/selftest/verifier.py": VERIFIER + "\n# c\n",
                            "problems/selftest/problem.yaml": bump(SELFTEST_YAML)}, prepare=with_solution)
    env = pr_env(tmp_path, pr)
    out = tmp_path / "o"
    rc = ci.main(["problem-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out),
                  "--no-tests"], api=gate_api(pr, reviews=[review(SCI, "APPROVED", pr.head_sha)]), env=env)
    assert rc == 0, summary_text(env)
    assert (out / "reverify.json").is_file() and EXISTING_PATH in summary_text(env)


# ---------------------------------------------------------------------------
# formal-env route (E2E-03; the validation and the build job are in tests/ci/test_formal_env.py)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-66", "R-E-186")
def test_a_formal_env_change_lists_every_formal_result_and_fails_on_an_invalid_toolchain(tmp_path):
    def prepare(origin):
        roster_with_reviewers(origin)
        for rel in o.FORMAL_ENV_FILES:
            origin.write(rel, (REPO / rel).read_bytes())
        add_formal_family(origin)
        origin.write("problems/selftest-lean/solutions/v1/dave.lean", "x\n")
    pr = make_pr(tmp_path, {"formal/lean-toolchain": "leanprover/lean4:v9\n"}, prepare=prepare)
    env = pr_env(tmp_path, pr)
    out = tmp_path / "o"
    rc = ci.main(["formal-env-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out)],
                 api=gate_api(pr, reviews=[review(LEAN_REV, "APPROVED", pr.head_sha)]), env=env)
    text = summary_text(env)
    assert rc == 1 and "`formal/lean-toolchain` must be an official release" in text, text
    import json
    rv = json.loads((out / "reverify.json").read_text())
    assert [r["path"] for r in rv["results"]] == ["problems/selftest-lean/solutions/v1/dave.lean"]
    assert "re-verify selftest-lean/v1 problems/selftest-lean/solutions/v1/dave.lean" in text


# ---------------------------------------------------------------------------
# catalog route
# ---------------------------------------------------------------------------

def catalog_entry(cid="lieb-conjecture", sources=("https://arxiv.org/abs/1234.5678",), **kw):
    doc = {"id": cid, "title": "A catalog entry", "kind": "unverifiable", "fields": ["mathematical-physics"],
           "state": "draft", "status": "open", "summary": "An open problem with no verifier yet.",
           "sources": list(sources), "verifiable_slice": "No checkable slice is known yet.",
           "status_checked": "2026-11-20", "added_by": "alice"}
    doc.update(kw)
    return yaml.safe_dump(doc, sort_keys=False)


def catalog_check(tmp_path, files, prepare=None):
    pr = make_pr(tmp_path, files, prepare=prepare)
    ev = ci.load_event(pr_env(tmp_path, pr))
    return ci.catalog_route_check(pr.base, pr.head, ev, changes(pr), POLICY)


@pytest.mark.W3
def test_a_valid_catalog_entry_passes(tmp_path):
    oks, errors = catalog_check(tmp_path, {"catalog/lieb-conjecture.yaml": catalog_entry()})
    assert errors == [] and oks
    assert "catalog/lieb-conjecture.yaml: valid (draft, open, 1 sources)" in oks


CATALOG_REFUSALS = [
    ({"catalog/a.yaml": catalog_entry(cid="b")}, None, "catalog/a.yaml: id 'b' does not match the file name"),
    ({"catalog/a.yaml": catalog_entry(cid="a", sources=["http://example.org/x"])}, None,
     "catalog/a.yaml: schema: sources/0: 'http://example.org/x' does not match"),
    ({"catalog/a.yaml": catalog_entry(cid="a", sources=["https://user@example.org/x"])}, None,
     "catalog/a.yaml: a source must not carry user information"),
    ({"catalog/a.yaml": catalog_entry(cid="a", sources=["https://localhost/x"])}, None,
     "catalog/a.yaml: a source must name a dotted host name"),
    ({"catalog/a.yaml": catalog_entry(cid="a", kind="record")}, None,
     "catalog/a.yaml: schema: kind: 'unverifiable' was expected"),
    ({"catalog/a.yaml": "id: a\n"}, None, "catalog/a.yaml: schema: <root>: 'title' is a required property"),
    ({"catalog/A b.yaml": catalog_entry(cid="a")}, None,
     "catalog/A b.yaml: a catalog file must be catalog/<id>.yaml with a lowercase slug id"),
    # checks the route gets from tools/dev/catalog_check.py that it did not make before
    ({"catalog/a.yaml": catalog_entry(cid="a", sources=["https://example.org/x", "https://example.org/x"])}, None,
     "catalog/a.yaml: the source 'https://example.org/x' is listed twice"),
    ({"catalog/a.yaml": catalog_entry(cid="a", added_by="not a login!")}, None,
     "catalog/a.yaml: added_by must be a GitHub login"),
    ({"catalog/a.yaml": catalog_entry(cid="a", status_checked="2999-01-01")}, None,
     "catalog/a.yaml: status_checked 2999-01-01 is in the future"),
    ({"catalog/a.yaml": catalog_entry(cid="a", status="resolved")}, None,
     "catalog/a.yaml: status resolved needs a status_note that says why"),
    ({"catalog/sub/a.yaml": catalog_entry(cid="a")}, None, "catalog/sub: folders are not allowed in catalog/"),
    ({"catalog/a.yaml": "id: a\nid: a\n"}, None, "catalog/a.yaml: duplicate YAML key 'id'"),
]


@pytest.mark.W3
@pytest.mark.parametrize("files, prepare, why", CATALOG_REFUSALS)
def test_catalog_refusals(tmp_path, files, prepare, why):
    _, errors = catalog_check(tmp_path, files, prepare)
    assert any(e.startswith(why) for e in errors), errors


@pytest.mark.W3
@pytest.mark.parametrize("files, prepare, why", CATALOG_REFUSALS)
def test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports(tmp_path, files, prepare, why):
    """The route imports tools/dev/catalog_check.py and runs it over the PR head's catalog/, so it is
    never weaker than the checker: its findings are the checker's own on the same tree."""
    pr = make_pr(tmp_path, files, prepare=prepare)
    ev = ci.load_event(pr_env(tmp_path, pr))
    _, errors = ci.catalog_route_check(pr.base, pr.head, ev, changes(pr), POLICY)
    checker = ci.catalog_checker()
    assert checker.__file__ == str(REPO / "tools" / "dev" / "catalog_check.py")
    assert errors == checker.check_catalog(pr.head / "catalog", login_pattern=POLICY["login_pattern"]).errors
    assert errors


def test_a_catalog_id_must_be_unique(tmp_path):
    def prepare(origin):
        origin.write("catalog/first.yaml", catalog_entry(cid="first"))
    # a second file whose id collides is caught even though its own name differs
    _, errors = catalog_check(tmp_path, {"catalog/second.yaml": catalog_entry(cid="first")}, prepare)
    assert "id 'first' is used by 2 entries: catalog/first.yaml, catalog/second.yaml" in errors, errors
    assert "catalog/second.yaml: id 'first' does not match the file name" in errors, errors


def test_a_bad_entry_already_on_main_fails_every_catalog_pr(tmp_path):
    """Fail closed: a finding in a file the PR did not touch still fails the route."""
    def prepare(origin):
        origin.write("catalog/old.yaml", catalog_entry(cid="old", added_by="not a login!"))
    oks, errors = catalog_check(tmp_path, {"catalog/new.yaml": catalog_entry(cid="new")}, prepare)
    assert errors == ["catalog/old.yaml: added_by must be a GitHub login"], errors
    assert "catalog/new.yaml: valid (draft, open, 1 sources)" in oks


def test_catalog_findings_reach_the_summary_as_one_capped_ascii_line(tmp_path):
    """The checker quotes contributor text (a source URL, a schema value): the route passes each
    finding on as one line of printable ASCII, at most 300 characters."""
    src = "https://example.org/" + chr(0xE9) * 400      # non-ASCII text the checker quotes back
    _, errors = catalog_check(tmp_path, {"catalog/a.yaml": catalog_entry(cid="a", sources=[src])})
    assert errors and all(len(e) <= 300 and all(" " <= ch <= "~" for ch in e) for e in errors), errors
    assert any(e.startswith("catalog/a.yaml: a source must be ASCII") for e in errors), errors


def test_an_oversized_or_linked_catalog_entry_is_refused_without_being_read(tmp_path):
    def prepare(origin):
        (origin.root / "catalog").mkdir(exist_ok=True)
        (origin.root / "catalog" / "big.yaml").write_bytes(b"#" * 1_000_001)
        (origin.root / "catalog" / "link.yaml").symlink_to("/etc/passwd")
    _, errors = catalog_check(tmp_path, {"catalog/a.yaml": catalog_entry(cid="a")}, prepare)
    assert "catalog/big.yaml: file is 1000001 bytes; the limit is 1000000" in errors, errors
    assert "catalog/link.yaml: symbolic links are not allowed in catalog/" in errors, errors


# ---------------------------------------------------------------------------
# catalog/README.md routes as a platform file (DECISIONS D-030)
# ---------------------------------------------------------------------------

@pytest.mark.W3
@pytest.mark.parametrize("files, route", [
    ({"catalog/README.md": "# The catalog\n\nA changed description.\n"}, "platform"),
    ({"catalog/README.md": None}, "platform"),
    ({"catalog/README.md": "# x\n", "catalog/lieb-conjecture.yaml": catalog_entry()}, "catalog+platform"),
    ({"catalog/lieb-conjecture.yaml": catalog_entry()}, "catalog"),
    ({"catalog/readme.md": "# x\n"}, "catalog"),
    ({"catalog/README.md.bak": "# x\n"}, "catalog"),
], ids=["readme-only", "readme-deleted", "readme-and-entry", "entry-only", "lowercase-name", "readme-prefix"])
def test_catalog_readme_routes_as_platform(tmp_path, files, route):
    def prepare(origin):
        origin.write("catalog/README.md", "# The catalog\n")
    pr = make_pr(tmp_path, files, prepare=prepare)
    r = ci.o.classify(changes(pr), POLICY)
    assert r.ok and r.route == route and r.routes == route.split("+"), r
    assert ci.REQUIREMENTS["platform"] == ("gate", "platform-checks")


def test_the_readme_rule_never_lifts_a_refusal(tmp_path):
    """A solution next to catalog/README.md is still a mixed-solution PR, as oppcore classifies it."""
    sol = solution_doc(note="readme")
    pr = make_pr(tmp_path, {"catalog/README.md": "# x\n", solution_path(sol, "alice"): sol})
    r = ci.o.classify(changes(pr), POLICY)
    assert (r.ok, r.route, r.message) == (False, "mixed-solution", POLICY["messages"]["mixed-solution"])


# ---------------------------------------------------------------------------
# decision route (RULES 3.3)
# ---------------------------------------------------------------------------

SUB = solution_doc(note="decided")
SUB_PATH = solution_path(SUB, "carol")
SUB_HEX = o.sha256_hex(SUB)
DEC_PATH = f"decisions/selftest/n-0002/{SUB_HEX}.yaml"


def entry(kind="literature-confirmed", reviewer=SCI, **kw):
    e = {"kind": kind, "date": "2026-11-21", "reviewer": reviewer, "reason": "matches the literature value"}
    e.update(kw)
    return e


def decision(entries, problem="selftest/n-0002", sub=f"sha256:{SUB_HEX}"):
    return yaml.safe_dump({"problem": problem, "submission_sha256": sub, "entries": entries}, sort_keys=False)


def dec_prepare(existing=None):
    def prepare(origin):
        roster_with_reviewers(origin)
        origin.write(SUB_PATH, SUB)
        if existing is not None:
            origin.write(DEC_PATH, existing)
    return prepare


def record_name(path: str, run: str = "gh-1-1") -> str:
    """A records-branch file name for the result at `path` (its 12-hex path discriminator, RULES 3.2)."""
    return f"records/selftest/n-0002/{SUB_HEX}/{'a' * 64}.{run}.{o.sha256_hex(path.encode())[:12]}.json"


RECORDS = {record_name(SUB_PATH): b"{}\n"}
COPY_PATH = solution_path(SUB, "dave")            # the same bytes at a second path


def decision_check(tmp_path, files, existing=None, approvers=(SCI,), records=RECORDS):
    pr = make_pr(tmp_path, files, prepare=dec_prepare(existing), records=records)
    ev = ci.load_event(pr_env(tmp_path, pr))
    api = gate_api(pr, reviews=[review(u, "APPROVED", pr.head_sha) for u in approvers])
    return ci.decision_route_check(pr.base, pr.head, ev, changes(pr), POLICY, api)


@pytest.mark.W3
@pytest.mark.req("R-B-61")
def test_a_valid_decision_passes(tmp_path):
    oks, errors = decision_check(tmp_path, {DEC_PATH: decision([entry()])})
    assert errors == [], errors
    assert any("approved this head commit" in x for x in oks)


@pytest.mark.W3
def test_decisions_are_append_only(tmp_path):
    first = decision([entry()])
    oks, errors = decision_check(tmp_path, {DEC_PATH: decision([entry(), entry(kind="revocation", reviewer="hculap",
                                                                           reason="verifier bug")])},
                                 existing=first, approvers=(SCI, "hculap"))
    assert errors == [], errors
    edited = decision([entry(reason="a different reason"), entry()])
    _, errors = decision_check(tmp_path / "e", {DEC_PATH: edited}, existing=first)
    assert any("append-only" in e for e in errors), errors


@pytest.mark.req("R-B-61", "R-C-69")
@pytest.mark.parametrize("files, why", [
    ({f"decisions/selftest/n-0002/{'c' * 64}.yaml": decision([entry()], sub="sha256:" + "c" * 64)},
     "no solution file on main has that sha256"),
    ({DEC_PATH: decision([entry()], problem="selftest/n-0003")}, "must match its path"),
    ({DEC_PATH: decision([entry()], sub="sha256:" + "d" * 64)}, "must match its path"),
    ({"decisions/selftest/n-0002/notes.yaml": decision([entry()])}, "decision files live at"),
    ({DEC_PATH: decision([entry(kind="bug-credit", reviewer="hculap")])}, "decision schema"),
    ({DEC_PATH: decision([entry(path="problems/selftest/solutions/n-0002/carol/2026-11-20-0000000.json")])},
     "names a path that does not hold that submission"),
    ({"decisions/selftest/n-0002/instance.yaml": decision([entry(kind="correction", reviewer="hculap",
                                                                  path=SUB_PATH)], sub=None)},
     "decision schema: entries/0/path"),
    ({"decisions/selftest/n-0002/instance.yaml": decision([entry()], sub=None)},   # literature-confirmed
     "decision schema: entries/0/kind"),
    ({"decisions/nosuch/n-0002/instance.yaml": decision([entry(kind="correction", reviewer="hculap")],
                                                        problem="nosuch/n-0002", sub=None)},
     "does not exist on main"),
])
def test_decision_refusals(tmp_path, files, why):
    _, errors = decision_check(tmp_path, files, approvers=(SCI, "hculap"))
    assert any(why in e for e in errors), errors


def test_a_decision_with_a_path_naming_the_submission_passes(tmp_path):
    _, errors = decision_check(tmp_path, {DEC_PATH: decision([entry(path=SUB_PATH)])})
    assert errors == [], errors


def with_copy(existing=None):
    inner = dec_prepare(existing)

    def prepare(origin):
        inner(origin)
        origin.write(COPY_PATH, SUB)
    return prepare


@pytest.mark.req("R-C-69")
def test_a_path_bound_entry_needs_a_record_for_that_path(tmp_path):
    """RULES 3.3/6: the entry references the result at its path; a record for the same bytes at
    another path is not that result's record."""
    pr = make_pr(tmp_path, {DEC_PATH: decision([entry(kind="revocation", reviewer="hculap", path=COPY_PATH)])},
                 prepare=with_copy(), records=RECORDS)
    api = gate_api(pr, reviews=[review("hculap", "APPROVED", pr.head_sha)])
    _, errors = ci.decision_route_check(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), changes(pr), POLICY, api)
    assert any(f"names {COPY_PATH}, which has no record" in e for e in errors), errors
    pr = make_pr(tmp_path / "b", {DEC_PATH: decision([entry(kind="revocation", reviewer="hculap", path=COPY_PATH)])},
                 prepare=with_copy(), records={**RECORDS, record_name(COPY_PATH, "gh-2-1"): b"{}\n"})
    api = gate_api(pr, reviews=[review("hculap", "APPROVED", pr.head_sha)])
    oks, errors = ci.decision_route_check(pr.base, pr.head, ci.load_event(pr_env(tmp_path / "b", pr)), changes(pr),
                                          POLICY, api)
    assert errors == [], errors
    # oppcore.is_revoked: the path-bound revocation takes out only that path
    assert f"{DEC_PATH}: after this PR, {COPY_PATH} is revoked" in oks
    assert f"{DEC_PATH}: after this PR, {SUB_PATH} is not revoked" in oks


def test_a_null_path_entry_applies_to_every_copy(tmp_path):
    pr = make_pr(tmp_path, {DEC_PATH: decision([entry(kind="revocation", reviewer="hculap")])},
                 prepare=with_copy(), records=RECORDS)
    api = gate_api(pr, reviews=[review("hculap", "APPROVED", pr.head_sha)])
    oks, errors = ci.decision_route_check(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), changes(pr), POLICY, api)
    assert errors == [], errors
    assert f"{DEC_PATH}: after this PR, {COPY_PATH} is revoked" in oks
    assert f"{DEC_PATH}: after this PR, {SUB_PATH} is revoked" in oks


@pytest.mark.req("R-C-69")
def test_a_decision_needs_a_record_on_the_records_branch(tmp_path):
    _, errors = decision_check(tmp_path, {DEC_PATH: decision([entry()])}, records=None)
    assert any("no record for that submission" in e for e in errors), errors


@pytest.mark.parametrize("reviewer, approvers, why", [
    ("hculap", ("hculap",), "role `scientific`"),        # a maintainer is not a scientific reviewer
    ("nobody", ("nobody",), "role `scientific`"),
    (SCI, (), "has not approved this head commit"),
])
def test_named_reviewers_need_the_role_and_an_approval(tmp_path, reviewer, approvers, why):
    _, errors = decision_check(tmp_path, {DEC_PATH: decision([entry(reviewer=reviewer)])}, approvers=approvers)
    assert any(why in e for e in errors), errors


def test_a_decision_file_may_not_be_deleted(tmp_path):
    _, errors = decision_check(tmp_path, {DEC_PATH: None}, existing=decision([entry()]))
    assert any("never deleted" in e for e in errors), errors


# ---------------------------------------------------------------------------
# platform route
# ---------------------------------------------------------------------------

BAD_WORKFLOW = """name: bad
on: pull_request_target
permissions: write-all
jobs:
  x:
    runs-on: ubuntu-latest
    steps:
      - run: echo ${{ github.event.pull_request.title }}
"""


@pytest.mark.W3
@pytest.mark.parametrize("workflow, ok", [(None, True), (BAD_WORKFLOW, False)])
def test_platform_checks_scan_the_pr_workflows_with_mains_scanner(tmp_path, workflow, ok):
    def prepare(origin):
        shutil.copytree(REPO / "tools" / "dev" / "checks", origin.root / "tools" / "dev" / "checks",
                        ignore=shutil.ignore_patterns("__pycache__"))
    files = {"tools/new_tool.py": "print('hello')\n"}
    if workflow:
        files[".github/workflows/bad.yml"] = workflow
    pr = make_pr(tmp_path, files, prepare=prepare)
    env = pr_env(tmp_path, pr)
    rc = ci.main(["platform-checks", "--base", str(pr.base), "--head", str(pr.head), "--no-tests"], env=env)
    text = summary_text(env)
    assert (rc == 0) is ok, text
    if not ok:
        assert "FAIL: W6 scan of the PR's workflows" in text and "exit 1" in text


def test_platform_checks_refuse_to_run_pr_code_next_to_a_token(tmp_path):
    pr = make_pr(tmp_path, {"tools/x.py": "pass\n"})
    env = pr_env(tmp_path, pr, extra={"GH_TOKEN": "t"})
    rc = ci.main(["platform-checks", "--base", str(pr.base), "--head", str(pr.head)], env=env)
    assert rc == 1 and "without a token" in summary_text(env)
    assert outputs(env) == {}


# ---------------------------------------------------------------------------
# SR3-04: the catalog and problem routes run the publication guard (tools/publication.py) on the PR's
# head files, reading the roster, DECISIONS and the agent checks from the base checkout
# ---------------------------------------------------------------------------

KOCHEN = "catalog/kochen-specker-3d-minimum.yaml"
CHECKS = "docs/build/evidence/content-check"
RECHECK = f"{CHECKS}/catalog-recheck.yaml"
DECISIONS = "docs/build/DECISIONS.md"
# Szymon's own word for the entry (D-040 d): a DECISIONS entry other than D-040 that names its path,
# which lifts the `fail` docs/build/evidence/content-check/catalog.yaml gives it. A test fixture only.
OWN_WORD = f"\n## D-099 Publish the Kochen-Specker entry (test fixture)\n\nPublish {KOCHEN}.\n"


def _publication_base(origin, own_word: bool = False):
    """main as the guard reads it: the real DECISIONS (with D-099 when `own_word`), the agent checks,
    and the Kochen-Specker entry as a draft."""
    shutil.copytree(REPO / CHECKS, origin.root / CHECKS)
    origin.write(DECISIONS, (REPO / DECISIONS).read_text(encoding="utf-8") + (OWN_WORD if own_word else ""))
    origin.write(KOCHEN, (REPO / KOCHEN).read_bytes())


def _published_kochen(**published_by) -> str:
    """The Kochen-Specker entry published on D-099 against the recheck, with the recheck's gaps."""
    doc = yaml.safe_load((REPO / KOCHEN).read_text(encoding="utf-8"))
    (entry,) = [e for e in yaml.safe_load((REPO / RECHECK).read_text(encoding="utf-8")) if e["item"] == KOCHEN]
    doc.update(state="published", known_gaps=entry["gaps"],
               published_by={"login": "hculap", "decision": "D-099", "read_by_person": False, "agent_check": RECHECK,
                             **published_by})
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)


def _catalog_route(tmp_path, files, own_word_on_main: bool):
    pr = make_pr(tmp_path, files, prepare=lambda r: _publication_base(r, own_word_on_main))
    env = pr_env(tmp_path, pr)
    rc = ci.main(["catalog-checks", "--base", str(pr.base), "--head", str(pr.head)], api=gate_api(pr), env=env)
    return rc, summary_text(env)


def test_a_publication_whose_decision_and_check_are_on_main_passes_the_catalog_route(tmp_path):
    """SR3-04, the control: D-099 names the entry on main and the recheck backs it with these gaps, so
    the route passes; each refusal below changes one thing."""
    rc, text = _catalog_route(tmp_path, {KOCHEN: _published_kochen()}, own_word_on_main=True)
    assert rc == 0, text


CATALOG_PUBLICATION_REFUSALS = [
    ("the DECISIONS entry is added in the same PR",
     {KOCHEN: _published_kochen(), DECISIONS: (REPO / DECISIONS).read_text(encoding="utf-8") + OWN_WORD}, False,
     "D-099 is not an entry in docs/build/DECISIONS.md"),
    ("a login without the maintainer role", {KOCHEN: _published_kochen(login="mallory")}, True,
     "`mallory` does not hold the role `maintainer` in contracts/roster.yaml"),
    ("read_by_person true with a missing check",
     {KOCHEN: _published_kochen(read_by_person=True, agent_check=f"{CHECKS}/missing.yaml")}, True,
     f"the agent check {CHECKS}/missing.yaml is not a file in the repository"),
    ("the check is added in the same PR",
     {KOCHEN: _published_kochen(agent_check=f"{CHECKS}/mine.yaml"),
      f"{CHECKS}/mine.yaml": yaml.safe_dump([{"item": KOCHEN, "verdict": "pass", "gaps": []}])}, True,
     f"the agent check {CHECKS}/mine.yaml is not a file in the repository"),
    ("D-040 does not lift another check's fail", {KOCHEN: _published_kochen(decision="D-040")}, False,
     f"{CHECKS}/catalog.yaml gives {KOCHEN} the verdict 'fail'"),
]


@pytest.mark.parametrize("why, files, own_word_on_main, says", CATALOG_PUBLICATION_REFUSALS,
                         ids=[c[0] for c in CATALOG_PUBLICATION_REFUSALS])
def test_a_catalog_publication_that_does_not_hold_on_main_fails_the_route(tmp_path, why, files, own_word_on_main,
                                                                          says):
    """SR3-04: before, the catalog route ran only the catalog checker, which accepts any `published`
    entry; the repository guard ran on main, after the merge."""
    rc, text = _catalog_route(tmp_path, files, own_word_on_main)
    assert rc == 1, (why, text)
    assert says in text.replace("\\", ""), (why, text)


def _thomson_base(origin):
    _publication_base(origin)
    shutil.copytree(REPO / "problems" / "thomson", origin.root / "problems" / "thomson",
                    ignore=shutil.ignore_patterns("solutions", "__pycache__"))


def test_a_family_publication_is_checked_against_main_in_the_problem_route(tmp_path):
    """SR3-04: the problem route runs the guard on a changed problem.yaml. Thomson as published passes,
    with the gap change its check records (GAP_CHANGES); the same file naming a login without the
    maintainer role fails."""
    text = (REPO / "problems" / "thomson" / "problem.yaml").read_text(encoding="utf-8")
    assert yaml.safe_load(text)["state"] == "published"
    pr = make_pr(tmp_path / "ok", {"problems/thomson/problem.yaml": text + "# an edit\n"}, prepare=_thomson_base)
    _, errors, _ = problem_check(tmp_path / "ok", pr, check_approvals=False)
    assert errors == [], errors
    doc = yaml.safe_load(text)
    doc["published_by"]["login"] = "mallory"
    pr = make_pr(tmp_path / "bad", {"problems/thomson/problem.yaml": yaml.safe_dump(doc, sort_keys=False,
                                                                                    allow_unicode=True)},
                 prepare=_thomson_base)
    _, errors, _ = problem_check(tmp_path / "bad", pr, check_approvals=False)
    assert any("`mallory` does not hold the role `maintainer`" in e for e in errors), errors
