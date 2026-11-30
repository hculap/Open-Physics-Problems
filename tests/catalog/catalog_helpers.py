"""Shared helpers for the catalog tests: the checker module, a valid entry, a scratch catalog
folder, and a minimal subprocess environment that never shows its values."""
from __future__ import annotations

import datetime as _dt
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CATALOG = REPO / "catalog"
CHECK = REPO / "tools" / "dev" / "catalog_check.py"
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

_spec = importlib.util.spec_from_file_location("opp_dev_catalog_check", CHECK)
cc = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cc      # dataclasses look their module up
_spec.loader.exec_module(cc)

TODAY = _dt.date(2026, 11, 30)


def entry(cid: str = "example-entry", **over) -> dict:
    """A valid draft catalog entry; keyword arguments replace fields (None deletes one)."""
    doc = {
        "id": cid,
        "title": "An example open problem",
        "kind": "unverifiable",
        "fields": ["quantum-information"],
        "state": "draft",
        "status": "open",
        "status_note": None,
        "summary": "A synthetic catalog entry used by the catalog check tests.",
        "sources": ["https://example.org/paper"],
        "verifiable_slice": "A synthetic slice description for the tests.",
        "status_checked": "2026-11-30",
        "added_by": "agent",
    }
    for k, v in over.items():
        if v is None:
            doc.pop(k, None)
        else:
            doc[k] = v
    return doc


def write(folder: Path, name: str, doc: dict | str | bytes) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if isinstance(doc, dict):
        path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    elif isinstance(doc, str):
        path.write_text(doc, encoding="utf-8")
    else:
        path.write_bytes(doc)
    return path


def run_check(folder: Path, today: _dt.date = TODAY):
    return cc.check_catalog(folder, today=today)


class Env(dict):
    """A subprocess environment whose repr never prints its values."""

    def __repr__(self) -> str:
        return f"Env({sorted(self)})"


KEEP = ("PATH", "HOME", "LANG", "TMPDIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy",
        "https_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR")


def minimal_env() -> Env:
    """What uv and the network need (PATH, HOME, locale, temp, proxies, certificates, UV_* and
    XDG_* locations) and nothing else: no tokens, no OPP_* settings."""
    return Env({k: v for k, v in os.environ.items()
                if (k in KEEP or k.startswith(("UV_", "XDG_", "LC_"))) and k != "UV_PROJECT_ENVIRONMENT"})


def run_cli(*args: str, timeout: int = 600) -> subprocess.CompletedProcess:
    uv = shutil.which("uv")
    if uv is None:
        raise AssertionError("uv is not on PATH; the catalog check is run with `uv run`")
    return subprocess.run([uv, "run", "--quiet", str(CHECK), *args], cwd=str(REPO), env=minimal_env(),
                          capture_output=True, text=True, timeout=timeout, check=False)
