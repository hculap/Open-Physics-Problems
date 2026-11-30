# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Lock-down (PLAN 3, Phase 7): repository settings, branch protection and the Actions approval policy.

    uv run tools/dev/lockdown.py [--repo OWNER/NAME]            # dry run: print the calls, read back
    uv run tools/dev/lockdown.py [--repo OWNER/NAME] --apply    # make the calls, then read back

Token: GH_TOKEN or GITHUB_TOKEN (an admin of the repository; for example GH_TOKEN="$(gh auth token)").
The script prints every planned call, then the API read-back of each setting and every gap between the
read-back and the wanted state. It exits 0 only when every setting reads back as wanted and no gap
remains; a gap that needs a person (an organization owner, a paid plan) is named with its human gate.

Settings (RULES 3.2 and 6, R-B-88, R-C-41, R-E-180, R-E-196, R-E-202):
  - merges: squash only; auto-merge off.
  - main: required status check `verdict` from GitHub Actions (app id 15368), branches up to date,
    one approving review from a code owner, stale approvals dismissed, approval of the last push,
    linear history, no force-push, no deletion, enforced for administrators.
  - records: no force-push, no deletion, enforced for administrators. Restricting pushes to the
    automation needs an organization repository (gap otherwise).
  - Actions: default workflow token read-only and unable to approve reviews; approval required before
    workflows run for first-time outside contributors.
  - the `production` environment (the Netlify secrets, build-deploy.yml's deploy job) deploys only from
    the branch `main`: a custom deployment-branch policy with the one pattern `main` (SEC-07).
  - private vulnerability reporting on (R-D-253), so a security report never has to be a public issue.
  - read-back only: no Actions cache entry exists, and none under a `refs/pull/*` ref (RULES 12, R-B-49);
    no workflow saves one, so an entry means something outside the four workflows wrote it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ci  # noqa: E402  (tools/ci.py: the same API client the workflows use)

ACTIONS_APP_ID = 15368          # the GitHub Actions app; binds the required check to it
REQUIRED_CHECK = "verdict"
APPROVAL_POLICY = "first_time_contributors"
DEPLOY_ENV = "production"
DEPLOY_BRANCHES = [("main", "branch")]


def wanted_repo() -> dict:
    return {"allow_squash_merge": True, "allow_merge_commit": False, "allow_rebase_merge": False,
            "allow_auto_merge": False}


def wanted_main(enforce_admins: bool = True) -> dict:
    return {
        "required_status_checks": {"strict": True, "checks": [{"context": REQUIRED_CHECK, "app_id": ACTIONS_APP_ID}]},
        "enforce_admins": enforce_admins,
        "required_pull_request_reviews": {"dismiss_stale_reviews": True, "require_code_owner_reviews": True,
                                          "required_approving_review_count": 1, "require_last_push_approval": True},
        "restrictions": None,
        "required_linear_history": True,
        "allow_force_pushes": False,
        "allow_deletions": False,
    }


def wanted_records(enforce_admins: bool = True) -> dict:
    return {"required_status_checks": None, "enforce_admins": enforce_admins, "required_pull_request_reviews": None,
            "restrictions": None, "allow_force_pushes": False, "allow_deletions": False}


def wanted_workflow_permissions() -> dict:
    return {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}


def wanted_environment() -> dict:
    """PUT /environments/production: only branches matching the custom policies below may deploy."""
    return {"deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True}}


def plan(enforce_admins: bool = True) -> list[tuple[str, str, dict | None]]:
    return [
        ("PATCH", "", wanted_repo()),
        ("PUT", "/branches/main/protection", wanted_main(enforce_admins)),
        ("PUT", "/branches/records/protection", wanted_records(enforce_admins)),
        ("PUT", "/actions/permissions/workflow", wanted_workflow_permissions()),
        ("PUT", "/actions/permissions/fork-pr-contributor-approval", {"approval_policy": APPROVAL_POLICY}),
        ("PUT", f"/environments/{DEPLOY_ENV}", wanted_environment()),
        *[("POST", f"/environments/{DEPLOY_ENV}/deployment-branch-policies", {"name": n, "type": t})
          for n, t in DEPLOY_BRANCHES],
        ("PUT", "/private-vulnerability-reporting", None),
    ]


def _enabled(obj, key) -> bool | None:
    """Branch protection read-back nests booleans as {"enabled": bool}."""
    v = obj.get(key) if isinstance(obj, dict) else None
    if isinstance(v, dict):
        return v.get("enabled")
    return v


def _get(api: ci.GitHub, path: str) -> tuple[dict | None, str | None]:
    try:
        r = api.get(path)
        return (r if isinstance(r, dict) else None), None
    except ci.APIError as exc:
        return None, str(exc)


def read_back(api: ci.GitHub, enforce_admins: bool = True) -> tuple[dict, list[str]]:
    """GET every setting and compare it with the wanted state. Returns (read-back, gaps)."""
    gaps: list[str] = []
    out: dict = {}

    repo, err = _get(api, "")
    out["repository"] = repo or {"error": err}
    if repo is None:
        gaps.append(f"repository settings unreadable: {err}")
    else:
        for k, v in wanted_repo().items():
            if repo.get(k) != v:
                gaps.append(f"repository `{k}` is {repo.get(k)!r}, wanted {v!r}")
        owner = (repo.get("owner") or {}).get("type")
        if owner != "Organization":
            gaps.append("HUMAN-2: the repository is owned by a user, not an organization, so CODEOWNERS cannot "
                        "name a team (R-E-196) and pushes to `records` cannot be restricted to the automation "
                        "(R-E-202)")

    main, err = _get(api, "/branches/main/protection")
    out["main"] = main or {"error": err}
    if main is None:
        gaps.append(f"main has no readable branch protection: {err}")
    else:
        checks = (main.get("required_status_checks") or {}).get("checks") or []
        contexts = sorted((c.get("context"), c.get("app_id")) for c in checks if isinstance(c, dict))
        if contexts != [(REQUIRED_CHECK, ACTIONS_APP_ID)]:
            gaps.append(f"main required checks are {contexts}, wanted only [('verdict', {ACTIONS_APP_ID})]")
        if (main.get("required_status_checks") or {}).get("strict") is not True:
            gaps.append("main does not require branches to be up to date before merging")
        rev = main.get("required_pull_request_reviews") or {}
        for k in ("dismiss_stale_reviews", "require_code_owner_reviews", "require_last_push_approval"):
            if rev.get(k) is not True:
                gaps.append(f"main review setting `{k}` is {rev.get(k)!r}, wanted True")
        if not isinstance(rev.get("required_approving_review_count"), int) or rev["required_approving_review_count"] < 1:
            gaps.append("main requires no approving review")
        for k, want in (("allow_force_pushes", False), ("allow_deletions", False), ("required_linear_history", True),
                        ("enforce_admins", enforce_admins)):
            if _enabled(main, k) is not want:
                gaps.append(f"main `{k}` is {_enabled(main, k)!r}, wanted {want!r}")

    rec, err = _get(api, "/branches/records/protection")
    out["records"] = rec or {"error": err}
    if rec is None:
        gaps.append(f"records has no readable branch protection: {err} (the branch exists after the first record run)")
    else:
        for k, want in (("allow_force_pushes", False), ("allow_deletions", False), ("enforce_admins", enforce_admins)):
            if _enabled(rec, k) is not want:
                gaps.append(f"records `{k}` is {_enabled(rec, k)!r}, wanted {want!r}")

    wf, err = _get(api, "/actions/permissions/workflow")
    out["workflow_permissions"] = wf or {"error": err}
    if wf is None:
        gaps.append(f"Actions workflow permissions unreadable: {err}")
    else:
        for k, v in wanted_workflow_permissions().items():
            if wf.get(k) != v:
                gaps.append(f"Actions `{k}` is {wf.get(k)!r}, wanted {v!r}")

    ap, err = _get(api, "/actions/permissions/fork-pr-contributor-approval")
    out["contributor_approval"] = ap or {"error": err}
    if ap is None:
        gaps.append(f"HUMAN-2: the first-run approval policy is unreadable ({err}); set \"Require approval for "
                    "first-time contributors\" in Settings > Actions (R-E-180)")
    elif ap.get("approval_policy") not in (APPROVAL_POLICY, "all_external_contributors"):
        gaps.append(f"first-run approval policy is {ap.get('approval_policy')!r}, wanted {APPROVAL_POLICY!r}")

    env, err = _get(api, f"/environments/{DEPLOY_ENV}")
    out["environment"] = env or {"error": err}
    want_policy = wanted_environment()["deployment_branch_policy"]
    if env is None:
        gaps.append(f"the `{DEPLOY_ENV}` environment is unreadable: {err}")
    elif env.get("deployment_branch_policy") != want_policy:
        gaps.append(f"`{DEPLOY_ENV}` deployment branch policy is {env.get('deployment_branch_policy')!r}, wanted "
                    f"{want_policy!r} (SEC-07: only `main` may deploy)")
    pol, err = _get(api, f"/environments/{DEPLOY_ENV}/deployment-branch-policies")
    out["deployment_branch_policies"] = pol or {"error": err}
    if pol is None:
        gaps.append(f"the `{DEPLOY_ENV}` deployment branch policies are unreadable: {err}")
    else:
        items = pol.get("branch_policies") if isinstance(pol.get("branch_policies"), list) else []
        found = sorted((i.get("name"), i.get("type")) for i in items if isinstance(i, dict))
        if found != sorted(DEPLOY_BRANCHES) or pol.get("total_count") != len(DEPLOY_BRANCHES):
            gaps.append(f"`{DEPLOY_ENV}` deploys from {found} ({pol.get('total_count')!r} in all), wanted only "
                        f"{DEPLOY_BRANCHES}")

    pvr, err = _get(api, "/private-vulnerability-reporting")
    out["private_vulnerability_reporting"] = pvr or {"error": err}
    if pvr is None:
        gaps.append(f"private vulnerability reporting is unreadable: {err} (R-D-253)")
    elif pvr.get("enabled") is not True:
        gaps.append(f"private vulnerability reporting is {pvr.get('enabled')!r}, wanted True (R-D-253)")
    try:
        caches = api.paginate("/actions/caches", key="actions_caches")
        out["actions_caches"] = len(caches)
        pull = sorted({c.get("ref") for c in caches if isinstance(c, dict)
                       and str(c.get("ref", "")).startswith("refs/pull/")})
        if pull:
            gaps.append(f"Actions cache entries exist under pull request refs {pull[:5]} (R-B-49)")
        if len(caches) > 0:
            gaps.append(f"{len(caches)} Actions cache entr{'y' if len(caches) == 1 else 'ies'} exist; no workflow "
                        "may save one (RULES 12)")
    except ci.APIError as exc:
        out["actions_caches"] = {"error": str(exc)}
        gaps.append(f"Actions caches unreadable: {exc}")
    return out, gaps


def run(api: ci.GitHub, apply: bool, enforce_admins: bool = True, out=sys.stdout) -> int:
    print(f"repository {api.repo} ({'apply' if apply else 'dry run'})", file=out)
    for method, path, body in plan(enforce_admins):
        print(f"{'CALL' if apply else 'PLAN'} {method} /repos/{api.repo}{path} {json.dumps(body, sort_keys=True)}", file=out)
        if apply:
            try:
                api.request(method, path, None, body)
                print("  -> ok", file=out)
            except ci.APIError as exc:
                print(f"  -> refused: {exc}", file=out)
    back, gaps = read_back(api, enforce_admins)
    print("READ-BACK " + json.dumps(back, sort_keys=True, indent=2), file=out)
    if enforce_admins:
        print("NOTE with enforce_admins and a required code-owner review, a PR by the only maintainer needs a "
              "second maintainer to approve it (human gate 8)", file=out)
    for g in gaps:
        print(f"GAP {g}", file=out)
    print(f"{len(gaps)} gap(s)", file=out)
    return 0 if not gaps else 1


def main(argv: list[str] | None = None, api: ci.GitHub | None = None, env=None) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(prog="lockdown.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default=env.get("GITHUB_REPOSITORY", "hculap/Open-Physics-Problems"))
    ap.add_argument("--apply", action="store_true", help="make the calls (default: dry run)")
    ap.add_argument("--no-enforce-admins", action="store_true",
                    help="leave administrators able to bypass protection (only while there is one maintainer)")
    a = ap.parse_args(argv)
    if api is None:
        token = env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")
        if not token:
            print("lockdown.py: set GH_TOKEN (for example GH_TOKEN=\"$(gh auth token)\")", file=sys.stderr)
            return 2
        api = ci.GitHub(a.repo, token)
    return run(api, a.apply, not a.no_enforce_admins)


if __name__ == "__main__":
    sys.exit(main())
