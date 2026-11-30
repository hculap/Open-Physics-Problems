"""tools/dev/baselines.py: --verify (check N8), --recompute (diagnostic) and the configuration
converter.

Unit tests replace the network through the `fetch` argument (the cached-response mode): the
stand-in pages are built from the committed baseline files in the table's own markup, never from
a saved copy of the source page. The tests named test_live_* fetch the real pages; without the
network they fail with the fetch error, they never skip."""
from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "problems" / "thomson" / "tests"))
import oppcore as o  # noqa: E402
import thomson_cases as tc  # noqa: E402  (numeric-judge's fixtures, read only)

_spec = importlib.util.spec_from_file_location("opp_dev_baselines", REPO / "tools" / "dev" / "baselines.py")
b = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = b      # dataclasses look their module up
_spec.loader.exec_module(b)

THOMSON = [i for i in o.instances(REPO, "thomson")]
CCD = b.CCD_THOMSON_TABLE


def _quote_cells(quote: str, part: str) -> list[str]:
    text = quote.split(f"{part}: ", 1)[1]
    return text.split(";", 1)[0].split(" | ") if part == "header" else text.split(" | ")


def ccd_page(edit=None, extra_rows: str = "") -> bytes:
    """A stand-in for the CCD Thomson table in its LaTeX2HTML markup, holding the rows the
    committed baselines quote. `edit(n, cells, links)` may change a row before it is rendered."""
    first = o.load_baseline(REPO, THOMSON[0].problem_id)["published"]["quote"]
    head = _quote_cells(first, "header")
    out = ['<HTML><BODY><TABLE CELLPADDING=3 BORDER="1">',
           f'<TR><TD ALIGN="CENTER"><IMG\n WIDTH="22" HEIGHT="17" SRC="img1.png"\n ALT="{head[0]}"></TD>']
    out += [f'<TD ALIGN="CENTER">{h}</TD>' for h in head[1:]] + ["</TR>"]
    for inst in THOMSON:
        n = inst.params["n"]
        cells = _quote_cells(o.load_baseline(REPO, inst.problem_id)["published"]["quote"], "row")
        links = [None, None, None, f"gif/{n}.gif", f"xyz/{n}.xyz"]
        if edit:
            cells, links = edit(n, list(cells), list(links))
            if cells is None:
                continue
        out.append(f'<TR><TD ALIGN="CENTER">{cells[0]}</TD>\n<TD ALIGN="CENTER">{cells[1]}</TD>\n'
                   f'<TD ALIGN="CENTER"><IMG\n WIDTH="35" HEIGHT="34" ALIGN="MIDDLE" BORDER="0"\n SRC="img2.png"\n'
                   f' ALT="{html.escape(cells[2])}"></TD>\n'
                   f'<TD ALIGN="CENTER"><A HREF="{links[3]}">{cells[3]}</A></TD>\n'
                   f'<TD ALIGN="CENTER"><A HREF="{links[4]}">{cells[4]}</TD>\n</TR>')
    out += [extra_rows, "</TABLE></BODY></HTML>"]
    return "\n".join(out).encode("latin-1")


def serving(pages: dict[str, bytes]):
    def fetch(url: str) -> bytes:
        if url not in pages:
            raise b.FetchError(f"HTTP 404 for {url}")
        return pages[url]
    return fetch


def by_id(findings):
    return {f.problem_id: f for f in findings}


# ---------------------------------------------------------------------------
# --verify in cached-response mode
# ---------------------------------------------------------------------------

@pytest.mark.N8
def test_verify_accepts_a_page_that_prints_every_baseline_value():
    findings = b.verify(REPO, ["thomson"], serving({CCD: ccd_page()}))
    assert len(findings) == len(THOMSON) and all(f.ok for f in findings), [f.line() for f in findings]


@pytest.mark.N8
def test_verify_fails_when_one_digit_of_one_value_changes():
    target = THOMSON[4]

    def bump_last_digit(n, cells, links):
        if n == target.params["n"]:
            cells[1] = cells[1][:-1] + str((int(cells[1][-1]) + 1) % 10)
        return cells, links

    findings = by_id(b.verify(REPO, ["thomson"], serving({CCD: ccd_page(bump_last_digit)})))
    bad = findings[target.problem_id]
    value = o.load_baseline(REPO, target.problem_id)["published"]["value"]
    assert not bad.ok and f"the baseline says {value!r}" in bad.message and "the page prints" in bad.message
    assert all(f.ok for pid, f in findings.items() if pid != target.problem_id)


