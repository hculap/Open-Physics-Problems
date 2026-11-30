"""Site test inputs: the Step 0 fixture main plus a synthetic overlay, and a hand-built index.

Everything here is synthetic test data, not science: the families `fixture-*`, their values,
logins, sources (`https://example.invalid/...`) and run URLs are invented to exercise the
renderer. Nothing is a real problem, value or citation. The self-test family and its results
come from tests/fixtures/step0 (their scores are Step 0 fixture numbers, README there).

    make_repos(tmp) -> (main_dir, records_dir, main_sha, records_sha)
        step0 `repos.make_repos(tmp, "v1")`, then one commit that adds the overlay to main.
    make_index(main_dir, main_sha, records_sha) -> {name: bytes}
        problems.json, leaderboard.json, feed.xml, pending.json (schema-valid; see test_fixture_index.py).
    scale(main_dir, index_dir, families, per_family) adds synthetic families (S1 timing only).

The index is built by hand from oppcore primitives (spec_id, policy_id, published_interval),
never by tools/build_index.py; only feed.xml is written by build_index's own Atom writer from
the hand-built events, because Atom is the one frozen feed format (CONF-12). The chained build
from real records is tests/site/test_chain.py. `uv run tests/site/fixture_data.py` rewrites
tests/site/data/.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STEP0 = REPO / "tests" / "fixtures" / "step0"
DATA = HERE / "data"
for p in (REPO / "tools", STEP0):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_index  # noqa: E402  (only its Atom writer, for the one frozen feed format)
import oppcore as o  # noqa: E402
import repos  # noqa: E402  (tests/fixtures/step0/repos.py)

SLUG = "opp-fixture/site"
OVERLAY_COMMITTED = "2026-11-20T12:00:00Z"
RUN_URL = "https://github.com/opp-fixture/site/actions/runs/{n}/attempts/1"
STEP0_RUN_URL = "https://github.com/opp-fixture/step0/actions/runs/{n}/attempts/1"
SOURCE = "https://example.invalid/site-fixture/"

AGENTS_MD = ("# Agent protocol (site test fixture)\r\n\r\n"
             "Synthetic AGENTS.md for the site tests – the real file is written by the docs slice.  \n"
             "Trailing spaces, a CRLF line and a non-ASCII dash check that join.txt is copied byte for byte.\n")

# A snapshot of contracts/path-policy.yaml with its track switches fixed (build_site reads only
# `tracks`; build_index needs the whole policy for the chained build in test_chain.py). It is a
# file of its own, not read from contracts/ at import, so an edit to the live policy never moves
# the fixture main_sha and leaves tests/site/data/ stale.
PATH_POLICY = (HERE / "path-policy.yaml").read_text(encoding="utf-8")

VERIFIER = """# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "mpmath==1.3.0",
# ]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
\"\"\"Site test fixture verifier stub for {family}. Never executed: only its bytes are hashed.\"\"\"
import sys


def verify(params: dict, payload: dict) -> dict:
    raise RuntimeError("site test fixture stub: not a verifier")


if __name__ == "__main__":
    sys.exit(2)
"""

SCHEMA = json.dumps({"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
                     "additionalProperties": False, "required": ["points"],
                     "properties": {"points": {"type": "array", "items": {"type": "string",
                                    "pattern": "^-?(0|[1-9][0-9]*)(\\.[0-9]+)?(?![\\s\\S])"}}}},
                    indent=2, sort_keys=True) + "\n"

ALPHA_STATEMENT = """# Site fixture alpha

Synthetic statement for the site tests. **Not a physics problem**; every value on this page is a fixture number.

Math stays TeX: $a_i * b_j$ and \\(x_k^2\\) inline, and a display block:

$$
E = \\sum_{i<j} \\frac{1}{|u_i - u_j|}
$$

