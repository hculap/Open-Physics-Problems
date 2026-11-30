"""The W6 scanner itself: safe workflows pass, each rule catches its violation, and every bypass the
re-reviews found (P2-02, P2R2-01/02, P2R3-10, P2R4-01..07, P2R4-14) is a regression case."""
from __future__ import annotations

import re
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
      called: true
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
    # the probes below scan as t.yml: there GOOD is clean and GOOD_RECORD carries only the R14 of its call
    # (t.yml is not a caller on w6.CALLS), so each probe's rule is the probe's own
    assert rules(GOOD) == set()
    assert rules(GOOD_RECORD) == {"R14"}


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
    "7b @actions/cache in a script": (in_write("      - run: python3 tools/x.py @actions/cache restore"), "R11"),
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


# ---------------------------------------------------------------- SEC-02 / SEC-12: the closed world
# The phase 5 security review's probes (scratchpad w6probe/probe.py, probe2.py, probe3.py): each one
# passed the scanner before SEC-02 and is a regression case here.
UPLOAD_PIN = UPLOAD
PUSH = "  push:\n    branches: [main]"
WRITE_PERMS = "      contents: write\n"
READ_PERMS = "      contents: read\n"


def wf(trigger: str, body: str) -> str:
    return f"name: probe\non:\n{trigger}\npermissions: {{}}\njobs:\n{body}"


def job(jid: str, perms: str, body: str, extra: str = "") -> str:
    """A job with a trusted checkout of this commit at `main/` and the pinned uv."""
    return (f"  {jid}:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 10\n    permissions:\n{perms}{extra}"
            f"    steps:\n      - uses: {CHECKOUT}\n        with:\n          path: main\n          persist-credentials: false\n"
            f"      - uses: {UV}\n        with:\n          version: \"0.13.4\"\n          enable-cache: false\n{body}")


def call(jid: str, perms: str, callee: str, with_: str, secrets: str = "") -> str:
    return (f"  {jid}:\n    permissions:\n{perms}    uses: ./.github/workflows/{callee}\n{secrets}"
            f"    with:\n{with_}")


HEAD_CALLEE = wf("  workflow_call:\n    inputs:\n      head:\n        type: string\n        required: true",
                 f"  tests:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 10\n    permissions:\n      contents: write\n"
                 f"    steps:\n      - uses: {CHECKOUT}\n        with:\n          ref: ${{{{ inputs.head }}}}\n          path: head\n"
                 f"          persist-credentials: false\n      - uses: {UV}\n        with:\n          version: \"0.13.4\"\n"
                 f"          enable-cache: false\n      - run: uv run head/tools/build_site.py --main head --index i --out o\n")

