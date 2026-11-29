"""R-B-54: the largest live instance verifies within the per-submission budget. The sizes and the
limit come from problems/thomson/problem.yaml once it exists; until then N = 282 and N = 972 (the
CCD-selected sizes named in the PRD) and the contract maximum of 300 s."""
from __future__ import annotations

import judge_helpers as h
import pytest
from judge_helpers import REPO, o, tc

HEAD = "0" * 40   # the temporary repository has no git HEAD; a pr-check must name one


def _live_sizes() -> tuple[list[int], int]:
    if (REPO / "problems" / "thomson" / "problem.yaml").is_file():
        prob = o.load_problem(REPO, "thomson")
        return sorted({i["params"]["n"] for i in prob["instances"]}), prob["verifier"]["time_limit_s"]
    return [282, 972], 300


SIZES, LIMIT = _live_sizes()


@pytest.mark.req("R-B-54")
@pytest.mark.parametrize("n", sorted({SIZES[0], SIZES[-1]}))
def test_instance_verifies_within_the_budget(tmp_path, n):
    iid = f"n-{n:04d}"
    repo = h.make_family_repo(tmp_path / "repo", {iid: n}, time_limit_s=LIMIT)
    sol = h.solution_file(tmp_path, f"selftest/{iid}", tc.lcg_points(n))
    out = h.check_output(h.jn.run_numeric(repo, f"selftest/{iid}", sol, "pr-check", head_sha=HEAD))
    print(f"\nN = {n}: {out['outcome']} in {out['seconds']} s (budget {LIMIT} s)")
    assert out["outcome"] == "accepted", out
    assert out["seconds"] < LIMIT
    assert out["summary"]["precision_steps"] == 1
