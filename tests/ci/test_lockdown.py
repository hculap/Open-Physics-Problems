"""tools/dev/lockdown.py against fake API JSON: the planned calls, the read-back and every gap
(R-B-88, R-C-41, R-E-180, R-E-196, R-B-49, R-D-253, SEC-07). The live run is the lead's (Phase 7)."""
from __future__ import annotations

import copy
import importlib.util
import io

import pytest
from ci_helpers import REPO, FakeGitHub, Resp

_spec = importlib.util.spec_from_file_location("lockdown", REPO / "tools" / "dev" / "lockdown.py")
lockdown = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lockdown)


def protected_main() -> dict:
    """GET /branches/main/protection as the API returns it once lockdown.py has applied it."""
    return {
        "required_status_checks": {"strict": True, "contexts": ["verdict"],
                                   "checks": [{"context": "verdict", "app_id": 15368}]},
        "required_pull_request_reviews": {"dismiss_stale_reviews": True, "require_code_owner_reviews": True,
                                          "required_approving_review_count": 1, "require_last_push_approval": True},
        "enforce_admins": {"enabled": True},
        "required_linear_history": {"enabled": True},
        "allow_force_pushes": {"enabled": False},
        "allow_deletions": {"enabled": False},
    }


def protected_records() -> dict:
    return {"enforce_admins": {"enabled": True}, "allow_force_pushes": {"enabled": False},
            "allow_deletions": {"enabled": False}}


