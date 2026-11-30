"""The frozen JSON Schemas (contracts/schemas/) against the requirement rows that name them.

Each test starts from a real file of the repository (or a Step 0 fixture file) that validates, then
changes exactly the part one row speaks about and asserts that the schema, or the oppcore function
that RULES names for it, rejects that change at that place. A test carries only the rows whose whole
sentence it shows.
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "step0"
RECORD_FILE = (FIX / "records" / "records" / "selftest" / "n-0002"
               / "1455a2197e434742a43b00776f0780c920ae967416b64880138c2073c62b7e12"
               / "99c3147d143a6e4a232ca562b0e9b5ddce6c3760dc225b4244a2a7ab4183cbe6.gh-1001-1.bbe011be9688.json")
MANIFEST_FILE = FIX / "records" / "specs" / "99c3147d143a6e4a232ca562b0e9b5ddce6c3760dc225b4244a2a7ab4183cbe6.json"
SHA = "sha256:" + "a" * 64


def numeric_problem() -> dict:
    return o.load_yaml(REPO / "problems" / "selftest" / "problem.yaml")


def formal_problem() -> dict:
    return o.load_yaml(REPO / "problems" / "selftest-lean" / "problem.yaml")


def baseline() -> dict:
    return o.load_yaml(REPO / "problems" / "selftest" / "baselines" / "n-0002.yaml")


def record() -> dict:
    return json.loads(RECORD_FILE.read_text(encoding="utf-8"))


def solution() -> dict:
    return json.loads((REPO / "problems" / "selftest" / "starter" / "n-0002.json").read_text(encoding="utf-8"))


def decision(kind: str = "revocation", **entry) -> dict:
    e = {"kind": kind, "date": "2026-12-01", "reviewer": "hculap", "reason": "the verifier had a bug"}
    e.update(entry)
    return {"problem": "selftest/n-0002", "submission_sha256": SHA, "entries": [e]}


def _all_errors(doc, name: str):
    """Every schema error of doc, including the branch errors under a oneOf/anyOf (a nullable object
    such as `published` or `submission` reports its inner failures only there)."""
    from jsonschema import Draft202012Validator, FormatChecker

    v = Draft202012Validator(o.schema(name), registry=o._registry(), format_checker=FormatChecker())
    stack = list(v.iter_errors(doc))
    while stack:
        e = stack.pop()
        yield "/".join(str(p) for p in e.absolute_path) or "<root>"
        stack.extend(e.context or [])


def errors_at(doc, name: str, where: str) -> list[str]:
    """The schema error locations of `doc` that are `where` (or below it)."""
    return [p for p in _all_errors(doc, name) if p == where or p.startswith(where + "/")]


def accepts(doc, name: str) -> bool:
    return o.validate(doc, name) == []


def with_(doc: dict, path: str, value) -> dict:
    """A deep copy of doc with doc[path] = value (path "a/b/0/c"); value DELETE removes the key."""
    out = copy.deepcopy(doc)
    *head, last = path.split("/")
    node = out
    for k in head:
        node = node[int(k)] if isinstance(node, list) else node[k]
    if value is DELETE:
        del node[last]
    elif isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value
    return out


DELETE = object()


def test_the_starting_files_validate():
    assert accepts(numeric_problem(), "problem") and accepts(formal_problem(), "problem")
    assert accepts(baseline(), "baseline") and accepts(record(), "record") and accepts(solution(), "solution")
    assert accepts(decision(), "decision")


# ---------------------------------------------------------------------------
# problem.yaml (PRD problem.yaml L383-L411)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-A-16", "R-B-135")
def test_problem_kinds_are_the_five_and_catalog_entries_have_their_own_kind():
    kinds = o.schema("problem")["properties"]["kind"]["enum"]
    assert sorted(kinds) == sorted(["record", "object", "theorem", "formalize", "warmup"])
    for k in kinds:
        assert errors_at(with_(numeric_problem(), "kind", k), "problem", "kind") == []
    for bad in ("unverifiable", "open", "Record", 1, None):
        assert errors_at(with_(numeric_problem(), "kind", bad), "problem", "kind"), bad
    catalog_kind = o.schema("catalog")["properties"]["kind"]
    assert catalog_kind == {"const": "unverifiable"} and catalog_kind["const"] not in kinds
    entry = o.load_yaml(REPO / "catalog" / "dark-matter.yaml")
    assert accepts(entry, "catalog")
    assert errors_at(with_(entry, "kind", "record"), "catalog", "kind")


@pytest.mark.req("R-A-72", "R-B-141")
def test_difficulty_is_an_integer_from_1_to_5():
    for ok in (1, 2, 3, 4, 5):
        assert errors_at(with_(numeric_problem(), "difficulty", ok), "problem", "difficulty") == []
    for bad in (0, 6, -1, 2.5, "3", True, None):
        assert errors_at(with_(numeric_problem(), "difficulty", bad), "problem", "difficulty"), bad
    assert errors_at(with_(numeric_problem(), "difficulty", DELETE), "problem", "<root>")


@pytest.mark.req("R-A-149", "R-B-138")
def test_only_assurance_certified_passes_and_every_numeric_family_is_certified():
    assert o.schema("problem")["properties"]["assurance"] == {"enum": ["certified"]}
    assert errors_at(with_(numeric_problem(), "assurance", "reproducible"), "problem", "assurance")
    assert o.validate(with_(numeric_problem(), "assurance", DELETE), "problem"), "numeric needs assurance"
    numeric = [f for f in o.list_families(REPO) if o.load_problem(REPO, f)["track"] == "numeric"]
    assert len(numeric) >= 2, numeric
    for fam in numeric:
        assert o.load_problem(REPO, fam)["assurance"] == "certified", fam


@pytest.mark.req("R-B-133")
def test_the_problem_id_is_a_string_equal_to_its_folder(tmp_path):
    assert errors_at(with_(numeric_problem(), "id", 7), "problem", "id")
    assert errors_at(with_(numeric_problem(), "id", "Self Test"), "problem", "id")
    fam = tmp_path / "problems" / "other"
    shutil.copytree(REPO / "problems" / "selftest", fam, ignore=shutil.ignore_patterns("__pycache__"))
    with pytest.raises(o.ContractError, match="does not match its folder"):
        o.load_problem(tmp_path, "other")
    assert o.load_problem(REPO, "selftest")["id"] == "selftest"


@pytest.mark.req("R-B-134")
def test_the_title_is_a_non_empty_string():
    for bad in ("", 12, None, ["t"]):
        assert errors_at(with_(numeric_problem(), "title", bad), "problem", "title"), bad
    assert o.validate(with_(numeric_problem(), "title", DELETE), "problem")


@pytest.mark.req("R-B-136")
def test_the_track_is_numeric_or_formal():
    assert o.schema("problem")["properties"]["track"]["enum"] == ["numeric", "formal"]
    assert errors_at(with_(numeric_problem(), "track", "lean"), "problem", "track")
    assert accepts(formal_problem(), "problem") and formal_problem()["track"] == "formal"


@pytest.mark.req("R-B-137")
def test_the_objective_is_minimize_maximize_or_satisfy():
    for ok in ("minimize", "maximize", "satisfy"):
        assert errors_at(with_(numeric_problem(), "objective", ok), "problem", "objective") == []
    for bad in ("min", "MINIMIZE", None):
        assert errors_at(with_(numeric_problem(), "objective", bad), "problem", "objective"), bad


@pytest.mark.req("R-B-139")
def test_fields_is_a_list_of_field_slugs():
    slugs = o.schema("problem")["$defs"]["field"]["enum"]
    assert len(slugs) == 10 and all(s == s.lower() and " " not in s for s in slugs)
    assert errors_at(with_(numeric_problem(), "fields", slugs[:3]), "problem", "fields") == []
    for bad in ("electromagnetism", [], ["Electromagnetism"], ["quantum information"], ["electromagnetism"] * 2):
        assert errors_at(with_(numeric_problem(), "fields", bad), "problem", "fields"), bad


@pytest.mark.req("R-B-140")
def test_the_source_is_a_string_naming_the_source():
    assert "ccd" in o.schema("problem")["properties"]["source"]["enum"]
    assert o.load_problem(REPO, "thomson")["source"] == "ccd"
    for bad in (1, None, "", "the internet"):
        assert errors_at(with_(numeric_problem(), "source", bad), "problem", "source"), bad


@pytest.mark.req("R-B-142")
def test_the_state_is_draft_published_or_reviewed():
    for ok in ("draft", "published", "reviewed"):
        assert errors_at(with_(numeric_problem(), "state", ok), "problem", "state") == []
    for bad in ("live", "Draft", None):
        assert errors_at(with_(numeric_problem(), "state", bad), "problem", "state"), bad
    assert o.validate(with_(numeric_problem(), "state", DELETE), "problem"), "state is required"


@pytest.mark.req("R-B-144")
def test_the_version_is_an_integer_and_enters_the_manifest():
    for bad in ("1", 1.5, 0, None):
        assert errors_at(with_(numeric_problem(), "version", bad), "problem", "version"), bad
    for fam in ("selftest", "thomson"):
        prob = o.load_problem(REPO, fam)
        for inst in o.instances(REPO, fam):
            assert o.spec_manifest(REPO, inst.problem_id)[0]["statement_version"] == prob["version"]


@pytest.mark.req("R-B-145")
def test_the_verifier_entry_names_a_file_of_the_family_folder(tmp_path):
    assert errors_at(with_(numeric_problem(), "verifier/entry", "../tools/judge_numeric.py"), "problem", "verifier/entry")
    assert errors_at(with_(numeric_problem(), "verifier/entry", "other.py"), "problem", "verifier/entry")
    for fam in ("selftest", "thomson"):
        assert (REPO / "problems" / fam / o.load_problem(REPO, fam)["verifier"]["entry"]).is_file()
    # without the file there is no specification: spec_manifest (the problem route's check) fails
    shutil.copytree(REPO / "problems" / "selftest", tmp_path / "problems" / "selftest",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "problems" / "selftest" / "verifier.py").unlink()
    with pytest.raises(FileNotFoundError):
        o.spec_manifest(tmp_path, "selftest/n-0002")


@pytest.mark.req("R-B-146")
def test_the_numeric_time_limit_is_whole_seconds_at_most_300():
    for ok in (1, 60, 300):
        assert errors_at(with_(numeric_problem(), "verifier/time_limit_s", ok), "problem", "verifier/time_limit_s") == []
    for bad in (301, 0, 1.5, "60", None):
        assert errors_at(with_(numeric_problem(), "verifier/time_limit_s", bad), "problem", "verifier/time_limit_s"), bad


@pytest.mark.req("R-B-148")
def test_min_improvement_is_decimal_text_read_exactly_as_an_absolute_margin():
    at = "comparison/min_improvement"
    for ok in ("0", "1e-6", "0.000001", "2.5E-3"):
        assert errors_at(with_(numeric_problem(), at, ok), "problem", at) == []
    for bad in (1e-6, 0, "-1e-6", "1e-6 ", ".5", "1/3", "0x1"):
        assert errors_at(with_(numeric_problem(), at, bad), "problem", at), bad
    assert o.dec("1e-6") == Fraction(1, 10 ** 6) and o.dec("0.1") == Fraction(1, 10)   # exact, not binary
    # absolute: the same margin at any magnitude (RULES 5.2: C.hi + delta < I.lo)
    E, delta = o.Enclosure, o.dec("1e-6")
    assert o.beats("minimize", E(Fraction("37147.2944170"), Fraction("37147.2944170")),
                   E(Fraction("37147.2944184"), Fraction("37147.2944184")), delta)
    assert not o.beats("minimize", E(Fraction("37147.2944175"), Fraction("37147.2944175")),
                       E(Fraction("37147.2944184"), Fraction("37147.2944184")), delta)
    assert o.policy_preimage(REPO, "selftest/n-0002")["min_improvement"] == "1e-9"


@pytest.mark.req("R-B-154")
def test_references_are_a_list_of_citation_strings():
    for bad in ([], "a citation", [7], ["ok", ""], None):
        assert errors_at(with_(numeric_problem(), "references", bad), "problem", "references"), bad
    assert o.validate(with_(numeric_problem(), "references", DELETE), "problem")


@pytest.mark.req("R-B-155")
def test_prize_is_null_or_a_prize_description():
    for ok in (None, {"announcement": "https://example.org/prize", "by": "the poser"}):
        assert errors_at(with_(numeric_problem(), "prize", ok), "problem", "prize") == []
    for bad in ("1000 USD", 1000, ["x"]):
        assert errors_at(with_(numeric_problem(), "prize", bad), "problem", "prize"), bad


@pytest.mark.req("R-B-156")
def test_instance_ids_are_unique_and_are_the_path_segments(tmp_path):
    fam = tmp_path / "problems" / "selftest"
    shutil.copytree(REPO / "problems" / "selftest", fam, ignore=shutil.ignore_patterns("__pycache__"))
    text = (fam / "problem.yaml").read_text(encoding="utf-8")
    (fam / "problem.yaml").write_text(text.replace("- id: n-0003", "- id: n-0002"), encoding="utf-8")
    with pytest.raises(o.ContractError, match="duplicate instance ids"):
        o.load_problem(tmp_path, "selftest")
    assert errors_at(with_(numeric_problem(), "instances/0/id", "N 2"), "problem", "instances/0/id")
    policy = o.load_path_policy()
    path = "problems/selftest/solutions/n-0002/alice/2026-12-01-abcdef0.json"
    assert o.parse_solution_path(path, policy)["instance"] == "n-0002"
    assert o.record_path("selftest/n-0002", SHA, SHA, "gh-1-1", path).startswith("records/selftest/n-0002/")


@pytest.mark.req("R-B-157")
def test_instance_params_are_a_mapping_handed_to_the_verifier_as_params(monkeypatch, tmp_path):
    for bad in ([2], "n=2", 2, None):
        assert errors_at(with_(numeric_problem(), "instances/0/params", bad), "problem", "instances/0/params"), bad
    import judge_numeric as jn

    seen = []
    real = jn._judge_verifier

    def spy(uv, python, verifier_bytes, request, *rest):   # the request the real verifier reads on stdin
        seen.append(json.loads(request))
        return real(uv, python, verifier_bytes, request, *rest)

    monkeypatch.setattr(jn, "_judge_verifier", spy)
    out = jn.run_numeric(REPO, "selftest/n-0003", REPO / "problems" / "selftest" / "starter" / "n-0003.json",
                         "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "accepted", out
    assert [r["params"] for r in seen] == [o.get_instance(REPO, "selftest/n-0003").params] == [{"n": 3}]


@pytest.mark.req("R-B-159")
def test_instance_baselines_resolve_to_baselines_named_for_the_instance():
    at = "instances/0/baseline"
    for bad in ("../../../etc/passwd", "/abs/n-0002.yaml", "baselines/../x.yaml", "n-0002.yaml", "baselines/n-0002.yml"):
        assert errors_at(with_(numeric_problem(), at, bad), "problem", at), bad
    seen = 0
    for fam in o.list_families(REPO):
        if o.load_problem(REPO, fam)["track"] != "numeric":
            continue
        for inst in o.instances(REPO, fam):
            assert inst.baseline == f"baselines/{inst.id}.yaml", inst.problem_id
            assert (REPO / "problems" / fam / inst.baseline).is_file(), inst.problem_id
            assert o.load_baseline(REPO, inst.problem_id) is not None
            seen += 1
    assert seen >= 4


@pytest.mark.req("R-B-150")
def test_a_bound_is_null_or_a_proven_bound_in_decimal_text():
    bound = {"kind": "lower", "value": "24", "source": "a proof, cited"}
    for ok in (None, bound, dict(bound, value="-1.5e-3"), dict(bound, kind="upper", value="0.125")):
        assert errors_at(with_(numeric_problem(), "bound", ok), "problem", "bound") == [], ok
    # RULES 1.6: the value is exact decimal text, read like every other number (RULES 3.4)
    for bad in (24, 24.0, "24 vectors", "1/3", ".5", "+1", "0x18", "NaN", "Infinity", "", "1e-6 "):
        assert errors_at(with_(numeric_problem(), "bound", dict(bound, value=bad)), "problem", "bound"), bad
    assert errors_at(with_(numeric_problem(), "bound", dict(bound, kind="exact")), "problem", "bound")
    assert errors_at(with_(numeric_problem(), "bound", {"kind": "lower", "value": "24"}), "problem", "bound")
    assert o.dec(bound["value"]) == 24


@pytest.mark.parametrize("field", [
    pytest.param("proposer", marks=pytest.mark.req("R-B-151")),
    pytest.param("verifier_author", marks=pytest.mark.req("R-B-152")),
])
def test_proposer_and_verifier_author_are_github_logins_or_null(field):
    for ok in (None, "hculap", "Bob-2", "a", "a" * 39):
        assert errors_at(with_(numeric_problem(), field, ok), "problem", field) == [], ok
    # the login grammar of contracts/path-policy.yaml login_pattern (defs.schema.json login)
    for bad in ("", "-bob", "bob-", "bo--b", "a" * 40, "bob smith", "@bob", "bob\n", "<login>", "Bób", 7, ["bob"]):
        assert errors_at(with_(numeric_problem(), field, bad), "problem", field), bad
    assert o.load_path_policy()["login_pattern"] in o.schema("defs")["$defs"]["login"]["pattern"]


@pytest.mark.req("R-B-158")
def test_an_instance_kind_is_the_family_kind_or_warmup():
    """PRD L410: "small instances can be marked warmup". The instance kinds are `record` and `warmup`
    for a record family. `object` stays for an object family's instances (PRD L110: "Open · object",
    numeric, accepts submissions; L385 family kinds), so an instance is its family's kind or a warm-up."""
    at = "instances/0/kind"
    record_family = numeric_problem()
    assert record_family["kind"] == "record"
    for ok in ("record", "warmup"):
        assert errors_at(with_(record_family, at, ok), "problem", at) == [], ok
    for bad in ("object", "theorem", "formalize", "Record", None):
        assert errors_at(with_(record_family, at, bad), "problem", at), bad
    object_family = with_(with_(record_family, "kind", "object"), "objective", "satisfy")
    for ok in ("object", "warmup"):
        assert errors_at(with_(object_family, at, ok), "problem", at) == [], ok
    assert errors_at(with_(object_family, at, "record"), "problem", at)
    warmup_family = with_(record_family, "kind", "warmup")
    assert errors_at(with_(warmup_family, at, "warmup"), "problem", at) == []
    for bad in ("record", "object"):
        assert errors_at(with_(warmup_family, at, bad), "problem", at), bad
    for fam in o.list_families(REPO):
        prob = o.load_problem(REPO, fam)
        for inst in prob.get("instances", []):
            assert inst["kind"] in (prob["kind"], "warmup"), (fam, inst["id"])


