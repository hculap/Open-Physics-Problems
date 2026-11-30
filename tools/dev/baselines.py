# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""Baseline provenance for numeric families: create, re-fetch (check N8) and recompute.

    uv run tools/dev/baselines.py --verify [--family F ...]
    uv run tools/dev/baselines.py --recompute [--family F ...] [--instance F/I ...]
    uv run tools/dev/baselines.py --create thomson/n-0282 [...]

--verify (check N8, docs/BUILD_BRIEF.md section 6)
    Re-fetches the source page of every published baseline value of every numeric family (or of
    the families named) and checks, for each one, that the page has exactly one row for the
    instance's N, that the value printed in that row equals `published.value` character for
    character, that `decimals`, the uncertainty basis and its half_width agree (RULES 5.3,
    `oppcore.published_interval`), that `retrieved` is a date not in the future, that the quote
    holds the value and the row as it is printed today, and, where a `reference_config` exists,
    that its source is the coordinate file that row links. It exits 1 on any mismatch or fetch
    failure and 0 only when every value matched. Unit tests replace the network through the
    `fetch` argument of `verify()`; the command line always fetches live.

--recompute (diagnostic only, RULES 5.3 and DECISIONS D-021)
    Downloads each baseline's `reference_config.source` into the git-ignored cache `.opp/`,
    checks its sha256 before reading it, converts it to a solution file with `payload_from_config`
    (coordinates copied verbatim as decimal text, in file order) and runs the main-branch numeric
    judge (`tools/judge_numeric.run_numeric`) on it. It prints the outcome, the enclosure, the
    spec_id and whether the enclosure meets the published interval. It writes nothing into any
    baseline file: `recomputed` is filled only by copying a `reference` record that the `record`
    workflow's reference job writes on `records`. Exit 1 if a download, a hash or a judge run fails.

--create (writes a new baseline file)
    For an instance whose problem.yaml entry names a baseline file that does not exist yet, fetches
    the Cambridge Cluster Database Thomson table, takes the row for N, downloads the coordinate
    file that row links, and writes the baseline from those bytes: value and decimals as printed,
    the quote of the row, the retrieval date (UTC), the configuration's https URL and sha256,
    `redistributed: false`, `path: null`, `recomputed: null`. Nothing is typed by hand.

Every downloaded byte is hostile input: pages and configuration files are size-capped, decoded
strictly and parsed with anchored patterns; a configuration is read only after its hash matched.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as _dt
import hashlib
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from fractions import Fraction
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import judge_numeric as jn  # noqa: E402
import oppcore as o  # noqa: E402

USER_AGENT = "open-physics-problems-baselines/1"
TIMEOUT_S = 60
MAX_DOWNLOAD_BYTES = 5_000_000      # one page or one configuration file
CACHE_DIR = REPO / ".opp" / "baselines"

CCD_THOMSON_TABLE = "https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html"
CCD_THOMSON_SOURCE = "Cambridge Cluster Database, Thomson table"
CCD_THOMSON_TITLE = "Global Minima for the Thomson Problem"
WIKIPEDIA_THOMSON = "https://en.wikipedia.org/wiki/Thomson_problem"

# Configuration formats a baseline's reference_config.format may name.
CCD_XYZ = "ccd-thomson-xyz"

Fetch = Callable[[str], bytes]


class FetchError(RuntimeError):
    """A page or file could not be fetched (network error, non-200 status, size, scheme)."""


class ConfigError(ValueError):
    """A configuration file does not follow its declared format."""


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def http_get(url: str, max_bytes: int = MAX_DOWNLOAD_BYTES) -> bytes:
    """GET an https URL and return its body. Raises FetchError on anything but a 200 response
    of at most max_bytes that stayed on https."""
    if not isinstance(url, str) or not url.startswith("https://"):
        raise FetchError(f"refusing to fetch a non-https URL: {str(url)[:200]!r}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (https checked above)
            final = resp.geturl()
            if not final.startswith("https://"):
                raise FetchError(f"{url} redirected to a non-https URL {final[:200]!r}")
            if resp.status != 200:
                raise FetchError(f"HTTP {resp.status} for {url}")
            data = resp.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} for {url}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"could not fetch {url}: {exc}") from None
    if len(data) > max_bytes:
        raise FetchError(f"{url} is larger than {max_bytes} bytes")
    return data


