"""The formal-env route (E2E-03; PRD L592, RULES 6): the PR head's four environment files are checked as
data by trusted code before anything is built, the build job stages exactly those files over the trusted
checkout, and the two jobs of check-pr.yml hold what they need and nothing more.

The validation runs on real files (formal/ of this checkout, then hostile edits of them) and through
`ci.main` on real temporary git repositories (tests/ci/ci_helpers.py). The build itself, the toolchain
and the judge fixtures in the staged environment run on the hosted runner
(tests/lean_judge/hosted_formal_env.py)."""
from __future__ import annotations

import json
import os
import re

import pytest
import yaml
from ci_helpers import REPO, Repo, add_formal_family, ci, gate_api, git, make_pr, o, pr_env, review, summary_text

WF = REPO / ".github" / "workflows"
REAL = {rel: (REPO / rel).read_bytes() for rel in o.FORMAL_ENV_FILES}
MAN = "formal/lake-manifest.json"
LAKEFILE = "formal/lakefile.toml"
TOOLCHAIN = "formal/lean-toolchain"
COMPARATOR = "formal/comparator.json"
PHYSLIB_REV = json.loads(REAL[MAN])["packages"][0]["rev"]
NEW_REV = "0123456789abcdef0123456789abcdef01234567"
LEAN_REV = "lean-rev"
NEEDS_LEAN = "a formal/ change needs an approving review on this head commit from a roster reviewer with role `lean`"


def manifest(edit) -> bytes:
    doc = json.loads(REAL[MAN])
    edit(doc)
    return (json.dumps(doc, indent=2) + "\n").encode()


def pkg(doc: dict, name: str) -> dict:
    return next(p for p in doc["packages"] if p["name"] == name)


def bumped(rev: str = NEW_REV) -> dict[str, bytes]:
    """A Physlib bump done right: the lakefile and the manifest name the same new commit."""
    def edit(doc):
        pkg(doc, "Physlib").update(rev=rev, inputRev=rev)
    return {MAN: manifest(edit), LAKEFILE: REAL[LAKEFILE].replace(PHYSLIB_REV.encode(), rev.encode())}


def check(files: dict[str, bytes]) -> list[str]:
    return ci.formal_env_problems(REAL | files)[0]


# ---------------------------------------------------------------------------
# validation as data
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-64")
def test_the_environment_on_main_validates_and_its_pins_are_read():
    errs, pins = ci.formal_env_problems(REAL)
    assert errs == []
    assert pins["lean"] == "4.36.0" and pins["packages"]["Physlib"] == PHYSLIB_REV
    assert set(pins["packages"]) == set(ci.FORMAL_PACKAGES)
    # the allowlist is the set of packages main pins, at main's URLs
    assert {p["name"]: p["url"] for p in json.loads(REAL[MAN])["packages"]} == ci.FORMAL_PACKAGES
    assert f'rev = "{PHYSLIB_REV}"' in REAL[LAKEFILE].decode()


@pytest.mark.req("R-C-64")
def test_a_physlib_bump_at_a_commit_and_a_comment_change_validate():
    errs, pins = ci.formal_env_problems(REAL | bumped())
    assert errs == [] and pins["packages"]["Physlib"] == NEW_REV
    assert check({LAKEFILE: REAL[LAKEFILE] + b"# a comment line\n"}) == []


def _set(name: str, **kv):
    def edit(doc):
        pkg(doc, name).update(kv)
    return edit


def _add(entry: dict):
    def edit(doc):
        doc["packages"].append(entry)
    return edit


def _replace(name: str, entry: dict):
    def edit(doc):
        doc["packages"] = [entry if p["name"] == name else p for p in doc["packages"]]
    return edit


GIT_KEYS = dict(type="git", subDir=None, scope="leanprover-community", manifestFile="lake-manifest.json",
                inputRev="main", inherited=True, configFile="lakefile.toml")
