# W10: The repository is locked down (auto-merge off, squash only, verdict required, code-owner review, stale dismissed)

- status: **PASS**
- detail: auto-merge off, squash only, verdict required, code-owner review required, stale approvals dismissed
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/branches/main/protection -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `uv run tools/dev/lockdown.py --repo hculap/Open-Physics-Problems --profile single-maintainer` → exit 1

## GitHub runs

- none

## Evidence

    lockdown read-back: PROFILE single-maintainer
    lockdown read-back: PLAN PATCH /repos/hculap/Open-Physics-Problems {"allow_auto_merge": false, "allow_merge_commit": false, "allow_rebase_merge": false, "allow_squash_merge": true}
    lockdown read-back: PLAN PUT /repos/hculap/Open-Physics-Problems/branches/main/protection {"allow_deletions": false, "allow_force_pushes": false, "enforce_admins": false, "required_linear_history": true, "required_pull_request_reviews": {"dismiss_stale_reviews": true, "require_code_owner_reviews": true, "require_last_push_approval": true, "required_approving_review_count": 1}, "required_status_checks": {"checks": [{"app_id": 15368, "context": "verdict"}], "strict": true}, "restrictions": null}
    lockdown read-back: PLAN PUT /repos/hculap/Open-Physics-Problems/branches/records/protection {"allow_deletions": false, "allow_force_pushes": false, "enforce_admins": true, "required_pull_request_reviews": null, "required_status_checks": null, "restrictions": null}
    lockdown read-back: PLAN PUT /repos/hculap/Open-Physics-Problems/actions/permissions/workflow {"can_approve_pull_request_reviews": false, "default_workflow_permissions": "read"}
    lockdown read-back: PLAN PUT /repos/hculap/Open-Physics-Problems/actions/permissions/fork-pr-contributor-approval {"approval_policy": "first_time_contributors"}
    lockdown read-back: PLAN PUT /repos/hculap/Open-Physics-Problems/private-vulnerability-reporting null
    lockdown read-back: GAP HUMAN-2: the repository is owned by a user, not an organization, so CODEOWNERS cannot name a team (R-E-196) and pushes to `records` cannot be restricted to the automation (R-E-202)
    lockdown read-back: 1 gap(s)
    allow_auto_merge False
    merges: squash True, merge commit False, rebase False
    main required checks ['verdict']
    code-owner review required True
    stale approvals dismissed True
    profile single-maintainer: main does not enforce protection for administrators, chosen in D-041
