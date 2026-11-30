# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""Check the catalog of problems without a verifier (catalog/<id>.yaml).

    uv run tools/dev/catalog_check.py [--catalog DIR]
    uv run tools/dev/catalog_check.py --online [--markdown] [--catalog DIR]

Offline (always):
    - the folder holds only `<id>.yaml` entries and `README.md`: no other file, no folder, no
      symbolic link;
    - every entry loads as strict YAML (oppcore.load_yaml_text: no duplicate keys, anchors,
      aliases, floats or control characters) within MAX_ENTRY_BYTES and validates against
      contracts/schemas/catalog.schema.json;
    - its `id` equals its file name, and no two entries share an id;
    - every source is a well-formed https URL (the rule the catalog route of `check-pr` applies,
      plus non-empty host labels and a valid port), and no entry lists the same source twice;
    - `added_by` is a GitHub login (contracts/path-policy.yaml `login_pattern`, R-B-190);
    - `status_checked` is not later than tomorrow in UTC (one day of slack for time zones);
    - an entry whose status is `claimed-resolution`, `resolved` or `needs-refresh` says why in
      `status_note`.

--online
    Also requests every distinct source, without following redirects, and requires a 2xx or 3xx
    answer; a 429 or 5xx answer is retried twice. Only https URLs whose host resolves to public
    addresses are requested (a dev check: the address is not pinned between the lookup and the
    request, so it is no defence against DNS rebinding). With
    --markdown the results are printed as the Markdown table kept in catalog/README.md under
    "Sources fetched for the draft queue".

Publication state is a reviewer's call, never this check's (RULES 6, catalog route): the check
accepts `published` and `reviewed` entries. Entry files are contributor-written and hostile: they
are size-capped, read without following links and never executed; every failure is one line.

Exit status: 0 when nothing failed, 1 on any finding, 2 on a usage or internal error.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as _dt
import ipaddress
import os
import re
import socket
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

MAX_ENTRY_BYTES = 1_000_000         # the limit the index builder and the catalog route use
MAX_FILES = 5_000                   # a catalog folder larger than this is refused outright
MAX_URL_CHARS = 2_000
ENTRY_FILE = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\.yaml")     # used with fullmatch
OTHER_FILES = frozenset({"README.md"})
NOTE_REQUIRED = ("claimed-resolution", "resolved", "needs-refresh")
HOSTNAME = re.compile(r"[A-Za-z0-9.-]+")                      # used with fullmatch
USER_AGENT = "catalog-link-check/1"
TIMEOUT_S = 30
READ_BYTES = 65_536
RETRY_DELAYS_S = (5.0, 20.0)


class FetchError(RuntimeError):
    """A source could not be requested (refused, network error, timeout)."""


# ---------------------------------------------------------------------------
# Offline checks
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class Report:
    entries: dict[str, dict] = dataclasses.field(default_factory=dict)   # file name -> valid document
    errors: list[str] = dataclasses.field(default_factory=list)
    oks: list[str] = dataclasses.field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def url_problem(url: Any) -> str | None:
    """None when `url` is a well-formed https URL, else the reason it is not."""
    if not isinstance(url, str):
        return "a source must be a string"
    if len(url) > MAX_URL_CHARS:
        return f"a source is longer than {MAX_URL_CHARS} characters"
    if not url.isascii():
        return "a source must be ASCII (percent-encode other characters)"
    if any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F for c in url):
        return "a source contains whitespace or a control character"
    try:
        u = urllib.parse.urlsplit(url)
        port = u.port
    except ValueError:
        return "a source is not a parseable URL"
    if u.scheme != "https":
        return "a source must use https"
    if "@" in u.netloc:
        return "a source must not carry user information"
    host = u.hostname or ""
    if not HOSTNAME.fullmatch(host) or "." not in host or any(not label for label in host.split(".")):
        return "a source must name a dotted host name"
    if port == 0:
        return "a source names port 0"
    return None


