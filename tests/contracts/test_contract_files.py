"""The frozen contract files themselves: enums, claim fields, groups, solution paths, routes, the
decision layout and formal problem ids (RULES 1, 3, 4; brief Step 0).

Each test reads the frozen file (a schema, contracts/path-policy.yaml, RULES.md) and checks the
code that consumes it against it, so a copy that drifts fails here.
"""
from __future__ import annotations

import ast
import copy
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import build_index  # noqa: E402
import build_site  # noqa: E402
import ci  # noqa: E402
import judge_numeric as jn  # noqa: E402
import oppcore as o  # noqa: E402

SCHEMAS = REPO / "contracts" / "schemas"
DEFS = "https://contracts.opp.invalid/defs.schema.json#/$defs/"
POLICY = o.load_path_policy(REPO)
CONSUMERS = ("opp.py", "judge_numeric.py", "judge_lean.py", "build_index.py", "build_site.py", "ci.py",
             "reference_convert.py")


def schema_docs() -> dict[str, dict]:
    return {p.name: json.loads(p.read_text(encoding="utf-8")) for p in sorted(SCHEMAS.glob("*.schema.json"))}


def sites(keys: set[str]):
    """(file, json pointer, node) for every property named in `keys`, in every frozen schema."""
    def walk(node, where, name):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in keys and where.endswith("/properties"):
                    yield name, f"{where}/{k}", v
                yield from walk(v, f"{where}/{k}", name)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from walk(v, f"{where}/{i}", name)
    for name, doc in schema_docs().items():
        yield from walk(doc, "", name)


def values(node: dict, name: str) -> set[str]:
    """The value set a property schema allows: an enum, a const, or a $ref into defs."""
    if "$ref" in node:
        ref = node["$ref"]
        target = ref[len(DEFS):] if ref.startswith(DEFS) else ref.split("/")[-1]
        return set(o.schema("defs")["$defs"][target]["enum"])
    if "enum" in node:
        return set(node["enum"])
    if "const" in node:
        return {node["const"]}
    raise AssertionError(f"{name}: no enum, const or $ref")


# ---------------------------------------------------------------------------
# Outcomes (RULES 1.1)
# ---------------------------------------------------------------------------

RECORD_REL = ("records/selftest/n-0002/1455a2197e434742a43b00776f0780c920ae967416b64880138c2073c62b7e12/"
              "99c3147d143a6e4a232ca562b0e9b5ddce6c3760dc225b4244a2a7ab4183cbe6.gh-1001-1.bbe011be9688.json")


def _record() -> dict:
    """A submission record from the Step 0 fixture records branch (ada, run gh-1001-1)."""
    return json.loads((REPO / "tests/fixtures/step0/records" / RECORD_REL).read_text(encoding="utf-8"))


def _rename_outcomes(node, new: str):
    if isinstance(node, dict):
        return {k: (new if k == "outcome" and isinstance(v, str) else _rename_outcomes(v, new)) for k, v in node.items()}
    if isinstance(node, list):
        return [_rename_outcomes(v, new) for v in node]
    return node


def _validated_schemas(module: str) -> set[str]:
    """Schema names passed as literals to o.validate(...) in a tool module."""
    tree = ast.parse((REPO / "tools" / module).read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "validate"
                and isinstance(n.func.value, ast.Name) and n.func.value.id == "o" and len(n.args) == 2
                and isinstance(n.args[1], ast.Constant)):
            out.add(n.args[1].value)
    return out


@pytest.mark.req("R-E-06", "R-A-112")
def test_outcomes_are_one_frozen_enum_of_four():
    defs = set(o.schema("defs")["$defs"]["outcome"]["enum"])
    assert defs == {"accepted", "rejected", "inconclusive", "error"} == set(o.OUTCOMES)
    assert len(o.OUTCOMES) == 4 and set(o.EXIT_CODES) == defs
    found = {(f, w): values(n, f"{f}{w}") for f, w, n in sites({"outcome"})
             if "/if/" not in w}                      # if-clauses select one outcome, they define none
    assert {f for f, _ in found} >= {"judge-output.schema.json", "record.schema.json", "receipt.schema.json",
                                      "leaderboard.schema.json"}
    for where, allowed in found.items():
        assert allowed == defs, where
    rules = (REPO / "contracts" / "RULES.md").read_text(encoding="utf-8")
    table = rules.split("### 1.1 Judge outcomes", 1)[1].split("###", 1)[0]
    assert re.findall(r"^\| `([a-z]+)` \|", table, re.M) == list(o.OUTCOMES)
    assert {k: v for k, v in o.EXIT_CODES.items()} == {"accepted": 0, "rejected": 1, "error": 2, "inconclusive": 3}


