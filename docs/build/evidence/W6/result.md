# W6: Workflows are safe by construction (static scan)

- status: **PASS**
- detail: 5 workflows scanned, 0 violations; scanner rules self-tested
- where: local
- subject: `sha256:dce9ec0a2de91ba0610c58a4307f115581e16d67800de8bb1ffb23418ba3e401`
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
    scanner self-test: PASS tests.dev.test_w6_scan::test_ci_cross_run_reads_stay_in_the_verdict_lookup
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[          fetch-depth: 0\n          persist-credentials: false\n      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d-          fetch-depth: 0\n      - uses: astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d-R11]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[    permissions:\n      contents: read\n    steps:\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333-    permissions:\n      contents: write\n    steps:\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333-R5]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[    timeout-minutes: 20\n--R7]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1-- uses: actions/checkout@v4\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1-R3]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[enable-cache: false-enable-cache: true-R11]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  issue_comment:-R0]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  pull_request_target:-R2]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[on:\n  pull_request:-on:\n  workflow_run:-R2]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[permissions: {}\nconcurrency-concurrency-R1]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[permissions: {}\nconcurrency-permissions: read-all\nconcurrency-R1]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[run: uv run base/tools/ci.py gate --base base --head head --out gate-out-run: uv run base/tools/ci.py gate --title '${{ github.event.pull_request.title }}'-R4]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[run: uv run base/tools/ci.py verdict --gate gate --reports reports-run: gh pr merge --auto --squash 1-R8]
    scanner self-test: PASS tests.dev.test_w6_scan::test_each_rule_bites[runs-on: ubuntu-24.04\n    timeout-minutes: 20-runs-on: ubuntu-latest\n    timeout-minutes: 20-R7]
    scanner self-test: PASS tests.dev.test_w6_scan::test_good_workflows_pass
    scanner self-test: PASS tests.dev.test_w6_scan::test_head_ref_is_untrusted_and_github_sha_is_untrusted_in_pr_workflows
    scanner self-test: PASS tests.dev.test_w6_scan::test_main_fails_on_a_missing_or_empty_directory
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
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_allows_version_checks_and_non_command_mentions
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: '"$LEAN_ROOT/bin/lake" comparator c.json']
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: /opt/lean/bin/lake comparator --paranoid c.json]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: F=--inadvisably-no-sandbox; lake env lake comparator --paranoid $F c.json]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: L=lake; $L build]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: bash -c 'lake build']
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: echo ok\n        env:\n          OPTS: --inadvisably-no-sandbox]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: eval "$CMD"]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: uv run tools/opp.py verify --unsandboxed x.lean]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: x="$(lake env printenv)"]
    scanner self-test: PASS tests.dev.test_w6_scan::test_r9_catches_every_lean_bypass[      - run: |\n          lake comparator --paranoid \\\n            --inadvisably-no-sandbox c.json]
    scanner self-test: PASS tests.dev.test_w6_scan::test_record_write_job_must_not_run_judge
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
    scanner self-test: PASS tests.dev.test_w6_scan::test_token_step_may_pass_quoted_env_values
