"""tools/ci.py gate: route classification and the cheap checks of RULES 3.1 and 6, on real git
repositories (base and head checkouts) with a fake GitHub API."""
from __future__ import annotations

import hashlib
import json
import time

import pytest
from ci_helpers import (MAINTAINER, PUBLISHED_BY_YAML, T0, add_formal_family, check_run, ci, gate_api, git, lean_solution, make_pr,
                        o, outputs, pr_env, pr_obj, solution_doc, solution_path, summary_text)

POLICY = o.load_path_policy()
MSG = POLICY["messages"]


def gate(tmp_path, files, author="alice", prepare=None, api_kw=None, env_kw=None, records=None):
    pr = make_pr(tmp_path, files, prepare=prepare, records=records)
    env = pr_env(tmp_path, pr, **(env_kw or {}))
    api = gate_api(pr, author=author, **(api_kw or {}))
    res, data = ci.run_gate(pr.base, pr.head, ci.load_event(env), api)
    return res, data, pr, api


def one_solution(login="alice", note="a", **kw):
    data = solution_doc(note=note, **kw)
    return solution_path(data, login), data


def published_copy(origin, name="pubfam", state="published", selftest=False, instance_state=None):
    """A non-self-test copy of the self-test family (same verifier, schema and instances)."""
    import shutil
    src = origin.root / "problems" / "selftest"
    dst = origin.root / "problems" / name
    shutil.copytree(src, dst)
    text = (dst / "problem.yaml").read_text().replace("id: selftest", f"id: {name}").replace(
        "state: draft", f"state: {state}")
    if state == "published":
        text = text.replace("state: published\n", "state: published\n" + PUBLISHED_BY_YAML, 1)
    if not selftest:
        text = text.replace("selftest: true ", "selftest: false ")
    if instance_state:
        text = text.replace("  - id: n-0002\n", f"  - id: n-0002\n    state: {instance_state}\n", 1)
    (dst / "problem.yaml").write_text(text)
    if (dst / "tests").exists():
        shutil.rmtree(dst / "tests")


def rename_problem(data: bytes, problem: str) -> bytes:
    doc = json.loads(data)
    doc["problem"] = problem
    return (json.dumps(doc, indent=2) + "\n").encode()


# ---------------------------------------------------------------------------
# Routes (W3)
# ---------------------------------------------------------------------------

@pytest.mark.W3
@pytest.mark.req("R-C-01", "R-C-55", "R-C-57", "R-A-43", "R-B-241", "R-C-83", "R-E-177")
def test_numeric_solution_passes_the_gate_and_hands_off_its_bytes(tmp_path):
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    env = pr_env(tmp_path, pr)
    api = gate_api(pr)
    out = tmp_path / "gate-out"
    rc = ci.main(["gate", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out)], api=api, env=env)
    assert rc == 0, summary_text(env)
    got = outputs(env)
    assert got["route"] == "solution-numeric" and json.loads(got["routes"]) == ["solution-numeric"]
    assert got["judge"] == "numeric" and got["ok"] == "true"
    doc = json.loads((out / "gate.json").read_text())
    assert doc["head_sha"] == pr.head_sha and doc["sha256"] == o.sha256_id(data) and doc["path"] == path
    targets = json.loads((out / "targets" / "targets.json").read_text())
    assert targets == {"head_sha": pr.head_sha, "kind": "pr-check", "targets": [
        {"problem_id": "selftest/n-0002", "path": path, "sha256": o.sha256_id(data), "track": "numeric"}]}
    assert (out / "targets" / "files" / path).read_bytes() == data
    assert "route: `solution-numeric`" in summary_text(env)


@pytest.mark.W3
@pytest.mark.req("R-C-54")
@pytest.mark.parametrize("change", ["modify", "delete"])
def test_a_merged_solution_is_immutable(tmp_path, change):
    path, data = one_solution(note="old")

    def prepare(origin):
        origin.write(path, data)
    files = {path: None} if change == "delete" else {path: data + b" "}
    res, *_ = gate(tmp_path, files, prepare=prepare)
    assert not res.ok and res.route == "invalid" and res.message == MSG["solution-modified"]