@pytest.mark.req("R-A-84")
def test_a_scientific_status_always_carries_its_note_field_and_check_date():
    """RULES 1.4: catalog entries and problems carry the scientific status apart from sources and
    dates, and every entry that carries one carries `status_checked`, a date."""
    entry = o.load_yaml(REPO / "catalog" / "dark-matter.yaml")
    assert accepts(entry, "catalog")
    cat = o.schema("catalog")
    assert {"status", "status_checked"} <= set(cat["required"]) and "status_note" in cat["properties"]
    for key in ("status", "status_checked"):
        assert errors_at(with_(entry, key, DELETE), "catalog", "<root>"), key
    for bad in ("2026-13-01", "yesterday", "2026-11-30T00:00:00Z", 20261130):
        assert errors_at(with_(entry, "status_checked", bad), "catalog", "status_checked"), bad
    assert errors_at(with_(entry, "status_note", 7), "catalog", "status_note")
    # a problem family may carry a scientific status; then it carries the check date too, and the reverse
    prob = numeric_problem()
    assert "scientific_status" not in prob and accepts(prob, "problem")
    both = dict(prob, scientific_status="open", status_checked="2026-11-30")
    assert accepts(both, "problem")
    assert errors_at(with_(both, "status_checked", DELETE), "problem", "<root>")
    assert errors_at(with_(both, "scientific_status", DELETE), "problem", "<root>")
    assert errors_at(with_(both, "status_checked", "soon"), "problem", "status_checked")
    for fam in o.list_families(REPO):
        p = o.load_problem(REPO, fam)
        assert ("scientific_status" in p) == ("status_checked" in p), fam


