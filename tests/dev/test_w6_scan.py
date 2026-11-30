"""The W6 scanner itself: safe workflows pass, each rule catches its violation, and every bypass the
re-reviews found (P2-02, P2R2-01/02, P2R3-10, P2R4-01..07, P2R4-14) is a regression case."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev" / "checks"))
import w6  # noqa: E402

CHECKOUT = w6.PINS["actions/checkout"]
UPLOAD = w6.PINS["actions/upload-artifact"]
DOWNLOAD = w6.PINS["actions/download-artifact"]
UV = w6.PINS["astral-sh/setup-uv"]
SHA = CHECKOUT.split("@")[1]
CACHE = "actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9"
ZERO = "0" * 40

GOOD = f"""
name: check-pr
on:
  pull_request:
    types: [opened, synchronize, reopened, labeled]
permissions: {{}}
concurrency:
  group: check-pr-${{{{ github.event.pull_request.number }}}}
  cancel-in-progress: true
jobs:
  gate:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: read
      pull-requests: read
      actions: read
    outputs:
      judge: ${{{{ steps.gate.outputs.judge }}}}
    steps:
      - uses: {CHECKOUT}
        with:
          ref: ${{{{ github.event.pull_request.base.sha || github.event.repository.default_branch }}}}
          path: base
          persist-credentials: false
      - uses: {CHECKOUT}
        with:
          ref: ${{{{ github.event.pull_request.head.sha || github.sha }}}}
          path: head
          fetch-depth: 0
          persist-credentials: false
      - uses: {UV}
        with:
          version: "0.13.4"
          enable-cache: false
      - name: gate
        id: gate
        env:
          GH_TOKEN: ${{{{ github.token }}}}
        run: uv run base/tools/ci.py gate --base base --head head --out gate-out
      - uses: {UPLOAD}
        with:
          name: gate
          path: gate-out
  numeric-judge:
    needs: gate
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    permissions:
      contents: read
    steps:
      - uses: {CHECKOUT}
        with:
          ref: ${{{{ github.event.pull_request.base.sha || github.event.repository.default_branch }}}}
          path: base
          persist-credentials: false
      - uses: {DOWNLOAD}
        with:
          name: targets
          path: targets
      - run: uv run base/tools/ci.py judge --repo base --targets targets --out out/reports
      - uses: {UPLOAD}
        with:
          name: numeric-reports
          path: out/reports
  verdict:
    if: always()
    needs: [gate, numeric-judge]
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: read
      actions: read
    steps:
      - uses: {CHECKOUT}
        with:
          ref: ${{{{ github.event.pull_request.base.sha || github.event.repository.default_branch }}}}
          path: base
          persist-credentials: false
      - uses: {DOWNLOAD}
        with:
          name: gate
          path: gate
      - name: verdict
        env:
          GH_TOKEN: ${{{{ github.token }}}}
        run: uv run base/tools/ci.py verdict --gate gate --reports reports
"""

GOOD_RECORD = f"""
name: record
on:
  push:
    branches: [main]
permissions: {{}}
jobs:
  judge:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    permissions:
      contents: read
    steps:
      - uses: {CHECKOUT}
        with:
          path: main
          persist-credentials: false
      - uses: {DOWNLOAD}
        with:
          name: targets
          path: targets
      - run: uv run main/tools/ci.py judge --repo main --targets targets --out out/reports
  write:
    needs: judge
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: write
      actions: read
    steps:
      - uses: {CHECKOUT}
        with:
          path: main
          fetch-depth: 0
          persist-credentials: false
      - name: write
        env:
          GH_TOKEN: ${{{{ github.token }}}}
        run: uv run main/tools/ci.py write-records --main main --plan plan --reports reports --work work
  publish:
    needs: write
    permissions:
      contents: read
    uses: ./.github/workflows/build-deploy.yml
    with:
      main_sha: ${{{{ needs.write.outputs.main_sha }}}}