@pytest.mark.W3
@pytest.mark.req("R-C-01", "R-B-243", "R-B-38")
@pytest.mark.parametrize("second", ["numeric", "lean", "other"])
def test_a_solution_with_any_other_change_fails_with_the_split_message(tmp_path, second):
    path, data = one_solution(note="one")
    if second == "numeric":
        p2, d2 = one_solution(note="two")
    elif second == "lean":
        p2, d2 = f"problems/{'selftest-lean'}/solutions/v1/alice.lean", lean_solution()
    else:
        p2, d2 = "README.md", b"hello\n"
    res, *_ = gate(tmp_path, {path: data, p2: d2})
    assert not res.ok and res.route == "mixed-solution" and res.message == MSG["mixed-solution"]
    assert res.judge == "none"


@pytest.mark.W3
@pytest.mark.req("R-C-54")
@pytest.mark.parametrize("files, route", [
    ({"catalog/some-entry.yaml": "id: some-entry\n"}, ["catalog"]),
    ({"decisions/selftest/n-0002/instance.yaml": "problem: selftest/n-0002\n"}, ["decision"]),
    ({"problems/selftest/verifier.py": "# changed\n"}, ["problem"]),
    ({"formal/lean-toolchain": "leanprover/lean4:v4.0.0\n"}, ["formal-env"]),
    ({"tools/new_tool.py": "print(1)\n"}, ["platform"]),
    ({"catalog/x.yaml": "id: x\n", "tools/y.py": "pass\n"}, ["catalog", "platform"]),
])
def test_non_solution_routes(tmp_path, files, route):
    res, *_ = gate(tmp_path, files)
    assert res.ok, res.message
    assert res.routes == route and res.judge == "none"


@pytest.mark.W3
@pytest.mark.req("R-C-55")
@pytest.mark.parametrize("bad", [
    "problems/selftest/solutions/n-0002/alice/solution.json",
    "problems/selftest/solutions/n-0002/alice/2026-11-20-abc.json",
    "problems/selftest/solutions/n-0002/al_ice/2026-11-20-0000000.json",
    "problems/selftest/solutions/v1/alice.lean",
])
def test_a_file_under_solutions_with_a_bad_name_is_invalid(tmp_path, bad):
    data = solution_doc()
    if bad.endswith(".lean"):
        res, *_ = gate(tmp_path, {bad: lean_solution(family="selftest")})
        # a .lean file under a numeric family parses as a formal path; the gate refuses the track
        assert not res.ok and "numeric family" in res.message
        return
    res, *_ = gate(tmp_path, {bad: data})
    assert not res.ok and res.route == "invalid" and res.message == MSG["bad-solution-path"]


@pytest.mark.req("R-C-55")
@pytest.mark.parametrize("path", ["problems/selftest/.hidden/x.json", "problems/selftest/solutions/n-0002/äl/x.json",
                                  "problems/selftest/solutions/n-0002/a l/x.json"])
def test_path_hygiene(tmp_path, path):
    res, *_ = gate(tmp_path, {path: b"{}\n"})
    assert not res.ok and res.message in (MSG["path-hygiene"], MSG["bad-solution-path"])


def test_a_symlink_solution_is_refused(tmp_path):
    path, data = one_solution()
    pr = make_pr(tmp_path, {})
    target = pr.origin.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    pr.origin.checkout("pr")
    target.symlink_to("/etc/passwd")
    head_sha = pr.origin.commit("symlink")
    pr.origin.checkout("main")
    git(pr.head, "fetch", "-q", "origin")
    git(pr.head, "checkout", "-q", "--detach", head_sha)
    env = pr_env(tmp_path, pr, head_sha=head_sha)
    api = gate_api(pr)
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(env), api)
    assert not res.ok and res.message == MSG["symlink"]