@pytest.mark.N8
def test_verify_fails_on_a_missing_row_and_on_a_duplicated_row():
    gone, twice = THOMSON[0], THOMSON[1]
    page = ccd_page(lambda n, cells, links: (None, None) if n == gone.params["n"] else (cells, links))
    assert by_id(b.verify(REPO, ["thomson"], serving({CCD: page})))[gone.problem_id].message.startswith(
        f"the page has 0 rows for N={gone.params['n']}")
    n = twice.params["n"]
    dup = f'<TR><TD ALIGN="CENTER">{n}</TD>\n<TD ALIGN="CENTER">1.0000000</TD>\n</TR>'
    f = by_id(b.verify(REPO, ["thomson"], serving({CCD: ccd_page(extra_rows=dup)})))[twice.problem_id]
    assert not f.ok and f"the page has 2 rows for N={n}, expected exactly 1" in f.message


@pytest.mark.N8
@pytest.mark.parametrize("error", ["HTTP 503 for " + CCD, "could not fetch " + CCD + ": timed out"],
                         ids=["http-503", "network-error"])
def test_verify_fails_every_baseline_when_the_source_cannot_be_fetched(error, capsys):
    def down(url):
        raise b.FetchError(error)

    findings = b.verify(REPO, ["thomson"], down)
    assert all(not f.ok and f.message == f"fetch failed: {error}" for f in findings)
    assert b.main(["--verify", "--family", "thomson"], fetch=down) == 1
    out = capsys.readouterr().out
    assert f"VERIFY: 0 matched, {len(THOMSON)} failed" in out


@pytest.mark.N8
def test_verify_fails_when_the_row_links_another_configuration_file():
    target = THOMSON[-1]

    def relink(n, cells, links):
        if n == target.params["n"]:
            links[4] = f"xyz/{n + 1}.xyz"
        return cells, links

    f = by_id(b.verify(REPO, ["thomson"], serving({CCD: ccd_page(relink)})))[target.problem_id]
    assert not f.ok and "is not the file the row links" in f.message


@pytest.mark.N8
def test_verify_fails_when_the_quote_no_longer_matches_the_printed_row():
    target = THOMSON[2]

    def regroup(n, cells, links):
        if n == target.params["n"]:
            cells[2] = "$C_{1}$" if cells[2] != "$C_{1}$" else "$T$"
        return cells, links

    f = by_id(b.verify(REPO, ["thomson"], serving({CCD: ccd_page(regroup)})))[target.problem_id]
    assert not f.ok and "the quote does not hold the row as printed today" in f.message


@pytest.mark.N8
@pytest.mark.parametrize("change,expected", [
    (lambda p: p["uncertainty"].update(half_width="5e-8"), "assumed-truncation needs half_width = 1e-7"),
    (lambda p: p.update(decimals=6), "decimals 6 does not match"),
    (lambda p: p.update(retrieved="2999-01-01"), "retrieved 2999-01-01 is in the future"),
    (lambda p: p.update(quote="no value here"), "the quote does not hold the printed value"),
], ids=["half-width", "decimals", "future-date", "quote"])
def test_verify_checks_decimals_basis_date_and_quote(change, expected):
    inst = THOMSON[0]
    base = o.load_baseline(REPO, inst.problem_id)
    change(base["published"])
    errs = b.check_published(inst, base, ccd_page().decode("latin-1"), b._dt.date(2026, 11, 30))
    assert any(expected in e for e in errs), errs


@pytest.mark.N8
def test_http_get_refuses_anything_but_https():
    for url in ("http://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html", "file:///etc/passwd", "ftp://x.y/z"):
        with pytest.raises(b.FetchError, match="refusing to fetch a non-https URL"):
            b.http_get(url)


# ---------------------------------------------------------------------------
# The ccd-thomson-xyz converter
# ---------------------------------------------------------------------------

OCTAHEDRON = (b"           6\nEnergy of minimum      1=        9.9852813742 first found at step 1\n"
              b"LA  1.0000000000  0.0 0\nLA -1.0000000000 0.0 0\nLA 0 1e+00 0\nLA 0 -1E0 0\n"
              b"LA 0 0 0.5\nLA 0 0 -2.5e-1\n\n")


def test_converter_copies_coordinate_text_verbatim_in_file_order():
    payload = b.payload_from_config("ccd-thomson-xyz", OCTAHEDRON, 6)
    assert payload == {"points": [["1.0000000000", "0.0", "0"], ["-1.0000000000", "0.0", "0"], ["0", "1e+00", "0"],
                                  ["0", "-1E0", "0"], ["0", "0", "0.5"], ["0", "0", "-2.5e-1"]]}
    assert b.header_energy(OCTAHEDRON) == "9.9852813742"
    assert b.truncate("9.9852813742", 7) == "9.9852813"