@pytest.mark.req("R-A-112")
def test_a_judge_output_carries_exactly_one_outcome():
    s = o.schema("judge-output")
    assert "outcome" in s["required"] and s["additionalProperties"] is False
    assert set(s["properties"]["outcome"]["enum"]) == set(o.OUTCOMES)
    out = jn.run_numeric(REPO, "selftest/n-0002", REPO / "problems/selftest/starter/n-0002.json", "pr-check",
                         head_sha="0" * 40)
    assert out["outcome"] in o.OUTCOMES and not o.validate(out, "judge-output")
    for bad in (["accepted", "rejected"], "passed", None):
        assert o.validate(dict(out, outcome=bad), "judge-output"), bad
    assert o.validate({k: v for k, v in out.items() if k != "outcome"}, "judge-output")


@pytest.mark.req("R-E-06")
def test_the_judge_record_index_and_site_validate_against_the_outcome_enum(tmp_path):
    # the judges and the record writer validate what they emit
    assert "judge-output" in _validated_schemas("judge_numeric.py")
    assert "judge-output" in _validated_schemas("judge_lean.py")
    assert {"record", "judge-output"} <= _validated_schemas("ci.py")
    # the index refuses a record whose outcome is not in the enum
    rec = _record()
    assert build_index._check_record(rec, RECORD_REL, False) is None
    bad = _rename_outcomes(rec, "passed")
    assert build_index._check_record(bad, RECORD_REL, False).startswith("schema: ")
    # the site refuses an index whose outcome is not in the enum
    lb = json.loads((REPO / "tests/site/data/leaderboard.json").read_bytes())
    assert '"outcome"' in json.dumps(lb), "the site fixture must carry evaluations"
    for doc, ok in ((lb, True), (_rename_outcomes(lb, "passed"), False)):
        (tmp_path / "leaderboard.json").write_text(json.dumps(doc), encoding="utf-8")
        if ok:
            build_site._load_index_json(tmp_path, "leaderboard.json", "leaderboard")
        else:
            with pytest.raises(build_site.BuildError, match="does not validate against leaderboard"):
                build_site._load_index_json(tmp_path, "leaderboard.json", "leaderboard")


# ---------------------------------------------------------------------------
# Claims (RULES 1.2)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-E-07")
def test_claim_labels_are_one_enum_in_defs_and_every_use_refers_to_it():
    d = o.schema("defs")["$defs"]
    assert tuple(d["literature"]["enum"]) == o.LITERATURE_CLAIMS
    assert d["formalized"]["enum"] == ["none", "valid-provisional-statement", "formalized"]
    uses = list(sites({"literature"})) + [s for s in sites({"formalized"}) if "/people/" not in s[1]
                                          and "/agents/" not in s[1]]
    assert uses
    for f, w, node in uses:
        assert node.get("$ref", "").endswith(("#/$defs/literature", "#/$defs/formalized")), (f, w, node)
    claims = list(sites({"claims"}))
    assert claims and all(n.get("$ref", "").endswith("#/$defs/claims") for _f, _w, n in claims), claims
    # the site words every label and only those
    assert set(build_site.LITERATURE_TEXT) == set(o.LITERATURE_CLAIMS)


@pytest.mark.req("R-A-88")
def test_a_result_carries_five_separate_claim_fields():
    c = o.schema("defs")["$defs"]["claims"]
    five = ["valid", "platform_record", "literature", "formalized", "resolved"]
    assert c["required"] == five and sorted(c["properties"]) == sorted(five) and c["additionalProperties"] is False
    good = {"valid": True, "platform_record": False, "literature": "none", "formalized": "none", "resolved": False}
    lb = o.schema("leaderboard")
    assert "claims" in lb["$defs"]["result"]["required"]
    # one field cannot stand in for another: each is its own key with its own type
    from jsonschema import Draft202012Validator
    v = Draft202012Validator({"$ref": DEFS + "claims"}, registry=o._registry())
    assert not list(v.iter_errors(good))
    for k in five:
        assert list(v.iter_errors({x: y for x, y in good.items() if x != k})), k
    assert list(v.iter_errors(dict(good, record=True)))
    assert list(v.iter_errors(dict(good, literature=True)))