def test_the_family_id_catalog_is_reserved_for_catalog_decisions():
    """RULES 3.3: decisions/catalog/<entry>.yaml holds a catalog entry's decisions, so no family is
    called `catalog`."""
    assert errors_at(with_(numeric_problem(), "id", "catalog"), "problem", "id")
    for ok in ("catalogue", "catalog-2", "thomson"):
        assert errors_at(with_(numeric_problem(), "id", ok), "problem", "id") == [], ok
    assert "catalog" not in o.list_families(REPO)


# ---------------------------------------------------------------------------
# Baselines (PRD Baseline L420-L435, RULES 5.3)
# ---------------------------------------------------------------------------

def pub(value: str, decimals: int, basis: str, hw: str) -> dict:
    return {"value": value, "decimals": decimals, "uncertainty": {"basis": basis, "half_width": hw},
            "source": "fixture", "url": "https://example.org", "retrieved": "2026-11-29"}


@pytest.mark.req("R-B-164")
def test_decimals_is_an_integer_equal_to_the_printed_fraction_digits():
    for bad in ("9", 9.5, -1):
        assert errors_at(with_(baseline(), "published/decimals", bad), "baseline", "published/decimals"), bad
    with pytest.raises(o.ContractError, match="floats are not allowed"):   # YAML 9.0 never reaches the schema
        o.load_yaml_text("decimals: 9.0\n")
    assert o.published_interval(pub("1.234", 3, "assumed-rounding", "5e-4"))
    for value, d in (("1.234", 4), ("1.234", 2), ("1234", 1), ("1.2340", 3)):
        with pytest.raises(o.ContractError, match="does not match the digits printed"):
            o.published_interval(pub(value, d, "assumed-rounding", f"5e-{d + 1}"))


