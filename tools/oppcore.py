"""Reference implementation of the frozen contracts (contracts/RULES.md).

Shared by tools/opp.py, tools/build_index.py, tools/build_site.py and the CI
scripts, so identities, policies and routes are implemented exactly once.

Dependencies (callers declare them in their PEP 723 headers):
    pyyaml==6.0.2, jsonschema==4.23.0, referencing==0.35.1

This module never executes submission code. Functions that touch the network
or run a judge live elsewhere.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import subprocess
import tomllib
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, Iterable

import yaml

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"
SCHEMA_BASE = "https://contracts.opp.invalid/"
PRIORITY_RULE = "opp-priority/1"

OUTCOMES = ("accepted", "rejected", "error", "inconclusive")
EXIT_CODES = {"accepted": 0, "rejected": 1, "error": 2, "inconclusive": 3}
PUBLICATION_STATES = ("draft", "published", "reviewed")
SCIENTIFIC_STATUSES = ("open", "claimed-resolution", "resolved", "needs-refresh")
LITERATURE_CLAIMS = ("none", "eligible-pending-review", "blocked-discrepancy", "confirmed", "below-literature")
GROUPS = {
    "open-record": "Open · record",
    "open-object": "Open · object",
    "open-theorem": "Open · theorem",
    "known-formalize": "Known result · formalize",
    "open-unverifiable": "Open · not yet verifiable",
    "warmup": "Warm-up",
}


class ContractError(ValueError):
    """Input violates a frozen contract. The message is safe to show."""


# ---------------------------------------------------------------------------
# Canonical JSON and hashing (RULES 2)
# ---------------------------------------------------------------------------

def _check_canonical(obj: Any, path: str = "$") -> None:
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return
    if isinstance(obj, int):
        return
    if isinstance(obj, float):
        raise ContractError(f"canonical JSON forbids non-integer numbers at {path}; write them as strings")
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise ContractError(f"canonical JSON needs string keys at {path}")
            _check_canonical(v, f"{path}.{k}")
        return
    if isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            _check_canonical(v, f"{path}[{i}]")
        return
    raise ContractError(f"type {type(obj).__name__} not allowed in canonical JSON at {path}")


def canonical_json(obj: Any) -> bytes:
    _check_canonical(obj)
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_id(data: bytes) -> str:
    return "sha256:" + sha256_hex(data)


def file_sha256_id(path: Path) -> str:
    return sha256_id(Path(path).read_bytes())


def bare_hex(identifier: str) -> str:
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", identifier or ""):
        raise ContractError(f"not a sha256 identifier: {identifier!r}")
    return identifier.split(":", 1)[1]


# ---------------------------------------------------------------------------
# Safe loading of untrusted JSON (verifier standard point 5; check N4)
# ---------------------------------------------------------------------------

MAX_NUMBER_LITERAL = 120          # characters in one JSON number literal
MAX_JSON_DEPTH = 32


def _reject_constant(name: str) -> Any:
    raise ContractError(f"non-finite value {name} is not allowed")


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict:
    out: dict = {}
    for k, v in pairs:
        if k in out:
            raise ContractError(f"duplicate key {k[:40]!r}")
        out[k] = v
    return out


def _depth_ok(raw: str, limit: int) -> None:
    depth = 0
    in_str = False
    esc = False
    for ch in raw:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "[{":
            depth += 1
            if depth > limit:
                raise ContractError(f"nesting deeper than {limit}")
        elif ch in "]}":
            depth -= 1


def _int(literal: str) -> int:
    if len(literal) > MAX_NUMBER_LITERAL:
        raise ContractError("number literal too long")
    return int(literal)


def _float(literal: str) -> Decimal:
    # Decimal keeps the exact text value (no binary rounding) and stays a JSON
    # "number" for schema validation, so "numbers must be decimal strings" rules
    # in a family schema still reject bare numbers.
    if len(literal) > MAX_NUMBER_LITERAL:
        raise ContractError("number literal too long")
    return Decimal(literal)


def load_untrusted_json(data: bytes, max_bytes: int) -> Any:
    """Parse hostile JSON: size cap first, strict UTF-8, no BOM, no NaN/Infinity,
    no duplicate keys, bounded depth, bounded number literals. Integers come back
    as int, other numbers as exact Decimal."""
    if len(data) > max_bytes:
        raise ContractError(f"file is {len(data)} bytes; the limit is {max_bytes}")
    if data.startswith(b"\xef\xbb\xbf"):
        raise ContractError("byte order mark not allowed")
    try:
        raw = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise ContractError("file is not valid UTF-8") from None
    _depth_ok(raw, MAX_JSON_DEPTH)
    try:
        return json.loads(
            raw,
            parse_constant=_reject_constant,
            object_pairs_hook=_no_duplicates,
            parse_int=_int,
            parse_float=_float,
        )
    except ContractError:
        raise
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ContractError(f"not valid JSON ({type(exc).__name__})") from None


# ---------------------------------------------------------------------------
# Exact decimals (RULES 5.1)
# ---------------------------------------------------------------------------

_DEC = re.compile(r"^[-+]?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]{1,3})?$")


def dec(text: str) -> Fraction:
    """Exact rational value of a decimal string. Rejects anything else."""
    if not isinstance(text, str) or len(text) > MAX_NUMBER_LITERAL or not _DEC.match(text):
        raise ContractError(f"not a decimal number: {str(text)[:40]!r}")
    return Fraction(text)


def fraction_to_decimal(x: Fraction, digits: int = 30, rounding: str = "down") -> str:
    """Render a rational as a decimal string with `digits` fractional digits,
    rounding toward -inf ("down") or +inf ("up"), so enclosures stay valid."""
    scale = 10 ** digits
    n = x * scale
    q = n.numerator // n.denominator  # floor
    if rounding == "up" and q * n.denominator != n.numerator:
        q += 1
    sign = "-" if q < 0 else ""
    q = abs(q)
    whole, frac = divmod(q, scale)
    return f"{sign}{whole}.{frac:0{digits}d}" if digits else f"{sign}{whole}"


# ---------------------------------------------------------------------------
# YAML and schema validation
# ---------------------------------------------------------------------------

def _normalize_yaml(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _normalize_yaml(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_yaml(v) for v in obj]
    if isinstance(obj, (_dt.date, _dt.datetime)):
        return obj.isoformat()
    if isinstance(obj, float):
        raise ContractError("YAML floats are not allowed; quote decimal numbers as strings")
    return obj


def load_yaml(path: Path) -> Any:
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > 2_000_000:
        raise ContractError(f"{path}: YAML file too large")
    return _normalize_yaml(yaml.safe_load(data.decode("utf-8")))


_REGISTRY = None


def _registry():
    global _REGISTRY
    if _REGISTRY is None:
        from referencing import Registry, Resource

        resources = []
        for p in sorted((CONTRACTS_DIR / "schemas").glob("*.json")):
            doc = json.loads(p.read_text(encoding="utf-8"))
            resources.append((doc["$id"], Resource.from_contents(doc)))
        _REGISTRY = Registry().with_resources(resources)
    return _REGISTRY


def schema(name: str) -> dict:
    return json.loads((CONTRACTS_DIR / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))


def validate(instance: Any, name: str) -> list[str]:
    """Validate against contracts/schemas/<name>.schema.json. Returns error strings."""
    from jsonschema import Draft202012Validator, FormatChecker

    v = Draft202012Validator(schema(name), registry=_registry(), format_checker=FormatChecker())
    errs = sorted(v.iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message[:300]}" for e in errs]


def validate_with(instance: Any, schema_doc: dict) -> list[str]:
    from jsonschema import Draft202012Validator

    v = Draft202012Validator(schema_doc)
    errs = sorted(v.iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message[:300]}" for e in errs]


# ---------------------------------------------------------------------------
# Problems
# ---------------------------------------------------------------------------

@dataclass
class Instance:
    family: str
    id: str
    params: dict
    kind: str
    baseline: str | None
    min_improvement: str | None
    problem: dict = field(repr=False)

    @property
    def problem_id(self) -> str:
        return f"{self.family}/{self.id}"


def problem_dir(repo: Path, family: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", family or ""):
        raise ContractError(f"bad family id {str(family)[:40]!r}")
    return Path(repo) / "problems" / family


def load_problem(repo: Path, family: str) -> dict:
    d = problem_dir(repo, family)
    data = load_yaml(d / "problem.yaml")
    errs = validate(data, "problem")
    if errs:
        raise ContractError(f"problems/{family}/problem.yaml: " + "; ".join(errs[:5]))
    if data["id"] != family:
        raise ContractError(f"problems/{family}/problem.yaml: id {data['id']!r} does not match its folder")
    if data["track"] == "formal" and data["version"] != data["statement"]["version"]:
        raise ContractError(f"problems/{family}/problem.yaml: version must equal statement.version")
    if data["track"] == "numeric":
        ids = [i["id"] for i in data["instances"]]
        if len(ids) != len(set(ids)):
            raise ContractError(f"problems/{family}/problem.yaml: duplicate instance ids")
    return data


def list_families(repo: Path) -> list[str]:
    root = Path(repo) / "problems"
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / "problem.yaml").is_file())


def instances(repo: Path, family: str) -> list[Instance]:
    prob = load_problem(repo, family)
    if prob["track"] == "formal":
        v = prob["statement"]["version"]
        return [Instance(family, f"v{v}", {}, prob["kind"], None, None, prob)]
    out = []
    for inst in prob["instances"]:
        out.append(Instance(family, inst["id"], inst["params"], inst["kind"], inst.get("baseline"),
                            inst.get("min_improvement"), prob))
    return out


def get_instance(repo: Path, problem_id: str) -> Instance:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}", problem_id or ""):
        raise ContractError(f"bad problem id {str(problem_id)[:80]!r}; expected <family>/<instance>")
    family, inst = problem_id.split("/")
    for i in instances(repo, family):
        if i.id == inst:
            return i
    raise ContractError(f"unknown instance {problem_id}")


# ---------------------------------------------------------------------------
# PEP 723 and env_id (RULES 2.2)
# ---------------------------------------------------------------------------

_PEP723 = re.compile(r"(?m)^# /// script\s*$\n(?P<body>(?:^#(?: .*)?$\n)+?)^# ///\s*$")


def parse_pep723(text: str) -> dict:
    m = _PEP723.search(text)
    if not m:
        raise ContractError("no PEP 723 script metadata block")
    body = "".join(line[2:] if line.startswith("# ") else line[1:] for line in m.group("body").splitlines(True))
    return tomllib.loads(body)


_PIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][A-Za-z0-9.+!-]*$")


def numeric_env(repo: Path, family: str, prob: dict | None = None) -> dict:
    prob = prob or load_problem(repo, family)
    text = (problem_dir(repo, family) / prob["verifier"]["entry"]).read_text(encoding="utf-8")
    meta = parse_pep723(text)
    deps = meta.get("dependencies", [])
    for dep in deps:
        if not _PIN.match(dep.replace(" ", "")):
            raise ContractError(f"verifier dependency {dep!r} is not pinned with ==")
    return {"contract": "opp-env/1", "track": "numeric", "python": prob["verifier"]["python"],
            "dependencies": sorted(d.replace(" ", "") for d in deps)}


FORMAL_ENV_FILES = ("formal/lean-toolchain", "formal/lake-manifest.json", "formal/lakefile.toml", "formal/comparator.json")


def formal_env(repo: Path) -> dict:
    inputs = {}
    for rel in FORMAL_ENV_FILES:
        p = Path(repo) / rel
        if not p.is_file():
            raise ContractError(f"formal environment file missing: {rel}")
        inputs[rel] = file_sha256_id(p)
    return {"contract": "opp-env/1", "track": "formal", "inputs": inputs}


def env_id(env: dict) -> str:
    return sha256_id(canonical_json(env))


# ---------------------------------------------------------------------------
# spec_id (RULES 2.3) and policy_id (RULES 2.4)
# ---------------------------------------------------------------------------

def spec_manifest(repo: Path, problem_id: str) -> tuple[dict, dict]:
    """Return (hashed manifest, env preimage)."""
    inst = get_instance(repo, problem_id)
    prob = inst.problem
    fam = inst.family
    base = f"problems/{fam}"
    if prob["track"] == "numeric":
        env = numeric_env(repo, fam, prob)
        v = prob["verifier"]
        judge = {"entry": v["entry"], "time_limit_s": v["time_limit_s"],
                 "max_solution_bytes": v["max_solution_bytes"], "python": v["python"]}
        inputs = {f"{base}/schema.json": file_sha256_id(Path(repo) / base / "schema.json"),
                  f"{base}/{v['entry']}": file_sha256_id(Path(repo) / base / v["entry"])}
        params = inst.params
        statement_version = prob["version"]
    else:
        env = formal_env(repo)
        f = prob["formal"]
        judge = {"theorem": f["theorem"], "time_limit_s": f["time_limit_s"],
                 "max_solution_bytes": f["max_solution_bytes"],
                 "permitted_axioms": sorted(f["permitted_axioms"])}
        inputs = {f"{base}/Challenge.lean": file_sha256_id(Path(repo) / base / "Challenge.lean")}
        params = {}
        statement_version = prob["statement"]["version"]
    manifest = {
        "contract": "opp-spec/1",
        "problem": inst.problem_id,
        "track": prob["track"],
        "statement_version": statement_version,
        "params": params,
        "judge": judge,
        "inputs": inputs,
        "env_id": env_id(env),
    }
    return manifest, env


def spec_id(repo: Path, problem_id: str) -> str:
    manifest, _ = spec_manifest(repo, problem_id)
    return sha256_id(canonical_json(manifest))


def stored_manifest(repo: Path, problem_id: str, main_sha: str) -> dict:
    manifest, env = spec_manifest(repo, problem_id)
    out = dict(manifest)
    out["env"] = env
    out["spec_id"] = sha256_id(canonical_json(manifest))
    out["main_sha"] = main_sha
    return out


def manifest_spec_id(stored: dict) -> str:
    """Recompute spec_id from a stored manifest (drop unhashed fields)."""
    hashed = {k: v for k, v in stored.items() if k not in ("spec_id", "main_sha", "env")}
    if env_id(stored["env"]) != hashed["env_id"]:
        raise ContractError("stored manifest env does not hash to its env_id")
    return sha256_id(canonical_json(hashed))


def policy_preimage(repo: Path, problem_id: str) -> dict:
    inst = get_instance(repo, problem_id)
    prob = inst.problem
    if prob["track"] == "formal":
        mi = "0"
    else:
        mi = inst.min_improvement or prob["comparison"]["min_improvement"]
    baseline_hash = None
    if inst.baseline:
        baseline_hash = file_sha256_id(problem_dir(repo, inst.family) / inst.baseline)
    return {"contract": "opp-policy/1", "objective": prob["objective"], "min_improvement": mi,
            "baseline": baseline_hash, "priority_rule": PRIORITY_RULE}


def policy_id(repo: Path, problem_id: str) -> str:
    return sha256_id(canonical_json(policy_preimage(repo, problem_id)))


def load_baseline(repo: Path, problem_id: str) -> dict | None:
    inst = get_instance(repo, problem_id)
    if not inst.baseline:
        return None
    data = load_yaml(problem_dir(repo, inst.family) / inst.baseline)
    errs = validate(data, "baseline")
    if errs:
        raise ContractError(f"baseline {inst.baseline}: " + "; ".join(errs[:5]))
    return data


# ---------------------------------------------------------------------------
# Comparison policy (RULES 5)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Enclosure:
    lo: Fraction
    hi: Fraction

    @staticmethod
    def of(score: dict) -> "Enclosure":
        lo, hi = dec(score["lo"]), dec(score["hi"])
        if lo > hi:
            raise ContractError("enclosure has lo > hi")
        return Enclosure(lo, hi)


def beats(objective: str, cand: Enclosure, inc: Enclosure, delta: Fraction) -> bool:
    if objective == "minimize":
        return cand.hi + delta < inc.lo
    if objective == "maximize":
        return cand.lo - delta > inc.hi
    raise ContractError(f"objective {objective!r} has no ordering")


def published_interval(published: dict, objective: str) -> Enclosure:
    v = dec(published["value"])
    basis = published["uncertainty"]["basis"]
    hw = dec(published["uncertainty"]["half_width"])
    if basis in ("stated", "assumed-rounding"):
        return Enclosure(v - hw, v + hw)
    unit = Fraction(1, 10 ** published["decimals"])
    if basis == "assumed-truncation":
        return Enclosure(v, v + unit) if objective == "minimize" else Enclosure(v - unit, v)
    raise ContractError(f"unknown uncertainty basis {basis!r}")


def overlaps(a: Enclosure, b: Enclosure) -> bool:
    return a.lo <= b.hi and b.lo <= a.hi


def literature_claim(objective: str, score: Enclosure, baseline: dict | None, delta: Fraction,
                     confirmed: bool) -> str:
    if not baseline or not baseline.get("published") or not baseline.get("recomputed"):
        return "none"
    pub = published_interval(baseline["published"], objective)
    rec = Enclosure.of(baseline["recomputed"])
    if not (beats(objective, score, pub, delta) and beats(objective, score, rec, delta)):
        return "none"
    if confirmed:
        return "confirmed"
    if not overlaps(pub, rec) and not baseline.get("discrepancy_note"):
        return "blocked-discrepancy"
    return "eligible-pending-review"


@dataclass
class Result:
    """One in-effect result of an instance, as the index sees it."""
    login: str
    submission_sha256: str
    first_seen: str
    pr: int | None
    score: Enclosure | None
    meta: dict | None = None


def priority_key(r: Result) -> tuple:
    return (r.first_seen, r.pr if r.pr is not None else 10 ** 12, r.submission_sha256)


@dataclass
class ReplayStep:
    result: Result | None          # None for the literature reference
    sets_record: bool
    incumbent_after: Enclosure | None


def replay(objective: str, results: Iterable[Result], reference: Enclosure | None,
           delta: Fraction) -> tuple[list[ReplayStep], Result | None]:
    """RULES 5.4. A result sets a record iff it beats, by the certified margin,
    the best bound among the reference and EVERY earlier valid result (whether or
    not that earlier result set a record). Returns (history, holder); holder is
    the last record-setter, or None while the literature reference holds."""
    if objective not in ("minimize", "maximize"):
        raise ContractError(f"objective {objective!r} has no ordering")
    ordered = sorted(results, key=priority_key)
    steps: list[ReplayStep] = []
    bound: Fraction | None = None      # min lo (minimize) / max hi (maximize) seen so far
    best: Enclosure | None = None

    def absorb(e: Enclosure) -> None:
        nonlocal bound, best
        if objective == "minimize":
            if bound is None or e.lo < bound:
                bound = e.lo
            if best is None or e.hi < best.hi:
                best = e
        else:
            if bound is None or e.hi > bound:
                bound = e.hi
            if best is None or e.lo > best.lo:
                best = e

    holder: Result | None = None
    if reference is not None:
        absorb(reference)
        steps.append(ReplayStep(None, False, reference))
    for r in ordered:
        if r.score is None:
            steps.append(ReplayStep(r, False, best))
            continue
        if bound is None:
            absorb(r.score)
            steps.append(ReplayStep(r, False, best))
            continue
        if objective == "minimize":
            sets = r.score.hi + delta < bound
        else:
            sets = r.score.lo - delta > bound
        absorb(r.score)
        if sets:
            holder = r
        steps.append(ReplayStep(r, sets, best))
    return steps, holder


# ---------------------------------------------------------------------------
# Paths and routes (RULES 3.1, 6)
# ---------------------------------------------------------------------------

def load_path_policy(repo: Path | None = None) -> dict:
    p = (Path(repo) / "contracts" / "path-policy.yaml") if repo else CONTRACTS_DIR / "path-policy.yaml"
    return load_yaml(p)


@dataclass
class Change:
    status: str          # A, M, D, R, T (git --name-status letters)
    path: str
    mode: str = "100644"  # git file mode of the new side
    old_path: str | None = None


@dataclass
class Route:
    route: str                      # solution-numeric | solution-formal | problem | ... | mixed-solution | invalid
    routes: list[str]               # union for non-solution PRs
    ok: bool
    message: str | None = None
    solution: dict | None = None    # parsed solution path fields


def _hygienic(path: str, policy: dict) -> bool:
    if len(path.encode("utf-8")) > policy["limits"]["max_path_bytes"]:
        return False
    if not path.isascii() or "\\" in path or path.startswith("/"):
        return False
    parts = path.split("/")
    return all(p and p not in (".", "..") and not p.startswith(".") for p in parts) or path.startswith(".github/")


def parse_solution_path(path: str, policy: dict) -> dict | None:
    for track in ("numeric", "formal"):
        m = re.fullmatch(policy["solution_patterns"][track], path)
        if m:
            d = m.groupdict()
            if not re.fullmatch(policy["login_pattern"], d["login"]):
                return None
            d["track"] = track
            return d
    return None


def classify(changes: list[Change], policy: dict) -> Route:
    msgs = policy["messages"]
    if not changes:
        return Route("platform", ["platform"], True, "no changed files")
    if len(changes) > policy["limits"]["max_changed_files"]:
        return Route("invalid", [], False, msgs["too-many-files"])
    sol_area = re.compile(policy["solutions_area"])
    for c in changes:
        for p in filter(None, (c.path, c.old_path)):
            if not _hygienic(p, policy):
                return Route("invalid", [], False, msgs["path-hygiene"])
        if c.mode in ("120000", "160000"):
            return Route("invalid", [], False, msgs["symlink"])
    in_solutions = [c for c in changes if sol_area.match(c.path) or (c.old_path and sol_area.match(c.old_path))]
    for c in in_solutions:
        if c.status != "A":
            return Route("invalid", [], False, msgs["solution-modified"])
    if in_solutions:
        if len(changes) > 1:
            return Route("mixed-solution", [], False, msgs["mixed-solution"])
        c = in_solutions[0]
        parsed = parse_solution_path(c.path, policy)
        if not parsed:
            return Route("invalid", [], False, msgs["bad-solution-path"])
        route = "solution-numeric" if parsed["track"] == "numeric" else "solution-formal"
        return Route(route, [route], True, None, parsed)
    routes: list[str] = []
    for c in changes:
        for p in filter(None, (c.path, c.old_path)):
            for r in policy["routes"]:
                if re.match(r["pattern"], p):
                    if r["id"] not in routes:
                        routes.append(r["id"])
                    break
    order = [r["id"] for r in policy["routes"]]
    routes.sort(key=order.index)
    return Route(routes[0] if len(routes) == 1 else "+".join(routes), routes, True)


def git_changes(repo: Path, base: str, head: str) -> list[Change]:
    """Changed files between merge-base(base, head) and head, with new-side modes.
    Paths come back NUL-separated, so hostile names cannot inject anything."""
    out = subprocess.run(["git", "-C", str(repo), "diff", "--no-renames", "-z", "--raw", "--no-abbrev",
                          f"{base}...{head}"], check=True, capture_output=True).stdout
    fields = out.split(b"\0")
    changes: list[Change] = []
    i = 0
    while i < len(fields) - 1:
        meta = fields[i].decode("ascii", errors="replace")
        if not meta.startswith(":"):
            i += 1
            continue
        parts = meta[1:].split()
        new_mode, status = parts[1], parts[4][0]
        path = fields[i + 1].decode("utf-8", errors="surrogateescape")
        changes.append(Change(status, path, new_mode))
        i += 2
    return changes


def solution_name_ok(path: str, data: bytes) -> bool:
    """Numeric file names end in the first 7 hex of the file's SHA-256."""
    m = re.search(r"-([0-9a-f]{7})\.json$", path)
    return bool(m) and sha256_hex(data).startswith(m.group(1))


