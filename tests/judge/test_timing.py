"""R-B-54: the largest live instance verifies within the per-submission budget. The size and the
limit come from problems/thomson/problem.yaml once it exists; until then N = 972 (the largest
CCD-selected size named in the PRD) and the contract maximum of 300 s."""
from __future__ import annotations

import judge_helpers as h
import pytest
from judge_helpers import REPO, o, tc


def _largest_live_instance() -> tuple[int, int]:
    if (REPO / "problems" / "thomson" / "problem.yaml").is_file():
        prob = o.load_problem(REPO, "thomson")
        return max(i["params"]["n"] for i in prob["instances"]), prob["verifier"]["time_limit_s"]
    return 972, 300


@pytest.mark.req("R-B-54")
def test_largest_instance_verifies_within_the_budget(tmp_path):
    n, limit = _largest_live_instance()
    repo = h.make_family_repo(tmp_path / "repo", {f"n-{n:04d}": n}, time_limit_s=limit)
    sol = h.solution_file(tmp_path, f"selftest/n-{n:04d}", tc.lcg_points(n))
    out = h.check_output(h.jn.run_numeric(repo, f"selftest/n-{n:04d}", sol, "pr-check"))
    print(f"\nN = {n}: {out['outcome']} in {out['seconds']} s (budget {limit} s)")
    assert out["outcome"] == "accepted", out
    assert out["seconds"] < limit
    assert out["summary"]["precision_steps"] == 1