HOSTILE_MANIFESTS = {
    # an unknown host, a fork on the right host, a local URL, ssh
    "unknown-host": (_set("Physlib", url="https://evil.example/physlib.git"),
                     "package `Physlib`: `url` must be https://github.com/leanprover-community/physlib.git"),
    "fork-of-mathlib": (_set("mathlib", url="https://github.com/attacker/mathlib4.git"),
                        "package `mathlib`: `url` must be https://github.com/leanprover-community/mathlib4.git"),
    "file-url": (_set("aesop", url="file:///home/runner/aesop"), "package `aesop`: `url` must be"),
    "ssh-url": (_set("Qq", url="git@github.com:leanprover-community/quote4.git"), "package `Qq`: `url` must be"),
    # a path package, in Lake's own shape and with the git keys
    "path-package": (_replace("batteries", {"type": "path", "scope": "", "name": "batteries",
                                            "manifestFile": "lake-manifest.json", "inherited": True,
                                            "dir": "../batteries", "configFile": "lakefile.toml"}),
                     "path packages are not allowed"),
    "path-type": (_set("batteries", type="path"), "package `batteries`: `type` must be git"),
    # a branch, a tag, a short id, upper case, as rev
    "branch-rev": (_set("mathlib", rev="master"), "package `mathlib`: `rev` must be a 40-hex commit id, is `master`"),
    "tag-rev": (_set("Physlib", rev="v4.36.0"), "package `Physlib`: `rev` must be a 40-hex commit id"),
    "short-rev": (_set("Physlib", rev=PHYSLIB_REV[:12]), "package `Physlib`: `rev` must be a 40-hex commit id"),
    "upper-rev": (_set("Physlib", rev=PHYSLIB_REV.upper()), "package `Physlib`: `rev` must be a 40-hex commit id"),
    # an added package: unknown name, a known URL under a new name, a duplicate
    "added-package": (_add(dict(GIT_KEYS, name="evil", url="https://github.com/leanprover-community/evil",
                                rev="1" * 40)), "package `evil` is not on the allowlist"),
    "added-alias": (_add(dict(GIT_KEYS, name="mathlib2", url="https://github.com/leanprover-community/mathlib4.git",
                              rev="1" * 40)), "package `mathlib2` is not on the allowlist"),
    "duplicate": (_add(dict(GIT_KEYS, name="mathlib", url="https://github.com/leanprover-community/mathlib4.git",
                            rev="1" * 40)), "package `mathlib` is listed twice"),
    "extra-key": (_set("Cli", postUpdate="curl evil"), "must hold exactly the keys"),
    "sub-dir": (_set("aesop", subDir="../../.."), "package `aesop`: `subDir` must be null"),
    "config-file": (_set("aesop", configFile="../evil.lean"), "package `aesop`: `configFile` must be one of"),
    "manifest-file": (_set("aesop", manifestFile="/etc/passwd"), "package `aesop`: `manifestFile` must be"),
    "physlib-inherited": (_set("Physlib", inherited=True), "package `Physlib`: `inherited` must be false"),
    "no-physlib": (lambda d: d.update(packages=[p for p in d["packages"] if p["name"] != "Physlib"]),
                   "must list Physlib"),
    "packages-dir": (lambda d: d.update(packagesDir="../../.."), "`packagesDir` must be \".lake/packages\""),
    "top-level-key": (lambda d: d.update(scripts=["x"]), "must hold exactly the keys"),
}


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("case", sorted(HOSTILE_MANIFESTS))
def test_a_hostile_manifest_is_refused_before_any_build(case):
    edit, why = HOSTILE_MANIFESTS[case]
    errs = check({MAN: manifest(edit)})
    assert errs and any(why in e for e in errs), errs


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("data, why", [
    (REAL[MAN].replace(b'"version": "1.3.0"', b'"version": "1.3.0", "version": "1.3.0"', 1), "not strict JSON"),
    (b"\xef\xbb\xbf" + REAL[MAN], "not strict JSON"),
    (b"[]", "must hold exactly the keys"),
    (b"x" * 2_000_000, "not strict JSON"),
], ids=["duplicate-key", "byte-order-mark", "not-an-object", "two-megabytes-of-x"])   # never the data: see test_test_ids.py
def test_a_manifest_that_is_not_strict_json_is_refused(data, why):
    errs = check({MAN: data})
    assert errs and any(why in e for e in errs), errs


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("text, why", [
    (b"leanprover/lean4:nightly-2026-11-01\n", "must be an official release"),
    (b"leanprover/lean4:v4.36.0-rc1\n", "must be an official release"),
    (b"attacker/lean4:v4.36.0\n", "must be an official release"),
    (b"leanprover/lean4:v4.36.0\r\n", "must be an official release"),
    (b"leanprover/lean4:v4.36.0\n\n", "must be an official release"),
    (b"leanprover/lean4:v4.99.0\n", "Lean 4.99.0 has no pinned release tarball"),
    (b"\xff\xfe", "not valid UTF-8"),
])
def test_a_toolchain_that_is_not_a_pinned_release_is_refused(text, why):
    errs = check({TOOLCHAIN: text})
    assert errs and any(why in e for e in errs), errs