# ---------------------------------------------------------------------------
# Author, size, schema, name and date
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-241", "R-A-43", "R-C-55")
@pytest.mark.parametrize("author", ["bob", "Alice", "alice2"])
def test_the_path_login_must_equal_the_pr_author_exactly(tmp_path, author):
    path, data = one_solution(login="alice")
    res, *_ = gate(tmp_path, {path: data}, author=author)
    assert not res.ok and "must equal the PR author" in res.message


@pytest.mark.req("R-C-56")
def test_a_file_above_the_size_limit_fails_before_any_judge(tmp_path):
    data = b'{"problem": "selftest/n-0002", "pad": "' + b"x" * 200_000 + b'"}\n'
    path = solution_path(data, "alice")
    res, *_ = gate(tmp_path, {path: data})
    assert not res.ok and res.message.startswith("size:") and res.judge == "none"


@pytest.mark.req("R-A-17", "R-D-287", "R-C-57")
@pytest.mark.parametrize("data, why", [
    (b"%PDF-1.4\n%binary paper\n", "not acceptable JSON"),
    (b"# My proof\n\nIt is obvious.\n", "not acceptable JSON"),
    (json.dumps({"problem": "selftest/n-0002", "payload": {"text": "I believe the answer is 0.5"},
                 "claimed_score": "0.5"}).encode(), "family schema"),
    (json.dumps({"problem": "selftest/n-0002", "payload": {"points": [[0, 0, 1], [0, 0, -1]]},
                 "claimed_score": "0.5"}).encode(), "schema"),
    (json.dumps({"problem": "selftest/n-0002", "explanation": "see attached"}).encode(), "solution contract"),
])
def test_descriptive_or_non_json_solutions_fail_the_schema_rule(tmp_path, data, why):
    path = solution_path(data, "alice")
    res, *_ = gate(tmp_path, {path: data})
    assert not res.ok
    assert ("not acceptable JSON" in res.message or "solution contract" in res.message
            or "schema.json" in res.message), res.message


@pytest.mark.req("R-C-57", "R-B-232")
def test_the_problem_field_must_name_the_path_instance(tmp_path):
    data = solution_doc(problem="selftest/n-0003")
    path = solution_path(data, "alice", instance="n-0002")
    res, *_ = gate(tmp_path, {path: data})
    assert not res.ok and "does not name selftest/n-0002" in res.message


@pytest.mark.req("R-B-244")
def test_the_file_name_must_carry_the_content_hash(tmp_path):
    data = solution_doc()
    wrong = hashlib.sha256(b"other").hexdigest()[:7]
    path = f"problems/selftest/solutions/n-0002/alice/2026-11-20-{wrong}.json"
    res, *_ = gate(tmp_path, {path: data})
    assert not res.ok and "first 7 hex" in res.message


@pytest.mark.req("R-B-244")
def test_the_file_date_may_not_be_later_than_the_first_check_run_plus_one_day(tmp_path):
    data = solution_doc()
    late = solution_path(data, "alice", date="2026-11-22")      # first check run 2026-11-20
    res, *_ = gate(tmp_path, {late: data})
    assert not res.ok and "date in the file name" in res.message
    ok = solution_path(data, "alice", date="2026-11-21")
    res, *_ = gate(tmp_path / "ok", {ok: data})
    assert res.ok, res.message


# ---------------------------------------------------------------------------
# What may receive solutions (R-A-14, R-A-65, R-A-100, D-010, D-017)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-A-14", "R-A-65")
def test_a_solution_for_an_unknown_family_or_instance_fails(tmp_path):
    data = rename_problem(solution_doc(), "nosuch/n-0002")
    path = solution_path(data, "alice", family="nosuch")
    res, *_ = gate(tmp_path, {path: data})
    assert not res.ok and "does not exist on main" in res.message
    data = rename_problem(solution_doc(), "selftest/n-0099")
    path = solution_path(data, "alice", instance="n-0099")
    res, *_ = gate(tmp_path / "i", {path: data})
    assert not res.ok and "does not exist on main" in res.message