@pytest.mark.parametrize("data,n,message", [
    (OCTAHEDRON, 7, "is not the point count 7"),
    (OCTAHEDRON.replace(b"-2.5e-1", b"-2.5D-1"), 6, "is not a decimal in the schema grammar"),
    (OCTAHEDRON.replace(b"0.5", b"+0.5"), 6, "is not a decimal in the schema grammar"),
    (OCTAHEDRON.replace(b"0.5", b".5"), 6, "is not a decimal in the schema grammar"),
    (OCTAHEDRON.replace(b"0.5", b"0." + b"1" * 200), 6, "is not a decimal in the schema grammar"),
    (OCTAHEDRON.replace(b"LA 0 0 0.5", b"LA 0 0"), 6, "is not '<label> <x> <y> <z>'"),
    (OCTAHEDRON + b"LA 0 0 3\n", 6, "has content after its 6 points"),
    (OCTAHEDRON.replace(b"\n", b"\r\n"), 6, "CR line ends"),
    (OCTAHEDRON.replace(b"Energy", "Énergie".encode()), 6, "not ASCII"),
    (b"6\n\nLA 0 0 1\n", 6, "fewer than the 8 it needs"),
], ids=["wrong-count", "fortran-exponent", "plus-sign", "bare-fraction", "too-long", "missing-coordinate",
        "trailing-point", "crlf", "non-ascii", "truncated"])
def test_converter_refuses_anything_outside_the_format(data, n, message):
    with pytest.raises(b.ConfigError, match=re.escape(message)):
        b.payload_from_config("ccd-thomson-xyz", data, n)


def test_converter_refuses_an_unknown_format():
    with pytest.raises(b.ConfigError, match="unknown configuration format 'xyz'"):
        b.payload_from_config("xyz", OCTAHEDRON, 6)


# ---------------------------------------------------------------------------
# --recompute on a throw-away repository (no network)
# ---------------------------------------------------------------------------

CONFIG_URL = "https://example.invalid/octahedron.xyz"


def _scratch_repo(tmp_path: Path, config: bytes) -> Path:
    repo = tmp_path / "repo"
    fam = repo / "problems" / "thomson"
    (fam / "baselines").mkdir(parents=True)
    for name in ("verifier.py", "schema.json"):
        shutil.copy2(REPO / "problems" / "thomson" / name, fam / name)
    prob = (REPO / "problems" / "thomson" / "problem.yaml").read_text(encoding="utf-8").split("\ninstances:\n")[0]
    (fam / "problem.yaml").write_text(prob + "\ninstances:\n  - id: n-0006\n    params: {n: 6}\n    kind: warmup\n"
                                      "    baseline: baselines/n-0006.yaml\n    state: draft\n", encoding="utf-8")
    (fam / "baselines" / "n-0006.yaml").write_text(
        "published: null\nreference_config:\n"
        f"  source: {CONFIG_URL}\n  sha256: \"sha256:{hashlib.sha256(config).hexdigest()}\"\n"
        "  format: ccd-thomson-xyz\n  redistributed: false\n  path: null\n"
        "recomputed: null\ndiscrepancy_note: null\nversion: 1\n", encoding="utf-8")
    return repo


def _tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def test_recompute_judges_the_held_configuration_and_writes_no_baseline(tmp_path):
    repo, cache = _scratch_repo(tmp_path, OCTAHEDRON), tmp_path / "cache"
    before = _tree(repo)
    [rep] = b.recompute(repo, ["thomson"], fetch=serving({CONFIG_URL: OCTAHEDRON}), cache_dir=cache)
    assert rep["ok"] and rep["outcome"] == "accepted", rep
    assert rep["spec_id"] == o.spec_id(repo, "thomson/n-0006")
    assert rep["config_sha256"] == "sha256:" + hashlib.sha256(OCTAHEDRON).hexdigest()
    lo, hi = tc.closed_form_bracket(*tc.EXACT[6][1])                 # 6*sqrt(2) + 3/2, bracketed exactly
    enc = o.Enclosure.of(rep["score"])
    assert enc.lo <= lo and hi <= enc.hi
    assert _tree(repo) == before, "recompute must write nothing into the repository"
    held = cache / "thomson" / "n-0006" / f"{hashlib.sha256(OCTAHEDRON).hexdigest()}.config"
    assert held.read_bytes() == OCTAHEDRON
    sol = json.loads((held.parent / "reference-solution.json").read_text(encoding="ascii"))
    assert sol["meta"]["derived_from"] == "literature:thomson/n-0006" and sol["payload"]["points"][2][1] == "1e+00"

    def offline(url):
        raise b.FetchError("offline")

    [again] = b.recompute(repo, ["thomson"], fetch=offline, cache_dir=cache)   # served from the hashed cache
    assert again["ok"] and again["score"] == rep["score"]