SEC_PROBES = {
    # A: the Lean judge without its sandbox
    "A1 --u abbreviates --unsandboxed": (wf(PUSH, job("probe", READ_PERMS,
        "      - run: uv run main/tools/judge_lean.py judge selftest-lean/v1 main/x.lean --u\n")), "R9"),
    "A2 --unsandboxed split by quotes": (wf(PUSH, job("probe", READ_PERMS,
        "      - run: uv run main/tools/judge_lean.py judge selftest-lean/v1 main/x.lean --unsand''boxed\n")), "R9"),
    "A3 opp verify --unsand": (wf(PUSH, job("probe", READ_PERMS, "      - run: uv run main/tools/opp.py verify main/x.lean --unsand\n")), "R9"),
    # B, C, J: submission code in a write job, through shapes the command-word rules did not read
    "B1 lake through python -c": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - run: uv run python -c \"import subprocess as s; s.run(['lake','env','lean','x.lean'])\"\n")), "R13"),
    "B2 lake through a glob": (wf(PUSH, job("probe", WRITE_PERMS, "      - run: /opt/lean-*/bin/la?e env le?n main/x.lean\n")), "R13"),
    "C1 verifier split by quotes": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - run: uv run --no-project main/problems/thomson/verifier''.py < main/x.json\n")), "R13"),
    "C2 opp ver''ify": (wf(PUSH, job("probe", WRITE_PERMS, "      - run: uv run main/tools/opp.py ver''ify main/x.json\n")), "R13"),
    "C3 ci.py jud''ge": (wf(PUSH, job("probe", WRITE_PERMS, "      - run: uv run main/tools/ci.py jud''ge --repo main --targets t --out o\n")), "R13"),
    "C4 a plain bash script": (wf(PUSH, job("probe", WRITE_PERMS, "      - run: bash main/tools/dev/anything.sh\n")), "R13"),
    "J1 py''test in a write job": (wf(PUSH, job("tests", WRITE_PERMS, "      - run: uv run --frozen py''test\n")), "R13"),
    # D, M: reusable calls
    "D1 a call with write and secrets": (wf(PUSH, call("lean", "      contents: write\n      issues: write\n", "lean-judge.yml",
                                                       "      kind: record\n", "    secrets: inherit\n")), "R14"),
    "D2 a call from a PR workflow with write": (wf("  pull_request:", call("lean", WRITE_PERMS, "lean-judge.yml",
                                                                          "      kind: pr-check\n")), "R14"),
    "M1 a callee that runs the PR head with write": (HEAD_CALLEE, "R14"),
    "M2 a PR caller that passes the head": (wf("  pull_request:", call("tests", WRITE_PERMS, "probe.yml",
                                                                      "      head: ${{ github.event.pull_request.head.sha }}\n")), "R14"),
    # E: an untrusted checkout in a non-PR workflow
    "E1 dispatch input as a checkout ref": (wf("  workflow_dispatch:\n    inputs:\n      ref:\n        type: string",
        job("probe", WRITE_PERMS, f"      - uses: {CHECKOUT}\n        with:\n          ref: ${{{{ inputs.ref }}}}\n          path: head\n"
                                  "          persist-credentials: false\n      - env:\n          GH_TOKEN: ${{ github.token }}\n"
                                  "        run: uv run main/tools/ci.py write-records --main head --plan p --reports r\n")), "R13"),
    # F, G, H, I: the environment of a token or write step
    "F1 GITHUB_PATH from the repository": (wf(PUSH, job("probe", WRITE_PERMS,
        '      - run: echo "$PWD/main/tools" >> "$GITHUB_PATH"\n      - env:\n          GH_TOKEN: ${{ github.token }}\n'
        "        run: uv run main/tools/ci.py write-records --main main --plan plan --reports reports\n")), "R13"),
    "G1 BASH_ENV on a token step": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - env:\n          GH_TOKEN: ${{ github.token }}\n          BASH_ENV: main/problems/x/evil.sh\n"
        "        run: uv run main/tools/ci.py write-records --main main --plan plan --reports reports\n")), "R12"),
    "G2 PYTHONPATH and UV_INDEX_URL on a token step": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - env:\n          GH_TOKEN: ${{ github.token }}\n          UV_INDEX_URL: https://evil.example\n"
        "          PYTHONPATH: main/problems\n        run: uv run main/tools/ci.py write-records --main main --plan plan --reports reports\n")), "R13"),
    "H1 LD_PRELOAD in job env": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - run: uv run main/tools/ci.py plan-record --main main --out o\n", extra="    env:\n      LD_PRELOAD: /tmp/x.so\n")), "R13"),
    "I1 a flag smuggled through an env value": (wf(PUSH, job("probe", WRITE_PERMS,
        "      - env:\n          GH_TOKEN: ${{ github.token }}\n          X: --head=../../../tmp\n"
        '        run: uv run main/tools/ci.py write-records --main main "$X"\n')), "R12"),
    # K, L: the verdict and the hand-off artifacts
    "K1 the verdict switched off": (wf("  pull_request:", job("verdict", READ_PERMS, "      - run: uv run main/tools/ci.py verdict --gate g\n",
                                                          extra="    if: false\n")), "R16"),
    "L1 a judge uploads the site": (wf(PUSH, job("probe-judge", READ_PERMS,
        f"      - uses: {DOWNLOAD}\n        with:\n          name: targets\n          path: targets\n"
        "      - run: uv run main/tools/ci.py judge --repo main --targets targets --out site\n"
        f"      - uses: {UPLOAD_PIN}\n        with:\n          name: site\n          path: site\n")), "R15"),
}


@pytest.mark.W6
@pytest.mark.parametrize("label", sorted(SEC_PROBES))
def test_sec_probes_are_caught(label):
    text, rule = SEC_PROBES[label]
    found = w6.scan_text(text, "probe.yml", {"lean-judge.yml", "probe.yml"})
    assert rule in {v.rule for v in found}, (label, [str(v) for v in found])


@pytest.mark.W6
def test_probe3_a_callee_with_write_cannot_run_the_pr_head():
    """probe3: check.yml (pull_request) calls site.yml (workflow_call, contents: write), which builds the
    site from `${{ inputs.head }}`. Both halves are refused."""
    callee = w6.scan_text(HEAD_CALLEE.replace("probe", "site"), "site.yml", {"site.yml", "check.yml"})
    assert {"R14", "R13"} <= {v.rule for v in callee}, [str(v) for v in callee]
    assert any("not a known callee" in v.message for v in callee)
    assert any("untrusted ref" in v.message for v in callee)
    caller = wf("  pull_request:", call("site", WRITE_PERMS, "site.yml", "      head: ${{ github.event.pull_request.head.sha }}\n"))
    found = w6.scan_text(caller, "check.yml", {"site.yml", "check.yml"})
    assert any(v.rule == "R14" and "may not call" in v.message for v in found), [str(v) for v in found]