@pytest.mark.req("R-B-165")
def test_the_uncertainty_basis_is_one_of_three():
    at = "published/uncertainty/basis"
    for ok in ("stated", "assumed-rounding", "assumed-truncation"):
        assert errors_at(with_(baseline(), at, ok), "baseline", at) == []
    for bad in ("rounded", "assumed", None):
        assert errors_at(with_(baseline(), at, bad), "baseline", at), bad


@pytest.mark.req("R-B-166", "R-A-154")
def test_the_half_width_is_decimal_text_that_follows_from_the_basis():
    at = "published/uncertainty/half_width"
    assert errors_at(with_(baseline(), at, 5e-10), "baseline", at), "a bare number is not decimal text"
    assert errors_at(with_(baseline(), at, "-5e-10"), "baseline", at)
    # rounding to nearest: half a unit of the last printed digit (7 decimals give 5e-8)
    iv = o.published_interval(pub("37147.2944184", 7, "assumed-rounding", "5e-8"))
    assert (iv.lo, iv.hi) == (Fraction("37147.29441835"), Fraction("37147.29441845"))
    for wrong in ("1e-7", "5e-7", "5e-9", "0"):
        with pytest.raises(o.ContractError):
            o.published_interval(pub("37147.2944184", 7, "assumed-rounding", wrong))
    # stated: the source's own bound, any positive value; never zero
    assert o.published_interval(pub("2.5", 1, "stated", "0.03")) == o.Enclosure(Fraction("2.47"), Fraction("2.53"))
    with pytest.raises(o.ContractError, match="stated uncertainty must be positive"):
        o.published_interval(pub("2.5", 1, "stated", "0"))
    # the basis is always named: a baseline without it does not validate
    assert o.validate(with_(baseline(), "published/uncertainty/basis", DELETE), "baseline")


@pytest.mark.req("R-B-167")
def test_assumed_truncation_gives_the_one_sided_interval():
    assert o.published_interval(pub("1.234", 3, "assumed-truncation", "0.001")) == \
        o.Enclosure(Fraction("1.234"), Fraction("1.235"))
    assert o.published_interval(pub("37147.294417", 6, "assumed-truncation", "1e-6"), "maximize") == \
        o.Enclosure(Fraction("37147.294417"), Fraction("37147.294418"))
    with pytest.raises(o.ContractError, match="assumed-truncation needs half_width"):
        o.published_interval(pub("1.234", 3, "assumed-truncation", "5e-4"))


@pytest.mark.req("R-B-172")
def test_recomputed_lo_and_hi_are_decimal_text_with_lo_at_most_hi():
    rec = {"lo": "1.5", "hi": "1.6", "spec_id": SHA, "run_id": "gh-1-1", "config_sha256": SHA}
    cfg = {"source": "https://example.org/c.xyz", "sha256": SHA, "format": "xyz", "redistributed": False, "path": None}
    ok = dict(baseline(), recomputed=rec, reference_config=cfg)
    assert accepts(ok, "baseline")
    for key in ("lo", "hi"):
        assert errors_at(with_(ok, f"recomputed/{key}", 1.5), "baseline", f"recomputed/{key}")
        assert errors_at(with_(ok, f"recomputed/{key}", "1,5"), "baseline", f"recomputed/{key}")
    # lo > hi is not an enclosure: the index never uses it as the reference (RULES 5.1, 5.3)
    backwards = with_(ok, "recomputed/lo", "1.7")
    with pytest.raises(o.ContractError, match="lo > hi"):
        o.Enclosure.of(backwards["recomputed"])
    ref = with_(with_(record(), "run/kind", "reference"), "run/run_id", "gh-1-1")
    ref.update(submission=None, review=None, spec=dict(ref["spec"], spec_id=SHA),
               reference={"config_sha256": SHA, "config_source": cfg["source"], "payload_sha256": SHA})
    ref["result"]["score"] = {"lo": "1.5", "hi": "1.6"}
    assert accepts(ref, "record")
    assert o.reference_state(ok, SHA, [ref]) == (o.Enclosure(Fraction("1.5"), Fraction("1.6")), "current")
    ref["result"]["score"] = {"lo": "1.7", "hi": "1.6"}
    assert o.reference_state(backwards, SHA, [ref]) == (None, "unverified")


@pytest.mark.req("R-B-177")
def test_the_baseline_version_is_an_integer():
    for bad in ("1", 1.5, 0, None):
        assert errors_at(with_(baseline(), "version", bad), "baseline", "version"), bad
    assert o.validate(with_(baseline(), "version", DELETE), "baseline")


# ---------------------------------------------------------------------------
# Records (PRD Record L495-L518, RULES 3.2)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-209")
def test_the_record_problem_is_family_slash_instance():
    for bad in ("selftest", "selftest/n-0002/x", "Selftest/n-0002", "selftest/n 2", ""):
        assert errors_at(with_(record(), "problem", bad), "record", "problem"), bad


@pytest.mark.req("R-B-211")
def test_the_record_pr_is_the_integer_pr_number():
    assert record()["submission"]["pr"] == 1
    for bad in ("1", 1.5, "#1"):
        assert errors_at(with_(record(), "submission/pr", bad), "record", "submission/pr"), bad


@pytest.mark.req("R-B-217")
def test_a_submission_record_is_of_kind_record_reverify_or_audit():
    for ok in ("record", "reverify", "audit"):
        assert accepts(with_(record(), "run/kind", ok), "record"), ok
    for bad in ("pr-check", "manual", "Record", None):
        assert errors_at(with_(record(), "run/kind", bad), "record", "run/kind"), bad
    # kind `reference` (DECISIONS D-021, D-022) is only the reference record, which has no submission
    assert o.validate(with_(record(), "run/kind", "reference"), "record")