def state(**over) -> dict:
    s = {
        "repo": {"allow_squash_merge": True, "allow_merge_commit": False, "allow_rebase_merge": False,
                 "allow_auto_merge": False, "owner": {"type": "Organization", "login": "acme"}},
        "main": protected_main(),
        "records": protected_records(),
        "workflow": {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False},
        "approval": {"approval_policy": "first_time_contributors"},
        "caches": [],
        "environment": {"name": "production", "protection_rules": [],
                        "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}},
        "branch_policies": {"total_count": 1, "branch_policies": [{"id": 3, "node_id": "x", "name": "main",
                                                                   "type": "branch"}]},
        "pvr": {"enabled": True},
    }
    s.update(over)
    return s


def api_for(s: dict, writes: bool = False) -> FakeGitHub:
    api = FakeGitHub()
    api.on("GET", "", s["repo"])
    api.on("GET", "/branches/main/protection", s["main"])
    api.on("GET", "/branches/records/protection", s["records"])
    api.on("GET", "/actions/permissions/workflow", s["workflow"])
    api.on("GET", "/actions/permissions/fork-pr-contributor-approval", s["approval"])
    api.on("GET", "/actions/caches", s["caches"] if isinstance(s["caches"], Resp)
           else {"total_count": len(s["caches"]), "actions_caches": s["caches"]})
    api.on("GET", "/environments/production", s["environment"])
    api.on("GET", "/environments/production/deployment-branch-policies", s["branch_policies"])
    api.on("GET", "/private-vulnerability-reporting", s["pvr"])
    if writes:
        for method, path, _ in lockdown.plan():
            api.on(method, path, {})
    return api


def run(api, *args, profile: str = "strict") -> tuple[int, str]:
    out = io.StringIO()
    rc = lockdown.run(api, "--apply" in args, profile, out=out)
    return rc, out.getvalue()


ENV_CALLS = {("PUT", "/environments/production"), ("POST", "/environments/production/deployment-branch-policies")}
UNSET_ENV = {"environment": {"name": "production", "protection_rules": [], "deployment_branch_policy": None},
             "branch_policies": {"total_count": 0, "branch_policies": []}}


def test_a_dry_run_makes_no_write_call_and_reads_everything_back():
    api = api_for(state())                 # no PUT/PATCH route: any write call fails the test
    rc, out = run(api)
    assert rc == 0, out
    assert "0 gap(s)" in out and out.count("PLAN ") == 6 and out.count("SKIP ") == 2 and "CALL " not in out
    assert "PROFILE strict" in out and '"profile": "strict"' in out
    assert {m for m, *_ in api.log} == {"GET"}
    rc, out = run(api_for(state(**UNSET_ENV)))
    assert rc == 1 and out.count("PLAN ") == 8 and "SKIP " not in out


@pytest.mark.req("R-B-88", "R-C-41", "R-E-180")
def test_apply_makes_exactly_the_planned_calls():
    api = api_for(state(), writes=True)
    rc, out = run(api, "--apply")
    assert rc == 0, out
    calls = {(m, p): b for m, p, _, b in api.log if m != "GET"}
    assert not ENV_CALLS & set(calls), "an environment already restricted to main is never written again"
    assert len(calls) == len(lockdown.plan()) - 2 == 6
    api = api_for(state(**UNSET_ENV), writes=True)
    run(api, "--apply")
    calls = {(m, p): b for m, p, _, b in api.log if m != "GET"}
    assert calls[("PATCH", "")] == {"allow_squash_merge": True, "allow_merge_commit": False,
                                    "allow_rebase_merge": False, "allow_auto_merge": False}
    main = calls[("PUT", "/branches/main/protection")]
    assert main["required_status_checks"] == {"strict": True, "checks": [{"context": "verdict", "app_id": 15368}]}
    assert main["required_pull_request_reviews"] == {"dismiss_stale_reviews": True, "require_code_owner_reviews": True,
                                                     "required_approving_review_count": 1,
                                                     "require_last_push_approval": True}
    assert main["allow_force_pushes"] is False and main["allow_deletions"] is False and main["enforce_admins"] is True
    rec = calls[("PUT", "/branches/records/protection")]
    assert rec["allow_force_pushes"] is False and rec["allow_deletions"] is False
    assert calls[("PUT", "/actions/permissions/workflow")] == {"default_workflow_permissions": "read",
                                                               "can_approve_pull_request_reviews": False}
    assert calls[("PUT", "/actions/permissions/fork-pr-contributor-approval")] == {
        "approval_policy": "first_time_contributors"}
    assert calls[("PUT", "/environments/production")] == {
        "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}}
    assert calls[("POST", "/environments/production/deployment-branch-policies")] == {"name": "main", "type": "branch"}
    assert calls[("PUT", "/private-vulnerability-reporting")] is None
    assert len(calls) == len(lockdown.plan()) == 8


def test_the_live_production_restriction_is_verified_and_never_reset():
    """main has `production` restricted to `main` (applied by API): a dry run and an apply both read
    it back as in place, and neither sends the environment PUT or the policy POST again."""
    for args in ((), ("--apply",)):
        api = api_for(state(), writes=True)
        rc, out = run(api, *args)
        assert rc == 0 and "GAP" not in out, out
        assert "SKIP PUT /repos/acme/opp/environments/production" in out
        assert "SKIP POST /repos/acme/opp/environments/production/deployment-branch-policies" in out
        assert not ENV_CALLS & {(m, p) for m, p, _, _ in api.log if m != "GET"}


@pytest.mark.parametrize("profile, admins", [("strict", True), ("single-maintainer", False)])
def test_a_profile_changes_only_mains_enforce_admins(profile, admins):
    """D-040: single-maintainer is strict with `enforce_admins` false on main; everything else stays,
    `records` protection included."""
    strict = {(m, p): b for m, p, b in lockdown.plan("strict")}
    chosen = {(m, p): b for m, p, b in lockdown.plan(profile)}
    assert chosen[("PUT", "/branches/main/protection")] == dict(strict[("PUT", "/branches/main/protection")],
                                                                enforce_admins=admins)
    assert {k: v for k, v in chosen.items() if k != ("PUT", "/branches/main/protection")} == \
        {k: v for k, v in strict.items() if k != ("PUT", "/branches/main/protection")}
    assert chosen[("PUT", "/branches/records/protection")]["enforce_admins"] is True
    api = api_for(state(), writes=True)
    rc, out = run(api, "--apply", profile=profile)
    sent = {(m, p): b for m, p, _, b in api.log if m != "GET"}
    assert sent[("PUT", "/branches/main/protection")]["enforce_admins"] is admins
    assert f"PROFILE {profile}" in out and f'"profile": "{profile}"' in out


def test_the_read_back_verifies_the_profile_that_was_applied():
    single = state(main=_main(enforce_admins={"enabled": False}))
    rc, out = run(api_for(single), profile="single-maintainer")
    assert rc == 0 and "0 gap(s)" in out, out
    rc, out = run(api_for(single))
    assert rc == 1 and "GAP main `enforce_admins` is False, wanted True" in out, out
    rc, out = run(api_for(state()), profile="single-maintainer")
    assert rc == 1 and "GAP main `enforce_admins` is True, wanted False" in out, out
    rec_open = state(main=_main(enforce_admins={"enabled": False}),
                     records=dict(protected_records(), enforce_admins={"enabled": False}))
    rc, out = run(api_for(rec_open), profile="single-maintainer")
    assert rc == 1 and "GAP records `enforce_admins` is False, wanted True" in out, out


def test_the_profile_is_chosen_on_the_command_line_and_strict_by_default(capsys):
    api = api_for(state())
    assert lockdown.main(["--repo", "acme/opp", "--profile", "single-maintainer"], api=api, env={}) == 1
    assert "PROFILE single-maintainer" in capsys.readouterr().out
    assert lockdown.main(["--repo", "acme/opp"], api=api_for(state()), env={}) == 0
    assert "PROFILE strict" in capsys.readouterr().out
    for bad in (["--profile", "lenient"], ["--no-enforce-admins"], ["--prof", "strict"]):
        with pytest.raises(SystemExit):
            lockdown.main(["--repo", "acme/opp", *bad], api=api_for(state()), env={})


def _policies(*items) -> dict:
    return {"total_count": len(items), "branch_policies": [{"id": n, "name": nm, "type": t}
                                                           for n, (nm, t) in enumerate(items)]}


@pytest.mark.parametrize("over, gap", [
    ({"environment": {"deployment_branch_policy": None}}, "`production` deployment branch policy is None"),
    ({"environment": {"deployment_branch_policy": {"protected_branches": True, "custom_branch_policies": False}}},
     "`production` deployment branch policy is {'protected_branches': True"),
    ({"environment": Resp(404, {"message": "Not Found"})}, "the `production` environment is unreadable"),
    ({"branch_policies": _policies()}, "`production` deploys from [] (0 in all), wanted only [('main', 'branch')]"),
    ({"branch_policies": _policies(("main", "branch"), ("*", "branch"))}, "`production` deploys from [('*', 'branch'), ('main', 'branch')]"),
    ({"branch_policies": _policies(("main", "tag"))}, "`production` deploys from [('main', 'tag')]"),
    ({"branch_policies": dict(_policies(("main", "branch")), total_count=31)}, "`production` deploys from [('main', 'branch')] (31 in all)"),
    ({"branch_policies": Resp(404, {"message": "Not Found"})}, "the `production` deployment branch policies are unreadable"),
])
def test_production_deploys_only_from_main(over, gap):
    """SEC-07: without a deployment-branch policy any branch's workflow run could use the Netlify secrets."""
    rc, out = run(api_for(state(**over)))
    assert rc == 1 and f"GAP {gap}" in out, out


@pytest.mark.req("R-D-253")
@pytest.mark.parametrize("pvr, gap", [
    ({"enabled": False}, "private vulnerability reporting is False, wanted True (R-D-253)"),
    ({}, "private vulnerability reporting is None, wanted True"),
    (Resp(403, {"message": "Must have admin rights"}), "private vulnerability reporting is unreadable"),
])
def test_private_vulnerability_reporting_is_read_back(pvr, gap):
    rc, out = run(api_for(state(pvr=pvr)))
    assert rc == 1 and f"GAP {gap}" in out, out


def _main(**kw):
    m = protected_main()
    m.update(kw)
    return m


def _deep(path: str, value):
    m = protected_main()
    d = m
    *head, last = path.split(".")
    for k in head:
        d = d[k]
    d[last] = value
    return m


@pytest.mark.parametrize("over, gap", [
    ({"main": _main(allow_force_pushes={"enabled": True})}, "main `allow_force_pushes` is True"),
    ({"main": _main(allow_deletions={"enabled": True})}, "main `allow_deletions` is True"),
    ({"records": dict(protected_records(), allow_force_pushes={"enabled": True})}, "records `allow_force_pushes` is True"),
    ({"records": dict(protected_records(), allow_deletions={"enabled": True})}, "records `allow_deletions` is True"),
    ({"records": Resp(404, {"message": "Branch not protected"})}, "records has no readable branch protection"),
    ({"main": Resp(404, {"message": "Branch not protected"})}, "main has no readable branch protection"),
])
@pytest.mark.req("R-B-88")
def test_force_push_and_deletion_gaps(over, gap):
    rc, out = run(api_for(state(**over)))
    assert rc == 1 and f"GAP {gap}" in out, out


@pytest.mark.parametrize("over, gap", [
    ({"main": _deep("required_status_checks.checks", [])}, "main required checks are []"),
    ({"main": _deep("required_status_checks.checks", [{"context": "verdict", "app_id": 1}])},
     "main required checks are [('verdict', 1)]"),
    ({"main": _deep("required_status_checks.checks", [{"context": "verdict", "app_id": 15368},
                                                      {"context": "gate", "app_id": 15368}])},
     "main required checks are [('gate', 15368), ('verdict', 15368)]"),
    ({"main": _deep("required_pull_request_reviews.require_code_owner_reviews", False)},
     "main review setting `require_code_owner_reviews` is False"),
    ({"main": _deep("required_pull_request_reviews.dismiss_stale_reviews", False)},
     "main review setting `dismiss_stale_reviews` is False"),
    ({"main": _deep("required_pull_request_reviews.required_approving_review_count", 0)},
     "main requires no approving review"),
    ({"repo": dict(state()["repo"], allow_auto_merge=True)}, "repository `allow_auto_merge` is True"),
    ({"repo": dict(state()["repo"], allow_merge_commit=True)}, "repository `allow_merge_commit` is True"),
])
@pytest.mark.req("R-C-41")
def test_verdict_is_the_only_required_check_and_merges_are_reviewed_squashes(over, gap):
    rc, out = run(api_for(state(**over)))
    assert rc == 1 and f"GAP {gap}" in out, out


@pytest.mark.req("R-E-180")
@pytest.mark.parametrize("approval, gap", [
    ({"approval_policy": "first_time_contributors_new_to_github"}, "first-run approval policy is"),
    (Resp(403, {"message": "Must have admin rights"}), "HUMAN-2: the first-run approval policy is unreadable"),
])
def test_the_first_run_approval_setting_is_read_back(approval, gap):
    rc, out = run(api_for(state(approval=approval)))
    assert rc == 1 and gap in out, out


@pytest.mark.req("R-E-196")
def test_a_user_owned_repository_is_a_named_gap():
    s = state()
    s["repo"] = copy.deepcopy(s["repo"])
    s["repo"]["owner"] = {"type": "User", "login": "hculap"}
    rc, out = run(api_for(s))
    assert rc == 1 and "HUMAN-2: the repository is owned by a user" in out and "R-E-196" in out, out


@pytest.mark.req("R-B-49")
def test_cache_entries_are_gaps_and_pull_request_ones_are_named():
    caches = [{"id": 1, "ref": "refs/pull/7/merge", "key": "uv-x"}, {"id": 2, "ref": "refs/heads/main", "key": "y"}]
    rc, out = run(api_for(state(caches=caches)))
    assert rc == 1 and "GAP Actions cache entries exist under pull request refs ['refs/pull/7/merge']" in out
    assert "GAP 2 Actions cache entries exist" in out
    rc, out = run(api_for(state(caches=Resp(500, {"message": "boom"}))))
    assert rc == 1 and "GAP Actions caches unreadable" in out


def test_a_refused_call_is_reported_and_the_read_back_decides():
    api = api_for(state(main=_main(allow_force_pushes={"enabled": True})), writes=True)
    api.on("PUT", "/branches/main/protection", Resp(403, {"message": "Upgrade to GitHub Pro"}))
    rc, out = run(api, "--apply")
    assert rc == 1 and "-> refused: PUT /branches/main/protection: HTTP 403 (Upgrade to GitHub Pro)" in out
    assert "GAP main `allow_force_pushes` is True" in out


def test_without_a_token_nothing_is_called(capsys):
    assert lockdown.main(["--repo", "acme/opp"], env={}) == 2
    assert "set GH_TOKEN" in capsys.readouterr().err


def test_main_runs_a_dry_run_by_default():
    api = api_for(state())
    assert lockdown.main(["--repo", "acme/opp"], api=api, env={}) == 0
    assert {m for m, *_ in api.log} == {"GET"}
