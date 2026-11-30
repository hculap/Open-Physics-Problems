"""The chained build used by the site tests: tools/build_index.py into tools/build_site.py with the
same --base-url, as build-deploy's build job runs them (CONF-03). Imported by conftest.py and
test_chain.py; both builders are the real modules, nothing is stubbed."""
from __future__ import annotations

from pathlib import Path

import build_index
import build_site
import fixture_data as fd
from sitecheck import BASE_URL, Site


def chain(main: Path, records: Path | None, tmp: Path, base_url: str | None = BASE_URL,
          pending: bytes | None = None) -> tuple[dict[str, bytes], Site]:
    """(index files, built site). The pending snapshot, when given, is copied next to the index."""
    index = build_index.build(main, records, pending, base_url=base_url)
    if pending is not None:
        index["pending.json"] = pending
    idx = fd.write_index(index, Path(tmp) / "index")
    out = Path(tmp) / "out"
    return index, Site(out, build_site.build(main, idx, out, base_url=base_url))