@pytest.mark.req("R-A-118")
def test_judge_output_contains_no_record_or_literature_claim():
    s = o.schema("judge-output")
    claim_words = {"claims", "platform_record", "record", "literature", "formalized", "resolved", "credit",
                   "improvement", "beats", "frontier"}
    assert s["additionalProperties"] is False and not claim_words & set(s["properties"])
    out = jn.run_numeric(REPO, "selftest/n-0002", REPO / "problems/selftest/starter/n-0002.json", "pr-check",
                         head_sha="0" * 40)
    assert out["outcome"] == "accepted" and not claim_words & set(out)
    for k in sorted(claim_words):
        assert o.validate(dict(out, **{k: True}), "judge-output"), k


# ---------------------------------------------------------------------------
# Publication states and scientific statuses (RULES 1.3, 1.4)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-E-29", "R-A-78")
def test_publication_states_are_one_frozen_enum():
    assert o.PUBLICATION_STATES == ("draft", "published", "reviewed")
    found = {(f, w): values(n, f + w) for f, w, n in sites({"state"})}
    # the definitions; a condition on the state (`if: state: const ...`) names a subset, checked below
    sources = {k: v for k, v in found.items() if k[0] in ("problem.schema.json", "catalog.schema.json")
               and "/if/" not in k[1]}
    assert {f for f, _ in sources} == {"problem.schema.json", "catalog.schema.json"}
    assert all(v == set(o.PUBLICATION_STATES) for v in sources.values()), sources
    # derived outputs list only what is public, a subset of the same enum
    assert all(v <= set(o.PUBLICATION_STATES) for v in found.values()), found
    assert set(build_site.STATE_LABELS) == set(o.PUBLICATION_STATES)


@pytest.mark.req("R-A-78")
def test_every_entry_has_exactly_one_publication_state():
    p, c = o.schema("problem"), o.schema("catalog")
    assert "state" in p["required"] and "state" in c["required"]
    entries = sorted((REPO / "problems").glob("*/problem.yaml")) + sorted((REPO / "catalog").glob("*.yaml"))
    assert len(entries) >= 20
    for f in entries:
        doc = o.load_yaml(f)
        assert isinstance(doc["state"], str) and doc["state"] in o.PUBLICATION_STATES, f
    prob = o.load_yaml(REPO / "problems/selftest/problem.yaml")
    for bad in (None, ["draft", "published"], "live"):
        assert o.validate(dict(prob, state=bad), "problem"), bad
    assert o.validate({k: v for k, v in prob.items() if k != "state"}, "problem")


@pytest.mark.req("R-E-30")
def test_scientific_statuses_are_one_frozen_enum():
    assert o.SCIENTIFIC_STATUSES == ("open", "claimed-resolution", "resolved", "needs-refresh")
    found = {(f, w): values(n, f + w) for f, w, n in sites({"scientific_status", "status"})
             if f in ("problem.schema.json", "catalog.schema.json", "problems-index.schema.json")}
    assert len(found) == 4, found
    assert all(v == set(o.SCIENTIFIC_STATUSES) for v in found.values()), found
    assert set(build_site.STATUS_LABELS) == set(o.SCIENTIFIC_STATUSES)


# ---------------------------------------------------------------------------
# Groups (RULES 1, PRD list view)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-A-60")
def test_every_kind_derives_exactly_one_of_the_six_groups():
    assert list(o.GROUPS.values()) == ["Open · record", "Open · object", "Open · theorem",
                                       "Known result · formalize", "Open · not yet verifiable", "Warm-up"]
    idx = o.schema("problems-index")
    assert idx["properties"]["groups"]["items"]["properties"]["id"]["enum"] == list(o.GROUPS)
    assert idx["properties"]["problems"]["items"]["properties"]["group"]["enum"] == list(o.GROUPS)
    p = o.schema("problem")
    family_kinds = p["properties"]["kind"]["enum"]
    instance_kinds = p["properties"]["instances"]["items"]["properties"]["kind"]["enum"]
    reached = set()
    for fk in family_kinds:
        g = o.problem_group({"kind": fk})
        assert g in o.GROUPS, fk
        reached.add(g)
        for ik in instance_kinds:
            gi = o.problem_group({"kind": fk}, ik)
            assert gi == o.problem_group({"kind": ik}) and gi in o.GROUPS, (fk, ik)
    assert reached == set(o.GROUPS) - {"open-unverifiable"}
    # a catalog entry has the single kind `unverifiable`, which is the sixth group and no other
    assert o.schema("catalog")["properties"]["kind"] == {"const": "unverifiable"}
    with pytest.raises(KeyError):
        o.problem_group({"kind": "unverifiable"})       # no problem family can land in it


