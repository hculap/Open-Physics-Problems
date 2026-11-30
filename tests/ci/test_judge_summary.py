"""CONF-08 (R-C-79, PRD L607): the numeric judge job summary shows, per target, the outcome, the code
and reason, the score and the report's summary numbers, and for a point configuration a picture of
the submitted points drawn from the validated solution bytes. The judge runs for real here
(tools/judge_numeric.py, the self-test family's Thomson verifier under uv); only the helper tests at
the end feed hand-made reports to the renderer."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from ci_helpers import REPO, Repo, ci, o, pr_env, solution_doc, solution_path

SVG_TAG = re.compile(r"<(/?)([a-z]+)([^<>]*)>")


def _seed(tmp: Path) -> Repo:
    """main with the self-test family and, as on the real main, the Thomson family it copies."""
    repo = Repo(tmp / "main")
    shutil.copytree(REPO / "problems" / "thomson", repo.root / "problems" / "thomson",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "solutions"))
    repo.commit("thomson")
    return repo


def _judge(tmp: Path, repo: Repo, files: list[tuple[str, bytes]]) -> tuple[int, str, list[dict]]:
    policy = o.load_path_policy(repo.root)
    targets, blobs = [], {}
    for problem_id, data in files:
        fam, inst = problem_id.split("/")
        path = solution_path(data, "alice", instance=inst, family=fam)
        targets.append({"problem_id": problem_id, "path": path, "sha256": o.sha256_id(data), "track": "numeric"})
        blobs[path] = data
    tdir = tmp / "targets"
    ci.write_targets(tdir, repo.head(), "pr-check", targets, blobs, policy)
    env = pr_env(tmp, None, event="pull_request", action="opened", head_sha=repo.head(), base_sha=repo.head(),
                 number=7)
    out = tmp / "reports"
    rc = ci.main(["judge", "--repo", str(repo.root), "--targets", str(tdir), "--out", str(out)], env=env)
    text = Path(env["GITHUB_STEP_SUMMARY"]).read_text(encoding="utf-8")
    reports = [json.loads((out / f"{n}.json").read_text()) for n in range(len(files)) if (out / f"{n}.json").exists()]
    return rc, text, reports


def _block(text: str, n: int) -> str:
    m = re.search(rf"^### target {n}: .*?(?=^### target |\Z)", text, re.S | re.M)
    assert m, text
    return m.group(0)


def _svg_is_ours(svg: str) -> None:
    """Only svg, circle and text elements, numeric geometry and our own labels."""
    for close, name, attrs in SVG_TAG.findall(svg):
        assert name in ("svg", "circle", "text"), name
        for key, value in re.findall(r'([a-z-]+)="([^"]*)"', attrs):
            if key in ("cx", "cy", "r", "x", "y", "width", "height", "stroke-width", "fill-opacity"):
                assert re.fullmatch(r"-?\d+(\.\d+)?", value), (key, value)
    labels = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    assert labels == ["z &#8805; 0, seen from +z", "z &lt; 0, seen from &#8722;z"]


@pytest.mark.req("R-C-79")
def test_the_summary_shows_outcome_reason_numbers_and_a_picture_from_a_real_judge_run(tmp_path):
    repo = _seed(tmp_path)
    good = solution_doc("selftest/n-0002", "summary", [["0", "0", "1"], ["0", "0", "-1"]])
    short = solution_doc("selftest/n-0003", "short", [["1", "0", "0"], ["0", "1", "0"]])     # n = 3, two points
    bare = good.replace(b'"0",', b"0,", 1)                                                  # a bare JSON number
    rc, text, reports = _judge(tmp_path, repo, [("selftest/n-0002", good), ("selftest/n-0003", short),
                                                ("selftest/n-0004", bare.replace(b"n-0002", b"n-0004"))])
    assert rc == 0, text
    assert [r["outcome"] for r in reports] == ["accepted", "rejected", "rejected"]
    assert "- target 0 (selftest/n-0002): accepted" in text.replace("\\", "")    # the short list stays

    ok = _block(text, 0).replace("\\", "")
    r0 = reports[0]
    assert "- outcome: accepted" in ok and "- code: none" in ok and "- reason: none" in ok
    assert f"- score: [{r0['score']['lo']}, {r0['score']['hi']}]" in ok
    for key, value in r0["summary"].items():                                      # every number the report has
        shown = ci.summary_value(value)
        assert f"| {key} | {shown} |" in ok, key
    assert "| min_distance | [" in ok and "| n | 2 |" in ok
    assert "- points: 2 submitted, 0 zero vector(s) without a direction, 2 drawn" in ok
    svg = re.search(r"<svg .*?</svg>", ok, re.S).group(0)
    _svg_is_ours(svg)
    dots = re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="3"', svg)
    assert sorted(dots) == [("112.0", "112.0"), ("332.0", "112.0")]               # the two poles, one per side
    grid = re.search(r"```text\n(.*?)\n```", ok, re.S).group(1).splitlines()
    assert sum(line.count("1") for line in grid) == 2 and len(grid) == ci.GRID_H

    rej = _block(text, 1).replace("\\", "")
    r1 = reports[1]
    assert f"- outcome: rejected" in rej and f"- code: {r1['code']}" in rej
    assert f"- reason: `{' '.join(r1['reason'].split())}`" in rej
    assert "- points: 2 submitted" in rej and "<svg " in rej                     # the object is still shown

    bad = _block(text, 2).replace("\\", "")
    assert "- outcome: rejected" in bad and "- code: schema" in bad
    assert "- picture: none" in bad and "<svg" not in bad                        # never drawn from unchecked bytes


def test_coincident_points_and_extreme_scales_show_in_the_picture(tmp_path):
    repo = _seed(tmp_path)
    pts = [["1e999", "0", "0"], ["1e-999", "0", "0"], ["0", "1", "0"], ["0", "0", "0"]]
    data = solution_doc("selftest/n-0004", "scales", pts)
    rc, text, reports = _judge(tmp_path, repo, [("selftest/n-0004", data)])
    assert rc == 0 and reports[0]["outcome"] in ("rejected", "inconclusive", "accepted"), text
    block = _block(text, 0).replace("\\", "")
    assert "- points: 4 submitted, 1 zero vector(s) without a direction, 3 drawn" in block
    grid = re.search(r"```text\n(.*?)\n```", block, re.S).group(1)
    assert "2" in grid                                       # the two copies of +x share one cell
    svg = re.search(r"<svg .*?</svg>", block, re.S).group(0)
    _svg_is_ours(svg)
    assert svg.count('cx="212.0" cy="112.0"') == 2           # +x on the z >= 0 disc, twice


def test_the_details_stop_at_the_size_limit(tmp_path, monkeypatch):
    """Every target line stays; the details of the last targets are left out first, so the step
    summary stays under GitHub's 1 MiB."""
    repo = _seed(tmp_path)
    a = solution_doc("selftest/n-0002", "first")
    b = solution_doc("selftest/n-0002", "second")
    rc, full, _ = _judge(tmp_path / "full", _seed(tmp_path / "full"), [("selftest/n-0002", a),
                                                                       ("selftest/n-0002", b)])
    assert rc == 0 and "### target 1:" in full
    one = len(_block(full, 0).encode())
    limit = len(full.encode()) - one // 2                      # room for one block, not for two
    monkeypatch.setattr(ci, "MAX_SUMMARY_BYTES", limit)
    rc, text, _ = _judge(tmp_path / "cut", repo, [("selftest/n-0002", a), ("selftest/n-0002", b)])
    assert rc == 0
    assert "### target 0:" in text and "### target 1:" not in text
    assert "Details for 1 more target(s) are left out: the summary size limit was reached." in text
    assert "- target 1 (selftest/n-0002): accepted" in text.replace("\\", "")
    assert len(text.encode()) <= limit
    assert ci.MAX_SUMMARY_BYTES < 1024 * 1024