"""

WRITE_ANCHOR = "      - name: write\n"


def rules(text: str) -> set[str]:
    return {v.rule for v in w6.scan_text(text, "t.yml")}


def messages(text: str) -> list[str]:
    return [str(v) for v in w6.scan_text(text, "t.yml")]


def in_write(step: str) -> str:
    """GOOD_RECORD with one extra step in the write job (which holds contents: write)."""
    assert WRITE_ANCHOR in GOOD_RECORD
    return GOOD_RECORD.replace(WRITE_ANCHOR, step.rstrip("\n") + "\n" + WRITE_ANCHOR, 1)


@pytest.mark.W6
def test_good_workflows_pass():
    assert w6.scan_text(GOOD, "check-pr.yml") == []
    assert w6.scan_text(GOOD_RECORD, "record.yml") == []


@pytest.mark.W6
@pytest.mark.parametrize("old,new,rule", [
    ("permissions: {}\nconcurrency", "concurrency", "R1"),
    ("permissions: {}\nconcurrency", "permissions: read-all\nconcurrency", "R1"),
    ("on:\n  pull_request:", "on:\n  pull_request_target:", "R2"),
    ("on:\n  pull_request:", "on:\n  workflow_run:", "R2"),
    ("on:\n  pull_request:", "on:\n  issue_comment:", "R0"),
    (f"- uses: {CHECKOUT}\n        with:\n          ref: ${{{{ github.event.pull_request.base.sha || github.event.repository.default_branch }}}}\n          path: base\n          persist-credentials: false\n      - uses: {CHECKOUT}",
     f"- uses: actions/checkout@v4\n        with:\n          ref: ${{{{ github.event.pull_request.base.sha || github.event.repository.default_branch }}}}\n          path: base\n          persist-credentials: false\n      - uses: {CHECKOUT}", "R3"),
    ("run: uv run base/tools/ci.py gate --base base --head head --out gate-out",
     "run: uv run base/tools/ci.py gate --title '${{ github.event.pull_request.title }}'", "R4"),
    ("    permissions:\n      contents: read\n    steps:\n      - uses: " + CHECKOUT + "\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: " + DOWNLOAD,
     "    permissions:\n      contents: write\n    steps:\n      - uses: " + CHECKOUT + "\n        with:\n          ref: ${{ github.event.pull_request.base.sha || github.event.repository.default_branch }}\n          path: base\n          persist-credentials: false\n      - uses: " + DOWNLOAD, "R5"),
    ("    timeout-minutes: 20\n", "", "R7"),
    ("runs-on: ubuntu-24.04\n    timeout-minutes: 20", "runs-on: ubuntu-latest\n    timeout-minutes: 20", "R7"),
    ("run: uv run base/tools/ci.py verdict --gate gate --reports reports", "run: gh pr merge --auto --squash 1", "R8"),
    ("enable-cache: false", "enable-cache: true", "R11"),
    ("          fetch-depth: 0\n          persist-credentials: false\n      - uses: " + UV,
     "          fetch-depth: 0\n      - uses: " + UV, "R11"),
])
def test_each_rule_bites(old, new, rule):
    assert old in GOOD, old
    assert rule in rules(GOOD.replace(old, new, 1))


@pytest.mark.W6
def test_record_write_job_must_not_run_judge():
    bad = GOOD_RECORD.replace("uv run main/tools/ci.py write-records --main main --plan plan --reports reports --work work",
                              "uv run main/tools/ci.py judge --repo main --targets t --out o")
    assert {"R5", "R6"} <= rules(bad)


@pytest.mark.W6
def test_reusable_call_must_be_local():
    assert "R3" in rules(GOOD_RECORD.replace("./.github/workflows/build-deploy.yml", f"evil/repo/.github/workflows/x.yml@{SHA}"))
    assert "R3" in rules(GOOD_RECORD.replace("./.github/workflows/build-deploy.yml",
                                             f"hculap/Open-Physics-Problems/.github/workflows/build-deploy.yml@{SHA}"))
    found = w6.scan_text(GOOD_RECORD, "record.yml", siblings={"record.yml"})
    assert any(v.rule == "R0" and "not in the scanned directory" in v.message for v in found)


# ---------------------------------------------------------------- re-review probes as regressions
PROBES = {
    # 1: case variants and colliding keys
    "1a uses in another case": (in_write(f"      - uses: ACTIONS/CACHE@{CACHE.split('@')[1]}\n        with: {{path: x, key: k}}"), "R11"),
    "1b key Uses capitalised": (in_write(f"      - Uses: {CACHE}\n        with: {{path: x, key: k}}"), "R0"),
    "1c keys USES and With": (in_write(f"      - USES: actions/cache/restore@{SHA}\n        With: {{path: x, key: k}}"), "R0"),
    "1d setup-uv ENABLE-CACHE and enable-cache": (in_write(f"      - uses: {UV}\n        with:\n          ENABLE-CACHE: true\n          enable-cache: false"), "R11"),
    "1e With and with on one step": (in_write(f"      - uses: {UV}\n        With:\n          enable-cache: true\n        with:\n          enable-cache: false"), "R0"),
    # 2: anchors, aliases, merge keys
    "2a alias step": (GOOD_RECORD.replace("permissions: {}\njobs:", f"x-c: &c {{uses: '{CACHE}'}}\npermissions: {{}}\njobs:")
                      .replace(WRITE_ANCHOR, "      - *c\n" + WRITE_ANCHOR), "R0"),
    "2b merge key with override": (GOOD_RECORD.replace("permissions: {}\njobs:", f"x-c: &c {{uses: '{CACHE}'}}\npermissions: {{}}\njobs:")
                                   .replace(WRITE_ANCHOR, f"      - <<: *c\n        uses: {CHECKOUT}\n" + WRITE_ANCHOR), "R0"),
    "2d anchor on steps": (GOOD_RECORD.replace("    steps:\n      - uses: " + CHECKOUT + "\n        with:\n          path: main\n          fetch-depth: 0",
                                               "    steps: &s\n      - uses: " + CHECKOUT + "\n        with:\n          path: main\n          fetch-depth: 0"), "R0"),
    "2e duplicate key": (in_write(f"      - uses: {UV}\n        with:\n          enable-cache: true\n          enable-cache: false"), "R0"),
    # 3: expressions
    "3a uses expression": (in_write("      - uses: ${{ format('actions/cache@{0}', 'x') }}"), "R11"),
    "3b pin expression": (in_write("      - uses: actions/checkout@${{ vars.SHA }}"), "R3"),
    "3c env format builds a flag": (in_write("      - run: echo x\n        env:\n          F: ${{ format('--x-{0}', 'y') }}"), "R4"),
    # 4: images
    "4a docker step": (in_write("      - uses: docker://alpine@sha256:" + "a" * 64), "R11"),
    "4b job container and services": (GOOD_RECORD.replace("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    container: evil/image:latest\n"
                                                          "    services:\n      s: {image: evil/svc:latest}\n"), "R0"),
    # 5: composite, local, sub-path, secrets
    "5c secrets other than inherit": (GOOD_RECORD.replace("    with:\n      main_sha:", "    secrets:\n      X: y\n    with:\n      main_sha:"), "R0"),
    "5d remote composite": (in_write(f"      - uses: someone/composite@{SHA}"), "R11"),
    "5e local action": (in_write("      - uses: ./.github/actions/x"), "R11"),
    "5f allowed action sub-path": (in_write(f"      - uses: actions/checkout/sub@{SHA}"), "R11"),
    # 6, 7: cache and runtime services (P2R4-14)
    "6a ACTIONS_CACHE_URL in env": (in_write("      - run: some-tool restore\n        env:\n          ACTIONS_CACHE_URL: https://x/"), "R11"),
    "6b ACTIONS_RESULTS_URL in job env": (GOOD_RECORD.replace("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    env:\n      ACTIONS_RESULTS_URL: https://x/\n"), "R11"),
    "7a twirp CacheService": (in_write('      - run: curl -X POST "$U/twirp/github.actions.results.api.v1.CacheService/GetCacheEntryDownloadURL"'), "R11"),
    "7b @actions/cache in node": (in_write("      - run: node -e \"require('@actions/cache').restoreCache(['x'],'k')\""), "R11"),
    "7c gh api caches": (in_write("      - run: gh api repos/o/r/actions/caches"), "R11"),
    # 8: impostor commits (P2R4-01)
    "8a checkout at an unknown SHA": (in_write(f"      - uses: actions/checkout@{ZERO}\n        with:\n          persist-credentials: false"), "R3"),
    "8b setup-uv at an arbitrary SHA": (in_write(f"      - uses: astral-sh/setup-uv@{'f' * 40}\n        with: {{enable-cache: false}}"), "R3"),
    # 9: targets detection (P2R4-03)
    "9a padded name": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: 'targets '\n          path: in"), "R11"),
    "9b expression name": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: ${{{{ 'targets' }}}}\n          path: in"), "R11"),
    "9c Targets in another case": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: Targets\n          path: in"), "R11"),
    "9d no name at all": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          path: in"), "R11"),
    "9e targets in a write job": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: targets\n          path: in"), "R5"),
    "9f pattern input": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          pattern: targets*"), "R11"),
    "9g run-id input": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: plan\n          run-id: 1\n          github-token: t"), "R11"),
    # 10: shapes the scanner did not model (P2R4-07)
    "10a with as a string": (in_write(f"      - uses: {DOWNLOAD}\n        with: oops"), "R0"),
    "10b steps as a mapping": (GOOD_RECORD.replace("    steps:\n      - uses: " + CHECKOUT + "\n        with:\n          path: main\n          fetch-depth: 0",
                                                   f"    steps:\n      a: {{uses: '{CACHE}'}}\n    x-steps:\n      - uses: {CHECKOUT}\n        with:\n          path: main\n          fetch-depth: 0"), "R0"),
    "10c env as a string": (in_write("      - run: echo\n        env: oops"), "R0"),
    "10d permissions as a list": (GOOD_RECORD.replace("    permissions:\n      contents: write\n      actions: read", "    permissions: [contents]"), "R1"),
    "10e step with uses and run": (in_write(f"      - uses: {UV}\n        run: echo"), "R0"),
    "10f step with neither": (in_write("      - name: nothing"), "R0"),
    "10g shell other than bash": (in_write("      - run: print(1)\n        shell: python {0}"), "R0"),
    # 11: inputs through INPUT_ env
    "11 INPUT_ env": (in_write(f"      - uses: {DOWNLOAD}\n        with:\n          name: plan\n        env:\n          INPUT_RUN-ID: '1'"), "R11"),
}


@pytest.mark.W6
@pytest.mark.parametrize("label", sorted(PROBES))
def test_rereview_probes_are_caught(label):
    text, rule = PROBES[label]
    assert text not in (GOOD, GOOD_RECORD), "the probe did not change the fixture"
    found = rules(text)
    assert rule in found, (label, messages(text))


# P2R4-02 / P2R3-10: the Lean judge flag and direct comparator calls, in every shape the review found.
SANDBOX_PROBES = [
    "      - run: F=--inadvisably-no-sandbox; lake env lake comparator --paranoid $F c.json",
    "      - run: |\n          lake comparator --paranoid \\\n            --inadvisably-no-sandbox c.json",
    '      - run: /opt/lean/bin/lake comparator --paranoid c.json',
    '      - run: \'"$LEAN_ROOT/bin/lake" comparator c.json\'',
    "      - run: uv run tools/opp.py verify --unsandboxed x.lean",
    "      - run: echo ok\n        env:\n          OPTS: --inadvisably-no-sandbox",
    "      - run: L=lake; $L build",
    "      - run: bash -c 'lake build'",
    "      - run: eval \"$CMD\"",
    "      - run: x=\"$(lake env printenv)\"",
]


@pytest.mark.W6
@pytest.mark.parametrize("step", SANDBOX_PROBES)
def test_r9_catches_every_lean_bypass(step):
    text = GOOD.replace("      - run: uv run base/tools/ci.py judge", step + "\n      - run: uv run base/tools/ci.py judge", 1)
    assert text != GOOD
    assert "R9" in rules(text), messages(text)


@pytest.mark.W6
def test_r9_allows_version_checks_and_non_command_mentions():
    ok = GOOD.replace("      - run: uv run base/tools/ci.py judge",
                      '      - run: |\n          test -x "/opt/$LEAN_DIRNAME/bin/lake"\n          "/opt/$LEAN_DIRNAME/bin/lake" --version\n'
                      '          du -sh formal/.lake\n          echo "${LEAN_SHA256}  $RUNNER_TEMP/lean.tar.zst" | sha256sum --check\n'
                      '          # the judge goes through tools/judge_lean.py\n'
                      "      - run: uv run base/tools/ci.py judge", 1)
    assert "R9" not in rules(ok), messages(ok)


# P2R4-05 / R12: tokens only on ci.py steps from trusted checkouts, before any other run step.
TOKEN_PROBES = {
    "curl with the token": ("        run: uv run base/tools/ci.py verdict --gate gate --reports reports",
                            "        run: 'curl -H \"Authorization: Bearer $GH_TOKEN\" \"$U\"'"),
    "token under another key": ("          GH_TOKEN: ${{ github.token }}\n        run: uv run base/tools/ci.py verdict",
                                "          T: ${{ github.token }}\n        run: uv run base/tools/ci.py verdict"),
    "secrets.GITHUB_TOKEN": ("          GH_TOKEN: ${{ github.token }}\n        run: uv run base/tools/ci.py verdict",
                             "          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}\n        run: uv run base/tools/ci.py verdict"),
    "ci.py from the PR head": ("        run: uv run base/tools/ci.py gate --base base --head head --out gate-out",
                               "        run: uv run head/tools/ci.py gate --base base --head head --out gate-out"),
    "command substitution in args": ("        run: uv run base/tools/ci.py verdict --gate gate --reports reports",
                                     "        run: uv run base/tools/ci.py verdict --gate $(cat x)"),
    "working-directory on a token step": ("          GH_TOKEN: ${{ github.token }}\n        run: uv run base/tools/ci.py verdict",
                                          "          GH_TOKEN: ${{ github.token }}\n        working-directory: head\n        run: uv run base/tools/ci.py verdict"),
    "token in job env": ("    permissions:\n      contents: read\n      actions: read\n    steps:",
                         "    permissions:\n      contents: read\n      actions: read\n    env:\n      GH_TOKEN: ${{ github.token }}\n    steps:"),
    "token in an action input": (f"      - uses: {DOWNLOAD}\n        with:\n          name: gate\n          path: gate",
                                 f"      - uses: {DOWNLOAD}\n        with:\n          name: gate\n          path: ${{{{ github.token }}}}"),
    "PR code before the token step": ("      - name: verdict\n        env:",
                                      "      - run: uv run base/tools/ci.py platform-checks --base base --head head\n      - name: verdict\n        env:"),
    "unlisted secret": ("          GH_TOKEN: ${{ github.token }}\n        run: uv run base/tools/ci.py verdict",
                        "          GH_TOKEN: ${{ github.token }}\n          X: ${{ secrets.OTHER }}\n        run: uv run base/tools/ci.py verdict"),
}


@pytest.mark.W6
@pytest.mark.parametrize("label", sorted(TOKEN_PROBES))
def test_r12_tokens_only_on_trusted_ci_steps(label):
    old, new = TOKEN_PROBES[label]
    assert old in GOOD, label
    text = GOOD.replace(old, new, 1)
    assert "R12" in rules(text) or "R5" in rules(text), (label, messages(text))


@pytest.mark.W6
def test_token_step_may_pass_quoted_env_values():
    text = GOOD.replace("run: uv run base/tools/ci.py verdict --gate gate --reports reports",
                        'run: uv run base/tools/ci.py verdict --gate gate --partitions "$OPP_PARTITIONS"')
    assert rules(text) == set(), messages(text)


@pytest.mark.W6
def test_head_ref_is_untrusted_and_github_sha_is_untrusted_in_pr_workflows():
    assert not w6._trusted_ref("${{ github.event.pull_request.head.sha || github.sha }}", True)
    assert not w6._trusted_ref("${{ github.sha }}", True)
    assert not w6._trusted_ref(None, True)
    assert w6._trusted_ref("${{ github.sha }}", False)
    assert w6._trusted_ref(None, False)
    assert w6._trusted_ref("${{ needs.plan.outputs.main_sha }}", False)
    assert not w6._trusted_ref("${{ needs.plan.outputs.head_sha }}", False)


# ---------------------------------------------------------------- tools/ci.py cross-run reads
CI_OK = '''
def earlier_lean_report(api, run):
    return _artifact_json(api, api.paginate(f"/actions/runs/{run}/artifacts"))
def _artifact_json(api, arts):
    return api.download(arts[0]["archive_download_url"])
def cmd_verdict(a, env, api):
    return earlier_lean_report(api, 1)
def check_runs(api, sha):
    return api.paginate("/actions/runs", {"head_sha": sha})
'''


@pytest.mark.W6
def test_ci_cross_run_reads_stay_in_the_verdict_lookup(tmp_path):
    f = tmp_path / "ci.py"
    f.write_text(CI_OK)
    assert w6.scan_ci(f) == []
    f.write_text(CI_OK + '\ndef cmd_write_records(a, env, api):\n    return earlier_lean_report(api, 2)\n')
    assert [v.rule for v in w6.scan_ci(f)] == ["R11"]
    f.write_text(CI_OK + '\ndef cmd_gate(a, env, api):\n    return api.paginate(f"/actions/runs/{1}/artifacts")\n')
    assert [v.rule for v in w6.scan_ci(f)] == ["R11"]
    f.write_text(CI_OK + '\ndef cmd_gate(a, env, api):\n    return api.download("u")\n')
    assert [v.rule for v in w6.scan_ci(f)] == ["R11"]


@pytest.mark.W6
def test_main_fails_on_a_missing_or_empty_directory(tmp_path, capsys):
    assert w6.main([str(tmp_path / "nope")]) == 1
    assert w6.main([str(tmp_path)]) == 1