@pytest.mark.req("R-B-222")
def test_run_seconds_is_the_wall_time_as_a_number():
    for ok in (0, 7, 12.5):
        assert errors_at(with_(record(), "run/seconds", ok), "record", "run/seconds") == []
    for bad in ("7", -1, None):
        assert errors_at(with_(record(), "run/seconds", bad), "record", "run/seconds"), bad


@pytest.mark.req("R-B-223")
def test_the_record_outcome_is_one_of_the_four():
    for bad in ("passed", "ok", "Accepted", None):
        assert errors_at(with_(record(), "result/outcome", bad), "record", "result/outcome"), bad
    assert set(o.schema("record")["properties"]["result"]["properties"]["outcome"]["enum"]) == set(o.OUTCOMES)


@pytest.mark.req("R-B-226", "R-C-108")
def test_a_record_and_a_decision_store_no_claim_and_no_credit():
    for where in ("", "result/", "submission/"):
        for key in ("platform_record", "holds_record", "sets_record", "record_holder", "literature", "claims"):
            doc = with_(record(), where + key, True)
            assert o.validate(doc, "record"), (where, key)
    for key in ("platform_record", "holds_record", "record_holder"):
        assert o.validate(with_(decision(), key, True), "decision"), key
        assert o.validate(with_(decision(), "entries/0/" + key, True), "decision"), key

    def names(node) -> set[str]:
        out = set()
        if isinstance(node, dict):
            out |= set(node.get("properties", {}))
            for v in node.values():
                out |= names(v)
        elif isinstance(node, list):
            for v in node:
                out |= names(v)
        return out

    for name in ("record", "decision"):
        stored = names(o.schema(name))
        assert not stored & {"platform_record", "holds_record", "sets_record", "record_holder", "records_held",
                             "records_set", "credit", "holder"}, (name, stored)


def _formal_record() -> dict:
    rec = record()
    rec["problem"] = "selftest-lean/v1"
    rec["submission"]["path"] = "problems/selftest-lean/solutions/v1/alice.lean"
    rec["result"] = {"outcome": "accepted", "code": None, "reason": None, "score": None, "summary": None}
    return rec


def _reference_record() -> dict:
    rec = with_(record(), "run/kind", "reference")
    rec.update(submission=None, review=None,
               reference={"config_sha256": SHA, "config_source": "https://example.org/c.xyz", "payload_sha256": SHA})
    return rec


@pytest.mark.req("R-B-224")
def test_an_accepted_numeric_record_carries_its_enclosure_and_no_other_outcome_carries_a_score():
    """The record does not name its objective, so the schema cannot require a score on an accepted
    numeric record: a `satisfy` problem's accepted record has none (RULES 5.1). The judge-output
    contract requires it from the numeric runner on a minimize or maximize problem."""
    numeric = record()
    assert numeric["submission"]["path"].endswith(".json") and numeric["result"]["outcome"] == "accepted"
    assert accepts(numeric, "record")
    # accepted, numeric: the score is the enclosure {lo, hi} in decimal text, or null (satisfy)
    for bad in ({"lo": 0.5, "hi": "0.5"}, {"lo": "0.5"}, "0.5", {"lo": "1/2", "hi": "1/2"}):
        assert errors_at(with_(numeric, "result/score", bad), "record", "result"), bad
    assert accepts(with_(numeric, "result/score", None), "record")
    # lo <= hi is checked where RULES 3.2 says: the writing job and the index parse it with Enclosure.of
    with pytest.raises(o.ContractError, match="lo > hi"):
        o.Enclosure.of({"lo": "0.6", "hi": "0.5"})
    # every other outcome has no score; `rejected` always has a code and a reason (RULES 1.1)
    for outcome, code in (("rejected", "schema"), ("inconclusive", "precision"), ("error", "verifier")):
        res = {"outcome": outcome, "code": code, "reason": "a short English sentence", "score": None, "summary": None}
        doc = with_(numeric, "result", res)
        assert accepts(doc, "record"), (outcome, o.validate(doc, "record"))
        assert accepts(with_(doc, "result/score", DELETE), "record"), outcome
        assert errors_at(with_(doc, "result/score", {"lo": "1", "hi": "1"}), "record", "result"), outcome
    rejected = with_(numeric, "result", {"outcome": "rejected", "code": "schema", "reason": "wrong count",
                                         "score": None, "summary": None})
    for key in ("code", "reason"):
        assert errors_at(with_(rejected, f"result/{key}", None), "record", "result"), key
        assert errors_at(with_(rejected, f"result/{key}", ""), "record", "result"), key
    # a Lean proof has no score (RULES 5.1); an accepted reference run carries the recomputed enclosure
    assert accepts(_formal_record(), "record"), o.validate(_formal_record(), "record")
    assert errors_at(with_(_formal_record(), "result/score", {"lo": "1", "hi": "1"}), "record", "result")
    ref = _reference_record()
    assert accepts(ref, "record"), o.validate(ref, "record")
    assert errors_at(with_(ref, "result/score", None), "record", "result")


@pytest.mark.req("R-B-225")
def test_the_review_block_names_logins_and_a_utc_merge_time_and_a_reference_record_has_none():
    """`review` is the review of the PR that merged the file (RULES 3.2). A reference record has no
    PR, so no review. Later `reverify` and `audit` evaluations of the same file repeat that review,
    as the write job does and every such record on `records` already does, so the schema keeps it there."""
    rec = record()
    assert rec["review"]["approved_by"] == ["opp-maintainer"] and rec["review"]["merged_by"] == "opp-maintainer"
    for ok in ([], ["hculap"], ["hculap", "Bob-2"]):
        assert errors_at(with_(rec, "review/approved_by", ok), "record", "review") == [], ok
    for bad in (["Bob Smith"], [""], ["@bob"], ["bob-"], [7], "hculap", ["hculap", "hculap"]):
        assert errors_at(with_(rec, "review/approved_by", bad), "record", "review"), bad
    for ok in (None, "hculap"):
        assert errors_at(with_(rec, "review/merged_by", ok), "record", "review") == [], ok
    for bad in ("", "the maintainer", "-x"):
        assert errors_at(with_(rec, "review/merged_by", bad), "record", "review"), bad
    for bad in ("2026-12-14 11:03:10", "2026-12-14T11:03:10+00:00", "2026-12-14T11:03:10.5Z", None):
        assert errors_at(with_(rec, "review/merged_at", bad), "record", "review"), bad
    for kind in ("record", "reverify", "audit"):
        assert accepts(with_(rec, "run/kind", kind), "record"), kind
        assert accepts(with_(with_(rec, "run/kind", kind), "review", None), "record"), kind
    ref = _reference_record()
    assert errors_at(with_(ref, "review", rec["review"]), "record", "review")


@pytest.mark.req("R-E-12")
def test_the_run_id_format_is_enforced_by_the_record_schema():
    for ok in ("gh-1-1", "gh-46333436457-2"):
        assert errors_at(with_(record(), "run/run_id", ok), "record", "run/run_id") == []
    for bad in ("local-0123456789abcdef", "gh-1", "gh-1-1-1", "gh-a-1", "46333436457", "gh-1-1\n"):
        assert errors_at(with_(record(), "run/run_id", bad), "record", "run/run_id"), bad
    assert o.run_order("gh-10-2") == (10, 2)


