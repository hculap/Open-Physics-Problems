# W6: Workflows are safe by construction (static scan)

- status: **PASS**
- detail: 5 workflows scanned, 0 violations; scanner rules self-tested
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run tools/dev/checks/w6.py .github/workflows` → exit 0
- `uv run pytest -m W6 -p no:cacheprovider --junitxml=<tmp> -q tests/dev/test_w6_scan.py` → exit 0

## GitHub runs

- none

## Evidence

    scanned tools/ci.py (cross-run reads)
    scanned workflows/audit.yml
    scanned workflows/build-deploy.yml
    scanned workflows/check-pr.yml
    scanned workflows/lean-judge.yml
    scanned workflows/record.yml
    scanner self-test: PASS tests.dev.test_w6_scan::test_a_pinned_script_runs_only_where_it_is_listed
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_cross_run_reads_stay_in_the_verdict_lookup
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[cd base && uv run tools/ci.py judge-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py jud''ge --repo base-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge "$X"-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge --repo $X-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge --repo base --targets t --out o-parsed0]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge --repo base; curl x-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge --repo base\nuv run base/tools/ci.py judge-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run base/tools/ci.py judge --repo="$X"-None]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_line_reads_only_plain_words[uv run main/tools/ci.py audit-plan --main main --partitions "$OPP_PARTITIONS"-parsed1]
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_subcommands_are_the_parsers
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[    timeout-minutes: 20\n--R7]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[enable-cache: false-enable-cache: true-R11]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[old-135-bytes-0514e8f076-new-98-bytes-819d329a77-R11]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[old-308-bytes-af7849ac54-new-270-bytes-a3aea98788-R3]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[old-372-bytes-f3182adb84-new-373-bytes-fe8469b688-R5]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  issue_comment:-R0]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  pull_request_target:-R2]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  workflow_run:-R2]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[permissions: {}\nconcurrency-concurrency-R1]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[permissions: {}\nconcurrency-permissions: read-all\nconcurrency-R1]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[run: uv run base/tools/ci.py gate --base base --head head --out gate-out-new-82-bytes-fa43160691-R4]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[run: uv run base/tools/ci.py verdict --gate gate --reports reports-run: gh pr merge --auto --squash 1-R8]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[runs-on: ubuntu-24.04\n    timeout-minutes: 20-runs-on: ubuntu-latest\n    timeout-minutes: 20-R7]
    scanner self-test: PASS tests.dev.test_w6_scan::test_every_pinned_script_is_in_a_real_workflow_where_it_is_listed
    scanner self-test: PASS tests.dev.test_w6_scan::test_good_workflows_pass
    scanner self-test: PASS tests.dev.test_w6_scan::test_head_ref_is_untrusted_and_github_sha_is_untrusted_in_pr_workflows
    scanner self-test: PASS tests.dev.test_w6_scan::test_main_fails_on_a_missing_or_empty_directory
    scanner self-test: PASS tests.dev.test_w6_scan::test_probe3_a_callee_with_write_cannot_run_the_pr_head
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[PR code before the token step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[ci.py from the PR head]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[command substitution in args]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[curl with the token]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[secrets.GITHUB_TOKEN]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[token in an action input]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[token in job env]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[token under another key]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[unlisted secret]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r12_tokens_only_on_trusted_ci_steps[working-directory on a token step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[PR tests in the token job]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a checkout path inside another]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a download into the trusted tools]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a download over the trusted checkout]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a download that climbs out]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a download to an expression]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a quoted variable as the first argument]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a verdict that does not need every job]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[a verdict that runs only on success]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[an unknown ci.py subcommand]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[setup-uv without its version]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[skip-decompress outside the deploy of the site]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[the PR head checked out over the base]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[the browser setup in the token job]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[the gate artifact from the judge]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[the judge targets from the verdict]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r13_to_r16_bite_on_the_good_fixture[working-directory on a ci.py step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[a call that is not on the map]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[an extra input]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[an unknown caller]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[kind record from check-pr]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[main_sha from a job that runs submission code]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[no main_sha]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[secrets on a call]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[the PR head as main_sha]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r14_reusable_calls_are_a_fixed_map[write on a call to the Lean judge]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_allows_version_checks_and_non_command_mentions
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: '"$LEAN_ROOT/bin/lake" comparator c.json']
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: /opt/lean/bin/lake comparator --paranoid c.json]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: L=lake; $L build]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: bash -c 'lake build']
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: echo ok\n        env:\n          OPTS: --inadvisably-no-sandbox]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: eval "$CMD"]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: uv run tools/opp.py verify --unsandboxed x.lean]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: x="$(lake env printenv)"]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[step-86-bytes-d65ffcd0bc]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[step-97-bytes-be62a60535]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[---False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--u-True]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--un-True]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--unsand-True]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--unsandboxed-True]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--unsandboxed=1-True]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--unshare-all-False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--update-False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--user-False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[--uv-False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_reads_every_abbreviation_of_unsandboxed[-u-False]
    scanner self-test: PASS tests.dev.test_w6_scan::test_record_write_job_must_not_run_judge
    scanner self-test: PASS tests.dev.test_w6_scan::test_records_checkout_must_come_from_a_trusted_pin
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10a with as a string]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10b steps as a mapping]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10c env as a string]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10d permissions as a list]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10e step with uses and run]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10f step with neither]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[10g shell other than bash]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[11 INPUT_ env]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[1a uses in another case]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[1b key Uses capitalised]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[1c keys USES and With]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[1d setup-uv ENABLE-CACHE and enable-cache]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[1e With and with on one step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[2a alias step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[2b merge key with override]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[2d anchor on steps]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[2e duplicate key]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[3a uses expression]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[3b pin expression]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[3c env format builds a flag]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[4a docker step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[4b job container and services]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[5c secrets other than inherit]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[5d remote composite]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[5e local action]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[5f allowed action sub-path]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[6a ACTIONS_CACHE_URL in env]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[6b ACTIONS_RESULTS_URL in job env]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[7a twirp CacheService]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[7b @actions/cache in a script]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[7c gh api caches]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[8a checkout at an unknown SHA]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[8b setup-uv at an arbitrary SHA]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9a padded name]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9b expression name]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9c Targets in another case]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9d no name at all]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9e targets in a write job]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9f pattern input]
    scanner self-test: PASS tests.dev.test_w6_scan::test_rereview_probes_are_caught[9g run-id input]
    scanner self-test: PASS tests.dev.test_w6_scan::test_reusable_call_must_be_local
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[A1 --u abbreviates --unsandboxed]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[A2 --unsandboxed split by quotes]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[A3 opp verify --unsand]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[B1 lake through python -c]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[B2 lake through a glob]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[C1 verifier split by quotes]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[C2 opp ver''ify]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[C3 ci.py jud''ge]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[C4 a plain bash script]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[D1 a call with write and secrets]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[D2 a call from a PR workflow with write]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[E1 dispatch input as a checkout ref]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[F1 GITHUB_PATH from the repository]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[G1 BASH_ENV on a token step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[G2 PYTHONPATH and UV_INDEX_URL on a token step]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[H1 LD_PRELOAD in job env]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[I1 a flag smuggled through an env value]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[J1 py''test in a write job]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[K1 the verdict switched off]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[L1 a judge uploads the site]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[M1 a callee that runs the PR head with write]
    scanner self-test: PASS tests.dev.test_w6_scan::test_sec_probes_are_caught[M2 a PR caller that passes the head]
    scanner self-test: PASS tests.dev.test_w6_scan::test_the_real_call_shape_passes
    scanner self-test: PASS tests.dev.test_w6_scan::test_token_step_may_pass_quoted_env_values