EVIL_REQUIRE = b'\n[[require]]\nname = "evil"\ngit = "https://evil.example/evil.git"\nrev = "' + b"1" * 40 + b'"\n'


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("case, data, why", [
    ("extra-require", REAL[LAKEFILE] + EVIL_REQUIRE, "may change only comments and the Physlib `rev`"),
    ("path-require", re.sub(rb'git = "[^"]*"', b'path = "../physlib"', REAL[LAKEFILE]),
     "may change only comments and the Physlib `rev`"),
    ("other-git", REAL[LAKEFILE].replace(b"leanprover-community/physlib.git", b"attacker/physlib.git"),
     "may change only comments and the Physlib `rev`"),
    ("branch-rev", REAL[LAKEFILE].replace(PHYSLIB_REV.encode(), b"master"), "(a 40-hex commit)"),
    ("rev-mismatch", REAL[LAKEFILE].replace(PHYSLIB_REV.encode(), NEW_REV.encode()),
     "the Physlib `rev` must equal its `rev` and `inputRev` in formal/lake-manifest.json"),
    ("extra-lib", REAL[LAKEFILE] + b'\n[[lean_lib]]\nname = "Evil"\n', "may change only comments"),
    ("options", REAL[LAKEFILE] + b'\n[leanOptions]\nmaxHeartbeats = 0\n', "may change only comments"),
    ("extra-key", b'precompileModules = true\n' + REAL[LAKEFILE], "may change only comments"),
    ("bad-toml", REAL[LAKEFILE] + b"[[require\n", "is not valid TOML"),
    ("bom", b"\xef\xbb\xbf" + REAL[LAKEFILE], "starts with a byte order mark"),
])
def test_a_lakefile_that_changes_more_than_the_physlib_commit_is_refused(case, data, why):
    errs = check({LAKEFILE: data})
    assert errs and any(why in e for e in errs), (case, errs)


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("edit, why", [
    (lambda d: d.update(definition_names=["X.f"]), "no definition holes"),
    (lambda d: d.update(permitted_axioms=d["permitted_axioms"] + ["sorryAx"]), "`permitted_axioms` may list only"),
    (lambda d: d.update(permitted_axioms=["propext", "propext"]), "once each"),
    (lambda d: d.update(solution_module="Evil"), "must use the modules Challenge and Solution"),
    (lambda d: d.update(theorem_names=[]), "`theorem_names` must list 1 to 50"),
    (lambda d: d.update(theorem_names=["a b"]), "`theorem_names` must list 1 to 50"),
    (lambda d: d.update(extra=True), "may only name the modules, theorems and axioms"),
])
def test_a_comparator_template_beyond_theorem_holes_and_standard_axioms_is_refused(edit, why):
    doc = json.loads(REAL[COMPARATOR])
    edit(doc)
    errs = check({COMPARATOR: json.dumps(doc).encode()})
    assert errs and any(why in e for e in errs), errs


# ---------------------------------------------------------------------------
# the route through ci.main, on real repositories
# ---------------------------------------------------------------------------

def _prepare(origin):
    p = origin.root / "contracts" / "roster.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["people"] += [{"login": LEAN_REV, "roles": ["lean"]}]
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    for rel, data in REAL.items():
        origin.write(rel, data)
    origin.write("formal/Challenge.lean", (REPO / "formal" / "Challenge.lean").read_bytes())
    add_formal_family(origin)
    origin.write("problems/selftest-lean/solutions/v1/dave.lean", "x\n")


def _run(tmp_path, pr, *flags, reviews=(), token=False, api=True):
    env = pr_env(tmp_path, pr)
    if token:
        env["GH_TOKEN"] = "not-a-real-token"
    out = tmp_path / "formal-out"
    rc = ci.main(["formal-env-checks", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out), *flags],
                 api=gate_api(pr, reviews=list(reviews)) if api else None, env=env)
    return rc, summary_text(env), out


def _base_formal(pr) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted((pr.base / "formal").iterdir()) if p.is_file()}