# ---------------------------------------------------------------------------
# Decisions (PRD Record L520, RULES 3.3)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-230")
def test_a_revocation_states_its_reason():
    assert accepts(decision("revocation"), "decision")
    assert errors_at(with_(decision("revocation"), "entries/0/reason", DELETE), "decision", "entries/0")
    for bad in ("", "x", None):
        assert errors_at(with_(decision("revocation"), "entries/0/reason", bad), "decision", "entries/0/reason"), bad


@pytest.mark.req("R-C-71")
def test_a_decision_names_its_reviewer():
    for kind in o.schema("decision")["properties"]["entries"]["items"]["properties"]["kind"]["enum"]:
        if kind in PERSON_KINDS:
            doc = person_decision(kind)
        else:
            doc = decision(kind, **({"login": "someone"} if kind == "bug-credit" else {}))
        assert accepts(doc, "decision"), (kind, o.validate(doc, "decision"))
        assert errors_at(with_(doc, "entries/0/reviewer", DELETE), "decision", "entries/0"), kind
        assert errors_at(with_(doc, "entries/0/reviewer", ""), "decision", "entries/0/reviewer"), kind


# PRD L520 lists six kinds. The others stay only with a PRD or DECISIONS basis (contracts-followup).
# Publication is not a decision kind: D-040 records it as `published_by` in the file that holds the state.
DECISION_KIND_BASIS = {
    "literature-confirmed": "PRD L520 (a confirmed literature check)",
    "resolved": "PRD L520 (a resolved-problem decision); RULES 1.2",
    "derivative": "PRD L520 (a derivative mark)",
    "shared-credit": "PRD L520 (shared credit)",
    "revocation": "PRD L520 (a revocation with its reason)",
    "reinstatement": "PRD L520 (a reinstatement)",
    "correction": "PRD L321 (review decisions: corrections and revocations live in decisions/)",
    "bug-credit": "PRD L857 (the reporter gets an entry in the reported bugs column); D-011; RULES 9",
    "reviewed": "PRD L135 (a person who knows the field confirmed the status); D-013 (c); D-040",
    "statement-reviewed": "PRD L252, L840, L851 and L875 (the Lean reviewer's semantic review); D-040",
}
PERSON_KINDS = {"reviewed": "scientific", "statement-reviewed": "lean"}


def person_decision(kind: str, **entry) -> dict:
    """decisions/<family>/family.yaml with one entry of a person's review decision.
    `problem` names the family and `submission_sha256` is null (RULES 3.3)."""
    e = {"kind": kind, "date": "2026-12-01", "reviewer": "hculap", "role": PERSON_KINDS[kind],
         "reason": "I read the verifier, the statement and the sources"}
    if kind == "statement-reviewed":
        e["statement_version"] = 1
    e.update(entry)
    return {"problem": "selftest-lean" if kind == "statement-reviewed" else "selftest", "submission_sha256": None,
            "entries": [e]}


def catalog_decision(kind: str, **entry) -> dict:
    e = {"kind": kind, "date": "2026-12-01", "reviewer": "hculap", "role": "scientific",
         "reason": "sources and status checked"}
    e.update(entry)
    return {"problem": "catalog/dark-matter", "submission_sha256": None, "entries": [e]}


@pytest.mark.req("R-B-229")
def test_decision_kinds_are_the_prd_six_plus_kinds_with_a_named_basis():
    kinds = o.schema("decision")["properties"]["entries"]["items"]["properties"]["kind"]["enum"]
    assert kinds[:6] == ["literature-confirmed", "resolved", "derivative", "shared-credit", "revocation",
                         "reinstatement"], "the PRD's six kinds, in its order"
    assert set(kinds) == set(DECISION_KIND_BASIS) and len(kinds) == len(set(kinds))
    for kind, basis in DECISION_KIND_BASIS.items():
        assert basis.startswith(("PRD", "D-")), kind
    rules = (REPO / "contracts" / "RULES.md").read_text(encoding="utf-8")
    for kind in kinds:
        assert f"`{kind}`" in rules.split("### 3.3 Decision files", 1)[1].split("### 3.4", 1)[0], kind
    for bad in ("deletion", "publish", "published", "approve", "Revocation", None):
        assert errors_at(with_(decision(), "entries/0/kind", bad), "decision", "entries/0/kind"), bad


def test_a_person_s_review_decisions_name_a_login_and_its_roster_role():
    """Question 9 of the trace-coverage report, as D-040 narrows it (RULES 3.3): the record of a
    person's decision to mark a family, an instance or a catalog entry reviewed, to complete a Lean
    statement's review, or to resolve a catalog entry. Whether the login holds the role on the base
    commit's roster is checked by the gate and by tests/contracts/test_no_agent_reviewed.py."""
    for kind, own_role in PERSON_KINDS.items():
        doc = person_decision(kind)
        assert accepts(doc, "decision"), (kind, o.validate(doc, "decision"))
        for role in {"maintainer", "scientific", "lean"} - {own_role}:
            assert errors_at(with_(doc, "entries/0/role", role), "decision", "entries/0/role"), (kind, role)
        assert errors_at(with_(doc, "entries/0/role", DELETE), "decision", "entries/0"), kind
        for bad in ("Some One", "@hculap", "-x"):
            assert errors_at(with_(doc, "entries/0/reviewer", bad), "decision", "entries/0/reviewer"), (kind, bad)
        assert errors_at(with_(doc, "entries/0/path", "problems/selftest/x"), "decision", "entries/0"), kind
        # a person's decision is never filed under a submission, nor in instance.yaml
        assert o.validate({"problem": "selftest/n-0002", "submission_sha256": SHA, "entries": doc["entries"]},
                          "decision"), kind
        assert o.validate({"problem": "selftest/n-0002", "submission_sha256": None, "entries": doc["entries"]},
                          "decision"), kind
    assert accepts(person_decision("reviewed", instance="n-0002"), "decision")
    assert accepts(person_decision("reviewed", instance=None), "decision")
    assert o.validate(person_decision("reviewed", instance="N 2"), "decision")
    assert o.validate(person_decision("statement-reviewed", instance="n-0002"), "decision")
    assert o.validate(person_decision("statement-reviewed", statement_version=DELETE), "decision")
    assert o.validate(person_decision("statement-reviewed", statement_version=0), "decision")
    assert o.validate(person_decision("reviewed", statement_version=1), "decision")
    # D-040: publication is never a decision entry
    assert o.validate(with_(person_decision("reviewed", role="maintainer"), "entries/0/kind", "published"), "decision")
    # family.yaml holds only these kinds, has no submission, and the family `catalog` does not exist
    assert o.validate(dict(person_decision("reviewed"), entries=decision("revocation")["entries"]), "decision")
    assert o.validate(dict(person_decision("reviewed"), submission_sha256=SHA), "decision")
    assert o.validate(dict(person_decision("reviewed"), problem="catalog"), "decision")
    for key in ("problem", "submission_sha256"):
        assert o.validate(with_(person_decision("reviewed"), key, DELETE), "decision"), key
    # the existing files keep their shape: a submission file and instance.yaml name an instance
    assert o.validate(dict(decision("revocation"), problem="selftest"), "decision")
    assert o.validate(dict(decision("revocation"), problem="catalog/dark-matter"), "decision")
    assert accepts(dict(decision("correction", path=None), submission_sha256=None), "decision")
    assert o.validate(dict(decision("revocation", role="maintainer")), "decision")
    # a catalog entry: reviewed or resolved by a roster `scientific`
    for kind in ("reviewed", "resolved"):
        assert accepts(catalog_decision(kind), "decision"), (kind, o.validate(catalog_decision(kind), "decision"))
        assert o.validate(catalog_decision(kind, role=DELETE), "decision"), kind
        assert o.validate(catalog_decision(kind, role="maintainer"), "decision"), kind
    assert o.validate(catalog_decision("published", role="maintainer"), "decision")
    assert o.validate(catalog_decision("reviewed", instance="x"), "decision")
    assert o.validate(catalog_decision("statement-reviewed", role="lean", statement_version=1), "decision")
    assert o.validate(dict(catalog_decision("reviewed"), problem="catalog/Dark Matter"), "decision")
    assert o.validate(dict(catalog_decision("reviewed"), submission_sha256=SHA), "decision")
    for kind in ("revocation", "literature-confirmed", "correction"):
        assert o.validate(with_(catalog_decision("reviewed"), "entries/0/kind", kind), "decision"), kind