@pytest.mark.req("R-A-14")
def test_a_family_without_a_verifier_accepts_no_solution(tmp_path):
    def prepare(origin):
        published_copy(origin)
        (origin.root / "problems" / "pubfam" / "verifier.py").unlink()
    data = rename_problem(solution_doc(), "pubfam/n-0002")
    path = solution_path(data, "alice", family="pubfam")
    res, *_ = gate(tmp_path, {path: data}, prepare=prepare)
    assert not res.ok and "has no verifier on main" in res.message


@pytest.mark.req("R-A-100")
@pytest.mark.parametrize("state, instance_state, ok", [
    ("draft", None, False), ("published", None, True), ("reviewed", None, True), ("published", "draft", False)])
def test_only_published_families_and_instances_accept_solutions(tmp_path, state, instance_state, ok):
    def prepare(origin):
        published_copy(origin, state=state, instance_state=instance_state)
    data = rename_problem(solution_doc(), "pubfam/n-0002")
    path = solution_path(data, "alice", family="pubfam")
    res, *_ = gate(tmp_path, {path: data}, prepare=prepare)
    assert res.ok is ok, res.message
    if not ok:
        assert res.message == MSG["not-open"]


def test_a_draft_self_test_family_accepts_solutions(tmp_path):
    path, data = one_solution()
    res, *_ = gate(tmp_path, {path: data})
    assert res.ok, res.message     # problems/selftest is state: draft, selftest: true


@pytest.mark.req("R-A-07")
def test_a_browse_only_track_refuses_solutions_except_for_self_test_families(tmp_path):
    def prepare(origin):
        published_copy(origin)
        pol = origin.root / "contracts" / "path-policy.yaml"
        pol.write_text(pol.read_text().replace("  numeric: open", "  numeric: browse-only"))
    data = rename_problem(solution_doc(), "pubfam/n-0002")
    path = solution_path(data, "alice", family="pubfam")
    res, *_ = gate(tmp_path, {path: data}, prepare=prepare)
    assert not res.ok and res.message == MSG["track-closed"]
    path, data = one_solution()
    res, *_ = gate(tmp_path / "st", {path: data}, prepare=prepare)
    assert res.ok, res.message
    assert any("self-test family exempt" in c for c in res.checks)


@pytest.mark.req("R-A-07", "R-E-118", "R-E-129")
def test_the_formal_track_is_browse_only_for_a_real_family(tmp_path):
    """A `browse-only` switch refuses a real family's Lean solution. The repository's own switch is
    `open` since D-040(e), so this test sets `browse-only` in the base itself."""
    def prepare(origin):
        add_formal_family(origin, selftest=False, state="published", name="realthm")
        policy = (origin.root / "contracts" / "path-policy.yaml").read_text(encoding="utf-8")
        assert "  formal: open\n" in policy
        origin.write("contracts/path-policy.yaml", policy.replace("  formal: open\n", "  formal: browse-only\n"))
    path = "problems/realthm/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(family="realthm")}, prepare=prepare)
    assert not res.ok and res.message == MSG["track-closed"]


def test_an_open_formal_track_takes_a_real_published_familys_solution(tmp_path):
    """D-040(e): with the repository's own switch (`formal: open`) a published real family's Lean
    solution passes the cheap gate and goes to the Lean judge."""
    def prepare(origin):
        add_formal_family(origin, selftest=False, state="published", name="realthm")
    path = "problems/realthm/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(family="realthm")}, prepare=prepare)
    assert res.ok, res.message
    assert res.route == "solution-formal" and res.judge == "lean"


@pytest.mark.req("R-C-57", "R-C-83", "R-E-177")
def test_a_self_test_lean_solution_passes_the_cheap_gate(tmp_path):
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, data, pr, _ = gate(tmp_path, {path: lean_solution()}, prepare=add_formal_family)
    assert res.ok, res.message
    assert res.route == "solution-formal" and res.judge == "lean" and res.sha256 == o.sha256_id(data)


