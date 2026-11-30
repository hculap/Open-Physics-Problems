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
# Runner ids (RULES 2.3): bumped on any change to judge code that can change an outcome.
RUNNER_NUMERIC = "opp-judge-numeric/1"
RUNNER_LEAN = "opp-judge-lean/1"
# Contract ids (R-E-32): the `contract` const of each schema under contracts/schemas, named once here
# (tests/contracts checks each against its schema; no other tool spells one out).
CONTRACT_RECORD = "opp-record/1"
CONTRACT_JUDGE_OUTPUT = "opp-judge-output/1"
CONTRACT_RECEIPT = "opp-receipt/1"
CONTRACT_PENDING = "opp-pending/1"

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


_BAD_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069"
                        "\ud800-\udfff]")


def _check_strings(obj: Any) -> None:
    """Reject control characters (other than tab, newline, carriage return),
    bidirectional overrides and lone surrogates anywhere in keys or values."""
    stack = [obj]
    while stack:
        x = stack.pop()
        if isinstance(x, str):
            if _BAD_CHARS.search(x):
                raise ContractError("text contains a control, bidirectional-override or surrogate character")
        elif isinstance(x, dict):
            for k, v in x.items():
                stack.append(k)
                stack.append(v)
        elif isinstance(x, list):
            stack.extend(x)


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
        doc = json.loads(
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
    _check_strings(doc)
    return doc


# ---------------------------------------------------------------------------
# Exact decimals (RULES 5.1)
# ---------------------------------------------------------------------------

_DEC = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]{1,3})?")   # used with fullmatch (RULES 3.4)