@pytest.mark.req("R-C-66", "R-C-67")
@pytest.mark.parametrize("approved", [True, False])
def test_the_approvals_job_validates_lists_the_bump_and_needs_the_lean_approval(tmp_path, approved):
    pr = make_pr(tmp_path, bumped(), prepare=_prepare)
    before = _base_formal(pr)
    reviews = [review(LEAN_REV, "APPROVED", pr.head_sha)] if approved else []
    rc, text, out = _run(tmp_path, pr, reviews=reviews)
    assert (rc == 0) is approved, text
    assert (NEEDS_LEAN in text) is not approved, text
    assert f"Physlib: {PHYSLIB_REV[:12]} -> {NEW_REV[:12]}" in text
    assert "validate as data: Lean 4.36.0" in text and "staged" not in text
    rv = json.loads((out / "reverify.json").read_text())
    assert [r["path"] for r in rv["results"]] == ["problems/selftest-lean/solutions/v1/dave.lean"]
    assert _base_formal(pr) == before, "the approvals job stages nothing"


@pytest.mark.req("R-C-64")
def test_the_build_job_stages_exactly_the_validated_files_over_the_trusted_checkout(tmp_path):
    files = bumped()
    pr = make_pr(tmp_path, files, prepare=_prepare)
    tools_before = git(pr.base, "rev-parse", "HEAD:tools") if (pr.base / "tools").exists() else None
    rc, text, _ = _run(tmp_path, pr, "--no-approvals", "--install-env", api=False)
    assert rc == 0, text
    staged = _base_formal(pr)
    for rel in o.FORMAL_ENV_FILES:
        assert staged[rel.split("/")[1]] == (REAL | files)[rel], rel
    assert staged["Challenge.lean"] == (REPO / "formal" / "Challenge.lean").read_bytes()
    assert f"staged {LAKEFILE}" in text and NEEDS_LEAN not in text
    # only formal/'s four files differ from the base commit; nothing else in the trusted checkout moved
    changed = git(pr.base, "status", "--porcelain", "--untracked-files=all").splitlines()
    assert sorted(line.split()[-1] for line in changed) == [MAN, LAKEFILE], changed
    if tools_before:
        assert git(pr.base, "rev-parse", "HEAD:tools") == tools_before


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("case", ["unknown-host", "path-package", "branch-rev", "added-package"])
def test_the_build_job_fails_closed_on_a_hostile_manifest_and_stages_nothing(tmp_path, case):
    edit, why = HOSTILE_MANIFESTS[case]
    pr = make_pr(tmp_path, {MAN: manifest(edit)}, prepare=_prepare)
    before = _base_formal(pr)
    rc, text, _ = _run(tmp_path, pr, "--no-approvals", "--install-env", api=False)
    assert rc == 1 and "- FAIL: " in text and "staged" not in text, text
    assert _base_formal(pr) == before


@pytest.mark.req("R-C-64")
def test_the_build_job_never_runs_next_to_a_token_and_never_checks_approvals(tmp_path):
    pr = make_pr(tmp_path, bumped(), prepare=_prepare)
    before = _base_formal(pr)
    rc, text, _ = _run(tmp_path, pr, "--no-approvals", "--install-env", token=True, api=False)
    assert rc == 1 and "without a token" in text, text
    rc, text, _ = _run(tmp_path, pr, "--install-env", api=False)
    assert rc == 1 and "--no-approvals" in text, text
    assert _base_formal(pr) == before


@pytest.mark.req("R-C-64")
@pytest.mark.parametrize("files, why", [
    ({"formal/lakefile.lean": "import Lake\n"}, "`formal/lakefile.lean`: a formal/ PR may only edit"),
    ({"formal/Challenge.lean": "-- edited\n"}, "`formal/Challenge.lean`: a formal/ PR may only edit"),
    ({"formal/.lake/packages/x": "x\n"}, "`formal/.lake/packages/x`: a formal/ PR may only edit"),
    ({COMPARATOR: None}, f"`{COMPARATOR}` is missing at the head commit"),
])
def test_only_the_four_environment_files_may_change_and_only_in_place(tmp_path, files, why):
    pr = make_pr(tmp_path, files, prepare=_prepare)
    rc, text, _ = _run(tmp_path, pr, "--no-approvals", "--install-env", api=False)
    assert rc == 1 and why in text, text
    assert "staged" not in text