def test_recompute_refuses_a_configuration_whose_hash_does_not_match(tmp_path):
    repo, cache = _scratch_repo(tmp_path, OCTAHEDRON), tmp_path / "cache"
    tampered = OCTAHEDRON.replace(b"0.5", b"0.25")
    [rep] = b.recompute(repo, ["thomson"], fetch=serving({CONFIG_URL: tampered}), cache_dir=cache)
    assert not rep["ok"] and "outcome" not in rep, "a file with the wrong hash is never judged"
    assert rep["message"] == (f"{CONFIG_URL} has sha256 {hashlib.sha256(tampered).hexdigest()}, "
                              f"the baseline names {hashlib.sha256(OCTAHEDRON).hexdigest()}")
    assert not cache.exists() or not any(cache.rglob("*.config"))
    # a cached copy that no longer matches its name is downloaded again, never trusted
    held = cache / "thomson" / "n-0006" / f"{hashlib.sha256(OCTAHEDRON).hexdigest()}.config"
    held.parent.mkdir(parents=True)
    held.write_bytes(tampered)
    [rep] = b.recompute(repo, ["thomson"], fetch=serving({CONFIG_URL: OCTAHEDRON}), cache_dir=cache)
    assert rep["ok"] and held.read_bytes() == OCTAHEDRON


# ---------------------------------------------------------------------------
# Live: the real pages (network required; a fetch failure fails the test)
# ---------------------------------------------------------------------------

@pytest.mark.N8
@pytest.mark.req("R-E-194")
def test_live_verify_matches_every_published_value(capsys):
    code = b.main(["--verify"])
    out = capsys.readouterr().out
    assert code == 0, out
    expected = [i.problem_id for i in b.baseline_instances(REPO)]
    assert all(f"OK   {pid}: " in out for pid in expected), out
    assert f"VERIFY: {len(expected)} matched, 0 failed" in out


@pytest.fixture(scope="module")
def live_reports(tmp_path_factory):
    cache = tmp_path_factory.mktemp("opp-cache")
    before = _tree(REPO / "problems" / "thomson" / "baselines")
    reports = b.recompute(REPO, ["thomson"], cache_dir=cache)
    return reports, cache, before


@pytest.mark.req("R-A-138")
def test_live_reference_configurations_match_their_hashes_and_pass_the_judge(live_reports):
    reports, _, before = live_reports
    assert [r["problem"] for r in reports] == [i.problem_id for i in THOMSON]
    for r in reports:
        assert r["ok"] and r["outcome"] == "accepted", r
        assert r["spec_id"] == o.spec_id(REPO, r["problem"])
        assert r["meets_published_interval"], f"{r['problem']}: published interval and enclosure do not meet"
    assert _tree(REPO / "problems" / "thomson" / "baselines") == before, "recompute wrote into baselines/"


@pytest.mark.req("R-D-100", "R-D-279")
def test_live_no_tracked_file_holds_reference_coordinates(live_reports):
    _, cache, _ = live_reports
    tokens = set()
    for held in cache.rglob("*.config"):
        for line in held.read_bytes().decode("ascii").split("\n")[2:7]:
            tokens.update(t for t in line.split()[1:] if len(t) >= 10)
    assert len(tokens) >= 5 * len(THOMSON)
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    for path in [p for p in out.decode().split("\0") if p]:
        full = REPO / path
        if full.is_file() and not full.is_symlink():
            text = full.read_bytes().decode("utf-8", errors="replace")
            hits = [t for t in tokens if t in text]
            assert not hits, f"{path} holds coordinates from a reference configuration: {hits[:3]}"


def _page_text(url: str) -> str:
    raw = b.decode_page(b.http_get(url))
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", raw)).split())


@pytest.mark.req("R-D-247")
def test_live_citations_are_the_ones_the_source_pages_give():
    refs = o.load_problem(REPO, "thomson")["references"]
    home = _page_text("https://www-wales.ch.cam.ac.uk/CCD.html")
    table = _page_text(CCD)
    general = next(r for r in refs if r.startswith("The Cambridge Cluster Database, "))
    assert f"a suitable general citation for the CCD is {general}" in home
    paper = next(r for r in refs if r.startswith("David J. Wales and Sidika Ulker, "))
    authors, title = paper.split(", ", 1)
    assert authors in table and title.rstrip(".") in table
    assert CCD in refs[-1] and "Global Minima for the Thomson Problem" in table