def dec(text: str) -> Fraction:
    """Exact rational value of a decimal string. Rejects anything else."""
    if not isinstance(text, str) or len(text) > MAX_NUMBER_LITERAL or not _DEC.fullmatch(text):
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
        for k in obj:
            if not isinstance(k, str):
                raise ContractError(f"YAML mapping keys must be strings, got {type(k).__name__} {str(k)[:40]!r}")
        return {k: _normalize_yaml(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_yaml(v) for v in obj]
    if isinstance(obj, (_dt.date, _dt.datetime)):
        return obj.isoformat()
    if isinstance(obj, float):
        raise ContractError("YAML floats are not allowed; quote decimal numbers as strings")
    if isinstance(obj, (bytes, bytearray, set, frozenset, tuple)):
        raise ContractError(f"YAML value of type {type(obj).__name__} is not allowed")
    if obj is not None and not isinstance(obj, (str, int, bool)):
        raise ContractError(f"YAML value of type {type(obj).__name__} is not allowed")
    return obj


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate keys, anchors and aliases."""

    def compose_node(self, parent, index):  # type: ignore[override]
        if self.check_event(yaml.AliasEvent):
            raise ContractError("YAML aliases are not allowed")
        ev = self.peek_event()
        if getattr(ev, "anchor", None):
            raise ContractError("YAML anchors are not allowed")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):  # type: ignore[override]
        seen = set()
        for k, _ in node.value:
            key = self.construct_object(k, deep=True)
            if key in seen:
                raise ContractError(f"duplicate YAML key {str(key)[:40]!r}")
            seen.add(key)
        return super().construct_mapping(node, deep)


def load_yaml_text(text: str, name: str = "<yaml>") -> Any:
    if len(text) > 2_000_000:
        raise ContractError(f"{name}: YAML file too large")
    if _BAD_CHARS.search(text):
        raise ContractError(f"{name}: control, bidirectional-override or surrogate character")
    try:
        doc = _normalize_yaml(yaml.load(text, Loader=_StrictLoader))  # noqa: S506 (strict SafeLoader subclass)
    except ContractError:
        raise
    except RecursionError:
        raise ContractError(f"{name}: YAML nested too deeply") from None
    except (yaml.YAMLError, TypeError, ValueError) as exc:
        raise ContractError(f"{name}: not valid YAML ({type(exc).__name__})") from None
    _check_strings(doc)
    return doc


def load_yaml(path: Path) -> Any:
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > 2_000_000:
        raise ContractError(f"{path}: YAML file too large")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise ContractError(f"{path}: YAML file is not valid UTF-8") from None
    return load_yaml_text(text, str(path))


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
    state: str = "published"        # instances[].state (D-017): only a published instance accepts solutions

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
        return [Instance(family, f"v{v}", {}, prob["kind"], None, None, prob, "published")]
    out = []
    for inst in prob["instances"]:
        out.append(Instance(family, inst["id"], inst["params"], inst["kind"], inst.get("baseline"),
                            inst.get("min_improvement"), prob, inst.get("state", "published")))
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


_PIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][A-Za-z0-9.+!-]*")   # used with fullmatch


def numeric_env(repo: Path, family: str, prob: dict | None = None) -> dict:
    prob = prob or load_problem(repo, family)
    text = (problem_dir(repo, family) / prob["verifier"]["entry"]).read_text(encoding="utf-8")
    meta = parse_pep723(text)
    deps = meta.get("dependencies", [])
    for dep in deps:
        if not isinstance(dep, str) or not _PIN.fullmatch(dep.replace(" ", "")):
            raise ContractError(f"verifier dependency {dep!r} is not pinned with ==")
    exclude_newer = ((meta.get("tool") or {}).get("uv") or {}).get("exclude-newer")
    if not isinstance(exclude_newer, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                                                              exclude_newer):
        raise ContractError("verifier metadata needs [tool.uv] exclude-newer = \"YYYY-MM-DDTHH:MM:SSZ\" (RULES 2.2)")
    return {"contract": "opp-env/1", "track": "numeric", "python": prob["verifier"]["python"],
            "dependencies": sorted(d.replace(" ", "") for d in deps), "exclude_newer": exclude_newer}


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
        judge = {"runner": RUNNER_NUMERIC, "entry": v["entry"], "time_limit_s": v["time_limit_s"],
                 "max_solution_bytes": v["max_solution_bytes"], "python": v["python"]}
        inputs = {f"{base}/schema.json": file_sha256_id(Path(repo) / base / "schema.json"),
                  f"{base}/{v['entry']}": file_sha256_id(Path(repo) / base / v["entry"])}
        params = inst.params
        statement_version = prob["version"]
    else:
        env = formal_env(repo)
        f = prob["formal"]
        judge = {"runner": RUNNER_LEAN, "theorem": f["theorem"], "time_limit_s": f["time_limit_s"],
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


def printed_decimals(value: str) -> int:
    dec(value)
    if "e" in value.lower():
        raise ContractError("a published value is written without an exponent, as printed")
    return len(value.split(".", 1)[1]) if "." in value else 0


def published_interval(published: dict, objective: str | None = None) -> Enclosure:
    """RULES 5.3. The interval depends on the basis and, for truncation toward
    zero, on the sign of the printed value; never on the objective."""
    v = dec(published["value"])
    basis = published["uncertainty"]["basis"]
    hw = dec(published["uncertainty"]["half_width"])
    d = published["decimals"]
    if printed_decimals(published["value"]) != d:
        raise ContractError(f"decimals {d} does not match the digits printed in {published['value']!r}")
    unit = Fraction(1, 10 ** d)
    if basis == "stated":
        if hw <= 0:
            raise ContractError("a stated uncertainty must be positive")
        return Enclosure(v - hw, v + hw)
    if basis == "assumed-rounding":
        if hw != unit / 2:
            raise ContractError(f"assumed-rounding needs half_width = 5e-{d + 1}")
        return Enclosure(v - hw, v + hw)
    if basis == "assumed-truncation":
        if hw != unit:
            raise ContractError(f"assumed-truncation needs half_width = 1e-{d}")
        negative = published["value"].startswith("-")      # "-0.000" truncates a negative value
        return Enclosure(v - unit, v) if negative else Enclosure(v, v + unit)
    raise ContractError(f"unknown uncertainty basis {basis!r}")


def overlaps(a: Enclosure, b: Enclosure) -> bool:
    return a.lo <= b.hi and b.lo <= a.hi


def literature_claim(objective: str, score: Enclosure, baseline: dict | None, delta: Fraction,
                     confirmed: bool, *, reference_current: bool) -> str:
    """RULES 5.5. `confirmed` is True when a literature-confirmed decision exists
    for the submission. A discrepancy blocks the claim even with a decision. While
    the recomputed reference is not current (stale or unverified) no claim is made."""
    if not reference_current:
        return "none"
    if not baseline or not baseline.get("published") or not baseline.get("recomputed"):
        return "below-literature" if confirmed else "none"
    pub = published_interval(baseline["published"], objective)
    rec = Enclosure.of(baseline["recomputed"])
    if not (beats(objective, score, pub, delta) and beats(objective, score, rec, delta)):
        return "below-literature" if confirmed else "none"
    if not overlaps(pub, rec) and not baseline.get("discrepancy_note"):
        return "blocked-discrepancy"
    if confirmed:
        return "confirmed"
    return "eligible-pending-review"


def _same_enclosure(score: Any, rec: dict) -> bool:
    try:
        return Enclosure.of(score) == Enclosure.of(rec)
    except (ContractError, KeyError, TypeError):
        return False


def reference_state(baseline: dict | None, current_spec: str,
                    reference_records: list[dict]) -> tuple[Enclosure | None, str]:
    """RULES 5.3/5.4.2. The recomputed reference anchors the replay only if it was
    produced under the instance's current spec_id AND a `reference` record on the
    records branch backs it (same spec, run_id, configuration hash and source as
    `reference_config`, same enclosure by value). `reference_records` are the
    instance's reference record dicts (required; pass [] when there are none).
    A baseline that names a `reference_config` but has no `recomputed` yet is
    `unverified`, never `none`: it must not seed records (D-015 applies only when
    the baseline has no reference configuration at all). Current-spec runs of the same
    configuration (hash and source) that disagree make it `unverified`; runs of another
    configuration are ignored."""
    if reference_records is None:
        raise ContractError("reference_records is required; pass [] when there are none")
    cfg = (baseline or {}).get("reference_config")
    rec = (baseline or {}).get("recomputed")
    if not rec:
        return None, ("unverified" if cfg else "none")
    if not cfg:
        raise ContractError("baseline has `recomputed` without `reference_config`")
    if rec.get("spec_id") != current_spec:
        return None, "stale"
    if rec.get("config_sha256") != cfg.get("sha256"):
        return None, "unverified"
    # Only runs of the configuration in force count: an append-only record of an earlier
    # configuration (before a baseline correction, PRD L859) never wedges the instance (P2R4-04).
    cur_refs = [r for r in reference_records if r.get("run", {}).get("kind") == "reference"
                and r.get("spec", {}).get("spec_id") == current_spec
                and (r.get("reference") or {}).get("config_sha256") == cfg.get("sha256")
                and (r.get("reference") or {}).get("config_source") == cfg.get("source")]
    outcomes = {r.get("result", {}).get("outcome") for r in cur_refs} & {"accepted", "rejected"}
    scores = []
    for r in cur_refs:
        if r.get("result", {}).get("outcome") == "accepted":
            try:
                scores.append(Enclosure.of(r["result"]["score"]))
            except (ContractError, KeyError, TypeError):
                return None, "unverified"
    if len(outcomes) > 1 or any(not overlaps(x, y) for x in scores for y in scores):
        return None, "unverified"          # current-spec reference runs disagree (re-review P2R3-04)
    ok = any(r.get("run", {}).get("kind") == "reference"
             and r.get("spec", {}).get("spec_id") == current_spec
             and r.get("run", {}).get("run_id") == rec.get("run_id")
             and (r.get("reference") or {}).get("config_sha256") == rec.get("config_sha256")
             and (r.get("reference") or {}).get("config_source") == cfg.get("source")
             and r.get("result", {}).get("outcome") == "accepted"
             and _same_enclosure(r.get("result", {}).get("score"), rec)
             for r in reference_records)
    if not ok:
        return None, "unverified"
    return Enclosure.of(rec), "current"


def applicable_entries(entries: list[dict], path: str) -> list[dict]:
    """RULES 3.3: the decision entries that apply to the result at `path` (list order kept)."""
    return [e for e in entries if e.get("path") in (None, path)]


def is_revoked(entries: list[dict], path: str) -> bool:
    """RULES 3.3: the latest applicable revocation/reinstatement, in list order, decides."""
    state = False
    for e in applicable_entries(entries, path):
        if e.get("kind") == "revocation":
            state = True
        elif e.get("kind") == "reinstatement":
            state = False
    return state


@dataclass
class Result:
    """One in-effect result of an instance, as the index sees it."""
    login: str
    submission_sha256: str
    first_seen: str
    pr: int | None
    score: Enclosure | None
    meta: dict | None = None
    path: str = ""


def priority_key(r: Result) -> tuple:
    """RULES 5.4.1: first_seen, then PR number (no PR last), then sha256, then path."""
    return (r.first_seen, r.pr if r.pr is not None else 10 ** 12, r.submission_sha256, r.path)


def first_wins(results: Iterable[Result]) -> tuple[list[Result], Result | None]:
    """RULES 5.7 (formal track and `satisfy`): ordered by priority, the first
    valid result holds the credit; later ones are valid and not counted."""
    ordered = sorted(results, key=priority_key)
    return ordered, (ordered[0] if ordered else None)


def run_order(run_id: str) -> tuple[int, int]:
    m = re.fullmatch(r"gh-([0-9]{1,20})-([0-9]{1,6})", run_id)
    if not m:
        raise ContractError(f"bad run_id {run_id!r}")
    return int(m.group(1)), int(m.group(2))


def _flat(e: dict) -> dict:
    """A record file (record.schema.json) as the fields reconcile needs."""
    return {"spec_id": e["spec"]["spec_id"], "kind": e["run"]["kind"], "run_id": e["run"]["run_id"],
            "outcome": e["result"]["outcome"], "score": e["result"].get("score"), "record": e}


def reconcile(records: list[dict], current_spec: str) -> dict:
    """RULES 4, over one result's record files (record.schema.json dicts).

    Under the current spec, by run order: the result is in effect once it has an
    `accepted` evaluation of kind record or reverify (PRD); the deciding evaluation
    is the earliest such one and supplies the score. Without one, the earliest
    decisive `rejected` record/reverify makes it rejected; with only error or
    inconclusive record/reverify runs it is record-failed; with none, `none`.
    Any decisive disagreement among current-spec evaluations (accepted vs rejected,
    or accepted enclosures that do not overlap) flags `contradicted`; otherwise a
    later audit ending error or inconclusive flags audit-error / audit-inconclusive."""
    cur = sorted((_flat(e) for e in records if e["spec"]["spec_id"] == current_spec
                  and e["run"]["kind"] in ("record", "reverify", "audit")),
                 key=lambda f: run_order(f["run_id"]))
    rv = [f for f in cur if f["kind"] in ("record", "reverify")]
    accepted = [f for f in rv if f["outcome"] == "accepted"]
    rejected = [f for f in rv if f["outcome"] == "rejected"]
    if accepted:
        deciding, state = accepted[0], "in-effect"
    elif rejected:
        deciding, state = rejected[0], "rejected"
    elif rv:
        deciding, state = None, "record-failed"
    else:
        deciding, state = None, "none"
    decisive = [f for f in cur if f["outcome"] in ("accepted", "rejected")]
    flag = None
    if len({f["outcome"] for f in decisive}) > 1:
        flag = "contradicted"
    acc_scores = [Enclosure.of(f["score"]) for f in decisive if f["outcome"] == "accepted" and f["score"]]
    if flag is None and acc_scores:
        for x in acc_scores:
            for y in acc_scores:
                if not overlaps(x, y):
                    flag = "contradicted"
    if flag is None:
        audits = [f for f in cur if f["kind"] == "audit" and f["outcome"] in ("error", "inconclusive")
                  and deciding is not None and run_order(f["run_id"]) > run_order(deciding["run_id"])]
        if audits:
            flag = "audit-error" if audits[-1]["outcome"] == "error" else "audit-inconclusive"
    failed = [f for f in rv if f["outcome"] in ("error", "inconclusive")]
    return {"deciding": deciding["record"] if deciding else None, "state": state, "audit_flag": flag,
            "failed_attempts": len(failed) if state in ("record-failed", "none") else 0}


@dataclass
class ReplayStep:
    result: Result | None          # None for the literature reference
    sets_record: bool
    incumbent_after: Enclosure | None


def replay(objective: str, results: Iterable[Result], reference: Enclosure | None,
           delta: Fraction, *, reference_state: str) -> tuple[list[ReplayStep], Result | None]:
    """RULES 5.4. A result sets a record iff it beats, by the certified margin,
    the best bound among the reference and EVERY earlier valid result (whether or
    not that earlier result set a record). Returns (history, holder); holder is
    the last record-setter, or None while the literature reference holds."""
    if objective not in ("minimize", "maximize"):
        raise ContractError(f"objective {objective!r} has no ordering")
    ordered = sorted(results, key=priority_key)
    if reference_state in ("stale", "unverified"):
        # RULES 5.4.2: while the reference is pending re-verification no result sets a record
        return [ReplayStep(r, False, None) for r in ordered], None
    if reference_state not in ("current", "none"):
        raise ContractError(f"unknown reference state {reference_state!r}")
    if reference_state == "none" and reference is not None:
        raise ContractError("reference given with state 'none'")
    if reference_state == "current" and reference is None:
        raise ContractError("state 'current' needs a reference; pass reference_state='none' when there is none")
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


RUNNER_FILES = {
    RUNNER_NUMERIC: ("tools/judge_numeric.py", "tools/oppcore.py", "contracts/schemas/solution.schema.json",
                     "contracts/schemas/defs.schema.json", "contracts/schemas/judge-output.schema.json",
                     "tools/reference_convert.py"),
    RUNNER_LEAN: ("tools/judge_lean.py", "tools/oppcore.py", "contracts/schemas/solution.schema.json",
                  "contracts/schemas/defs.schema.json", "contracts/schemas/judge-output.schema.json"),
}


def runner_fingerprint(repo: Path, runner: str) -> str:
    """RULES 11: sha256 over (path, file hash) of the files a runner id names."""
    h = hashlib.sha256()
    for rel in sorted(RUNNER_FILES[runner]):
        fp = Path(repo) / rel
        h.update(rel.encode() + b"\0" + (hashlib.sha256(fp.read_bytes()).digest() if fp.is_file() else b"<absent>"))
    return "sha256:" + h.hexdigest()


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


ROOT_DOT_ENTRIES = (".github", ".claude", ".gitignore", ".gitattributes", ".python-version")


def _hygienic(path: str, policy: dict) -> bool:
    if len(path.encode("utf-8")) > policy["limits"]["max_path_bytes"]:
        return False
    if not path.isascii() or "\\" in path or path.startswith("/"):
        return False
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in path):
        return False
    parts = path.split("/")
    if parts[0] in ROOT_DOT_ENTRIES:
        parts = parts[1:] or ["root-file"]   # the allowed dot entries, at the root only
    return all(p and p not in (".", "..") and not p.startswith(".") for p in parts)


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


_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")


def record_path(problem_id: str, submission_sha: str, spec: str, run_id: str, solution_path: str) -> str:
    """RULES 3.2: records/<family>/<instance>/<submission hex>/<spec hex>.<run_id>.<p12>.json,
    where p12 is the first 12 hex of sha256(solution path), so two paths with the same bytes
    judged in one run never collide."""
    parts = problem_id.split("/")
    if len(parts) != 2 or not all(_ID.fullmatch(x) for x in parts):
        raise ContractError(f"bad problem id {problem_id[:80]!r}")
    family, inst = parts
    if not re.fullmatch(r"gh-[0-9]{1,20}-[0-9]{1,6}", run_id):
        raise ContractError(f"bad run_id {run_id!r}")
    p12 = sha256_hex(solution_path.encode("utf-8"))[:12]
    return f"records/{family}/{inst}/{bare_hex(submission_sha)}/{bare_hex(spec)}.{run_id}.{p12}.json"


def reference_record_path(problem_id: str, spec: str, run_id: str) -> str:
    """RULES 3.2: records/<family>/<instance>/reference/<spec hex>.<run_id>.json"""
    parts = problem_id.split("/")
    if len(parts) != 2 or not all(_ID.fullmatch(x) for x in parts):
        raise ContractError(f"bad problem id {problem_id[:80]!r}")
    if not re.fullmatch(r"gh-[0-9]{1,20}-[0-9]{1,6}", run_id):
        raise ContractError(f"bad run_id {run_id!r}")
    return f"records/{parts[0]}/{parts[1]}/reference/{bare_hex(spec)}.{run_id}.json"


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
    r"agent: (?P<agent>(?:(?!-/|/-)[\x20-\x7e]){1,100})\n"
    r"model: (?P<model>(?:(?!-/|/-)[\x20-\x7e]){1,100})\n"
    r"human_role: (?P<human_role>none|prompt-only|guided|co-author)\n"
    r"derived_from: (?P<derived_from>none|[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}/[0-9a-f]{64}"
    r"|literature:[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62})\n"
    r"-/\n"
)


def parse_lean_header(text: str, family: str | None = None, version: str | None = None) -> dict:
    """Parse the header; with family/version (from the solution path) also require that they match."""
    m = LEAN_HEADER.match(text)
    if not m:
        raise ContractError("the file must start with the open-physics-problems metadata header (see CONTRIBUTING.md)")
    d = m.groupdict()
    if family is not None and (d["family"] != family or d["version"] != str(version)):
        raise ContractError(f"the header names {d['family']}@{d['version']}, the path names {family}@{version}")
    return d


def same_content_paths(repo: Path, problem_id: str, data: bytes, exclude: str | None = None) -> list[str]:
    """RULES 2.1: solution files under the instance on this checkout whose bytes equal `data`."""
    inst = get_instance(repo, problem_id)
    folder = problem_dir(repo, inst.family) / "solutions" / inst.id
    want = sha256_hex(data)
    out = []
    if folder.is_dir():
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.is_symlink() and sha256_hex(f.read_bytes()) == want:
                rel = str(f.relative_to(repo))
                if rel != exclude:
                    out.append(rel)
    return out