# ---------------------------------------------------------------------------
# Table pages
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Row:
    cells: tuple[str, ...]          # visible text of each cell; an image cell is its ALT text
    links: tuple[str | None, ...]   # first href in each cell, as printed

    def render(self) -> str:
        return " | ".join(self.cells)


_TR = re.compile(r"<tr\b[^>]*>(.*?)(?=<tr\b|</table\b)", re.I | re.S)
_CELL_START = re.compile(r"<t[dh]\b[^>]*>", re.I)
_IMG_ALT = re.compile(r"<img\b[^>]*?\balt=\"([^\"]*)\"[^>]*>", re.I | re.S)
_HREF = re.compile(r"<a\b[^>]*?\bhref=\"([^\"]*)\"", re.I | re.S)
_TAG = re.compile(r"<[^>]*>", re.S)


def _cell_text(cell: str) -> str:
    text = _IMG_ALT.sub(lambda m: m.group(1), cell)
    text = _TAG.sub("", text)
    return " ".join(html.unescape(text).split())


def parse_rows(page: str) -> list[Row]:
    """Every table row of an HTML page, in page order. Works on closed and unclosed <td>."""
    rows = []
    for tr in _TR.findall(page):
        tr = re.split(r"</tr\s*>", tr, maxsplit=1, flags=re.I)[0]
        pieces = _CELL_START.split(tr)[1:]
        if not pieces:
            continue
        cells, links = [], []
        for piece in pieces:
            piece = re.split(r"</t[dh]\s*>", piece, maxsplit=1, flags=re.I)[0]
            cells.append(_cell_text(piece))
            m = _HREF.search(piece)
            links.append(html.unescape(m.group(1)) if m else None)
        rows.append(Row(tuple(cells), tuple(links)))
    return rows


@dataclasses.dataclass(frozen=True)
class SourceTable:
    url: str
    value_column: int               # cell index of the printed value
    link_column: int | None         # cell index of the configuration link, if the table has one
    header_first_cell: str          # text of the header row's first cell


SOURCES = {
    CCD_THOMSON_TABLE: SourceTable(CCD_THOMSON_TABLE, value_column=1, link_column=4, header_first_cell="$N$"),
    WIKIPEDIA_THOMSON: SourceTable(WIKIPEDIA_THOMSON, value_column=1, link_column=None, header_first_cell="N"),
}


def decode_page(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def rows_for(table: SourceTable, page: str, key: str) -> tuple[Row | None, list[Row]]:
    """The header row and every row whose first cell is exactly `key`."""
    rows = parse_rows(page)
    header = next((r for r in rows if r.cells and r.cells[0] == table.header_first_cell), None)
    return header, [r for r in rows if r.cells and r.cells[0] == key]


# ---------------------------------------------------------------------------
# Configuration files
# ---------------------------------------------------------------------------

_COORD = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]{1,3})?", re.ASCII)  # schema.json grammar
_LABEL = re.compile(r"[A-Za-z][A-Za-z0-9]{0,7}", re.ASCII)
_COUNT = re.compile(r" *([1-9][0-9]{0,6}) *", re.ASCII)
_PRINTABLE = re.compile(r"[\x20-\x7e]*", re.ASCII)
MAX_COORD_CHARS = 120