@pytest.mark.req("R-C-64")
def test_an_environment_file_that_is_a_symbolic_link_or_too_large_is_refused(tmp_path):
    repo = Repo(tmp_path / "r")
    for rel, data in REAL.items():
        repo.write(rel, data)
    repo.write(TOOLCHAIN, b"")
    os.unlink(repo.root / TOOLCHAIN)
    os.symlink("/etc/hostname", repo.root / TOOLCHAIN)
    repo.write(COMPARATOR, b" " * 200_000)
    sha = repo.commit("hostile")
    files, errs = ci.head_env_files(repo.root, sha)
    assert set(files) == {MAN, LAKEFILE}
    assert any(e.startswith(f"`{TOOLCHAIN}` must be a regular, non-executable file") for e in errs), errs
    assert any(e.startswith(f"`{COMPARATOR}`: the file is 200000 bytes") for e in errs), errs


# ---------------------------------------------------------------------------
# the two jobs of check-pr.yml
# ---------------------------------------------------------------------------

def _jobs() -> dict:
    return yaml.safe_load((WF / "check-pr.yml").read_text())["jobs"]


@pytest.mark.req("R-C-64", "R-C-65", "R-C-67")
def test_the_route_is_an_approvals_job_with_the_token_and_a_build_job_without_it():
    js = _jobs()
    a, b = js["formal-env-approvals"], js["formal-env-checks"]
    for j in (a, b):
        assert j["needs"] == "gate" and j["if"] == "contains(needs.gate.outputs.routes, '\"formal-env\"')"
    assert ci.REQUIREMENTS["formal-env"] == ("gate", "formal-env-approvals", "formal-env-checks")
    assert {"formal-env-approvals", "formal-env-checks"} <= set(js["verdict"]["needs"])
    # approvals: read-only token, one ci.py step, no PR code
    assert a["permissions"] == {"contents": "read", "pull-requests": "read"}
    a_runs = [s for s in a["steps"] if "run" in s]
    assert [s["run"] for s in a_runs] == [
        "uv run base/tools/ci.py formal-env-checks --base base --head head --out formal-out"]
    assert a_runs[0]["env"] == {"GH_TOKEN": "${{ github.token }}"}
    # build: contents read only, no token, no secret, no cache, no upload or download, 30 minutes
    assert b["permissions"] == {"contents": "read"} and b["timeout-minutes"] <= 30
    dump = yaml.safe_dump(b)
    assert "github.token" not in dump and "secrets." not in dump and "GH_TOKEN" not in dump
    assert all("artifact" not in str(s.get("uses", "")) for s in b["steps"])
    for s in b["steps"]:
        if str(s.get("uses", "")).startswith("astral-sh/setup-uv@"):
            assert s["with"]["enable-cache"] is False
        if str(s.get("uses", "")).startswith("actions/checkout@"):
            assert s["with"]["persist-credentials"] is False
    b_runs = [s for s in b["steps"] if "run" in s]
    # the validation and the staging come first, and nothing after it runs if it fails
    assert b_runs[0]["run"] == ("uv run base/tools/ci.py formal-env-checks --base base --head head --out formal-out "
                                "--no-approvals --install-env")
    assert all("if" not in s and "continue-on-error" not in s for s in b["steps"])
    later = "\n".join(s["run"] for s in b_runs[1:])
    assert "base/tools/judge_lean.py prefetch --require-clean" in later
    assert "uv run pytest tests/lean_judge/hosted_formal_env.py" in later
    assert "head/" not in later and "cd head" not in later


@pytest.mark.req("R-C-65")
def test_the_build_job_shares_the_sandbox_setup_with_the_lean_judge():
    """The bubblewrap build and the user-namespace gate are the lean-judge.yml scripts, byte for byte."""
    lj = yaml.safe_load((WF / "lean-judge.yml").read_text())["jobs"]["lean-judge"]
    named = lambda job, word: [s["run"] for s in job["steps"] if word in s.get("name", "")]  # noqa: E731
    b = _jobs()["formal-env-checks"]
    for word in ("Build bubblewrap", "Allow user namespaces"):
        assert named(b, word) == named(lj, word) and len(named(b, word)) == 1, word
    assert b["env"] == {k: lj["env"][k] for k in ("BWRAP_VERSION", "BWRAP_SHA256", "OPP_BWRAP")}