@pytest.mark.req("R-C-57")
@pytest.mark.parametrize("header_family, header_version", [("other-fam", 1), ("selftest-lean", 2)])
def test_a_lean_header_that_names_another_problem_fails(tmp_path, header_family, header_version):
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(family=header_family, version=header_version)},
                   prepare=add_formal_family)
    assert not res.ok and res.message == MSG["header-mismatch"]


@pytest.mark.req("R-C-57")
def test_a_lean_file_without_the_header_fails(tmp_path):
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: b"theorem warmup : True := trivial\n"}, prepare=add_formal_family)
    assert not res.ok and "metadata header" in res.message


@pytest.mark.req("R-C-83", "R-E-177")
@pytest.mark.parametrize("token", ["sorry", "axiom", "native_decide", "implemented_by", "#eval", "macro",
                                   "run_cmd", "initialize", "unsafe", "IO"])
def test_banned_lean_tokens_fail_the_cheap_gate(tmp_path, token):
    body = f"theorem warmup : True := by\n  {token}\n"
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(body=body)}, prepare=add_formal_family)
    assert not res.ok and f"uses `{token}`" in res.message


@pytest.mark.parametrize("name", ["sorryLemma", "my_axiom_free", "IOx", "trivial"])
def test_identifiers_that_only_contain_a_banned_word_pass(tmp_path, name):
    body = f"theorem warmup : True := by\n  exact {name}\n"
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(body=body)}, prepare=add_formal_family)
    assert res.ok, res.message


def test_a_lean_file_with_a_bidi_override_fails(tmp_path):
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    res, *_ = gate(tmp_path, {path: lean_solution(body="theorem warmup : True := trivial -- ‮\n")},
                   prepare=add_formal_family)
    assert not res.ok and "UTF-8 without control" in res.message


# ---------------------------------------------------------------------------
# Duplicates (RULES 2.1) and no leases (R-A-18)
# ---------------------------------------------------------------------------

MY_RUN = "2026-11-20T10:00:00Z"        # T0: gate_api's check run on the PR head


def _copy_on_main(tmp_path, first_seen: str | None, records_status: int | None = None):
    """RULES 2.1 (a) as amended (D-033, RT-01): bob's file with alice's bytes is on main, with a record
    whose first_seen is `first_seen` (None: no record yet). Returns the gate result of alice's PR."""
    from ci_helpers import Repo, Resp, record_file, serve_records
    data = solution_doc(note="shared")
    bob = solution_path(data, "bob")
    folder = f"records/selftest/n-0002/{o.bare_hex(o.sha256_id(data))}"
    records = {}
    if first_seen is not None:
        rel, raw = record_file(Repo(tmp_path / "probe").root, "selftest/n-0002", data, bob, first_seen, "bob")
        records[rel] = raw

    def prepare(origin):
        origin.write(bob, data)
    alice = solution_path(data, "alice")
    pr = make_pr(tmp_path, {alice: data}, prepare=prepare)
    api = serve_records(gate_api(pr, contents={(pr.head_sha, alice): ci.git_blob_sha(data)}), records,
                        folders=(folder,))
    if records_status is not None:
        api.on("GET", f"/contents/{folder}", Resp(records_status, {"message": "boom"}))
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    return res, bob


@pytest.mark.parametrize("first_seen", ["2026-11-19T10:00:00Z", MY_RUN])
def test_a_copy_of_an_earlier_file_on_main_fails(tmp_path, first_seen):
    res, _ = _copy_on_main(tmp_path, first_seen)
    assert not res.ok and res.message == MSG["duplicate-content"]


def test_a_later_copy_on_main_never_blocks_the_original(tmp_path):
    res, _ = _copy_on_main(tmp_path, "2026-11-21T10:00:00Z")
    assert res.ok, res.message
    assert any("came later by priority" in c for c in res.checks), res.checks


