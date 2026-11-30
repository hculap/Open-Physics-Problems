"""Shared fixtures for the site tests.

The site is built from the Step 0 fixture repositories (tests/fixtures/step0, replayed as git)
plus the synthetic overlay of tests/site/fixture_data.py. `built` uses the committed index under
tests/site/data/ (hand-built test input). `chained` builds the index from those repositories with
the real tools/build_index.py and the site from that index, the way build-deploy does (CONF-03).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(HERE))

import build_site  # noqa: E402
import fixture_data as fd  # noqa: E402
import oppcore as o  # noqa: E402,F401
from chainbuild import chain  # noqa: E402
from sitecheck import BASE_URL, Site  # noqa: E402


@pytest.fixture(scope="session")
def rich(tmp_path_factory):
    """(main_dir, records_dir, main_sha, records_sha): step0 v1 main plus the overlay commit."""
    return fd.make_repos(tmp_path_factory.mktemp("repos"))


@pytest.fixture(scope="session")
def built(rich, tmp_path_factory):
    """The site built once from the fixture repos and the committed index."""
    out = tmp_path_factory.mktemp("site") / "out"
    files = build_site.build(rich[0], fd.DATA, out, base_url=BASE_URL)
    return Site(out, files)


@pytest.fixture(scope="session")
def chained(rich, tmp_path_factory):
    """(index files, site): the fixture repos through the real index builder and the site builder."""
    return chain(rich[0], rich[1], tmp_path_factory.mktemp("chain"))