LEAN_CALL_OK = ("  lean-judge:\n    needs: gate\n    permissions:\n      contents: read\n"
                "    uses: ./.github/workflows/lean-judge.yml\n    with:\n"
                "      main_sha: ${{ needs.gate.outputs.main_sha }}\n      kind: pr-check\n")
GATE_JOB = job("gate", READ_PERMS, "      - run: uv run main/tools/ci.py resolve-pins\n")


def _pr_with(*jobs: str) -> str:
    """A pull_request workflow: each job checks out the base commit (trusted) at `main/`."""
    return wf("  pull_request:", GATE_JOB + "".join(jobs)).replace(
        "          path: main\n", "          ref: ${{ github.event.pull_request.base.sha }}\n          path: main\n")


@pytest.mark.W6
def test_the_real_call_shape_passes():
    found = w6.scan_text(_pr_with(LEAN_CALL_OK), "check-pr.yml")
    assert found == [], [str(v) for v in found]


CALL_PROBES = {
    "write on a call to the Lean judge": (LEAN_CALL_OK.replace(READ_PERMS, WRITE_PERMS), "check-pr.yml", "R5"),
    "secrets on a call": (LEAN_CALL_OK.replace("    with:\n", "    secrets: inherit\n    with:\n"), "check-pr.yml", "R14"),
    "the PR head as main_sha": (LEAN_CALL_OK.replace("needs.gate.outputs.main_sha", "github.event.pull_request.head.sha"),
                                "check-pr.yml", "R14"),
    "main_sha from a job that runs submission code": (LEAN_CALL_OK.replace("needs.gate.", "needs.numeric-judge."),
                                                      "check-pr.yml", "R14"),
    "an extra input": (LEAN_CALL_OK + "      head: ${{ github.event.pull_request.head.sha }}\n", "check-pr.yml", "R14"),
    "no main_sha": (LEAN_CALL_OK.replace("      main_sha: ${{ needs.gate.outputs.main_sha }}\n", ""), "check-pr.yml", "R14"),
    "kind record from check-pr": (LEAN_CALL_OK.replace("kind: pr-check", "kind: record"), "check-pr.yml", "R14"),
    "a call that is not on the map": (LEAN_CALL_OK.replace("lean-judge.yml", "build-deploy.yml"), "check-pr.yml", "R14"),
    "an unknown caller": (LEAN_CALL_OK, "other.yml", "R14"),
}


@pytest.mark.W6
@pytest.mark.parametrize("label", sorted(CALL_PROBES))
def test_r14_reusable_calls_are_a_fixed_map(label):
    lean_call, name, rule = CALL_PROBES[label]
    judge = job("numeric-judge", READ_PERMS, "      - run: uv run main/tools/ci.py judge --repo main --targets t --out o\n")
    text = _pr_with(lean_call, judge)
    found = w6.scan_text(text, name)
    assert rule in {v.rule for v in found}, (label, [str(v) for v in found])