# ---------------------------------------------------------------------------
# Solution paths (RULES 3.1) and routes (RULES 4)
# ---------------------------------------------------------------------------

H7 = "a1b2c3d"
PATHS = {
    "numeric": {
        "allowed": [f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7}.json",
                    f"problems/selftest/solutions/n-0002/Bob-2/2026-01-01-{H7}.json"],
        "disallowed": [f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7}.JSON",
                       f"problems/thomson/solutions/n-0282/alice/20261214-{H7}.json",
                       f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7}0.json",
                       f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7.upper()}.json",
                       f"problems/thomson/solutions/n-0282/2026-12-14-{H7}.json",
                       f"problems/thomson/solutions/alice/2026-12-14-{H7}.json",
                       f"problems/thomson/solutions/n-0282/-alice/2026-12-14-{H7}.json",
                       f"problems/thomson/solutions/n-0282/alice/sub/2026-12-14-{H7}.json"],
    },
    "formal": {
        "allowed": ["problems/qho/solutions/v1/bob.lean", "problems/qho/solutions/v12/Bob-2.lean"],
        "disallowed": ["problems/qho/solutions/v0/bob.lean", "problems/qho/solutions/1/bob.lean",
                       "problems/qho/solutions/v1/bob.json", "problems/qho/solutions/v1/bob/proof.lean",
                       "problems/qho/solutions/v01/bob.lean", "problems/qho/solutions/v1/bob-.lean"],
    },
}


@pytest.mark.req("R-B-72", "R-B-74", "R-E-21")
@pytest.mark.parametrize("track", ["numeric", "formal"])
def test_solution_paths_allowed_and_disallowed_on_each_track(track):
    for path in PATHS[track]["allowed"]:
        d = o.parse_solution_path(path, POLICY)
        assert d and d["track"] == track, path
        r = o.classify([o.Change("A", path)], POLICY)
        assert (r.route, r.ok) == (f"solution-{track}", True), (path, r)
    for path in PATHS[track]["disallowed"]:
        assert o.parse_solution_path(path, POLICY) is None, path
        r = o.classify([o.Change("A", path)], POLICY)
        assert (r.route, r.ok) == ("invalid", False), (path, r)


@pytest.mark.req("R-B-72")
def test_a_numeric_path_names_family_instance_login_date_and_hash():
    d = o.parse_solution_path(f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7}.json", POLICY)
    assert {k: d[k] for k in ("family", "instance", "login", "date", "h7", "track")} == {
        "family": "thomson", "instance": "n-0282", "login": "alice", "date": "2026-12-14", "h7": H7,
        "track": "numeric"}


@pytest.mark.req("R-B-74", "R-B-86")
def test_a_formal_path_names_the_statement_version_and_the_login():
    d = o.parse_solution_path("problems/selftest-lean/solutions/v1/alice.lean", POLICY)
    assert {k: d[k] for k in ("family", "version", "login", "track")} == {
        "family": "selftest-lean", "version": "1", "login": "alice", "track": "formal"}
    prob = o.load_problem(REPO, "selftest-lean")
    assert prob["version"] == prob["statement"]["version"] == int(d["version"])


@pytest.mark.req("R-B-244")
def test_a_numeric_file_name_is_a_date_and_the_first_7_hex_of_its_sha256():
    data = b'{"problem": "selftest/n-0002"}\n'
    h7 = o.sha256_hex(data)[:7]
    assert o.solution_name_ok(f"problems/selftest/solutions/n-0002/alice/2026-11-20-{h7}.json", data)
    assert not o.solution_name_ok(f"problems/selftest/solutions/n-0002/alice/2026-11-20-{o.sha256_hex(b'x')[:7]}.json",
                                  data)
    assert ci.filename_date_ok("2026-11-21", "2026-11-20T23:00:00Z")
    assert not ci.filename_date_ok("2026-11-22", "2026-11-20T23:00:00Z")
    assert not ci.filename_date_ok("2026-13-01", "2026-11-20T23:00:00Z")
    assert o.parse_solution_path(f"problems/selftest/solutions/n-0002/alice/26-11-20-{h7}.json", POLICY) is None