# ---------------------------------------------------------------------------
# Publication on a maintainer's recorded instruction (RULES 1.3, D-040 b)
# ---------------------------------------------------------------------------

PUBLISHED_BY = {"login": "hculap", "decision": "D-040", "read_by_person": False,
                "agent_check": "docs/build/evidence/content-check/thomson.yaml"}


def published(doc: dict, **pb) -> dict:
    return dict(doc, state="published", published_by=dict(PUBLISHED_BY, **pb))


def as_draft(doc: dict) -> dict:
    """The same file as a draft: a catalog seed entry may be published under D-040."""
    return {k: v for k, v in dict(doc, state="draft").items() if k != "published_by"}


@pytest.mark.req("R-A-83")
@pytest.mark.parametrize("name, doc", [("problem", numeric_problem()), ("problem", formal_problem()),
                                       ("catalog", {k: v for k, v in as_draft(o.load_yaml(REPO / "catalog" / "dark-matter.yaml")).items()
                                                   if k != "known_gaps"})])
def test_published_requires_published_by_and_a_draft_has_none(name, doc):
    assert accepts(doc, name), "the draft itself is valid"
    assert doc["state"] == "draft" and "published_by" not in doc
    assert accepts(published(doc), name), o.validate(published(doc), name)
    assert accepts(published(doc, read_by_person=True), name)
    assert o.validate(dict(doc, state="published"), name), "published without published_by"
    assert o.validate(dict(doc, published_by=PUBLISHED_BY), name), "a draft carries no published_by"
    # on `reviewed` the record is allowed and means nothing: a person's review decides (D-043)
    assert accepts(dict(published(doc), state="reviewed"), name), "a reviewed item keeps its publication record"
    assert accepts(dict(doc, state="reviewed"), name), "a reviewed item needs no publication record"
    for key in PUBLISHED_BY:
        assert o.validate(with_(published(doc), f"published_by/{key}", DELETE), name), key
    assert o.validate(with_(published(doc), "published_by/reviewed_by", "hculap"), name)
    for key, bad in (("login", "Some One"), ("login", "@hculap"), ("login", None),
                     ("decision", "D-40"), ("decision", "D-0400"), ("decision", "d-040"), ("decision", "D-040 "),
                     ("read_by_person", "false"), ("read_by_person", 0), ("read_by_person", None),
                     ("agent_check", "/etc/passwd"), ("agent_check", "docs/build/DECISIONS.md"),
                     ("agent_check", "docs/build/evidence/content-check/../../../x.yaml"),
                     ("agent_check", "docs/build/evidence/content-check/.hidden.yaml"),
                     ("agent_check", "docs/build/evidence/content-check/thomson.md"),
                     ("agent_check", "docs/build/evidence/content-check/a\nb.yaml"),
                     ("agent_check", "docs/build/evidence/content-check/" + "a" * 200 + ".yaml")):
        assert errors_at(with_(published(doc), f"published_by/{key}", bad), name, "published_by"), (key, bad)
    assert accepts(published(doc, agent_check="docs/build/evidence/content-check/formal/qho-1.yaml"), name)


def test_published_by_sits_on_the_family_and_covers_its_instances():
    fam = numeric_problem()
    assert all("state" not in i or i["state"] == "draft" for i in fam["instances"])
    one = with_(fam, "instances/0/state", "published")
    assert accepts(published(one), "problem"), "the family's one record covers its published instance"
    assert accepts(with_(published(fam), "instances/0/state", "draft"), "problem")
    assert o.validate(with_(published(one), "instances/0/published_by", PUBLISHED_BY), "problem"), (
        "an instance carries no record of its own")
    assert o.validate(dict(one, published_by=PUBLISHED_BY), "problem"), "a draft family carries no published_by"
    # A published instance under a draft family validates: the schema has only the two rules of D-040
    # (required when the family is published, forbidden on a draft). In the repository's own files the
    # guard refuses it, because no published_by stands behind it (tests/contracts/test_no_agent_reviewed.py).
    assert accepts(one, "problem")


@pytest.mark.parametrize("name, doc", [("problem", numeric_problem()), ("problem", formal_problem()),
                                       ("catalog", {k: v for k, v in as_draft(o.load_yaml(REPO / "catalog" / "dark-matter.yaml")).items()
                                                   if k != "known_gaps"})])
def test_known_gaps_is_an_optional_list_of_short_plain_strings_on_any_state(name, doc):
    """D-040 (c): the reader-facing gaps from the agent source check, shown by the site."""
    gaps = ["The table gives no error bound for N = 470.", "x" * 1200]
    assert "known_gaps" not in doc and accepts(doc, name), "optional"
    for state_doc in (doc, published(doc), dict(published(doc), state="reviewed")):
        assert accepts(dict(state_doc, known_gaps=gaps), name), state_doc["state"]
    assert accepts(dict(doc, known_gaps=["é, ℏ and a tab-free line"] * 20), name)
    for bad in ([], ["x"] * 21, [""], ["x" * 1201], ["two\nlines"], ["a\ttab"], ["nul\x00"], ["del\x7f"],
                ["c1\x85"], ["trailing newline\n"], [3], [None], "one string", {"gap": "x"}, None):
        assert errors_at(dict(doc, known_gaps=bad), name, "known_gaps"), bad


# ---------------------------------------------------------------------------
# Solution files (PRD Solution file L524-L535, Rules L554-L557, RULES 3.4)
# ---------------------------------------------------------------------------