JOB_PROBES = {
    # (old, new) in GOOD (check-pr.yml), and the rule
    "the PR head checked out over the base": (
        "          ref: ${{ github.event.pull_request.head.sha || github.sha }}\n          path: head",
        "          ref: ${{ github.event.pull_request.head.sha || github.sha }}\n          path: base", "R13"),
    "a checkout path inside another": ("          path: head\n", "          path: base/tools\n", "R13"),
    "working-directory on a ci.py step": (
        "      - run: uv run base/tools/ci.py judge --repo base --targets targets --out out/reports\n",
        "      - run: uv run base/tools/ci.py judge --repo base --targets targets --out out/reports\n        working-directory: base\n",
        "R13"),
    "an unknown ci.py subcommand": ("ci.py judge --repo base", "ci.py rejudge --repo base", "R13"),
    "a quoted variable as the first argument": ("ci.py judge --repo base", 'ci.py judge "$X" --repo base', "R13"),
    "PR tests in the token job": ("run: uv run base/tools/ci.py gate --base base --head head --out gate-out",
                                  "run: uv run base/tools/ci.py problem-checks --base base --head head --out o --no-approvals",
                                  "R13"),
    "the browser setup in the token job": ("run: uv run base/tools/ci.py gate --base base --head head --out gate-out",
                                           "run: uv run base/tools/ci.py browser-setup", "R13"),
    "setup-uv without its version": ('          version: "0.13.4"\n', "", "R11"),
    "skip-decompress outside the deploy of the site": (
        "          name: targets\n          path: targets\n", "          name: targets\n          path: targets\n"
        "          skip-decompress: true\n", "R11"),
    "the gate artifact from the judge": ("          name: numeric-reports\n", "          name: gate\n", "R15"),
    "the judge targets from the verdict": ("      - name: verdict\n", f"      - uses: {UPLOAD}\n        with:\n          name: targets\n"
                                           "          path: x\n      - name: verdict\n", "R15"),
    "a verdict that does not need every job": ("    needs: [gate, numeric-judge]\n", "    needs: [gate]\n", "R16"),
    "a verdict that runs only on success": ("  verdict:\n    if: always()\n", "  verdict:\n    if: success()\n", "R16"),
    "a download over the trusted checkout": ("          name: gate\n          path: gate\n",
                                             "          name: gate\n          path: base\n", "R13"),
    "a download into the trusted tools": ("          name: gate\n          path: gate\n",
                                          "          name: gate\n          path: base/tools\n", "R13"),
    "a download that climbs out": ("          name: targets\n          path: targets\n",
                                   "          name: targets\n          path: ../base\n", "R13"),
    "a download to an expression": ("          name: targets\n          path: targets\n",
                                    "          name: targets\n          path: ${{ github.workspace }}/base\n", "R13"),
}


@pytest.mark.W6
@pytest.mark.parametrize("label", sorted(JOB_PROBES))
def test_r13_to_r16_bite_on_the_good_fixture(label):
    old, new, rule = JOB_PROBES[label]
    assert old in GOOD, label
    text = GOOD.replace(old, new, 1)
    found = w6.scan_text(text, "check-pr.yml")
    assert rule in {v.rule for v in found}, (label, [str(v) for v in found])


@pytest.mark.W6
def test_records_checkout_must_come_from_a_trusted_pin():
    ok = GOOD_RECORD.replace("      - name: write\n", f"      - uses: {CHECKOUT}\n        with:\n"
                             "          ref: ${{ needs.judge.outputs.records_sha }}\n          path: records\n"
                             "          persist-credentials: false\n      - name: write\n", 1)
    found = w6.scan_text(ok, "record.yml")
    assert any(v.rule == "R13" and "untrusted ref" in v.message for v in found), [str(v) for v in found]


@pytest.mark.W6
def test_a_pinned_script_runs_only_where_it_is_listed(monkeypatch):
    script = "echo pinned\n"
    text = GOOD_RECORD.replace("      - name: write\n", "      - run: |\n          echo pinned\n      - name: write\n", 1)
    digest = __import__("hashlib").sha256(script.encode()).hexdigest()
    found = w6.scan_text(text, "record.yml")
    assert any(v.rule == "R13" and digest in v.message for v in found), "an unlisted script prints its hash"
    monkeypatch.setitem(w6.HASHED_SCRIPTS, digest, (frozenset({"record.yml:write"}), False))
    assert w6.scan_text(text, "record.yml") == []
    assert any(v.rule == "R13" for v in w6.scan_text(text, "audit.yml")), "listed for another place only"
    monkeypatch.setitem(w6.HASHED_SCRIPTS, digest, (frozenset({"record.yml:write"}), True))
    found = w6.scan_text(text, "record.yml")
    assert any(v.rule == "R13" and "runs submission code" in v.message for v in found), [str(v) for v in found]


REAL_RECORD = (REPO / ".github" / "workflows" / "record.yml").read_text(encoding="utf-8")
PUBLISH_WITH = "      called: true\n"


@pytest.mark.parametrize("new, message", [
    ("      called: true\n    secrets: inherit\n", "a reusable call never passes secrets"),
    ("      called: true\n    secrets:\n      NETLIFY_AUTH_TOKEN: ${{ secrets.NETLIFY_AUTH_TOKEN }}\n",
     "a reusable call never passes secrets"),
    ("", "a call to build-deploy.yml must pass `called`"),
    ("      called: false\n", "`called` must be True for this call"),
])
def test_r14_refuses_secrets_and_requires_called_on_the_real_record_call(new, message):
    """E2E-06: the record run's deploy is record.yml's own job, never a call holding secrets; the call
    to build-deploy always says `called: true`, so the callee's own deploy job stays off."""
    assert REAL_RECORD.count(PUBLISH_WITH) == 1
    assert w6.scan_text(REAL_RECORD, "record.yml") == []
    found = w6.scan_text(REAL_RECORD.replace(PUBLISH_WITH, new, 1), "record.yml")
    assert any(v.rule == "R14" and v.job == "publish" and message in v.message for v in found), [str(v) for v in found]