ROUTE_FIXTURES = {
    # route id: one changed path that the frozen policy classifies there
    "solution-numeric": f"problems/thomson/solutions/n-0282/alice/2026-12-14-{H7}.json",
    "solution-formal": "problems/qho/solutions/v1/bob.lean",
    "problem": "problems/thomson/verifier.py",
    "formal-env": "formal/lean-toolchain",
    "catalog": "catalog/x.yaml",
    "decision": "decisions/a/b/c.yaml",
    "platform": "tools/opp.py",
}


@pytest.mark.req("R-E-26")
def test_every_route_in_the_frozen_policy_has_a_classification_fixture():
    text = (REPO / "contracts" / "path-policy.yaml").read_text(encoding="utf-8")
    assert o.load_path_policy(REPO) == o.load_yaml_text(text, "path-policy.yaml")
    routes = [r["id"] for r in POLICY["routes"]] + [f"solution-{t}" for t in POLICY["solution_patterns"]]
    assert sorted(ROUTE_FIXTURES) == sorted(routes), "one fixture per route, and no route without one"
    for route, path in ROUTE_FIXTURES.items():
        r = o.classify([o.Change("A" if route.startswith("solution") else "M", path)], POLICY)
        assert (r.route, r.ok) == (route, True), (route, path, r)


# ---------------------------------------------------------------------------
# Decision layout (RULES 3.3)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-61")
@pytest.mark.parametrize("path, ok", [
    (f"decisions/thomson/n-0282/{'ab' * 32}.yaml", True),           # one file per submission
    ("decisions/thomson/n-0282/instance.yaml", True),               # one per problem, no submission
    ("decisions/thomson/n-0282/notes.yaml", False),
    (f"decisions/thomson/n-0282/{'ab' * 31}.yaml", False),
    (f"decisions/thomson/n-0282/{'AB' * 32}.yaml", False),
    (f"decisions/thomson/{'ab' * 32}.yaml", False),
    (f"decisions/thomson/n-0282/x/{'ab' * 32}.yaml", False),
    ("decisions/thomson/n-0282/instance.yml", False),
])
def test_decision_files_are_keyed_by_submission_hash_or_by_problem(path, ok):
    """The gate and the index read the same layout."""
    assert bool(ci.DECISION_PATH.fullmatch(path)) is ok
    assert bool(build_index.DECISION.fullmatch(path)) is ok
    rules = (REPO / "contracts" / "RULES.md").read_text(encoding="utf-8")
    assert "`decisions/<family>/<instance>/<submission hex>.yaml` — one per submission" in rules
    assert "`decisions/<family>/<instance>/instance.yaml`" in rules


# ---------------------------------------------------------------------------
# Formal problem ids (RULES 1, 3.2)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-86")
def test_a_formal_problem_is_one_instance_named_by_its_statement_version():
    rules = (REPO / "contracts" / "RULES.md").read_text(encoding="utf-8")
    assert "Formal instance id is `v<statement version>`, so formal problem ids are `<family>/v<n>`." in rules
    prob = o.load_problem(REPO, "selftest-lean")
    [inst] = o.instances(REPO, "selftest-lean")
    assert inst.id == f"v{prob['statement']['version']}" and inst.problem_id == "selftest-lean/v1"
    assert o.get_instance(REPO, "selftest-lean/v1") == inst
    with pytest.raises(o.ContractError):
        o.get_instance(REPO, "selftest-lean/v2")
    # the record's problem field and its path use the same id
    rec = copy.deepcopy(_record())
    rec["problem"] = inst.problem_id
    rec["submission"]["path"] = "problems/selftest-lean/solutions/v1/alice.lean"
    rec["result"]["score"] = None                     # a Lean proof has no score (RULES 3.2, 5.1)
    assert not o.validate(rec, "record")
    path = o.record_path(inst.problem_id, rec["submission"]["sha256"], rec["spec"]["spec_id"], "gh-1-1",
                         rec["submission"]["path"])
    assert path.startswith("records/selftest-lean/v1/")


# ---------------------------------------------------------------------------
# Single source (R-E-32): no consumer shadows oppcore, reads a schema itself, or lists an enum
# ---------------------------------------------------------------------------