def test_a_file_on_main_without_a_record_yet_fails_with_the_re_run_message(tmp_path):
    res, bob = _copy_on_main(tmp_path, None)
    assert not res.ok
    assert res.message == f"an identical file at {bob} is waiting for its record; re-run the check once it is written"


def test_an_api_error_reading_the_records_fails_the_gate_closed(tmp_path):
    res, _ = _copy_on_main(tmp_path, "2026-11-21T10:00:00Z", records_status=502)
    assert not res.ok and "HTTP 502" in res.message, res.message


def _other_pr(n, login, path, data, sha, created):
    return pr_obj(n, login, sha, created_at=created), [{"filename": path, "status": "added", "sha": ci.git_blob_sha(data)}]


@pytest.mark.parametrize("earlier, ok", [(True, False), (False, True)])
def test_a_copy_of_a_file_in_an_earlier_open_pr_fails(tmp_path, earlier, ok):
    data = solution_doc(note="shared")
    mine = solution_path(data, "alice")
    theirs = solution_path(data, "bob")
    other_sha = "b" * 40
    pr = make_pr(tmp_path, {mine: data})
    other, files = _other_pr(3, "bob", theirs, data, other_sha, T0)
    their_run = "2026-11-19T09:00:00Z" if earlier else "2026-11-21T09:00:00Z"
    runs = {pr.head_sha: [check_run(1, pr.head_sha, "2026-11-20T09:00:00Z")],
            other_sha: [check_run(2, other_sha, their_run)]}
    blob = ci.git_blob_sha(data)
    contents = {(pr.head_sha, mine): blob, (other_sha, theirs): blob}
    api = gate_api(pr, open_prs=[other], files={3: files, pr.number: []}, runs=runs, contents=contents,
                   blobs={blob: data})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    assert res.ok is ok, res.message
    if not ok:
        assert res.message == MSG["duplicate-content"]


@pytest.mark.req("R-A-18")
def test_an_open_pr_on_the_same_instance_never_blocks_another_solver(tmp_path):
    mine_data = solution_doc(note="mine")
    their_data = solution_doc(note="theirs")
    mine = solution_path(mine_data, "alice")
    theirs = solution_path(their_data, "bob")
    pr = make_pr(tmp_path, {mine: mine_data})
    other, files = _other_pr(3, "bob", theirs, their_data, "b" * 40, T0)
    api = gate_api(pr, open_prs=[other], files={3: files})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    assert res.ok, res.message


# ---------------------------------------------------------------------------
# Participant limits (D-016)
# ---------------------------------------------------------------------------

def _open(n, login, files=None):
    return pr_obj(n, login, f"{n:040x}"), files or [{"filename": "README.md", "status": "modified", "sha": "0" * 40}]


@pytest.mark.req("R-D-285", "R-E-166", "R-E-178")
@pytest.mark.parametrize("others, ok", [(2, True), (3, False)])
def test_at_most_three_open_prs_per_author(tmp_path, others, ok):
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    opens = [_open(10 + i, "alice") for i in range(others)] + [_open(30, "bob")]
    api = gate_api(pr, open_prs=[p for p, _ in opens], files={p["number"]: f for p, f in opens})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    assert res.ok is ok, res.message
    if not ok:
        assert res.message == MSG["pr-limit"]


@pytest.mark.req("R-D-285", "R-E-166")
def test_a_roster_member_is_exempt_from_the_pr_limit(tmp_path):
    path, data = one_solution(login=MAINTAINER)
    pr = make_pr(tmp_path, {path: data})
    opens = [_open(10 + i, MAINTAINER) for i in range(5)]
    api = gate_api(pr, author=MAINTAINER, open_prs=[p for p, _ in opens], files={p["number"]: f for p, f in opens})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr, actor=MAINTAINER)), api)
    assert res.ok, res.message