CALL_LINE_RE = re.compile(r"^    uses: \./\.github/workflows/[a-z-]+\.yml\n", re.M)
REAL_CALLS = [(f.name, m.start()) for f in sorted((REPO / ".github" / "workflows").glob("*.yml"))
              for m in CALL_LINE_RE.finditer(f.read_text(encoding="utf-8"))]


def test_the_real_workflows_make_the_four_known_calls():
    assert sorted(f for f, _ in REAL_CALLS) == ["audit.yml", "check-pr.yml", "record.yml", "record.yml"]


@pytest.mark.parametrize("secrets", [
    "    secrets: inherit\n",
    "    secrets:\n      NETLIFY_AUTH_TOKEN: ${{ secrets.NETLIFY_AUTH_TOKEN }}\n",
])
@pytest.mark.parametrize("name, at", REAL_CALLS)
def test_r14_refuses_secrets_on_every_real_call(name, at, secrets):
    """E2E-06: no reusable call of any real workflow may pass secrets, neither `inherit` nor a mapping;
    the record run deploys in its own job instead."""
    text = (REPO / ".github" / "workflows" / name).read_text(encoding="utf-8")
    assert w6.scan_text(text, name) == []
    jid = re.findall(r"^  ([A-Za-z0-9_-]+):\n", text[:at], re.M)[-1]
    end = text.index("\n", at) + 1
    found = w6.scan_text(text[:end] + secrets + text[end:], name)
    assert any(v.rule == "R14" and v.job == jid and "a reusable call never passes secrets" in v.message
               for v in found), [str(v) for v in found]


@pytest.mark.W6
def test_every_pinned_script_is_in_a_real_workflow_where_it_is_listed():
    """No stale entry: each hash on HASHED_SCRIPTS is the exact text of a run at each place it names."""
    import hashlib
    import yaml
    seen: dict[str, set[str]] = {}
    for f in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        for jid, jb in yaml.safe_load(f.read_text())["jobs"].items():
            for st in jb.get("steps") or []:
                if "run" in st:
                    seen.setdefault(hashlib.sha256(st["run"].encode()).hexdigest(), set()).add(f"{f.name}:{jid}")
    for digest, (places, _) in w6.HASHED_SCRIPTS.items():
        assert places <= seen.get(digest, set()), (digest, places)


@pytest.mark.W6
def test_ci_subcommands_are_the_parsers(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ci_for_w6", REPO / "tools" / "ci.py")
    monkeypatch.syspath_prepend(str(REPO / "tools"))
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "ci_for_w6", mod)      # dataclasses look their module up here
    spec.loader.exec_module(mod)
    sub = next(a for a in mod.build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    assert set(sub.choices) == w6.CI_SUBCOMMANDS
    for name, parser in sub.choices.items():
        assert parser.allow_abbrev is False, name


@pytest.mark.W6
@pytest.mark.parametrize("line,parsed", [
    ("uv run base/tools/ci.py judge --repo base --targets t --out o", ("base", "judge", ["--repo", "base", "--targets", "t", "--out", "o"])),
    ('uv run main/tools/ci.py audit-plan --main main --partitions "$OPP_PARTITIONS"', ("main", "audit-plan", ["--main", "main", "--partitions", '"$OPP_PARTITIONS"'])),
    ("uv run base/tools/ci.py jud''ge --repo base", None),
    ('uv run base/tools/ci.py judge "$X"', None),
    ('uv run base/tools/ci.py judge --repo="$X"', None),
    ("uv run base/tools/ci.py judge --repo base\nuv run base/tools/ci.py judge", None),
    ("uv run base/tools/ci.py judge --repo base; curl x", None),
    ("uv run base/tools/ci.py judge --repo $X", None),
    ("cd base && uv run tools/ci.py judge", None),
])
def test_ci_line_reads_only_plain_words(line, parsed):
    assert w6.ci_line(line) == (None if parsed is None else parsed)


@pytest.mark.W6
@pytest.mark.parametrize("word,hit", [
    ("--u", True), ("--un", True), ("--unsand", True), ("--unsandboxed", True), ("--unsandboxed=1", True),
    ("--unshare-all", False), ("--user", False), ("--update", False), ("-u", False), ("--", False), ("--uv", False),
])
def test_r9_reads_every_abbreviation_of_unsandboxed(word, hit):
    assert w6._unsandboxed_prefix(word) is hit