def payload_from_ccd_xyz(data: bytes, n: int) -> dict:
    """Format `ccd-thomson-xyz`: ASCII, LF line ends; line 1 is the point count (must equal n);
    line 2 is a free comment; then exactly n lines `<label> <x> <y> <z>` separated by spaces;
    then only empty lines. Each coordinate token must already match the family schema's decimal
    grammar and is copied verbatim, never through a float, so the judge reads exactly the
    printed numbers in the file's order (the order fixes the summation order of the enclosure)."""
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise ConfigError(f"configuration larger than {MAX_DOWNLOAD_BYTES} bytes")
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise ConfigError("configuration is not ASCII") from None
    if "\r" in text:
        raise ConfigError("configuration has CR line ends")
    lines = text.split("\n")
    if len(lines) < n + 2:
        raise ConfigError(f"configuration has {len(lines)} lines, fewer than the {n + 2} it needs")
    m = _COUNT.fullmatch(lines[0])
    if not m or int(m.group(1)) != n:
        raise ConfigError(f"first line {lines[0][:40]!r} is not the point count {n}")
    if not _PRINTABLE.fullmatch(lines[1]):
        raise ConfigError("comment line holds non-printable characters")
    points = []
    for k, line in enumerate(lines[2:2 + n], start=3):
        tokens = line.split(" ")
        tokens = [t for t in tokens if t != ""]
        if len(tokens) != 4 or not _LABEL.fullmatch(tokens[0]):
            raise ConfigError(f"line {k} is not '<label> <x> <y> <z>'")
        for t in tokens[1:]:
            if len(t) > MAX_COORD_CHARS or not _COORD.fullmatch(t):
                raise ConfigError(f"line {k}: coordinate {t[:40]!r} is not a decimal in the schema grammar")
        points.append(tokens[1:])
    if any(line.strip(" ") for line in lines[2 + n:]):
        raise ConfigError(f"configuration has content after its {n} points")
    return {"points": points}


CONFIG_FORMATS = {CCD_XYZ: payload_from_ccd_xyz}


def payload_from_config(fmt: str, data: bytes, n: int) -> dict:
    """Convert configuration bytes in a named format to a family payload. The trusted reference
    job can import this so that it judges exactly what this diagnostic judges."""
    try:
        convert = CONFIG_FORMATS[fmt]
    except KeyError:
        raise ConfigError(f"unknown configuration format {str(fmt)[:80]!r}") from None
    return convert(data, n)


def header_energy(data: bytes) -> str | None:
    """The energy a CCD xyz file prints in its comment line ('Energy of minimum 1= <E> ...'), if any."""
    try:
        comment = data.decode("ascii").split("\n")[1]
    except (UnicodeDecodeError, IndexError):
        return None
    m = re.search(r"Energy of minimum +[0-9]+= +([0-9]+\.[0-9]+)(?![0-9])", comment)
    return m.group(1) if m else None


def truncate(value: str, decimals: int) -> str:
    whole, _, frac = value.partition(".")
    return f"{whole}.{frac[:decimals]}" if decimals else whole


# ---------------------------------------------------------------------------
# Instances with baselines
# ---------------------------------------------------------------------------

def numeric_families(repo: Path) -> list[str]:
    return [f for f in o.list_families(repo) if o.load_problem(repo, f)["track"] == "numeric"]


def baseline_instances(repo: Path, families: list[str] | None = None) -> list[o.Instance]:
    out = []
    for fam in families or numeric_families(repo):
        out += [i for i in o.instances(repo, fam) if i.baseline]
    return out


def _row_key(inst: o.Instance) -> str:
    n = inst.params.get("n")
    if type(n) is not int:
        raise o.ContractError(f"{inst.problem_id}: params has no integer n to find its table row")
    return str(n)


# ---------------------------------------------------------------------------
# --verify
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class Finding:
    problem_id: str
    ok: bool
    message: str

    def line(self) -> str:
        return f"{'OK  ' if self.ok else 'FAIL'} {self.problem_id}: {self.message}"


