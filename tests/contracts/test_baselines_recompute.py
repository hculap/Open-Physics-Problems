"""CONF-21: `tools/dev/baselines.py --recompute` reports a baseline without `reference_config` as
skipped, not failed. The self-test baselines name no configuration (they cite a printed value only),
so they are the real case; nothing is fetched and nothing is judged for them."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

_spec = importlib.util.spec_from_file_location("opp_dev_baselines_conf21", REPO / "tools" / "dev" / "baselines.py")
b = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = b
_spec.loader.exec_module(b)


def no_network(url):
    raise AssertionError(f"a baseline without reference_config must not fetch anything ({url})")


def test_a_baseline_without_reference_config_is_skipped_not_failed(tmp_path, capsys):
    selftest = [i.problem_id for i in o.instances(REPO, "selftest") if i.baseline]
    assert selftest and all(o.load_baseline(REPO, pid)["reference_config"] is None for pid in selftest)
    reports = b.recompute(REPO, ["selftest"], fetch=no_network, cache_dir=tmp_path)
    assert [r["problem"] for r in reports] == selftest
    for r in reports:
        assert r == {"problem": r["problem"], "ok": False, "skipped": True,
                     "message": "no reference_config (skipped)"}, r
    code = b.main(["--recompute", "--family", "selftest"], fetch=no_network)
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == (f"RECOMPUTE (diagnostic, local; writes nothing): 0 accepted, 0 failed, "
                         f"{len(selftest)} skipped")
    assert [json.loads(x)["skipped"] for x in lines[:-1]] == [True] * len(selftest)
    assert code == 0


@pytest.mark.parametrize("reports, line, code", [
    ([{"ok": True}, {"ok": False, "skipped": True}], "1 accepted, 0 failed, 1 skipped", 0),
    ([{"ok": True}, {"ok": False, "message": "judge outcome rejected"}, {"ok": False, "skipped": True}],
     "1 accepted, 1 failed, 1 skipped", 1),
    ([{"ok": False, "message": "https://x has sha256 aa, the baseline names bb"}], "0 accepted, 1 failed, 0 skipped", 1),
    ([], "0 accepted, 0 failed, 0 skipped", 1),
])
def test_the_summary_counts_skipped_apart_and_fails_only_on_a_failure(reports, line, code):
    got_line, got_code = b.recompute_summary(reports)
    assert got_line == f"RECOMPUTE (diagnostic, local; writes nothing): {line}" and got_code == code
