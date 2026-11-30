"""Make the CLI helpers, tools/ and the Thomson test cases importable (import mode is importlib)."""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for _p in (_HERE, _REPO / "tools", _REPO / "problems" / "thomson" / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

import pytest  # noqa: E402
from build_index import REPOSITORY  # noqa: E402

# The repository the real data names: build_index writes every report_url against REPOSITORY, and
# build_site refuses an index that names two repositories (pending.json `repo` and report_url).
PENDING = {"contract": "opp-pending/1", "fetched_at": "2026-11-30T00:00:00Z", "prs": [],
           "repo": REPOSITORY}


@pytest.fixture(scope="session")
def real_site(tmp_path_factory):
    """(clone, built site folder, (trust.pem, server.pem, server.key)): a fresh clone of the
    committed HEAD, the real tools/build_index.py and tools/build_site.py run on it (with an empty
    pending-review list, as build-deploy writes it), and a throwaway certificate for serving it."""
    from cli_helpers import REPO, base_env, git, make_clone, o, tool_path
    from tls_site import make_certificates
    dirty = git(REPO, "status", "--porcelain", "--", "tools", "contracts", "problems", "site", "formal", "AGENTS.md")
    if dirty.strip():
        pytest.fail("the site and the opp copy come from a fresh clone, which holds only committed files; commit "
                    "first. Uncommitted:\n" + dirty)
    root = tmp_path_factory.mktemp("site")
    clone = make_clone(root / "clone")
    pending = root / "pending.json"
    assert o.validate(PENDING, "pending") == []
    pending.write_text(json.dumps(PENDING), encoding="utf-8")
    index, out = root / "index", root / "site"
    uv = tool_path("uv")
    env = base_env(root)
    r = subprocess.run([uv, "run", "--quiet", str(clone / "tools/build_index.py"), "--main", str(clone), "--out",
                        str(index), "--pending", str(pending)], capture_output=True, text=True, env=env, timeout=900,
                       check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    shutil.copyfile(pending, index / "pending.json")          # build-deploy publishes it with the index
    r = subprocess.run([uv, "run", "--quiet", str(clone / "tools/build_site.py"), "--main", str(clone), "--index",
                        str(index), "--out", str(out)], capture_output=True, text=True, env=env, timeout=900,
                       check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (out / "bundles" / "selftest.zip").is_file(), sorted(p.name for p in (out / "bundles").iterdir())
    return clone, out, make_certificates(root / "certs")