def check_published(inst: o.Instance, base: dict, page: str, today: _dt.date) -> list[str]:
    """Problems with one baseline's published value against the page as fetched now."""
    pub = base["published"]
    table = SOURCES[pub["url"]]
    errs = []
    try:
        o.published_interval(pub, inst.problem["objective"])
    except o.ContractError as exc:
        errs.append(f"published value is inconsistent: {exc}")
    if o.printed_decimals(pub["value"]) != pub["decimals"]:
        errs.append(f"decimals {pub['decimals']} does not count the digits printed in {pub['value']!r}")
    try:
        retrieved = _dt.date.fromisoformat(pub["retrieved"])
        if retrieved > today:
            errs.append(f"retrieved {pub['retrieved']} is in the future")
    except ValueError:
        errs.append(f"retrieved {pub['retrieved']!r} is not a date")
    if not pub["source"].strip():
        errs.append("source is empty")
    header, rows = rows_for(table, page, _row_key(inst))
    if len(rows) != 1:
        errs.append(f"the page has {len(rows)} rows for N={_row_key(inst)}, expected exactly 1")
        return errs
    row = rows[0]
    if len(row.cells) <= table.value_column:
        errs.append(f"the row for N={_row_key(inst)} has no value column")
        return errs
    printed = row.cells[table.value_column]
    if printed != pub["value"]:
        errs.append(f"the page prints {printed!r} for N={_row_key(inst)}, the baseline says {pub['value']!r}")
    quote = pub.get("quote") or ""
    if pub["value"] not in quote:
        errs.append("the quote does not hold the printed value")
    if f"row: {row.render()}" not in quote:
        errs.append(f"the quote does not hold the row as printed today: {row.render()[:200]!r}")
    ref = base.get("reference_config")
    if ref is not None and table.link_column is not None:
        link = row.links[table.link_column] if len(row.links) > table.link_column else None
        linked = urllib.parse.urljoin(pub["url"], link) if link else None
        if linked != ref["source"]:
            errs.append(f"reference_config.source {ref['source']!r} is not the file the row links ({linked!r})")
    return errs


def verify(repo: Path = REPO, families: list[str] | None = None, fetch: Fetch = http_get,
           today: _dt.date | None = None) -> list[Finding]:
    """Check N8 for every published baseline value. `fetch` maps a URL to its body (unit tests
    pass a stand-in); every page is fetched once per call."""
    today = today or _dt.datetime.now(_dt.UTC).date()
    pages: dict[str, str | FetchError] = {}
    findings = []
    for inst in baseline_instances(repo, families):
        pid = inst.problem_id
        try:
            base = o.load_baseline(repo, pid)
        except o.ContractError as exc:
            findings.append(Finding(pid, False, f"baseline does not load: {exc}"))
            continue
        pub = base["published"]
        if pub is None:
            findings.append(Finding(pid, False, "no published value to re-fetch"))
            continue
        if pub["url"] not in SOURCES:
            findings.append(Finding(pid, False, f"no table parser for {pub['url']!r}"))
            continue
        if pub["url"] not in pages:
            try:
                pages[pub["url"]] = decode_page(fetch(pub["url"]))
            except FetchError as exc:
                pages[pub["url"]] = exc
        page = pages[pub["url"]]
        if isinstance(page, FetchError):
            findings.append(Finding(pid, False, f"fetch failed: {page}"))
            continue
        try:
            errs = check_published(inst, base, page, today)
        except o.ContractError as exc:
            errs = [str(exc)]
        if errs:
            findings.append(Finding(pid, False, "; ".join(errs)))
        else:
            findings.append(Finding(pid, True, f"{pub['value']} ({pub['decimals']} decimals, "
                                               f"{pub['uncertainty']['basis']} ±{pub['uncertainty']['half_width']}, "
                                               f"retrieved {pub['retrieved']}) matches {pub['url']}"))
    if not findings:
        findings.append(Finding("-", False, "no baseline found"))
    return findings


# ---------------------------------------------------------------------------
# --recompute
# ---------------------------------------------------------------------------

def _hex(sha: str) -> str:
    return o.bare_hex(sha)


def held_configuration(inst: o.Instance, ref: dict, fetch: Fetch, cache_dir: Path) -> Path:
    """The cached configuration file for a reference_config, downloaded if needed. The file is
    written only after its sha256 matched, and a cached copy is re-hashed before use."""
    want = _hex(ref["sha256"])
    folder = cache_dir / inst.family / inst.id
    path = folder / f"{want}.config"
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == want:
        return path
    data = fetch(ref["source"])
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise ConfigError(f"{ref['source']} has sha256 {got}, the baseline names {want}")
    folder.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def reference_solution(inst: o.Instance, ref: dict, data: bytes) -> dict:
    return {
        "problem": inst.problem_id,
        "payload": payload_from_config(ref["format"], data, inst.params["n"]),
        "claimed_score": None,
        "meta": {
            "agent": "tools/dev/baselines.py --recompute",
            "model": "none",
            "human_role": "none",
            "method": f"reference configuration {ref['source']} ({ref['format']}), coordinates copied verbatim",
            "derived_from": f"literature:{inst.problem_id}",
            "notes": "local diagnostic; not a submission and not a record",
        },
    }


