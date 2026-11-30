"""R-C-67: a `formal/` PR needs a Lean reviewer's approval on its head commit (RULES 4, the formal-env
route), besides the code owner's review that branch protection requires (W10).

The route fails closed while the Lean judge's environment build is not wired into check-pr, so the
run is red either way; what this test pins is that the missing Lean approval is named as its own
error and that a scientific approval does not stand in for it. It uses the ci test helpers on real
temporary git repositories, like tests/ci/test_routes.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO / "tests" / "ci", REPO / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from ci_helpers import ci, gate_api, make_pr, o, pr_env, review, summary_text  # noqa: E402

SCI, LEAN_REV = "sci-rev", "lean-rev"
NEEDS_LEAN = "a formal/ change needs an approving review on this head commit from a roster reviewer with role `lean`"


def prepare(origin):
    p = origin.root / "contracts" / "roster.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["people"] += [{"login": SCI, "roles": ["scientific"]}, {"login": LEAN_REV, "roles": ["lean"]}]
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    for rel in o.FORMAL_ENV_FILES:
        origin.write(rel, f"{rel}\n")


@pytest.mark.req("R-C-67")
@pytest.mark.parametrize("approvers, named", [([], True), ([SCI], True), (["hculap"], True), ([LEAN_REV], False),
                                              ([SCI, LEAN_REV], False)])
def test_a_formal_env_change_needs_a_lean_approval_on_the_head_commit(tmp_path, approvers, named):
    pr = make_pr(tmp_path, {"formal/lean-toolchain": "leanprover/lean4:v9\n"}, prepare=prepare)
    env = pr_env(tmp_path, pr)
    rc = ci.main(["formal-env-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(tmp_path / "o")],
                 api=gate_api(pr, reviews=[review(u, "APPROVED", pr.head_sha) for u in approvers]), env=env)
    text = summary_text(env)
    assert rc == 1, text                                   # fails closed until the Lean judge is wired in
    assert (NEEDS_LEAN in text) is named, text


@pytest.mark.req("R-C-67")
def test_a_lean_approval_on_an_older_commit_does_not_count(tmp_path):
    pr = make_pr(tmp_path, {"formal/lean-toolchain": "leanprover/lean4:v9\n"}, prepare=prepare)
    env = pr_env(tmp_path, pr)
    ci.main(["formal-env-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(tmp_path / "o")],
            api=gate_api(pr, reviews=[review(LEAN_REV, "APPROVED", pr.base_sha)]), env=env)
    assert NEEDS_LEAN in summary_text(env)