# ---------------------------------------------------------------------------
# The renderer on hand-made reports: hostile text never becomes Markdown or HTML
# ---------------------------------------------------------------------------

HOSTILE = "line1\n<img src=x onerror=alert(1)> `code` [link](https://evil.invalid) @someone ‮RTL\x00|x|"


def test_a_hostile_reason_stays_inert_text_in_one_code_span():
    t = {"problem_id": "selftest/n-0002"}
    out = "\n".join(ci.judge_details(0, t, {"outcome": "rejected", "code": "Bad Code!", "reason": HOSTILE,
                                            "score": None, "summary": None}, None))
    reason = next(line for line in out.splitlines() if line.startswith("- reason: "))
    span = reason[len("- reason: "):]
    assert span.startswith("`") and span.endswith("`") and span.count("`") == 2
    assert "\n" not in span and "‮" not in span and "\x00" not in span
    assert "- code: other" in out                                     # an unknown code is never echoed
    assert "- outcome: rejected" in out and "- picture: none" in out
    long = ci._inert("x" * 500)
    assert len(long) == 202 and long.endswith("…`")


def test_summary_values_of_unexpected_shape_are_named_never_echoed():
    t = {"problem_id": "selftest/n-0002"}
    summ = {"n": 3, "min_distance": {"lo": "0.5", "hi": "0.6"}, "ladder_bits": [64, 128], "flag": True,
            "note": "<script>alert(1)</script>", "nested": {"a": {"b": 1}}, "big": 10 ** 60,
            "<img src=x>": 1, "Upper": 2, "decimal": "1.25e-7", "float": 0.5}
    out = "\n".join(ci.judge_details(0, t, {"outcome": "accepted", "code": None, "reason": None,
                                            "score": {"lo": "1", "hi": "2"}, "summary": summ}, None))
    assert "<script>" not in out and "<img" not in out and "alert" not in out
    plain = out.replace("\\", "")
    for row in ("| n | 3 |", "| min_distance | [0.5, 0.6] |", "| ladder_bits | 64, 128 |", "| flag | true |",
                "| decimal | 1.25e-7 |", "| big | (not shown: more than 40 digits) |",
                "| note | (not shown: not a number, an enclosure or a list of integers) |",
                "| nested | (not shown: not a number, an enclosure or a list of integers) |",
                "| float | (not shown: not a number, an enclosure or a list of integers) |",
                "| (fields not shown) | 2 |", "- score: [1, 2]"):
        assert row in plain, row


def test_the_picture_is_drawn_only_from_bytes_that_pass_the_input_checks(tmp_path):
    repo = _seed(tmp_path)
    good = solution_doc("selftest/n-0002", "p")
    assert ci.checked_points(repo.root, "selftest/n-0002", good) == [["0", "0", "1"], ["0", "0", "-1"]]
    for data, why in [(good.replace(b"n-0002", b"n-0003"), "names another problem"),
                      (b"\xef\xbb\xbf" + good, "byte order mark"),
                      (good.replace(b'"0",', b"0,", 1), "bare number"),
                      (good.replace(b'"points"', b'"pts"'), "family schema"),
                      (good + b" " * 200_001, "over max_solution_bytes"),
                      (b"{not json", "not JSON")]:
        assert ci.checked_points(repo.root, "selftest/n-0002", data) is None, why
    # a family that is not a point configuration never gets a picture
    repo.write("problems/selftest/schema.json", (repo.root / "problems/selftest/schema.json").read_text() + "\n")
    assert ci.checked_points(repo.root, "selftest/n-0002", good) is None