def recompute(repo: Path = REPO, families: list[str] | None = None, problem_ids: list[str] | None = None,
              fetch: Fetch = http_get,
              cache_dir: Path = CACHE_DIR) -> list[dict]:
    """Judge each baseline's reference configuration locally. Returns one report per instance."""
    reports = []
    for inst in baseline_instances(repo, families):
        pid = inst.problem_id
        if problem_ids and pid not in problem_ids:
            continue
        base = o.load_baseline(repo, pid)
        ref = base.get("reference_config")
        rep = {"problem": pid, "ok": False}
        reports.append(rep)
        if ref is None:
            rep["message"] = "no reference_config"
            continue
        rep["config_sha256"] = ref["sha256"]
        try:
            path = held_configuration(inst, ref, fetch, cache_dir)
            doc = reference_solution(inst, ref, path.read_bytes())
        except (FetchError, ConfigError) as exc:
            rep["message"] = str(exc)
            continue
        sol = path.parent / "reference-solution.json"
        sol.write_text(json.dumps(doc, indent=1, ensure_ascii=True) + "\n", encoding="ascii")
        out = jn.run_numeric(repo, pid, sol, "audit")
        rep.update({"outcome": out["outcome"], "code": out.get("code"), "reason": out.get("reason"),
                    "score": out.get("score"), "spec_id": out["spec_id"], "env_id": out["env_id"],
                    "seconds": out["seconds"]})
        if out["outcome"] != "accepted":
            rep["message"] = f"judge outcome {out['outcome']} ({out.get('code')}): {out.get('reason')}"
            continue
        enc = o.Enclosure.of(out["score"])
        pub = base["published"]
        if pub is not None:
            interval = o.published_interval(pub, inst.problem["objective"])
            rep["published_interval"] = {"lo": o.fraction_to_decimal(interval.lo, 30, "down"),
                                         "hi": o.fraction_to_decimal(interval.hi, 30, "up")}
            rep["meets_published_interval"] = o.overlaps(interval, enc)
        rep["ok"] = True
        rep["message"] = "accepted"
    return reports


# ---------------------------------------------------------------------------
# --create
# ---------------------------------------------------------------------------

NOTES_TEMPLATE = (
    "The table states no error bound. Its {decimals}-decimal values are read as truncated toward zero "
    "(assumed-truncation, half_width 10^-{decimals}); the evidence is in problems/thomson/README.md, "
    "'Uncertainty basis'.{header} recomputed stays null until the record workflow's reference job "
    "writes a reference record for the current spec_id and a maintainer copies it here (RULES 5.3)."
)