def family_schemas() -> list[tuple[str, dict]]:
    out = []
    for fam in o.list_families(REPO):
        if o.load_problem(REPO, fam)["track"] == "numeric":
            out.append((fam, json.loads((REPO / "problems" / fam / "schema.json").read_text(encoding="utf-8"))))
    return out


def _leaves(node, defs):
    """Every leaf type schema reached from node, following local $refs."""
    if "$ref" in node:
        yield from _leaves(defs[node["$ref"].split("/")[-1]], defs)
        return
    t = node.get("type")
    if t == "object":
        for v in node.get("properties", {}).values():
            yield from _leaves(v, defs)
    elif t == "array":
        yield from _leaves(node["items"], defs)
    else:
        yield node


@pytest.mark.req("R-B-69")
def test_every_family_schema_is_a_json_schema_that_the_payload_must_satisfy():
    from jsonschema import Draft202012Validator

    fams = family_schemas()
    assert len(fams) >= 2
    for fam, sch in fams:
        Draft202012Validator.check_schema(sch)
        assert sch.get("$schema") == "https://json-schema.org/draft/2020-12/schema", fam
        good = solution()["payload"] if fam == "selftest" else None
        if good is not None:
            assert o.validate_with(good, sch) == []
        assert o.validate_with({"points": "none"}, sch), fam
        assert o.validate_with({"points": [["1", "0", "0"]], "extra": 1}, sch), fam


@pytest.mark.req("R-B-233")
def test_every_number_in_a_payload_is_decimal_text():
    for fam, sch in family_schemas():
        leaves = list(_leaves(sch, sch.get("$defs", {})))
        assert leaves, fam
        for leaf in leaves:          # RULES 3.4: every numeric leaf is a string with a decimal pattern
            assert leaf["type"] == "string" and leaf["pattern"].startswith("^-?(0|[1-9][0-9]*)"), (fam, leaf)
        assert o.validate_with({"points": [["0", "0", "1"], ["0", "0", "-1"]]}, sch) == [], fam
        for bad in (1, 0.5, -1, 1e300):
            assert o.validate_with({"points": [["0", "0", bad], ["0", "0", "-1"]]}, sch), (fam, bad)
        for bad in ("1.", ".5", "+1", "1/3", "0x1", "1 ", "NaN", "Infinity"):
            assert o.validate_with({"points": [["0", "0", bad], ["0", "0", "-1"]]}, sch), (fam, bad)


@pytest.mark.req("R-B-235", "R-B-236", "R-B-238")
@pytest.mark.parametrize("field", ["agent", "model", "method"])
def test_meta_agent_model_and_method_are_required_strings(field):
    assert errors_at(with_(solution(), f"meta/{field}", DELETE), "solution", "meta")
    for bad in (None, 1, ["x"]):
        assert errors_at(with_(solution(), f"meta/{field}", bad), "solution", f"meta/{field}"), bad
    assert errors_at(with_(solution(), f"meta/{field}", "plain text"), "solution", f"meta/{field}") == []


@pytest.mark.req("R-B-237")
def test_human_role_is_one_of_four():
    for ok in ("none", "prompt-only", "guided", "co-author"):
        assert errors_at(with_(solution(), "meta/human_role", ok), "solution", "meta/human_role") == []
    for bad in ("author", "None", "", None):
        assert errors_at(with_(solution(), "meta/human_role", bad), "solution", "meta/human_role"), bad
    assert errors_at(with_(solution(), "meta/human_role", DELETE), "solution", "meta")


@pytest.mark.req("R-B-240")
def test_meta_notes_is_optional():
    assert accepts(with_(solution(), "meta/notes", DELETE), "solution")
    assert accepts(with_(solution(), "meta/notes", None), "solution")
    assert accepts(with_(solution(), "meta/notes", "free text"), "solution")


@pytest.mark.req("R-D-264")
def test_derived_from_is_carried_by_the_solution_schema_and_the_lean_header():
    ref = "selftest/n-0002/" + "b" * 64
    for ok in (None, ref, "literature:thomson/n-0282"):
        assert errors_at(with_(solution(), "meta/derived_from", ok), "solution", "meta/derived_from") == []
    assert errors_at(with_(solution(), "meta/derived_from", "my earlier idea"), "solution", "meta/derived_from")
    assert "derived_from" in o.schema("solution")["properties"]["meta"]["required"]
    head = ("/- open-physics-problems\nproblem: qho@1\nagent: a\nmodel: m\nhuman_role: none\n"
            "derived_from: {}\n-/\n")
    for ok in ("none", ref, "literature:thomson/n-0282"):
        assert o.parse_lean_header(head.format(ok))["derived_from"] == ok
    for bad in ("my earlier idea", ""):
        with pytest.raises(o.ContractError):
            o.parse_lean_header(head.format(bad))
    with pytest.raises(o.ContractError):
        o.parse_lean_header(head.replace("derived_from: {}\n", ""))


# ---------------------------------------------------------------------------
# Schemas as frozen files (PRD Plan, Step 0)
# ---------------------------------------------------------------------------

def _receipt() -> dict:
    return {"contract": "opp-receipt/1", "diagnostic": True, "notice": "Diagnostic only.", "problem": "selftest/n-0002",
            "submission_sha256": SHA, "spec_id": SHA, "env_id": SHA, "outcome": "accepted", "code": None,
            "reason": None, "score": {"lo": "0.5", "hi": "0.5"}, "summary": None, "sandbox": "not-applicable",
            "seconds": 1.0, "host": {"run_id": "local-0123456789abcdef"}}


FROZEN = {
    # schema name: (a valid document, (path, value) that makes it invalid)
    "record": (record, ("run/run_id", "local-1")),
    "manifest": (lambda: json.loads(MANIFEST_FILE.read_text(encoding="utf-8")), ("main_sha", "HEAD")),
    "decision": (decision, ("entries/0/kind", "deletion")),
    "baseline": (baseline, ("published/decimals", "9")),
    "receipt": (_receipt, ("diagnostic", False)),
}


@pytest.mark.parametrize("name", [
    pytest.param("record", marks=pytest.mark.req("R-E-14")),
    pytest.param("manifest", marks=pytest.mark.req("R-E-15")),
    pytest.param("decision", marks=pytest.mark.req("R-E-16")),
    pytest.param("baseline", marks=pytest.mark.req("R-E-17")),
    pytest.param("receipt", marks=pytest.mark.req("R-E-18")),
])
def test_each_format_is_a_frozen_json_schema_with_a_valid_and_an_invalid_fixture(name):
    from jsonschema import Draft202012Validator

    sch = o.schema(name)
    Draft202012Validator.check_schema(sch)
    assert sch["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert sch["$id"] == f"{o.SCHEMA_BASE}{name}.schema.json"
    assert sch.get("additionalProperties") is False, "a frozen format admits no unknown top-level field"
    make, (path, value) = FROZEN[name]
    good = make()
    assert accepts(good, name), o.validate(good, name)
    assert errors_at(with_(good, path, value), name, path), (name, path)
    assert o.validate(dict(good, unknown_field=1), name)