@pytest.mark.req("R-B-46", "R-D-285", "R-E-178")
def test_at_most_one_open_lean_solution_pr_per_author(tmp_path):
    path = "problems/selftest-lean/solutions/v1/alice.lean"
    pr = make_pr(tmp_path, {path: lean_solution()}, prepare=add_formal_family)
    other = _open(11, "alice", [{"filename": "problems/other/solutions/v2/alice.lean", "status": "added",
                                 "sha": "1" * 40}])
    api = gate_api(pr, open_prs=[other[0]], files={11: other[1]})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    assert not res.ok and res.message == MSG["pr-limit"]


# ---------------------------------------------------------------------------
# Trust boundaries
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-51")
def test_the_gate_reads_the_policy_from_the_base_checkout(tmp_path):
    def prepare(origin):
        published_copy(origin, state="draft")
    data = rename_problem(solution_doc(), "pubfam/n-0002")
    path = solution_path(data, "alice", family="pubfam")
    pr = make_pr(tmp_path, {path: data}, prepare=prepare)
    pol = pr.base / "contracts" / "path-policy.yaml"
    pol.write_text(pol.read_text().replace(MSG["not-open"], "SENTINEL FROM THE BASE CHECKOUT"))
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), gate_api(pr))
    assert not res.ok and res.message == "SENTINEL FROM THE BASE CHECKOUT"


@pytest.mark.req("R-C-51")
def test_a_pr_that_edits_the_policy_cannot_reroute_itself(tmp_path):
    path, data = one_solution()
    pol = (o.CONTRACTS_DIR / "path-policy.yaml").read_text()
    res, *_ = gate(tmp_path, {path: data, "contracts/path-policy.yaml": pol.replace("max_changed_files: 300",
                                                                                        "max_changed_files: 301")})
    assert not res.ok and res.route == "mixed-solution"


@pytest.mark.req("R-C-52", "R-A-54")
@pytest.mark.parametrize("event, action, label", [("pull_request", "labeled", "route:platform"),
                                                  ("pull_request", "opened", None),
                                                  ("pull_request_review", "submitted", None)])
def test_labels_titles_and_bodies_do_not_change_the_route(tmp_path, event, action, label):
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    env = pr_env(tmp_path, pr, event=event, action=action, label=label)
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(env), gate_api(pr))
    assert res.ok and res.route == "solution-numeric"


def test_a_pr_against_another_branch_fails(tmp_path):
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), gate_api(pr, base_ref="dev"))
    assert not res.ok and "must target `main`" in res.message


def test_the_trusted_checkout_must_be_the_base_commit(tmp_path):
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    git(pr.base, "checkout", "-q", "--detach", pr.head_sha)
    with pytest.raises(ci.CIError, match="not the PR's base commit"):
        ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), gate_api(pr))


def test_an_api_error_fails_the_gate_closed(tmp_path):
    from ci_helpers import Resp
    path, data = one_solution()
    pr = make_pr(tmp_path, {path: data})
    api = gate_api(pr)
    api.on("GET", "/pulls", Resp(502, {"message": "bad gateway"}))
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    assert not res.ok and "HTTP 502" in res.message


def test_a_manual_run_compares_with_the_default_branch_and_uses_the_actor(tmp_path):
    path, data = one_solution(login="alice")
    pr = make_pr(tmp_path, {path: data})
    env = pr_env(tmp_path, None, event="workflow_dispatch", action=None, head_sha=pr.head_sha, actor="alice")
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(env), None)
    assert res.ok and res.route == "solution-numeric" and res.pr is None, res.message


@pytest.mark.req("R-B-37", "R-E-181")
def test_the_gate_rejects_a_bad_file_in_seconds(tmp_path):
    data = b"# not json\n"
    path = solution_path(data, "alice")
    pr = make_pr(tmp_path, {path: data})
    started = time.monotonic()
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), gate_api(pr))
    took = time.monotonic() - started
    assert not res.ok and took < 10, took