def record_path(problem_id: str, submission_sha: str, spec: str, run_id: str) -> str:
    family, inst = problem_id.split("/")
    if not re.fullmatch(r"gh-[0-9]+-[0-9]+", run_id):
        raise ContractError(f"bad run_id {run_id!r}")
    return f"records/{family}/{inst}/{bare_hex(submission_sha)}/{bare_hex(spec)}.{run_id}.json"


def manifest_path(spec: str) -> str:
    return f"specs/{bare_hex(spec)}.json"


def problem_group(prob: dict, instance_kind: str | None = None) -> str:
    kind = instance_kind or prob["kind"]
    if kind == "warmup":
        return "warmup"
    return {"record": "open-record", "object": "open-object", "theorem": "open-theorem",
            "formalize": "known-formalize"}[kind]


LEAN_HEADER = re.compile(
    r"\A/- open-physics-problems\n"
    r"problem: (?P<family>[a-z0-9][a-z0-9-]{0,62})@(?P<version>[1-9][0-9]{0,3})\n"
    r"agent: (?P<agent>[^\n]{1,100})\n"
    r"model: (?P<model>[^\n]{1,100})\n"
    r"human_role: (?P<human_role>none|prompt-only|guided|co-author)\n"
    r"derived_from: (?P<derived_from>none|[a-z0-9-]+/[a-z0-9-]+/[0-9a-f]{64})\n"
    r"-/\n"
)


def parse_lean_header(text: str) -> dict:
    m = LEAN_HEADER.match(text)
    if not m:
        raise ContractError("the file must start with the open-physics-problems metadata header (see CONTRIBUTING.md)")
    return m.groupdict()