def _yaml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def create_baseline_text(inst: o.Instance, fetch: Fetch = http_get, today: _dt.date | None = None) -> str:
    """The text of a new CCD Thomson baseline file for `inst`, built only from fetched bytes."""
    today = today or _dt.datetime.now(_dt.UTC).date()
    table = SOURCES[CCD_THOMSON_TABLE]
    n = inst.params.get("n")
    page = decode_page(fetch(CCD_THOMSON_TABLE))
    header, rows = rows_for(table, page, _row_key(inst))
    if len(rows) != 1 or header is None:
        raise o.ContractError(f"{inst.problem_id}: the table has {len(rows)} rows for N={n} (header found: "
                              f"{header is not None})")
    row = rows[0]
    value = row.cells[table.value_column]
    decimals = o.printed_decimals(value)
    link = row.links[table.link_column]
    config_url = urllib.parse.urljoin(CCD_THOMSON_TABLE, link or "")
    if not link or not config_url.startswith("https://") or not config_url.endswith(f"/xyz/{n}.xyz"):
        raise o.ContractError(f"{inst.problem_id}: the row links {link!r}, not the coordinate file for N={n}")
    data = fetch(config_url)
    payload_from_ccd_xyz(data, n)                       # the file must be a valid N-point configuration
    longer = header_energy(data)
    if longer is not None and truncate(longer, decimals) != value:
        raise o.ContractError(f"{inst.problem_id}: the file header prints {longer}, which does not truncate "
                              f"to the table value {value}; assumed-truncation does not hold here")
    comment = data.decode("ascii").split("\n")[1].strip()
    header_note = f" The configuration file's comment line prints '{comment}'." if longer is not None else ""
    notes = NOTES_TEMPLATE.format(decimals=decimals, header=header_note)
    quote = (f"Table '{CCD_THOMSON_TITLE}' (David J. Wales and Sidika Ulker), header: {header.render()}; "
             f"row: {row.render()}")
    sha = hashlib.sha256(data).hexdigest()
    text = "\n".join([
        f"# Baseline for {inst.problem_id}, written by tools/dev/baselines.py --create from the fetched table",
        "# row and coordinate file. Check it with: uv run tools/dev/baselines.py --verify",
        "published:",
        f"  value: {_yaml_str(value)}",
        f"  decimals: {decimals}",
        "  uncertainty:",
        "    basis: assumed-truncation   # the table states no error bound; see notes",
        f"    half_width: \"1e-{decimals}\"" if decimals else "    half_width: \"1\"",
        f"  source: {_yaml_str(CCD_THOMSON_SOURCE)}",
        f"  url: {CCD_THOMSON_TABLE}",
        f"  retrieved: {today.isoformat()}         # UTC date of the fetch",
        f"  quote: {_yaml_str(quote)}",
        "reference_config:                # never committed: the table states no reuse terms (human gate 5)",
        f"  source: {config_url}",
        f"  sha256: \"sha256:{sha}\"",
        f"  format: {CCD_XYZ}",
        "  redistributed: false",
        "  path: null",
        "recomputed: null                 # copied from a reference record on records (Phase 6), never typed",
        "discrepancy_note: null",
        f"notes: {_yaml_str(notes)}",
        "version: 1",
        "",
    ])
    doc = o.load_yaml_text(text, inst.baseline)
    errs = o.validate(doc, "baseline")
    if errs:
        raise o.ContractError(f"{inst.problem_id}: generated baseline does not validate: {errs[:3]}")
    if doc["published"]["value"] != value or o.dec(doc["published"]["uncertainty"]["half_width"]) != Fraction(1, 10 ** decimals):
        raise o.ContractError(f"{inst.problem_id}: generated baseline does not round-trip")
    return text


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None, fetch: Fetch = http_get) -> int:
    """Command line. `fetch` is replaced only by unit tests; the command line always fetches live."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true", help="re-fetch every published value (check N8)")
    mode.add_argument("--recompute", action="store_true", help="judge each reference configuration (diagnostic)")
    mode.add_argument("--create", nargs="+", metavar="FAMILY/INSTANCE", help="write new CCD Thomson baselines")
    ap.add_argument("--family", action="append", help="limit to these families (default: every numeric family)")
    ap.add_argument("--instance", action="append", help="--recompute: limit to these problem ids")
    a = ap.parse_args(argv)
    try:
        if a.verify:
            findings = verify(REPO, a.family, fetch)
            for f in findings:
                print(f.line())
            bad = sum(not f.ok for f in findings)
            print(f"VERIFY: {len(findings) - bad} matched, {bad} failed")
            return 1 if bad else 0
        if a.recompute:
            reports = recompute(REPO, a.family, a.instance, fetch)
            for r in reports:
                print(json.dumps(r, sort_keys=True))
            bad = sum(not r["ok"] for r in reports)
            print(f"RECOMPUTE (diagnostic, local; writes nothing): {len(reports) - bad} accepted, {bad} failed")
            return 1 if bad or not reports else 0
        for pid in a.create:
            inst = o.get_instance(REPO, pid)
            if not inst.baseline:
                raise o.ContractError(f"{pid} names no baseline file in problem.yaml")
            target = o.problem_dir(REPO, inst.family) / inst.baseline
            if target.exists():
                raise o.ContractError(f"{target.relative_to(REPO)} exists; --create never overwrites")
            text = create_baseline_text(inst, fetch)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            print(f"wrote {target.relative_to(REPO)}")
        return 0
    except (o.ContractError, FetchError, ConfigError) as exc:
        print(f"baselines: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