Hostile input is shown as text: <script>alert("x")</script> and <b>bold</b>.
A [script link](javascript:alert(1)), a [plain http link](http://example.invalid/insecure),
an ![remote image](https://example.invalid/pixel.png) and a [relative link](verifier.py).
A [fragment link](#statement) and a [secure link](https://example.invalid/site-fixture/alpha).

| column | value |
| --- | --- |
| a | 1 |

    code with $dollar$ signs is code
"""

FAMILIES = {
    "fixture-alpha": {
        "title": "Site fixture alpha (synthetic record family)", "kind": "record", "track": "numeric",
        "objective": "minimize", "fields": ["classical-mechanics", "statistical-physics"], "source": "community",
        "difficulty": 2, "state": "reviewed", "issue": 42,
        "prize": {"title": "Synthetic fixture prize", "url": SOURCE + "prize"},
        "instances": [("a-0001", "record", "a-0001", None), ("a-0002", "record", "a-0002", None),
                      ("a-0003", "warmup", None, None), ("a-0004", "record", "a-0004", None),
                      ("a-0005", "record", None, "draft"), ("a-0006", "record", "a-0006", None)],
        "starter": {"starter/example.json": b'{"points": ["1"]}\n',
                    "starter/draw.py": b"# synthetic starter script for the site tests\nprint('fixture')\n",
                    "starter/a-0004-reference.txt": b"synthetic reference configuration that may not be redistributed\n",
                    "starter/.hidden": b"hidden files never enter a bundle\n"},
    },
    "fixture-beta": {
        "title": "Site fixture beta (synthetic formal family)", "kind": "formalize", "track": "formal",
        "objective": "satisfy", "fields": ["mathematical-physics"], "source": "physlib",
        "difficulty": 3, "state": "published", "issue": None, "prize": None,
        "starter": {"starter/Solution.lean": b"-- synthetic starter for the site tests\n"},
    },
    "fixture-delta": {
        "title": "Site fixture delta (synthetic object family)", "kind": "object", "track": "numeric",
        "objective": "satisfy", "fields": ["quantum-information"], "source": "published-list",
        "difficulty": 4, "state": "published", "issue": 7, "prize": None,
        "instances": [("d-0001", "object", None, None)], "starter": {},
    },
    "fixture-gamma": {
        "title": "Site fixture gamma (synthetic draft family)", "kind": "record", "track": "numeric",
        "objective": "minimize", "fields": ["cosmology"], "source": "ccd",
        "difficulty": 1, "state": "draft", "issue": None, "prize": None,
        "instances": [("g-0001", "record", None, None)], "starter": {},
    },
}

CATALOG = {
    "fixture-cat-open": ("published", "Site fixture catalog entry (published)"),
    "fixture-cat-reviewed": ("reviewed", "Site fixture catalog entry (reviewed)"),
    "fixture-cat-draft": ("draft", "Site fixture catalog entry (draft)"),
}

FORMAL_ENV = {
    "formal/lean-toolchain": b"leanprover/lean4:v0.0.0-site-fixture\n",
    "formal/lake-manifest.json": b'{"packages": [], "version": "site-fixture"}\n',
    "formal/lakefile.toml": b'name = "site-fixture"\n',
    # a theorem-holes-only template: the bundle builds each family's configuration from it (D-039(f))
    "formal/comparator.json": b'{"challenge_module": "Challenge", "solution_module": "Solution", '
                              b'"theorem_names": ["SiteFixture.template"], "permitted_axioms": []}\n',
}


def _yaml_list(items: list[str]) -> str:
    return "[" + ", ".join(items) + "]"


# a published fixture family or entry carries the record of who published it (RULES 1.3, D-040 b)
PUBLISHED_BY_LINES = ["published_by:", "  login: opp-maintainer", "  decision: D-040", "  read_by_person: false",
                      "  agent_check: docs/build/evidence/content-check/fixture.yaml"]


def without_published_by(text: str) -> str:
    """A published fixture problem.yaml or catalog entry without its `published_by` block, for a
    test that writes its own (or turns the item back into a draft)."""
    assert "\n".join(PUBLISHED_BY_LINES) + "\n" in text, "a published fixture carries its record"
    return text.replace("\n".join(PUBLISHED_BY_LINES) + "\n", "")


def as_draft(text: str) -> str:
    """A published fixture problem.yaml or catalog entry turned back into a draft, which carries no
    `published_by` (RULES 1.3)."""
    return without_published_by(text).replace("state: published", "state: draft")


def problem_yaml(fid: str, spec: dict) -> str:
    lines = [f"# Site test fixture (tests/site/fixture_data.py): synthetic, not a physics problem.",
             f"id: {fid}", f'title: "{spec["title"]}"', f"kind: {spec['kind']}", f"track: {spec['track']}",
             f"objective: {spec['objective']}"]
    if spec["track"] == "numeric":
        lines.append("assurance: certified")
    lines += [f"fields: {_yaml_list(spec['fields'])}", f"source: {spec['source']}",
              f"difficulty: {spec['difficulty']}", f"state: {spec['state']}", "scientific_status: open",
              'status_checked: "2026-11-20"', "version: 1"]
    if spec["state"] == "published":
        lines += PUBLISHED_BY_LINES
    if spec["track"] == "numeric":
        lines += ["verifier:", "  entry: verifier.py", "  time_limit_s: 60", "  max_solution_bytes: 100000",
                  '  python: "3.12.8"', "comparison:", '  min_improvement: "0.001"']
    else:
        lines += ["formal:", "  theorem: SiteFixture.beta", "  time_limit_s: 600", "  max_solution_bytes: 100000",
                  "  permitted_axioms: [propext, Quot.sound, Classical.choice]",
                  "statement:", "  version: 1", "  review: provisional"]
    lines += ["proposer: fixture-proposer", "verifier_author: fixture-verifier" if spec["track"] == "numeric"
              else "verifier_author: null", "reviewers: []", "references:",
              f'  - "Synthetic site test source, not a scientific reference: {SOURCE}{fid} (fixture)."',
              '  - "A reference with no link at all."']
    if spec["prize"]:
        lines += ["prize:", f'  title: "{spec["prize"]["title"]}"', f'  url: "{spec["prize"]["url"]}"']
    else:
        lines.append("prize: null")
    lines += ["license: CC-BY-4.0", f"issue: {spec['issue'] if spec['issue'] else 'null'}"]
    if spec["track"] == "numeric":
        lines.append("instances:")
        for iid, kind, base, state in spec["instances"]:
            lines += [f"  - id: {iid}", f"    params: {{n: {int(iid[-4:])}}}", f"    kind: {kind}"]
            if base:
                lines.append(f"    baseline: baselines/{base}.yaml")
            if state:
                lines.append(f"    state: {state}")
    return "\n".join(lines) + "\n"


def baseline_yaml(published: dict | None, config: dict | None, recomputed: dict | None, note: str | None) -> str:
    doc = {"published": published, "reference_config": config, "recomputed": recomputed,
           "discrepancy_note": note, "notes": "Site test fixture: synthetic values, not science.", "version": 1}
    return "# Site test fixture baseline: synthetic values.\n" + json.dumps(doc, indent=2, sort_keys=True) + "\n"


def published_block(value: str, decimals: int, half: str, fid: str, iid: str) -> dict:
    return {"value": value, "decimals": decimals, "uncertainty": {"basis": "assumed-rounding", "half_width": half},
            "source": f"Synthetic fixture source for {fid}/{iid} (not a publication)",
            "url": f"{SOURCE}{fid}/{iid}", "retrieved": "2026-11-20", "quote": "synthetic fixture text"}


def write_overlay(main: Path) -> None:
    """Write the overlay into a copy of the step0 main tree (deterministic)."""
    files: dict[str, bytes] = {"AGENTS.md": AGENTS_MD.encode("utf-8"),
                               "contracts/path-policy.yaml": PATH_POLICY.encode(), **FORMAL_ENV}
    for fid, spec in FAMILIES.items():
        base = f"problems/{fid}/"
        files[base + "problem.yaml"] = problem_yaml(fid, spec).encode()
        files[base + "statement.md"] = (ALPHA_STATEMENT if fid == "fixture-alpha" else
                                        f"# {spec['title']}\n\nSynthetic statement for the site tests. "
                                        "Not a physics problem.\n").encode()
        if spec["state"] != "draft":
            if spec["track"] == "numeric":
                files[base + "verifier.py"] = VERIFIER.format(family=fid).encode()
                files[base + "schema.json"] = SCHEMA.encode()
            else:
                files[base + "Challenge.lean"] = b"-- synthetic Challenge.lean for the site tests\ntheorem SiteFixture.beta : True := trivial\n"
        for rel, data in spec["starter"].items():
            files[base + rel] = data
    for cid, (state, title) in CATALOG.items():
        files[f"catalog/{cid}.yaml"] = (
            f"# Site test fixture catalog entry: synthetic.\nid: {cid}\ntitle: \"{title}\"\nkind: unverifiable\n"
            f"fields: [quantum-mechanics]\nsource_kind: community\nstate: {state}\nstatus: claimed-resolution\n"
            + ("\n".join(PUBLISHED_BY_LINES) + "\n" if state == "published" else "") +
            f"status_note: \"Synthetic status note.\"\nsummary: \"Synthetic catalog summary for the site tests.\"\n"
            f"sources: [\"{SOURCE}{cid}\"]\nverifiable_slice: \"Synthetic verifiable slice: check a finite case.\"\n"
            f"status_checked: \"2026-11-20\"\nadded_by: fixture-curator\nprize: null\n").encode()
    for rel, data in files.items():
        dest = main / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    # Baselines need the current spec ids (spec_id does not hash baselines, RULES 2.3).
    specs = {pid: o.spec_id(main, pid) for pid in ("fixture-alpha/a-0001", "fixture-alpha/a-0002",
                                                    "fixture-alpha/a-0004", "fixture-alpha/a-0006")}
    bdir = main / "problems/fixture-alpha/baselines"
    bdir.mkdir(parents=True, exist_ok=True)
    cfg1 = b"synthetic reference configuration a-0001 (redistributable)\n"
    (bdir / "a-0001-config.txt").write_bytes(cfg1)
    cfg4 = FAMILIES["fixture-alpha"]["starter"]["starter/a-0004-reference.txt"]
    cfg = lambda data, iid, redist: {"source": f"{SOURCE}{iid}-config.txt", "sha256": o.sha256_id(data),  # noqa: E731
                                     "format": "synthetic", "redistributed": redist,
                                     "path": f"problems/fixture-alpha/baselines/{iid}-config.txt" if redist else None}
    rec = lambda pid, lo, hi, run, data: {"lo": lo, "hi": hi, "spec_id": specs[pid], "run_id": run,  # noqa: E731
                                          "config_sha256": o.sha256_id(data)}
    (bdir / "a-0001.yaml").write_text(baseline_yaml(
        published_block("12.345", 3, "0.0005", "fixture-alpha", "a-0001"), cfg(cfg1, "a-0001", True),
        rec("fixture-alpha/a-0001", "12.3446", "12.3447", "gh-9001-1", cfg1), None))
    (bdir / "a-0002.yaml").write_text(baseline_yaml(
        published_block("20.50", 2, "0.005", "fixture-alpha", "a-0002"), cfg(cfg1, "a-0002", True),
        {**rec("fixture-alpha/a-0001", "20.501", "20.502", "gh-9002-1", cfg1),
         "spec_id": "sha256:" + "0" * 64}, None))
    (bdir / "a-0004.yaml").write_text(baseline_yaml(
        published_block("30.00", 2, "0.005", "fixture-alpha", "a-0004"), cfg(cfg4, "a-0004", False),
        rec("fixture-alpha/a-0004", "29.900", "29.901", "gh-9004-1", cfg4), None))
    (bdir / "a-0006.yaml").write_text(baseline_yaml(None, cfg(cfg1, "a-0006", True), None, None))


def sub(login: str, pid: str) -> str:
    return o.sha256_id(f"site fixture submission {login} {pid}".encode())


def sol_path(pid: str, login: str, date: str, sha: str) -> str:
    fam, inst = pid.split("/")
    return f"problems/{fam}/solutions/{inst}/{login}/{date}-{o.bare_hex(sha)[:7]}.json"


def write_decisions(main: Path) -> None:
    alice, erin = sub("alice", "fixture-alpha/a-0001"), sub("erin", "fixture-alpha/a-0001")
    docs = {
        f"decisions/fixture-alpha/a-0001/{o.bare_hex(alice)}.yaml": {
            "problem": "fixture-alpha/a-0001", "submission_sha256": alice,
            "entries": [{"kind": "literature-confirmed", "date": "2026-11-15", "reviewer": "fixture-reviewer",
                         "reason": "Synthetic literature check for the site tests.", "path": None}]},
        f"decisions/fixture-alpha/a-0001/{o.bare_hex(erin)}.yaml": {
            "problem": "fixture-alpha/a-0001", "submission_sha256": erin,
            "entries": [{"kind": "revocation", "date": "2026-11-16", "reviewer": "fixture-maintainer",
                         "reason": "Synthetic revocation for the site tests.", "path": None}]},
        "decisions/fixture-delta/d-0001/instance.yaml": {
            "problem": "fixture-delta/d-0001", "submission_sha256": None,
            "entries": [{"kind": "resolved", "date": "2026-11-17", "reviewer": "fixture-domain-reviewer",
                         "reason": "Synthetic resolution for the site tests."}]},
    }
    for rel, doc in docs.items():
        dest = main / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("# Site test fixture decision: synthetic.\n" + json.dumps(doc, indent=2) + "\n")


def make_repos(tmp: Path) -> tuple[Path, Path, str, str]:
    main, records, _sha, records_sha = repos.make_repos(Path(tmp), "v1")
    write_overlay(main)
    write_decisions(main)
    repos.git(main, "add", "-A")
    repos.git(main, "commit", "-q", "--no-verify", "-m", "test: add the site fixture overlay", when=OVERLAY_COMMITTED)
    main_sha = repos.git(main, "rev-parse", "HEAD").decode().strip()
    return main, records, main_sha, records_sha


def plain_copy(main: Path, dst: Path) -> Path:
    """The same tree without .git (build_site then skips the HEAD check)."""
    shutil.copytree(main, dst, ignore=shutil.ignore_patterns(".git"))
    return dst


# ---------------------------------------------------------------------------
# The index
# ---------------------------------------------------------------------------

def claims(valid=True, record=False, literature="none", formalized="none", resolved=False) -> dict:
    return {"valid": valid, "platform_record": record, "literature": literature, "formalized": formalized,
            "resolved": resolved}


def ev(spec: str, run: int, kind="record", outcome="accepted", score=None, code=None, current=True, url=RUN_URL):
    return {"spec_id": spec, "run_id": f"gh-{run}-1", "kind": kind, "outcome": outcome, "score": score,
            "url": url.format(n=run), "current_spec": current, "code": code}


def result(pid, login, pr, first_seen, status, score, cl, evals, sets=False, holds=False, audit=None, dup=None,
           derived=None, sha=None, path=None, basis="check-run", agent="fixture-agent", model="fixture-model"):
    sha = sha or sub(login, pid)
    return {"path": path or sol_path(pid, login, first_seen[:10], sha), "submission_sha256": sha, "login": login,
            "pr": pr, "first_seen": first_seen, "first_seen_basis": basis, "status": status,
            "in_effect": status == "in-effect", "score": score, "sets_record": sets, "holds_record": holds,
            "claims": cl, "audit_flag": audit, "duplicate_of": dup, "derived_from": derived,
            "meta": {"agent": agent, "model": model, "human_role": "none"}, "evaluations": evals}


def S(lo: str, hi: str) -> dict:
    return {"lo": lo, "hi": hi}


def record_of(r: dict, provisional=False) -> dict:
    return {"score": r["score"], "login": r["login"], "first_seen": r["first_seen"], "provisional": provisional,
            "claims": r["claims"], "submission_sha256": r["submission_sha256"], "path": r["path"]}


def history(seq, kind, r=None, score=None, reason=None, decision=None) -> dict:
    return {"seq": seq, "kind": kind, "login": r["login"] if r else None, "path": r["path"] if r else None,
            "submission_sha256": r["submission_sha256"] if r else None,
            "score": score if score is not None else (r["score"] if r else None),
            "first_seen": r["first_seen"] if r else None, "reason": reason, "decision": decision}


def lb_baseline(main: Path, pid: str, state: str) -> dict | None:
    b = o.load_baseline(main, pid)
    if b is None:
        return None
    pub = b["published"]
    iv = o.published_interval(pub) if pub else None
    return {"published": pub, "published_interval": {"lo": o.fraction_to_decimal(iv.lo, 6),
                                                       "hi": o.fraction_to_decimal(iv.hi, 6, "up")} if iv else None,
            "recomputed": {"lo": b["recomputed"]["lo"], "hi": b["recomputed"]["hi"]} if b["recomputed"] else None,
            "reference_state": state, "discrepancy_note": b["discrepancy_note"]}


def instance(main: Path, pid: str, kind: str, results: list, record=None, hist=(), pending=(), base_state=None,
             selftest=False) -> dict:
    d = {"id": pid, "family": pid.split("/")[0], "kind": kind, "spec_id": o.spec_id(main, pid),
         "policy_id": o.policy_id(main, pid) if kind != "formalize" else None,
         "baseline": lb_baseline(main, pid, base_state) if base_state else None, "record": record,
         "history": list(hist), "pending": list(pending),
         "pending_reverification": [{"path": r["path"], "submission_sha256": r["submission_sha256"],
                                     "login": r["login"]} for r in results if r["status"] == "pending-reverification"],
         "results": results,
         "awaiting_record": [{"path": r["path"], "submission_sha256": r["submission_sha256"], "login": r["login"]}
                             for r in results if r["status"] == "awaiting-record"]}
    if selftest:
        d["selftest"] = True
    return d


def _alpha(main: Path) -> list[dict]:
    a1 = "fixture-alpha/a-0001"
    s1 = o.spec_id(main, a1)
    old = "sha256:" + "1" * 64
    alice = result(a1, "alice", 21, "2026-11-12T10:00:00Z", "in-effect", S("12.3000", "12.3001"),
                   claims(record=True, literature="confirmed"), [ev(s1, 5001, score=S("12.3000", "12.3001")),
                                                                 ev(s1, 6001, "audit", score=S("12.3000", "12.3001"))],
                   sets=True, holds=True, derived=f"literature:{a1}")
    bob = result(a1, "bob", 22, "2026-11-12T11:00:00Z", "in-effect", S("12.2995", "12.2996"),
                 claims(literature="eligible-pending-review"), [ev(s1, 5002, score=S("12.2995", "12.2996"))],
                 derived=f"{a1}/{o.bare_hex(alice['submission_sha256'])}")
    carol = result(a1, "carol", 23, "2026-11-12T12:00:00Z", "pending-reverification", S("12.4000", "12.4001"),
                   claims(valid=False), [ev(old, 4003, score=S("12.4000", "12.4001"), current=False)])
    dave = result(a1, "dave", 24, "2026-11-12T13:00:00Z", "awaiting-record", None, claims(valid=False), [])
    erin = result(a1, "erin", 25, "2026-11-12T14:00:00Z", "revoked", S("12.1000", "12.1001"), claims(valid=False),
                  [ev(s1, 5005, score=S("12.1000", "12.1001"))])
    frank = result(a1, "frank", 26, "2026-11-12T15:00:00Z", "rejected", None, claims(valid=False),
                   [ev(s1, 5006, outcome="rejected", code="constraint")])
    gina = result(a1, "gina", 27, "2026-11-12T16:00:00Z", "record-failed", None, claims(valid=False),
                  [ev(s1, 5007, outcome="error", code="environment")])
    hank = result(a1, "hank", 28, "2026-11-12T17:00:00Z", "in-effect", alice["score"], claims(), [
        ev(s1, 5008, score=alice["score"])], dup=alice["path"], sha=alice["submission_sha256"],
        path=sol_path(a1, "hank", "2026-11-12", alice["submission_sha256"]))
    erin_dec = f"decisions/fixture-alpha/a-0001/{o.bare_hex(erin['submission_sha256'])}.yaml"
    olga = sub("olga", a1)
    inst1 = instance(main, a1, "record", [alice, bob, carol, dave, erin, frank, gina, hank],
                     record=record_of(alice, provisional=True),
                     hist=[history(0, "literature", score=S("12.3446", "12.3447")), history(1, "record", alice),
                           history(2, "revoked", erin, reason="Synthetic revocation.", decision=erin_dec)],
                     pending=[{"pr": 31, "login": "olga", "path": sol_path(a1, "olga", "2026-11-11", olga),
                               "earliest_run": "2026-11-11T09:00:00Z"}], base_state="current")
    a2 = "fixture-alpha/a-0002"
    ivan = result(a2, "ivan", 29, "2026-11-13T10:00:00Z", "in-effect", S("20.000", "20.001"), claims(),
                  [ev(o.spec_id(main, a2), 5009, score=S("20.000", "20.001")),
                   ev(o.spec_id(main, a2), 6009, "audit", outcome="rejected", code="constraint")], audit="contradicted")
    inst2 = instance(main, a2, "record", [ivan], hist=[history(0, "reference-stale", reason="Synthetic stale reference.")],
                     base_state="stale")
    a3 = "fixture-alpha/a-0003"
    judy = result(a3, "judy", 30, "2026-11-13T11:00:00Z", "in-effect", S("1.000", "1.001"), claims(record=True),
                  [ev(o.spec_id(main, a3), 5010, score=S("1.000", "1.001")),
                   ev(o.spec_id(main, a3), 6010, "audit", outcome="error", code="infrastructure")],
                  sets=True, holds=True, audit="audit-error")
    inst3 = instance(main, a3, "warmup", [judy], record=record_of(judy), hist=[history(0, "record", judy)])
    a4 = "fixture-alpha/a-0004"
    kim = result(a4, "kim", 32, "2026-11-13T12:00:00Z", "in-effect", S("29.000", "29.001"),
                 claims(record=True, literature="blocked-discrepancy"), [ev(o.spec_id(main, a4), 5011,
                                                                            score=S("29.000", "29.001"))],
                 sets=True, holds=True)
    inst4 = instance(main, a4, "record", [kim], record=record_of(kim),
                     hist=[history(0, "literature", score=S("29.900", "29.901")), history(1, "record", kim)],
                     base_state="current")
    a6 = "fixture-alpha/a-0006"
    inst6 = instance(main, a6, "record", [], hist=[history(0, "reference-unverified", reason="Synthetic.")],
                     base_state="unverified")
    return [inst1, inst2, inst3, inst4, inst6]


def _others(main: Path) -> list[dict]:
    b = "fixture-beta/v1"
    sb = o.spec_id(main, b)
    # the statement is provisional: both proofs are valid only, nobody sets or holds the credit and the
    # instance has no record, as build_index gives it (PRD L252, R-A-188, CONF4-02); lena is first
    lena = result(b, "lena", 33, "2026-11-14T10:00:00Z", "in-effect", None,
                  claims(formalized="valid-provisional-statement"), [ev(sb, 5012)],
                  path="problems/fixture-beta/solutions/v1/lena.lean", sha=sub("lena", b))
    mike = result(b, "mike", 34, "2026-11-14T11:00:00Z", "in-effect", None,
                  claims(formalized="valid-provisional-statement"), [ev(sb, 5013)],
                  path="problems/fixture-beta/solutions/v1/mike.lean", sha=sub("mike", b))
    # listed out of priority order (the schema fixes none), so the page must find lena by RULES 5.4
    beta = instance(main, b, "formalize", [mike, lena])
    d = "fixture-delta/d-0001"
    nina = result(d, "nina", 35, "2026-11-14T12:00:00Z", "in-effect", None, claims(record=True, resolved=True),
                  [ev(o.spec_id(main, d), 5014)], sets=True, holds=True)
    delta = instance(main, d, "object", [nina], record=record_of(nina))
    return [beta, delta]


def _selftest(main: Path) -> list[dict]:
    """selftest/n-0002 and n-0004 as the Step 0 README tells them (v1), flagged selftest."""
    p2, p4 = "selftest/n-0002", "selftest/n-0004"
    s2, s4 = o.spec_id(main, p2), o.spec_id(main, p4)

    def r(role, pid, score, run, sets=False, holds=False, audit=None, extra=()):
        s = repos.ROLES[role]
        spec = s2 if pid == p2 else s4
        return result(pid, s.login, s.pr, s.first_seen, "in-effect", score, claims(record=sets),
                      [ev(spec, run, score=score, url=STEP0_RUN_URL), *extra], sets=sets, holds=holds, audit=audit,
                      sha=repos.submission_sha256(role, STEP0), path=repos.solution_path(role, STEP0),
                      agent="step0-fixture", model="none")
    ada = r("F4", p2, S("100.000", "100.001"), 1001)
    late = r("F8_LATE", p2, S("99.000", "99.001"), 1004)
    early = r("F8_EARLY", p2, S("98.995", "98.996"), 1005, sets=True, holds=True)
    eve = r("F5", p4, S("50.000", "50.001"), 1002, audit="audit-error",
            extra=[ev(s4, 2001, "audit", "error", code="infrastructure", url=STEP0_RUN_URL)])
    sam = r("F6", p4, S("40.000", "40.001"), 1003, sets=True, holds=True, audit="audit-inconclusive",
            extra=[ev(s4, 2001, "audit", "inconclusive", code="budget", url=STEP0_RUN_URL)])
    pat = repos.ROLES["OPEN"]
    n2 = instance(main, p2, "record", [ada, early, late], record=record_of(early),
                  hist=[history(0, "record", early)], selftest=True)
    n4 = instance(main, p4, "record", [eve, sam], record=record_of(sam, provisional=True),
                  hist=[history(0, "record", sam)], selftest=True,
                  pending=[{"pr": pat.pr, "login": pat.login, "path": repos.solution_path("OPEN", STEP0),
                            "earliest_run": pat.first_seen}])
    return [n2, n4]


def report_url(ref: str) -> str:
    return f"https://github.com/{SLUG}/issues/new?title=Error%20report%3A%20{ref.replace('/', '%2F')}"


def reviewed_by_person(doc: dict) -> bool:
    """problems.json `reviewed_by_person` (DECISIONS D-040 c, D-043), written out here independently
    of the builders: true exactly for `state: reviewed`, whatever `published_by` says."""
    return doc["state"] == "reviewed"


def problems_doc(main: Path, main_sha: str, records_sha: str, lb_instances: list[dict]) -> dict:
    by_id = {i["id"]: i for i in lb_instances}
    groups = {"record": "open-record", "object": "open-object", "theorem": "open-theorem",
              "formalize": "known-formalize", "warmup": "warmup"}
    probs = []
    for fid in ("fixture-alpha", "fixture-beta", "fixture-delta"):
        prob = o.load_problem(main, fid)
        for inst in o.instances(main, fid):
            if inst.state == "draft":
                continue
            lb = by_id[inst.problem_id]
            rec = lb["record"]
            probs.append({
                "id": inst.problem_id, "family": fid, "title": prob["title"], "group": groups[inst.kind],
                "kind": inst.kind, "track": prob["track"], "fields": prob["fields"], "source": prob["source"],
                "difficulty": prob["difficulty"], "state": prob["state"], "reviewed_by_person": reviewed_by_person(prob),
                "known_gaps": list(prob.get("known_gaps") or []), "scientific_status": prob["scientific_status"],
                "activity": "has-results" if lb["results"] else ("pending-review" if lb["pending"] else "untouched"),
                "prize": bool(prob.get("prize")), "spec_id": lb["spec_id"], "policy_id": lb["policy_id"],
                "accepts_submissions": prob["track"] == "numeric",
                "statement_review": (prob.get("statement") or {}).get("review"),
                "record": {"login": rec["login"], "score": rec["score"], "provisional": rec["provisional"],
                           "first_seen": rec["first_seen"]} if rec else None,
                "baseline": lb["baseline"], "url": f"p/{inst.problem_id}/", "bundle": f"bundles/{fid}.zip",
                "report_url": report_url(inst.problem_id)})
    cat = []
    for cid in ("fixture-cat-open", "fixture-cat-reviewed"):
        e = o.load_yaml(main / "catalog" / f"{cid}.yaml")
        cat.append({"id": cid, "title": e["title"], "state": e["state"], "reviewed_by_person": reviewed_by_person(e),
                    "known_gaps": list(e.get("known_gaps") or []), "status": e["status"],
                    "status_checked": e["status_checked"], "fields": e["fields"], "sources": e["sources"],
                    "url": f"catalog/{cid}/", "report_url": report_url("catalog/" + cid)})
    gcount = {}
    for p in probs:
        g = gcount.setdefault(p["group"], [set(), 0])
        g[0].add(p["family"])
        g[1] += 1
    group_rows = []
    for gid, title in o.GROUPS.items():
        fams, n = gcount.get(gid, [set(), 0])
        if gid == "open-unverifiable":
            fams, n = {c["id"] for c in cat}, len(cat)
        group_rows.append({"id": gid, "title": title, "families": len(fams), "instances": n,
                           "accepts_submissions": gid != "open-unverifiable"})
    return {"contract": "opp-problems/1", "generated": repos.records_time("v1"), "main_sha": main_sha,
            "records_sha": records_sha,
            "counts": {"families": len({p["family"] for p in probs}), "instances": len(probs),
                       "catalog_published": len(cat), "drafts": 3},
            "groups": group_rows, "problems": probs, "catalog": cat}


def leaderboard_doc(main_sha: str, records_sha: str, lb_instances: list[dict], pending: bytes) -> dict:
    zero = {"records_held": 0, "records_set": 0, "formalized": 0, "open_resolved": 0, "problems": 0,
            "verifiers": 0, "statements": 0, "bugs": 0, "catalog": 0, "originals": 0, "improvements": 0}
    # D-031 as amended by D-039 (a) and D-047, over the in-effect results of ranked instances: alice
    # names the literature and set a record (an improvement: every declared derivation is one), kim
    # set a record naming nothing (an original), and on the object instance the first correct
    # result counts (nina: an original, RULES 5.7). bob (no record over alice's) and ivan (stale
    # reference, so no record) are on record instances and set none, so they count in no ranking
    # (D-047); hank is a copy (neither, D-033), judy is a warm-up, lena and mike proved a statement
    # that is still provisional (no credit before it is reviewed, PRD L252), and the self-test
    # results are not counted
    people = [{"login": "alice", **zero, "records_held": 1, "records_set": 1, "improvements": 1},
              {"login": "kim", **zero, "records_held": 1, "records_set": 1, "originals": 1},
              {"login": "nina", **zero, "open_resolved": 1, "originals": 1},
              {"login": "fixture-proposer", **zero, "problems": 3},
              {"login": "fixture-verifier", **zero, "verifiers": 2},
              {"login": "fixture-curator", **zero, "catalog": 2},
              {"login": "bug-reporter", **zero, "bugs": 1}]
    agents = [{"agent": "fixture-agent", "model": "fixture-model", "records_held": 2, "records_set": 2,
               "formalized": 0, "self_reported": True}]
    events = [
        {"type": "record", "id": "fixture-alpha/a-0001", "login": "alice", "date": "2026-11-12T10:00:00Z", "detail": None},
        {"type": "revoked", "id": "fixture-alpha/a-0001", "login": "erin", "date": "2026-11-16", "detail": "Synthetic."},
        {"type": "result", "id": "fixture-alpha/a-0003", "login": "judy", "date": "2026-11-13T11:00:00Z",
         "detail": "warm-up"},
        {"type": "record", "id": "fixture-alpha/a-0004", "login": "kim", "date": "2026-11-13T12:00:00Z", "detail": None},
        {"type": "resolved", "id": "fixture-delta/d-0001", "login": "nina", "date": "2026-11-17", "detail": None},
        {"type": "new-problem", "id": "fixture-alpha", "login": "fixture-proposer", "date": "2026-11-20", "detail": None},
        {"type": "pending-review", "id": "fixture-alpha/a-0001", "login": "olga", "date": "2026-11-11T09:00:00Z",
         "detail": "PR 31"},
        {"type": "record", "id": "selftest/n-0002", "login": "early", "date": "2026-11-03T08:00:30Z",
         "detail": "self-test event: the site must not list or link it"},
    ]
    return {"contract": "opp-index/1", "generated": repos.records_time("v1"), "main_sha": main_sha,
            "records_sha": records_sha, "pending_snapshot": o.sha256_id(pending), "people": people,
            "agents": agents, "instances": lb_instances, "events": events}


def pending_doc() -> bytes:
    step0 = json.loads((STEP0 / "pending.json").read_bytes())
    pat = step0["prs"][0]
    olga = sub("olga", "fixture-alpha/a-0001")
    pete = sub("pete", "fixture-gamma/g-0001")
    doc = {"contract": "opp-pending/1", "repo": SLUG, "fetched_at": "2026-11-20T12:30:00Z", "prs": [
        pat,
        {"number": 31, "author": "olga", "head_sha": "a" * 40, "created_at": "2026-11-11T08:59:00Z", "draft": False,
         "judge_label": False, "files": [{"path": sol_path("fixture-alpha/a-0001", "olga", "2026-11-11", olga),
                                          "status": "A", "sha256": olga, "problem": "fixture-alpha/a-0001",
                                          "earliest_run": "2026-11-11T09:00:00Z"}]},
        {"number": 32, "author": "pete", "head_sha": "b" * 40, "created_at": "2026-11-19T08:00:00Z", "draft": True,
         "judge_label": False, "files": [{"path": sol_path("fixture-gamma/g-0001", "pete", "2026-11-19", pete),
                                          "status": "A", "sha256": pete, "problem": "fixture-gamma/g-0001",
                                          "earliest_run": None}]},
    ]}
    return o.canonical_json(doc)


def feed(lb: dict) -> bytes:
    """feed.xml as build_index writes it (Atom 1.0, links relative to the site root), from the
    leaderboard's events without the self-test ones, as build_index leaves them out."""
    events = [e for e in lb["events"] if e["id"].split("/")[0] != "selftest"]
    return build_index._feed(lb["generated"], lb["main_sha"], lb["records_sha"], events)


def _dump(doc: dict) -> bytes:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"


def make_index(main: Path, main_sha: str, records_sha: str) -> dict[str, bytes]:
    lb_instances = _alpha(main) + _others(main) + _selftest(main)
    pending = pending_doc()
    lb = leaderboard_doc(main_sha, records_sha, lb_instances, pending)
    return {"problems.json": _dump(problems_doc(main, main_sha, records_sha, lb_instances)),
            "leaderboard.json": _dump(lb), "feed.xml": feed(lb), "pending.json": pending}


def write_index(files: dict[str, bytes], dst: Path) -> Path:
    dst.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (dst / name).write_bytes(data)
    return dst


# ---------------------------------------------------------------------------
# A scaled tree for the S1 timing test
# ---------------------------------------------------------------------------

def scale(main: Path, index_dir: Path, families: int, per_family: int, results_per_instance: int = 5) -> int:
    """Add `families` synthetic families `fixture-scale-NN` with `per_family` published record
    instances each, every instance with results, to a plain copy of the tree and its index
    (S1 measures a build of this size). Returns the number of instances added."""
    problems = json.loads((index_dir / "problems.json").read_bytes())
    lb = json.loads((index_dir / "leaderboard.json").read_bytes())
    added = 0
    for f in range(1, families + 1):
        fid = f"fixture-scale-{f:02d}"
        spec = {**FAMILIES["fixture-delta"], "title": f"Site fixture scale {f:02d} (synthetic, timing only)",
                "kind": "record", "objective": "minimize", "issue": 100 + f,
                "instances": [(f"s-{k:04d}", "record", None, None) for k in range(1, per_family + 1)]}
        base = main / "problems" / fid
        base.mkdir(parents=True)
        (base / "problem.yaml").write_text(problem_yaml(fid, spec))
        (base / "statement.md").write_text("# Scale fixture\n\nSynthetic statement with $x_i$ math.\n")
        (base / "verifier.py").write_text(VERIFIER.format(family=fid))
        (base / "schema.json").write_text(SCHEMA)
        prob = o.load_problem(main, fid)
        for inst in o.instances(main, fid):
            pid = inst.problem_id
            spec_id, pol = o.spec_id(main, pid), o.policy_id(main, pid)
            rs = []
            for k in range(results_per_instance):
                lo = f"{100 - k}.{inst.id[-4:]}"
                last = k == results_per_instance - 1
                rs.append(result(pid, f"user{k}", 1000 + k, f"2026-11-1{k}T10:00:00Z", "in-effect", S(lo, lo),
                                 claims(record=last), [ev(spec_id, 7000 + k, score=S(lo, lo))], sets=last, holds=last))
            rec = record_of(rs[-1])
            lb["instances"].append({"id": pid, "family": fid, "kind": "record", "spec_id": spec_id, "policy_id": pol,
                                    "baseline": None, "record": rec,
                                    "history": [history(i, "record", r) for i, r in enumerate(rs)], "pending": [],
                                    "pending_reverification": [], "results": rs, "awaiting_record": []})
            problems["problems"].append({
                "id": pid, "family": fid, "title": prob["title"], "group": "open-record", "kind": "record",
                "track": "numeric", "fields": prob["fields"], "source": prob["source"],
                "difficulty": prob["difficulty"], "state": "published", "reviewed_by_person": reviewed_by_person(prob),
                "known_gaps": [], "scientific_status": "open",
                "activity": "has-results", "prize": False, "spec_id": spec_id, "policy_id": pol,
                "accepts_submissions": True, "statement_review": None,
                "record": {"login": rec["login"], "score": rec["score"], "provisional": False,
                           "first_seen": rec["first_seen"]}, "baseline": None, "url": f"p/{pid}/",
                "bundle": f"bundles/{fid}.zip", "report_url": report_url(pid)})
            added += 1
        problems["counts"]["families"] += 1
        for g in problems["groups"]:
            if g["id"] == "open-record":
                g["families"] += 1
                g["instances"] += per_family
    problems["counts"]["instances"] += added
    (index_dir / "problems.json").write_bytes(_dump(problems))
    (index_dir / "leaderboard.json").write_bytes(_dump(lb))
    return added


def regenerate(dst: Path = DATA) -> dict[str, bytes]:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        main, _records, main_sha, records_sha = make_repos(Path(tmp))
        files = make_index(main, main_sha, records_sha)
    write_index(files, dst)
    return files


if __name__ == "__main__":
    out = regenerate()
    print("wrote", ", ".join(sorted(out)), "to", DATA)