def _read_entry(path: Path) -> bytes:
    """The bytes of a regular file, opened without following a symbolic link, within the cap."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise o.ContractError("not a regular file")
        if st.st_size > MAX_ENTRY_BYTES:
            raise o.ContractError(f"file is {st.st_size} bytes; the limit is {MAX_ENTRY_BYTES}")
        chunks, total = [], 0
        while total <= MAX_ENTRY_BYTES:
            chunk = os.read(fd, MAX_ENTRY_BYTES + 1 - total)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        data = b"".join(chunks)
    finally:
        os.close(fd)
    if len(data) > MAX_ENTRY_BYTES:
        raise o.ContractError(f"file is larger than {MAX_ENTRY_BYTES} bytes")
    return data


def _load(path: Path, name: str) -> Any:
    data = _read_entry(path)
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise o.ContractError("not valid UTF-8") from None
    if text.startswith("﻿"):
        raise o.ContractError("byte order mark not allowed")
    try:
        return o.load_yaml_text(text, name)
    except RecursionError:
        raise o.ContractError(f"{name}: YAML nested too deeply") from None


def _today_utc() -> _dt.date:
    return _dt.datetime.now(_dt.timezone.utc).date()


def check_catalog(catalog: Path, today: _dt.date | None = None, login_pattern: str | None = None) -> Report:
    """Run the offline checks over one catalog folder. Never raises on hostile content."""
    rep = Report()
    today = today or _today_utc()
    login = re.compile(login_pattern or o.load_path_policy(REPO)["login_pattern"])
    try:
        st = os.lstat(catalog)
    except OSError as exc:
        rep.errors.append(f"{catalog}: cannot read the catalog folder ({exc.strerror})")
        return rep
    if not stat.S_ISDIR(st.st_mode):
        rep.errors.append(f"{catalog}: the catalog must be a folder, not a link or a file")
        return rep
    names = []
    with os.scandir(catalog) as it:
        for de in it:
            names.append(de.name)
            if len(names) > MAX_FILES:
                rep.errors.append(f"{catalog}: more than {MAX_FILES} files; refusing to check")
                return rep
    ids: dict[str, list[str]] = {}
    for name in sorted(names):
        shown = "catalog/" + name.encode("unicode_escape").decode("ascii")[:120]   # no control bytes in output
        path = catalog / name
        try:
            st = os.lstat(path)
        except OSError as exc:
            rep.errors.append(f"{shown}: cannot read ({exc.strerror})")
            continue
        if stat.S_ISLNK(st.st_mode):
            rep.errors.append(f"{shown}: symbolic links are not allowed in catalog/")
            continue
        if stat.S_ISDIR(st.st_mode):
            rep.errors.append(f"{shown}: folders are not allowed in catalog/")
            continue
        if name in OTHER_FILES:
            if not stat.S_ISREG(st.st_mode):
                rep.errors.append(f"{shown}: not a regular file")
            continue
        if not ENTRY_FILE.fullmatch(name):
            rep.errors.append(f"{shown}: a catalog file must be catalog/<id>.yaml with a lowercase slug id")
            continue
        if not stat.S_ISREG(st.st_mode):
            rep.errors.append(f"{shown}: not a regular file")
            continue
        try:
            doc = _load(path, shown)
        except (o.ContractError, OSError) as exc:
            msg = str(exc) if isinstance(exc, o.ContractError) else (exc.strerror or type(exc).__name__)
            msg = msg.removeprefix(f"{shown}: ")
            rep.errors.append(f"{shown}: {msg[:300]}")
            continue
        errs = o.validate(doc, "catalog")
        if errs:
            rep.errors.extend(f"{shown}: schema: {e}" for e in errs[:20])
            continue
        before = len(rep.errors)
        stem = name[: -len(".yaml")]
        ids.setdefault(doc["id"], []).append(shown)
        if doc["id"] != stem:
            rep.errors.append(f"{shown}: id {doc['id']!r} does not match the file name")
        seen: set[str] = set()
        for src in doc["sources"]:
            why = url_problem(src)
            if why:
                rep.errors.append(f"{shown}: {why}: {src[:200]!r}")
            elif src in seen:
                rep.errors.append(f"{shown}: the source {src[:200]!r} is listed twice")
            seen.add(src)
        if not login.fullmatch(doc["added_by"]):
            rep.errors.append(f"{shown}: added_by must be a GitHub login")
        checked = _dt.date.fromisoformat(doc["status_checked"])
        if checked > today + _dt.timedelta(days=1):
            rep.errors.append(f"{shown}: status_checked {doc['status_checked']} is in the future")
        if doc["status"] in NOTE_REQUIRED and not (doc.get("status_note") or "").strip():
            rep.errors.append(f"{shown}: status {doc['status']} needs a status_note that says why")
        if len(rep.errors) == before:
            rep.entries[name] = doc
            rep.oks.append(f"{shown}: valid ({doc['state']}, {doc['status']}, {len(doc['sources'])} sources)")
    for cid, where in sorted(ids.items()):
        if len(where) > 1:
            rep.errors.append(f"id {cid!r} is used by {len(where)} entries: {', '.join(where)}")
    return rep


# ---------------------------------------------------------------------------
# Online check
# ---------------------------------------------------------------------------

Status = Callable[[str], tuple[int, str | None]]   # url -> (HTTP status, Location header or None)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None     # the 3xx answer itself is the result; urllib raises it as HTTPError


def _public_host(host: str, port: int) -> None:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError, OSError) as exc:
        raise FetchError(f"cannot resolve {host}: {exc}") from None
    for info in infos:
        addr = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not addr.is_global:
            raise FetchError(f"refusing {host}: it resolves to a non-public address")


def http_status(url: str) -> tuple[int, str | None]:
    """GET one https URL without following redirects; return its status and Location."""
    why = url_problem(url)
    if why:
        raise FetchError(why)
    u = urllib.parse.urlsplit(url)
    _public_host(u.hostname or "", u.port or 443)
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with opener.open(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (https checked above)
            resp.read(READ_BYTES)
            return resp.status, resp.headers.get("Location")
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location") if exc.headers else None
        exc.close()
        return exc.code, location
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        raise FetchError(f"could not request {url}: {str(reason)[:200]}") from None


@dataclasses.dataclass(frozen=True)
class Probe:
    url: str
    status: int | None
    detail: str             # Location for a 3xx, the error for a failure, else ""
    ok: bool

    def line(self) -> str:
        code = "---" if self.status is None else str(self.status)
        tail = f" ({self.detail})" if self.detail else ""
        return f"{'ok   ' if self.ok else 'FAIL '} {code} {self.url}{tail}"


def check_online(entries: dict[str, dict], status: Status = http_status,
                 sleep: Callable[[float], None] = time.sleep) -> list[Probe]:
    """Request every distinct source of the given entries; 2xx and 3xx resolve. A 429 or 5xx
    answer is retried after RETRY_DELAYS_S (rate limits and transient outages), and the last
    answer counts."""
    urls = sorted({s for doc in entries.values() for s in doc["sources"]})
    out = []
    for url in urls:
        try:
            code, location = status(url)
            for delay in RETRY_DELAYS_S:
                if code != 429 and code < 500:
                    break
                sleep(delay)
                code, location = status(url)
        except FetchError as exc:
            out.append(Probe(url, None, str(exc)[:300], False))
            continue
        ok = 200 <= code < 400
        detail = f"Location: {location[:200]}" if 300 <= code < 400 and location else ""
        out.append(Probe(url, code, detail, ok))
    return out


def markdown_table(probes: list[Probe], date: _dt.date) -> str:
    lines = [f"Requested on {date.isoformat()} (UTC) by `uv run tools/dev/catalog_check.py --online --markdown`.",
             "", "| HTTP status | URL |", "| --- | --- |"]
    for p in probes:
        code = "error" if p.status is None else str(p.status)
        lines.append(f"| {code} | {p.url} |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None, status: Status = http_status) -> int:
    """Command line. `status` is replaced only by unit tests; the command line always requests live."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--catalog", type=Path, default=REPO / "catalog", help="catalog folder (default: catalog/)")
    ap.add_argument("--online", action="store_true", help="also request every source (2xx/3xx resolves)")
    ap.add_argument("--markdown", action="store_true", help="with --online: print the README table")
    a = ap.parse_args(argv)
    if a.markdown and not a.online:
        ap.error("--markdown needs --online")
    try:
        rep = check_catalog(a.catalog)
        if not a.markdown:
            for line in rep.oks:
                print(f"ok    {line}")
        for line in rep.errors:
            print(f"ERROR {line}", file=sys.stderr if a.markdown else sys.stdout)
        bad = len(rep.errors)
        if a.online:
            probes = check_online(rep.entries, status)
            if a.markdown:
                print(markdown_table(probes, _today_utc()))
            else:
                for p in probes:
                    print(p.line())
            failed = sum(not p.ok for p in probes)
            print(f"ONLINE: {len(probes) - failed} sources resolved, {failed} failed", file=sys.stderr)
            bad += failed
        print(f"CATALOG: {len(rep.entries)} entries valid, {len(rep.errors)} errors", file=sys.stderr)
        return 1 if bad else 0
    except Exception as exc:  # noqa: BLE001 (a one-line message, never a traceback)
        print(f"catalog_check: internal error ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