def contract_ids() -> dict[str, str]:
    """{contract id: oppcore constant name} for the ids oppcore names (CONTRACT_*)."""
    return {v: k for k, v in vars(o).items() if k.startswith("CONTRACT_") and isinstance(v, str)}


def single_source_problems(sources: dict[str, str]) -> list[str]:
    """Places where a consumer redefines oppcore, lists a frozen enum, or reads a schema itself."""
    core = {n.name for n in ast.parse((REPO / "tools/oppcore.py").read_text(encoding="utf-8")).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith("_")}
    enums = {"OUTCOMES": set(o.OUTCOMES), "PUBLICATION_STATES": set(o.PUBLICATION_STATES),
             "SCIENTIFIC_STATUSES": set(o.SCIENTIFIC_STATUSES), "LITERATURE_CLAIMS": set(o.LITERATURE_CLAIMS),
             "GROUPS": set(o.GROUPS)}
    ids = contract_ids()
    problems = []
    for module, text in sources.items():
        tree = ast.parse(text)
        if not any(isinstance(n, ast.Import) and any(a.name == "oppcore" for a in n.names) for n in ast.walk(tree)):
            problems.append(f"{module}: does not import oppcore")
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in core:
                problems.append(f"{module}:{n.lineno}: redefines oppcore.{n.name}")
            if isinstance(n, (ast.Tuple, ast.List, ast.Set)) and len(n.elts) >= 2 and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.elts):
                vals = {e.value for e in n.elts}
                for name, s in enums.items():
                    if vals == s:
                        problems.append(f"{module}:{n.lineno}: a literal copy of oppcore.{name}")
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in ids:
                problems.append(f"{module}:{n.lineno}: spells out the contract id {n.value} "
                                f"(oppcore.{ids[n.value]})")
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(".schema.json") \
                    and "/" in n.value:
                problems.append(f"{module}:{n.lineno}: names a schema file path ({n.value})")
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and isinstance(n.right, ast.Constant) \
                    and n.right.value == "schemas":
                problems.append(f"{module}:{n.lineno}: builds a path into contracts/schemas")
    return problems


@pytest.mark.req("R-E-32", "R-E-162")
def test_no_consumer_shadows_oppcore_reads_a_schema_itself_or_lists_a_frozen_enum():
    """The checkable half of R-E-32: no consumer redefines oppcore, lists a frozen enum, reads a schema
    itself, or spells out a contract id that oppcore names. build_index.py still names its own two
    (opp-index/1, opp-problems/1), which oppcore does not name yet (an open item for build_index's owner)."""
    found = single_source_problems({m: (REPO / "tools" / m).read_text(encoding="utf-8") for m in CONSUMERS})
    assert not found, "\n".join(found)


@pytest.mark.req("R-E-32")
def test_each_contract_id_oppcore_names_is_a_schemas_own():
    """oppcore's CONTRACT_* constants are the `contract` const of a schema under contracts/schemas."""
    consts = {d["properties"]["contract"].get("const") for d in schema_docs().values()
              if isinstance(d.get("properties", {}).get("contract"), dict)}
    ids = contract_ids()
    assert {"opp-record/1", "opp-judge-output/1", "opp-receipt/1"} <= set(ids)
    assert set(ids) <= consts, sorted(set(ids) - consts)


@pytest.mark.parametrize("text, why", [
    ("import json\n", "does not import oppcore"),
    ("import oppcore as o\ndef canonical_json(x):\n    return x\n", "redefines oppcore.canonical_json"),
    ("import oppcore as o\nOUT = ('accepted', 'rejected', 'error', 'inconclusive')\n", "copy of oppcore.OUTCOMES"),
    ("import oppcore as o\nP = 'contracts/schemas/record.schema.json'\n", "names a schema file path"),
    ("import oppcore as o\nP = ROOT / 'contracts' / 'schemas'\n", "builds a path into contracts/schemas"),
    ("import oppcore as o\nC = 'opp-record/1'\n", "spells out the contract id opp-record/1 (oppcore.CONTRACT_RECORD)"),
    ("import oppcore as o\nd = {'contract': 'opp-judge-output/1'}\n", "spells out the contract id opp-judge-output/1"),
])
def test_the_single_source_scan_finds_a_planted_copy(text, why):
    [msg] = single_source_problems({"planted.py": text})
    assert why in msg, msg
