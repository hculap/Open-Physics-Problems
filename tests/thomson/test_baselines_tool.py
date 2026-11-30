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
# --recompute on a throw-away repository (no network)
# ---------------------------------------------------------------------------

# A synthetic configuration in the ccd-thomson-xyz format: the CCD files state no reuse terms, so
# none is stored (the converter's own tests are in test_reference_convert.py).
OCTAHEDRON = (b"           6\nsynthetic test file: the six signed axis vectors, scaled\n"
              b"LA  1.0000000000  0.0 0\nLA -1.0000000000 0.0 0\nLA 0 1e+00 0\nLA 0 -1E0 0\n"
              b"LA 0 0 0.5\nLA 0 0 -2.5e-1\n\n")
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


@pytest.mark.req("R-A-156")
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
    written = (held.parent / "reference-solution.json").read_bytes()
    assert written == b.rc.document_bytes(b.rc.convert("thomson", "ccd-thomson-xyz", OCTAHEDRON))
    assert rep["payload_sha256"] == o.sha256_id(written)
    sol = json.loads(written)
    assert sol["meta"]["derived_from"] == "literature:thomson/n-0006" and sol["payload"]["points"][2][1] == "1e+00"

    def offline(url):
        raise b.FetchError("offline")

    [again] = b.recompute(repo, ["thomson"], fetch=offline, cache_dir=cache)   # served from the hashed cache
    assert again["ok"] and again["score"] == rep["score"]


@pytest.mark.req("R-A-156")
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


RECORDS_REF = "refs/remotes/origin/records"


def _records_reference_docs(pid: str) -> dict[str, dict]:
    """Every reference record of `pid` on the records branch of this clone, by path. Fails (never
    skips) when the clone has no records branch."""
    have = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", "--quiet", RECORDS_REF + "^{commit}"],
                          capture_output=True, text=True, check=False)
    if have.returncode != 0:
        pytest.fail(f"{RECORDS_REF} is not in this clone, so the reference records cannot be read; "
                    "run `git fetch origin records` first")
    folder = f"records/{pid}/reference/"
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", RECORDS_REF, "--", folder],
                           capture_output=True, text=True, check=True).stdout.split()
    out = {}
    for name in names:
        data = subprocess.run(["git", "-C", str(REPO), "show", f"{RECORDS_REF}:{name}"], capture_output=True,
                              check=True).stdout
        out[name] = o.load_untrusted_json(data, 1_000_000)
    return out


@pytest.mark.req("R-B-173", "R-D-191", "R-D-240")
def test_live_recomputed_baselines_are_the_judge_on_the_held_configuration(live_reports):
    """Each Thomson baseline's `recomputed` block is reproduced here: the configuration fetched from
    `reference_config.source` has the SHA-256 that `recomputed.config_sha256` names (recompute
    refuses any other bytes before reading them), the main-branch judge on it gives exactly `lo`
    and `hi` under the current spec_id, the reference record it was copied from is on `records`
    with the same values, and the reference is `current`. The configuration is held only in the
    test's cache, never in the repository (R-D-100 checks the tracked files)."""
    reports, cache, _ = live_reports
    by_pid = {r["problem"]: r for r in reports}
    assert sorted(by_pid) == sorted(i.problem_id for i in THOMSON) and len(THOMSON) == 8
    for inst in THOMSON:
        pid, rep = inst.problem_id, by_pid[inst.problem_id]
        base = o.load_baseline(REPO, pid)
        ref, rec = base["reference_config"], base["recomputed"]
        assert rec is not None, f"{pid}: no recomputed reference"
        assert ref["redistributed"] is False and ref["path"] is None, pid
        assert rec["config_sha256"] == ref["sha256"] == rep["config_sha256"], pid
        held = cache / inst.family / inst.id / f"{o.bare_hex(ref['sha256'])}.config"
        assert "sha256:" + hashlib.sha256(held.read_bytes()).hexdigest() == rec["config_sha256"], pid
        assert rep["ok"] and rep["outcome"] == "accepted", rep
        spec = o.spec_id(REPO, pid)
        assert rep["spec_id"] == rec["spec_id"] == spec, pid
        assert rep["score"] == {"lo": rec["lo"], "hi": rec["hi"]}, (pid, rep["score"], rec)
        docs = _records_reference_docs(pid)
        path = o.reference_record_path(pid, rec["spec_id"], rec["run_id"])
        assert path in docs, f"{pid}: {path} is not on {RECORDS_REF}"
        doc = docs[path]
        assert o.validate(doc, "record") == [], pid
        assert doc["run"]["kind"] == "reference" and doc["run"]["run_id"] == rec["run_id"], pid
        assert doc["spec"]["spec_id"] == spec and doc["result"]["outcome"] == "accepted", pid
        assert doc["reference"]["config_sha256"] == rec["config_sha256"], pid
        assert doc["reference"]["config_source"] == ref["source"], pid
        assert doc["result"]["score"] == rep["score"], pid
        assert o.reference_state(base, spec, list(docs.values())) == (o.Enclosure.of(rec), "current"), pid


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
