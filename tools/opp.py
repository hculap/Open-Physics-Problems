# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""opp: the one command-line tool a solver's agent uses (PRD "Downloads, scripts and agent
instructions"). Run it from a clone with only uv installed:

    uv run tools/opp.py list [--kind K] [--field F] [--track T] [--open] [--drafts] [--index FILE] [--json]
    uv run tools/opp.py show <id> [--index FILE] [--json]
    uv run tools/opp.py get <id> [--dir D]
    uv run tools/opp.py setup [--lean]
    uv run tools/opp.py new <id> --agent A --model M --human-role R [--derived-from X] [--login L]
                                 [--payload FILE] [--method TEXT] [--notes TEXT]
    uv run tools/opp.py verify [<id>] <file> [--unsandboxed] [--budget S] [--receipt FILE]
    uv run tools/opp.py submit [<id>] <file> [--login L] [--upstream OWNER/REPO] [--base REF] [--run]
    uv run tools/opp.py check-pr [--base main] [--login L]

`<id>` is `<family>/<instance>` (numeric), `<family>/v<n>` or `<family>@<n>` (formal), or a bare
`<family>` where that names one instance. OPP_AGENT and OPP_MODEL fill --agent and --model.

Exit codes. `verify` follows the outcome (contracts/RULES.md 1.1): 0 accepted, 1 rejected, 2 error,
3 inconclusive. `check-pr` exits 0 when the gate passes and 1 when it fails. Every command exits 2
on a usage or environment error, with the reason on stderr.

Everything `opp verify` prints is a diagnostic: anyone can write a receipt by hand, and only the
record run in CI counts. A Lean file is judged only inside the sandbox (Bubblewrap); where the
sandbox cannot start, `verify` refuses and exits 2. `--unsandboxed` is the solver's explicit choice
for a file they wrote themselves, and the receipt says `sandbox: unsandboxed`.

Only `submit` needs `gh`; everything else needs `git` and `uv`. `submit` prints the exact commands
and runs them only with `--run`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import oppcore as o

DEFAULT_REPO = TOOLS.parent
ZERO_SHA = "0" * 40
RECEIPT_CONTRACT = "opp-receipt/1"
RECEIPTS = Path(".opp") / "receipts"
SUBMIT_STAGE = Path(".opp") / "submit"
# Tests only: point the sandbox probe at another Bubblewrap binary (for example a missing one) to
# show the refusal. It changes only the probe, never how a judge starts its sandbox.
BWRAP_TEST_ENV = "OPP_TEST_BWRAP_PATH"
SANDBOX_PROBE = ("--ro-bind", "/", "/", "--unshare-all", "true")
NOT_INSTALLED = "this judge is not installed yet"
NOTICE = ("Diagnostic only: this receipt comes from a local run and is not the authoritative result. "
          "Only the record run in CI counts, and anyone can write a receipt by hand.")
UNSANDBOXED_NOTICE = ("UNSANDBOXED: the solver asked for --unsandboxed; in this mode the Lean judge runs the "
                      "file with the solver's own permissions, outside the sandbox.")
UNSANDBOXED_WARNING = ("WARNING: --unsandboxed runs this Lean file with your own permissions, outside the "
                       "sandbox. A Lean file is a program that runs while it is checked. The agent protocol "
                       "(AGENTS.md, Safety) forbids this for any file the agent did not write itself.")
LEAN_HEADER_ROLES = ("none", "prompt-only", "guided", "co-author")
MAX_INDEX_BYTES = 50_000_000
MAX_SNIFF_BYTES = 5_000_000          # the largest max_solution_bytes problem.schema.json allows
FAMILY_FILES = ("problem.yaml", "statement.md", "README.md", "schema.json", "verifier.py", "Challenge.lean")
FAMILY_DIRS = ("baselines", "starter")
_ID_TEXT = re.compile(r"([a-z0-9][a-z0-9-]{0,62})(?:/([a-z0-9][a-z0-9-]{0,62})|@([1-9][0-9]{0,3}))?")
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}")
_UPSTREAM = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}/[A-Za-z0-9._-]{1,100}")
_DERIVED = re.compile(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}/[0-9a-f]{64}"
                      r"|literature:[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}")
_TERMINAL_UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")


class Fail(Exception):
    """A usage or environment error: the message is printed and the command exits with `code`."""

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def safe(text: object) -> str:
    """Text from files on main is contributor-written: never let it drive the terminal."""
    return _TERMINAL_UNSAFE.sub("\ufffd", str(text))


def warn(message: str) -> None:
    print(safe(message), file=sys.stderr)


def _json_default(x):
    if isinstance(x, Decimal):
        return str(x)
    raise TypeError(f"not JSON serializable: {type(x).__name__}")


def dumps(doc) -> str:
    return json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False, default=_json_default) + "\n"


def tool(name: str, why: str) -> str:
    path = shutil.which(name)
    if not path:
        raise Fail(f"{name} is not installed; {why}")
    return path


def git(repo: Path, *args: str, check: bool = True, input: bytes | None = None) -> subprocess.CompletedProcess:
    exe = tool("git", "opp needs git")
    r = subprocess.run([exe, "-C", str(repo), *args], capture_output=True, timeout=300, check=False,
                       input=input, stdin=None if input is not None else subprocess.DEVNULL)
    if check and r.returncode != 0:
        detail = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Fail(f"git {args[0]} failed: {safe(detail[0] if detail else 'exit ' + str(r.returncode))}")
    return r


def git_head(repo: Path) -> str | None:
    try:
        r = git(repo, "rev-parse", "HEAD", check=False)
    except (Fail, OSError, subprocess.SubprocessError):
        return None
    sha = r.stdout.decode("ascii", "replace").strip()
    return sha if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha) else None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def read_capped(path: Path, limit: int) -> bytes:
    """Read at most `limit` bytes of a regular file; a larger file is an error."""
    if not path.is_file():
        raise Fail(f"{path}: no such file")
    with open(path, "rb") as fh:
        data = fh.read(limit + 1)
    if len(data) > limit:
        raise Fail(f"{path}: the file is larger than {limit} bytes, the limit for this problem")
    return data


def rel_to(repo: Path, path: Path) -> str | None:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return None


def display(repo: Path, path: Path) -> str:
    return rel_to(repo, path) or str(path)


def utc_today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def check_repo(repo: Path) -> Path:
    repo = Path(repo).resolve()
    if not (repo / "contracts" / "path-policy.yaml").is_file() or not (repo / "problems").is_dir():
        raise Fail(f"{repo} is not a clone of Open Physics Problems (no contracts/ or problems/)")
    return repo


# ---------------------------------------------------------------------------
# Problems
# ---------------------------------------------------------------------------

def parse_target(repo: Path, text: str) -> tuple[str, list[o.Instance]]:
    """<family>/<instance>, <family>/v<n>, <family>@<n> or <family> -> (family, instances)."""
    m = _ID_TEXT.fullmatch(text or "")
    if not m:
        raise Fail(f"bad problem id {safe(str(text)[:80])!r}; expected <family>/<instance>, "
                   "<family>/v<n> or <family>")
    family = m.group(1)
    if not (repo / "problems" / family / "problem.yaml").is_file():
        raise Fail(f"unknown problem family {family!r} (see `opp list`)")
    insts = o.instances(repo, family)
    want = m.group(2) or (f"v{m.group(3)}" if m.group(3) else None)
    if want is not None:
        insts = [i for i in insts if i.id == want]
        if not insts:
            prob = o.load_problem(repo, family)
            if prob["track"] == "formal":
                raise Fail(f"{family} is at statement version v{prob['statement']['version']}; "
                           f"there is no {want}")
            raise Fail(f"unknown instance {family}/{want} (see `opp show {family}`)")
    return family, insts


def one_instance(repo: Path, text: str) -> o.Instance:
    family, insts = parse_target(repo, text)
    if len(insts) != 1:
        raise Fail(f"{family} has {len(insts)} instances; name one, for example {insts[0].problem_id}")
    return insts[0]


def is_draft(inst: o.Instance) -> bool:
    return inst.problem["state"] == "draft" or inst.state == "draft"


def accepts_submissions(inst: o.Instance, policy: dict) -> bool:
    """RULES 6 and DECISIONS D-010, D-017 as the gate applies them."""
    prob = inst.problem
    if inst.state == "draft":
        return False
    if prob.get("selftest"):
        return True
    if prob["state"] not in ("published", "reviewed"):
        return False
    return (policy.get("tracks") or {}).get(prob["track"]) == "open"


def baseline_summary(repo: Path, inst: o.Instance) -> dict | None:
    try:
        base = o.load_baseline(repo, inst.problem_id)
    except (o.ContractError, OSError) as exc:
        return {"error": safe(exc)}
    if not base:
        return None
    pub = base["published"]
    out = {"value": pub["value"], "decimals": pub["decimals"], "basis": pub["uncertainty"]["basis"],
           "half_width": pub["uncertainty"]["half_width"], "source": pub["source"], "url": pub["url"],
           "retrieved": pub["retrieved"]}
    rec = base.get("recomputed")
    out["recomputed"] = {"lo": rec["lo"], "hi": rec["hi"]} if rec else None
    return out


def load_index(text: str | None) -> dict | None:
    """problems.json from the site or a local index build: {problem id: entry}."""
    if not text:
        return None
    path = Path(text)
    if path.is_dir():
        path = path / "problems.json"
    if not path.is_file():
        raise Fail(f"index file {path} not found")
    try:
        doc = o.load_untrusted_json(read_capped(path, MAX_INDEX_BYTES), MAX_INDEX_BYTES)
    except o.ContractError as exc:
        raise Fail(f"{path}: {exc}") from None
    errs = o.validate(doc, "problems-index")
    if errs:
        raise Fail(f"{path} is not a valid problems.json: {safe(errs[0])}")
    return {p["id"]: p for p in doc["problems"]}


def record_text(index: dict | None, pid: str) -> str:
    if index is None:
        return "n/a"
    entry = index.get(pid)
    if entry is None:
        return "not in the index"
    rec = entry.get("record")
    if not rec:
        return "none yet"
    score = rec.get("score")
    where = f"[{score['lo']}, {score['hi']}]" if score else "valid"
    return f"{where} by {rec['login']}" + (" (provisional)" if rec.get("provisional") else "")


def index_record(index: dict | None, pid: str):
    if index is None:
        return None
    entry = index.get(pid)
    return None if entry is None else entry.get("record")


def family_paths(repo: Path, inst: o.Instance) -> dict:
    prob = inst.problem
    base = Path("problems") / inst.family
    paths = {"problem": base / "problem.yaml", "statement": base / "statement.md"}
    if prob["track"] == "numeric":
        paths["schema"] = base / "schema.json"
        paths["verifier"] = base / prob["verifier"]["entry"]
        if inst.baseline:
            paths["baseline"] = base / inst.baseline
        starter = base / "starter" / f"{inst.id}.json"
        if (repo / starter).is_file():
            paths["starter"] = starter
        paths["solutions"] = base / "solutions" / inst.id
    else:
        paths["challenge"] = base / "Challenge.lean"
        for rel in o.FORMAL_ENV_FILES:
            paths[rel.split("/")[-1]] = Path(rel)
        paths["solutions"] = base / "solutions" / inst.id
    return {k: v.as_posix() for k, v in paths.items()}


def instance_info(repo: Path, inst: o.Instance, policy: dict, index: dict | None) -> dict:
    prob = inst.problem
    try:
        spec = o.spec_id(repo, inst.problem_id)
    except (o.ContractError, OSError) as exc:
        spec = f"unavailable ({safe(exc)})"
    try:
        policy_id = o.policy_id(repo, inst.problem_id)
    except (o.ContractError, OSError) as exc:
        policy_id = f"unavailable ({safe(exc)})"
    return {
        "id": inst.problem_id, "family": inst.family, "instance": inst.id, "title": prob["title"],
        "group": o.problem_group(prob, inst.kind), "kind": inst.kind, "track": prob["track"],
        "fields": list(prob["fields"]), "objective": prob["objective"],
        "state": "draft" if is_draft(inst) else prob["state"], "selftest": bool(prob.get("selftest")),
        "accepts_submissions": accepts_submissions(inst, policy), "params": inst.params,
        "spec_id": spec, "policy_id": policy_id, "baseline": baseline_summary(repo, inst),
        "record": index_record(index, inst.problem_id), "files": family_paths(repo, inst),
    }


# ---------------------------------------------------------------------------
# list, show, get
# ---------------------------------------------------------------------------

def list_rows(repo: Path, a) -> list[dict]:
    policy = o.load_path_policy(repo)
    rows = []
    for family in o.list_families(repo):
        try:
            insts = o.instances(repo, family)
        except (o.ContractError, OSError) as exc:
            warn(f"opp list: skipping problems/{family}: {exc}")
            continue
        for inst in insts:
            prob = inst.problem
            if prob.get("selftest"):
                continue          # self-test families never appear (RULES 7)
            if is_draft(inst) and not a.drafts:
                continue
            if a.kind and inst.kind != a.kind:
                continue
            if a.field and a.field not in prob["fields"]:
                continue
            if a.track and prob["track"] != a.track:
                continue
            if a.open and not accepts_submissions(inst, policy):
                continue
            rows.append({"id": inst.problem_id, "family": family, "title": prob["title"],
                         "group": o.problem_group(prob, inst.kind), "kind": inst.kind, "track": prob["track"],
                         "fields": list(prob["fields"]), "state": "draft" if is_draft(inst) else prob["state"],
                         "accepts_submissions": accepts_submissions(inst, policy),
                         "baseline": baseline_summary(repo, inst), "inst": inst})
    return rows


def cmd_list(a) -> int:
    repo = check_repo(a.repo)
    index = load_index(a.index)
    rows = list_rows(repo, a)
    for r in rows:
        r["record"] = index_record(index, r["id"])
    if a.json:
        sys.stdout.write(dumps({"problems": [{k: v for k, v in r.items() if k != "inst"} for r in rows]}))
        return 0
    if index is None:
        print("Records: not shown (no index). Pass --index <problems.json> from the site to see them.")
    for group, title in o.GROUPS.items():
        members = [r for r in rows if r["group"] == group]
        if not members:
            continue
        print(f"\n{title}")
        for r in members:
            b = r["baseline"]
            base = "none" if not b else (f"error ({b['error']})" if "error" in b else b["value"])
            flags = []
            if r["state"] == "draft":
                flags.append("draft")
            if not r["accepts_submissions"]:
                flags.append("not open for submissions")
            tail = f"  [{', '.join(flags)}]" if flags else ""
            print(safe(f"  {r['id']}  {r['track']} \u00b7 {r['kind']} \u00b7 {', '.join(r['fields'])}  "
                       f"baseline: {base}  record: {record_text(index, r['id'])}{tail}"))
            print(safe(f"      {r['title']}"))
    hidden = "" if a.drafts else " Drafts are hidden; pass --drafts to see them."
    print(f"\n{len(rows)} problem instance(s).{hidden}")
    return 0


def cmd_show(a) -> int:
    repo = check_repo(a.repo)
    index = load_index(a.index)
    policy = o.load_path_policy(repo)
    family, insts = parse_target(repo, a.id)
    statement_path = repo / "problems" / family / "statement.md"
    statement = statement_path.read_text(encoding="utf-8") if statement_path.is_file() else ""
    infos = [instance_info(repo, i, policy, index) for i in insts]
    if a.json:
        sys.stdout.write(dumps({"family": family, "statement": statement, "instances": infos}))
        return 0
    prob = insts[0].problem
    print(safe(f"{prob['title']}  ({family})"))
    print(safe(f"track: {prob['track']}  objective: {prob['objective']}  fields: {', '.join(prob['fields'])}  "
               f"state: {prob['state']}{'  (pipeline self-test)' if prob.get('selftest') else ''}"))
    if index is None:
        print("Records: not shown (no index). Pass --index <problems.json> from the site to see them.")
    for info in infos:
        print(f"\n== {info['id']}")
        print(safe(f"kind: {info['kind']}  group: {o.GROUPS[info['group']]}  "
                   f"accepts submissions: {'yes' if info['accepts_submissions'] else 'no'}"))
        print(safe(f"parameters: {json.dumps(info['params'], sort_keys=True)}"))
        print(safe(f"spec_id: {info['spec_id']}"))
        print(safe(f"policy_id: {info['policy_id']}"))
        b = info["baseline"]
        if not b:
            print("baseline: none")
        elif "error" in b:
            print(safe(f"baseline: error ({b['error']})"))
        else:
            print(safe(f"baseline: {b['value']} as printed ({b['decimals']} decimals, {b['basis']}, "
                       f"half width {b['half_width']}); {b['source']}, {b['url']}, retrieved {b['retrieved']}"))
            rec = b["recomputed"]
            if rec:
                state = ((index or {}).get(info["id"]) or {}).get("baseline", {}) or {}
                state = state.get("reference_state") if isinstance(state, dict) else None
                note = f"reference state: {state}" if state else "not verified here; pass --index for its reference state"
                print(safe(f"recomputed reference: [{rec['lo']}, {rec['hi']}] ({note})"))
            else:
                print("recomputed reference: none")
        print(safe(f"current record: {record_text(index, info['id'])}"))
        print("files:")
        for k, v in info["files"].items():
            print(safe(f"  {k}: {v}"))
    print("\n--- statement.md ---")
    print(safe(statement.rstrip("\n")))
    return 0


def cmd_get(a) -> int:
    repo = check_repo(a.repo)
    family, insts = parse_target(repo, a.id)
    src = repo / "problems" / family
    dest = Path(a.dir).resolve() / family
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise Fail(f"{dest} already exists and is not empty; choose another --dir")
    written = []
    for name in FAMILY_FILES:
        p = src / name
        if p.is_file() and not p.is_symlink():
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dest / name)
            written.append(name)
    for d in FAMILY_DIRS:
        for p in sorted((src / d).rglob("*")) if (src / d).is_dir() else []:
            if p.is_file() and not p.is_symlink():
                rel = p.relative_to(src)
                (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dest / rel)
                written.append(rel.as_posix())
            elif p.is_symlink():
                warn(f"opp get: skipping symbolic link problems/{family}/{p.relative_to(src).as_posix()}")
    prob = insts[0].problem
    if prob["track"] == "formal":
        for rel in o.FORMAL_ENV_FILES:
            p = repo / rel
            if p.is_file():
                (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dest / rel)
                written.append(rel)
    print(f"Wrote {len(written)} file(s) to {dest}:")
    for w in written:
        print(f"  {w}")
    if prob["track"] == "numeric":
        print("The verifier copy runs on its own: "
              "echo '{\"params\": {...}, \"payload\": {...}}' | uv run --script verifier.py")
    return 0


# ---------------------------------------------------------------------------
# new
# ---------------------------------------------------------------------------

def resolve_login(given: str | None, policy: dict) -> str:
    if given:
        login = given
    else:
        gh = shutil.which("gh")
        if not gh:
            raise Fail("pass --login <your GitHub login> (opp looks it up with `gh api user` only when gh is "
                       "installed and signed in)")
        r = subprocess.run([gh, "api", "user", "--jq", ".login"], capture_output=True, text=True,
                           timeout=120, check=False, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            raise Fail("`gh api user` could not read your GitHub login; sign in with `gh auth login` "
                       "or pass --login")
        login = r.stdout.strip()
    if not re.fullmatch(policy["login_pattern"], login or ""):
        raise Fail(f"{safe(login[:60])!r} is not a valid GitHub login")
    return login


def payload_from(path: Path, max_bytes: int):
    try:
        doc = o.load_untrusted_json(read_capped(path, max_bytes), max_bytes)
    except o.ContractError as exc:
        raise Fail(f"{path}: {exc}") from None
    if isinstance(doc, dict) and isinstance(doc.get("payload"), dict):
        return doc["payload"]            # a whole solution file
    if isinstance(doc, dict):
        return doc                       # a bare payload object
    raise Fail(f"{path}: expected a JSON object (a payload, or a solution file holding one)")


def cmd_new(a) -> int:
    repo = check_repo(a.repo)
    policy = o.load_path_policy(repo)
    inst = one_instance(repo, a.id)
    prob = inst.problem
    agent = a.agent if a.agent is not None else os.environ.get("OPP_AGENT")
    model = a.model if a.model is not None else os.environ.get("OPP_MODEL")
    if not agent:
        raise Fail("pass --agent or set OPP_AGENT (the agent that wrote the solution, e.g. 'Claude Code')")
    if not model:
        raise Fail("pass --model or set OPP_MODEL (the model id)")
    if a.derived_from and not _DERIVED.fullmatch(a.derived_from):
        raise Fail("--derived-from must be <family>/<instance>/<submission sha256 hex> or "
                   "literature:<family>/<instance>")
    login = resolve_login(a.login, policy)
    if prob["track"] == "numeric":
        path = new_numeric(repo, inst, login, agent, model, a)
    else:
        path = new_formal(repo, inst, login, agent, model, a)
    rel = display(repo, path)
    print(rel)
    warn(f"opp new: wrote {rel}. Work on it, then run `uv run tools/opp.py verify {rel}`.")
    if prob["track"] == "numeric":
        warn("opp new: the file name ends in the first 7 hex characters of its SHA-256; after an edit, "
             "`opp submit` renames it to match the new bytes.")
    return 0


def new_numeric(repo: Path, inst: o.Instance, login: str, agent: str, model: str, a) -> Path:
    prob = inst.problem
    max_bytes = prob["verifier"]["max_solution_bytes"]
    starter = repo / "problems" / inst.family / "starter" / f"{inst.id}.json"
    if a.payload:
        payload = payload_from(Path(a.payload), max_bytes)
        family_schema = json.loads((repo / "problems" / inst.family / "schema.json").read_text(encoding="utf-8"))
        errs = o.validate_with(payload, family_schema)
        if errs:
            raise Fail(f"{a.payload}: the payload does not match problems/{inst.family}/schema.json: {safe(errs[0])}")
    elif starter.is_file():
        payload = payload_from(starter, max_bytes)
    else:
        payload = {}
        warn("opp new: this problem has no starter; the payload is empty, fill it in before verifying")
    doc = {"problem": inst.problem_id, "payload": payload, "claimed_score": a.claimed_score,
           "meta": {"agent": agent, "model": model, "human_role": a.human_role, "method": a.method or "",
                    "derived_from": a.derived_from, "notes": a.notes}}
    errs = o.validate(doc, "solution")
    if errs:
        raise Fail(f"the solution file would not match the solution schema: {safe(errs[0])}")
    try:
        data = dumps(doc).encode("utf-8")
    except TypeError:
        raise Fail("the payload holds bare JSON numbers; numbers in a payload must be decimal strings") from None
    if len(data) > max_bytes:
        raise Fail(f"the solution file would be {len(data)} bytes; the limit for this problem is {max_bytes}")
    folder = repo / "problems" / inst.family / "solutions" / inst.id / login
    staging = repo / ".opp" / "new"        # ignored by git, so a crash leaves nothing under solutions/
    staging.mkdir(parents=True, exist_ok=True)
    tmp = staging / f"{secrets.token_hex(8)}.json"
    tmp.write_bytes(data)
    h7 = sha256_file(tmp)[:7]             # computed after writing, from the bytes on disk
    final = folder / f"{utc_today().isoformat()}-{h7}.json"
    if final.exists():
        tmp.unlink()
        raise Fail(f"{display(repo, final)} already exists")
    folder.mkdir(parents=True, exist_ok=True)
    os.replace(tmp, final)
    rel = display(repo, final)
    policy = o.load_path_policy(repo)
    if not o.parse_solution_path(rel, policy) or not o.solution_name_ok(rel, final.read_bytes()):
        raise Fail(f"internal error: {rel} does not match the solution path contract")
    return final


def new_formal(repo: Path, inst: o.Instance, login: str, agent: str, model: str, a) -> Path:
    prob = inst.problem
    version = prob["statement"]["version"]
    challenge = (repo / "problems" / inst.family / "Challenge.lean").read_text(encoding="utf-8")
    header = (f"/- open-physics-problems\nproblem: {inst.family}@{version}\nagent: {agent}\nmodel: {model}\n"
              f"human_role: {a.human_role}\nderived_from: {a.derived_from or 'none'}\n-/\n")
    text = header + challenge
    try:
        o.parse_lean_header(text, inst.family, version)
    except o.ContractError:
        raise Fail("the Lean header would be invalid: agent and model must be 1-100 printable ASCII "
                   "characters without '-/' or '/-'") from None
    data = text.encode("utf-8")
    if len(data) > prob["formal"]["max_solution_bytes"]:
        raise Fail("the challenge file is larger than this problem's max_solution_bytes")
    path = repo / "problems" / inst.family / "solutions" / f"v{version}" / f"{login}.lean"
    if path.exists():
        raise Fail(f"{display(repo, path)} already exists (one Lean solution per login and statement version)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if not o.parse_solution_path(display(repo, path), o.load_path_policy(repo)):
        raise Fail(f"internal error: {display(repo, path)} does not match the solution path contract")
    return path


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

def infer_problem(repo: Path, path: Path, policy: dict) -> str:
    """The problem a file is for: from its contract path, else from its own content."""
    rel = rel_to(repo, path)
    parsed = o.parse_solution_path(rel, policy) if rel else None
    if parsed:
        if parsed["track"] == "numeric":
            return f"{parsed['family']}/{parsed['instance']}"
        return f"{parsed['family']}/v{parsed['version']}"
    if path.suffix == ".lean":
        try:
            head = read_capped(path, 200_000).decode("utf-8", "replace")
            h = o.parse_lean_header(head)
        except o.ContractError as exc:
            raise Fail(f"{path}: {exc}; or pass the id: opp verify <family>/v<n> <file>") from None
        return f"{h['family']}/v{h['version']}"
    try:
        doc = o.load_untrusted_json(read_capped(path, MAX_SNIFF_BYTES), MAX_SNIFF_BYTES)
    except (o.ContractError, Fail):
        doc = None
    pid = doc.get("problem") if isinstance(doc, dict) else None
    if isinstance(pid, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}", pid):
        return pid
    raise Fail(f"cannot tell which problem {path} is for; pass the id: opp verify <family>/<instance> <file>")


def split_target(targets: list[str]) -> tuple[str | None, Path]:
    if len(targets) == 1:
        return None, Path(targets[0])
    if len(targets) == 2:
        return targets[0], Path(targets[1])
    raise Fail("expected [<id>] <file>")


def load_judge(module: str, function: str):
    """The judge module next to this file, or None when it is not installed yet."""
    if not (TOOLS / f"{module}.py").is_file():
        return None
    mod = importlib.import_module(module)
    return getattr(mod, function, None)


def make_receipt(out: dict, sandbox: str, run_id: str, host: dict | None = None) -> dict:
    """A receipt per contracts/schemas/receipt.schema.json. The schema allows no run_id field, so the
    local run id (RULES 2.5) goes into `host`."""
    notice = NOTICE + (" " + UNSANDBOXED_NOTICE if sandbox == "unsandboxed" else "")
    receipt = {
        "contract": RECEIPT_CONTRACT, "diagnostic": True, "notice": notice,
        "problem": out["problem"], "submission_sha256": out["submission_sha256"], "spec_id": out["spec_id"],
        "env_id": out["env_id"], "outcome": out["outcome"], "code": out.get("code"),
        "reason": out.get("reason"), "score": out.get("score"), "summary": out.get("summary"),
        "sandbox": sandbox, "seconds": out["seconds"],
        "host": {"run_id": run_id, "kind": out.get("kind"), "runner": out.get("runner"),
                 "path": out.get("path"), "head_sha": out.get("head_sha"), "budget_s": out.get("budget_s"),
                 "platform": sys.platform, "machine": platform.machine(), "opp_python": platform.python_version(),
                 **(host or {})},
    }
    errs = o.validate(receipt, "receipt")
    if errs:
        raise Fail(f"internal error: the receipt does not match receipt.schema.json: {safe(errs[0])}")
    return receipt


def local_outcome(repo: Path, inst: o.Instance, path: Path, code: str, reason: str, started: float,
                  runner: str, head: str) -> dict:
    """An `error` produced by opp itself (no judge ran), in the judge-output fields a receipt needs."""
    manifest, env = o.spec_manifest(repo, inst.problem_id)
    return {"problem": inst.problem_id, "submission_sha256": "sha256:" + sha256_file(path),
            "spec_id": o.sha256_id(o.canonical_json(manifest)), "env_id": o.env_id(env), "outcome": "error",
            "code": code, "reason": reason[:200], "score": None, "summary": None,
            "seconds": round(time.monotonic() - started, 3), "kind": "pr-check", "runner": runner,
            "path": display(repo, path)[:300], "head_sha": head, "budget_s": None}


def sandbox_problem() -> str | None:
    """None when Bubblewrap can start a sandbox here, else what is missing."""
    if not sys.platform.startswith("linux"):
        return ("the Lean sandbox (Bubblewrap) runs only on Linux: use WSL2 on Windows or a Linux virtual "
                "machine on macOS, or run check-pr in your fork's Actions")
    test_path = os.environ.get(BWRAP_TEST_ENV)
    bwrap = test_path or shutil.which("bwrap")
    if not bwrap:
        return "Bubblewrap (bwrap) is not installed; install it, for example `sudo apt install bubblewrap`"
    if not (os.path.isfile(bwrap) and os.access(bwrap, os.X_OK)):
        return f"Bubblewrap was not found at {bwrap}"
    try:
        r = subprocess.run([bwrap, *SANDBOX_PROBE], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=60, check=False)
    except OSError as exc:
        return f"Bubblewrap at {bwrap} could not be started ({exc.strerror})"
    except subprocess.TimeoutExpired:
        return f"Bubblewrap at {bwrap} did not start a sandbox within 60 s"
    if r.returncode != 0:
        lines = r.stderr.decode("utf-8", "replace").strip().splitlines()
        detail = f": {safe(lines[0][:200])}" if lines else ""
        return (f"Bubblewrap at {bwrap} could not start a sandbox (`bwrap {' '.join(SANDBOX_PROBE)}` exited "
                f"{r.returncode}{detail}). Where unprivileged user namespaces are restricted (Ubuntu 24.04), "
                "give bwrap an AppArmor profile that allows `userns`; see the Lean track page")
    return None


def finish_verify(repo: Path, out: dict, sandbox: str, run_id: str, receipt_arg: str | None,
                  host: dict | None = None) -> int:
    errs = o.validate(out, "judge-output") if "contract" in out else []
    if errs:
        raise Fail(f"the judge returned output that does not match judge-output.schema.json: {safe(errs[0])}")
    receipt = make_receipt(out, sandbox, run_id, host)
    family, instance = out["problem"].split("/")
    target = Path(receipt_arg) if receipt_arg else repo / RECEIPTS / f"{family}-{instance}-{run_id}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    text = dumps(receipt)
    target.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    score = out.get("score")
    what = out["outcome"] + (f", score [{score['lo']}, {score['hi']}]" if score else "")
    if out.get("code"):
        what += f", code {out['code']}"
    warn(f"opp verify: {what}")
    if out.get("reason") and "contract" in out:      # opp's own errors were explained already
        warn(f"opp verify: {out['reason']}")
    warn(f"opp verify: diagnostic receipt written to {display(repo, target)} (not the authoritative result)")
    return o.EXIT_CODES[out["outcome"]]


def cmd_verify(a) -> int:
    repo = check_repo(a.repo)
    policy = o.load_path_policy(repo)
    pid, path = split_target(a.target)
    path = path.resolve()
    if not path.is_file():
        raise Fail(f"{path}: no such file")
    inst = o.get_instance(repo, pid or infer_problem(repo, path, policy))
    track = inst.problem["track"]
    if (track == "formal") != (path.suffix == ".lean"):
        raise Fail(f"{inst.problem_id} is on the {track} track; its solutions are "
                   f"{'.lean' if track == 'formal' else '.json'} files")
    head = git_head(repo) or ZERO_SHA
    run_id = "local-" + secrets.token_hex(8)
    if track == "numeric":
        if a.unsandboxed:
            raise Fail("--unsandboxed applies only to Lean files")
        run_numeric = load_judge("judge_numeric", "run_numeric")
        if run_numeric is None:
            raise Fail(f"{NOT_INSTALLED}: tools/judge_numeric.py (the numeric judge) is missing")
        try:
            out = run_numeric(repo, inst.problem_id, path, "pr-check", a.budget, head_sha=head)
        except (o.ContractError, ValueError) as exc:
            raise Fail(f"the judge could not start: {exc}") from None
        # The judge always runs the verifier in its pinned environment: the exact CPython of
        # problem.yaml through uv, with the verifier's == pins and exclude-newer (env_id, RULES 2.2).
        pinned = {"environment": "pinned", "verifier_python": inst.problem["verifier"]["python"]}
        return finish_verify(repo, out, "not-applicable", run_id, a.receipt, pinned)
    return verify_formal(repo, inst, path, a, head, run_id)


def verify_formal(repo: Path, inst: o.Instance, path: Path, a, head: str, run_id: str) -> int:
    started = time.monotonic()
    mode = "unsandboxed" if a.unsandboxed else "sandboxed"
    if a.budget is not None:
        raise Fail("--budget applies only to numeric problems; Lean runs use the problem's time_limit_s")
    if a.unsandboxed:
        warn(UNSANDBOXED_WARNING)
    else:
        missing = sandbox_problem()
        if missing:
            warn(f"opp verify: refusing to judge this Lean file: {missing}. Lean files are judged only inside "
                 "the sandbox, and nothing was run. For a file you wrote yourself, --unsandboxed is the "
                 "explicit alternative.")
            out = local_outcome(repo, inst, path, "sandbox", f"the Lean sandbox could not start: {missing}",
                                started, o.RUNNER_LEAN, head)
            finish_verify(repo, out, mode, run_id, a.receipt)
            return 2
    run_lean = load_judge("judge_lean", "run_lean")
    if run_lean is None:
        warn(f"opp verify: {NOT_INSTALLED}: tools/judge_lean.py (the Lean judge) is missing; nothing was judged")
        out = local_outcome(repo, inst, path, "environment",
                            f"{NOT_INSTALLED}: tools/judge_lean.py is missing", started, o.RUNNER_LEAN, head)
        finish_verify(repo, out, mode, run_id, a.receipt)
        return 2
    try:
        out = run_lean(repo, inst.problem_id, path, "pr-check", sandbox=not a.unsandboxed, head_sha=head)
    except (o.ContractError, ValueError) as exc:
        raise Fail(f"the judge could not start: {exc}") from None
    return finish_verify(repo, out, mode, run_id, a.receipt)


# ---------------------------------------------------------------------------
# check-pr
# ---------------------------------------------------------------------------

def resolve_base(repo: Path, name: str) -> tuple[str, str]:
    """(the ref used, its commit sha); `main` falls back to `origin/main` in a fresh clone."""
    if not _REF.fullmatch(name or "") or ".." in name:
        raise Fail(f"bad --base {safe(str(name)[:80])!r}")
    for ref in ([name] if "/" in name or re.fullmatch(r"[0-9a-f]{7,40}", name) else [name, f"origin/{name}"]):
        r = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
        sha = r.stdout.decode("ascii", "replace").strip()
        if r.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", sha):
            return ref, sha
    raise Fail(f"base {name!r} not found; fetch it (`git fetch origin main`) or pass --base <ref>")


def _mode_of(path: Path) -> str:
    st = os.lstat(path)
    if os.path.islink(path):
        return "120000"
    if path.is_dir():
        return "160000"        # an untracked nested repository
    return "100755" if st.st_mode & 0o111 else "100644"


def working_changes(repo: Path, base_sha: str) -> tuple[list[o.Change], bool]:
    """The PR this working tree would make: committed, staged, unstaged and untracked changes
    relative to merge-base(base, HEAD). With a clean tree this is exactly oppcore.git_changes,
    the function the CI gate uses. Returns (changes, tree_is_clean)."""
    status = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    if not status:
        return o.git_changes(repo, base_sha, "HEAD"), True
    mb = git(repo, "merge-base", base_sha, "HEAD").stdout.decode("ascii").strip()
    out = git(repo, "diff", "--no-renames", "-z", "--raw", "--no-abbrev", mb).stdout
    fields = out.split(b"\0")
    changes: list[o.Change] = []
    i = 0
    while i < len(fields) - 1:
        meta = fields[i].decode("ascii", errors="replace")
        if not meta.startswith(":"):
            i += 1
            continue
        parts = meta[1:].split()
        changes.append(o.Change(parts[4][0], fields[i + 1].decode("utf-8", errors="surrogateescape"), parts[1]))
        i += 2
    seen = {c.path for c in changes}
    others = git(repo, "ls-files", "--others", "--exclude-standard", "-z").stdout.split(b"\0")
    for raw in others:
        if not raw:
            continue
        p = raw.decode("utf-8", errors="surrogateescape").rstrip("/")
        if p not in seen:
            changes.append(o.Change("A", p, _mode_of(repo / p)))
    return changes, False


def _show(repo: Path, sha: str, rel: str) -> bytes | None:
    r = git(repo, "show", f"{sha}:{rel}", check=False)
    return r.stdout if r.returncode == 0 else None


def solution_checks(repo: Path, base_sha: str, rel: str, parsed: dict, policy: dict,
                    login: str | None, committed: bool = False) -> list[str]:
    """The gate's file rules that need no API, read against the base commit. The file is read from
    HEAD with `committed`, else from the working tree. Returns failures."""
    msgs = policy["messages"]
    family = parsed["family"]
    raw = _show(repo, base_sha, f"problems/{family}/problem.yaml")
    if raw is None:
        return [f"the family {family} does not exist on the base commit"]
    prob = o.load_yaml_text(raw.decode("utf-8"), f"problems/{family}/problem.yaml")
    if o.validate(prob, "problem"):
        return [f"problems/{family}/problem.yaml on the base commit is not valid"]
    if prob["track"] != parsed["track"]:
        return [f"{family} is on the {prob['track']} track; this file is a {parsed['track']} solution"]
    fails = []
    if (policy.get("tracks") or {}).get(prob["track"]) != "open" and not prob.get("selftest"):
        fails.append(msgs["track-closed"])
    if prob["state"] not in ("published", "reviewed") and not prob.get("selftest"):
        fails.append(msgs["not-open"])
    if login is not None and parsed["login"] != login:
        fails.append(f"the login in the path ({parsed['login']}) is not {login}; it must equal the PR author's login")
    path = repo / rel
    if committed:
        content = _show(repo, "HEAD", rel)
        if content is None:
            return fails + [f"{rel} is not in HEAD"]
    elif not path.is_file():
        return fails + [f"{rel} is not in the working tree"]
    if prob["track"] == "numeric":
        inst = next((i for i in prob["instances"] if i["id"] == parsed["instance"]), None)
        if inst is None:
            return fails + [f"the instance {family}/{parsed['instance']} does not exist on the base commit"]
        if inst.get("state", "published") == "draft":
            fails.append(msgs["not-open"])
        limit = prob["verifier"]["max_solution_bytes"]
    else:
        if parsed["version"] != str(prob["statement"]["version"]):
            fails.append(f"{family} is at statement version {prob['statement']['version']}, "
                         f"the path names v{parsed['version']}")
        limit = prob["formal"]["max_solution_bytes"]
    if committed:
        data = content if len(content) <= limit else None
    else:
        data = path.read_bytes() if path.stat().st_size <= limit else None
    if data is None:
        return fails + [f"the file is larger than {limit} bytes, the limit for this problem"]
    if prob["track"] == "numeric":
        try:
            day = dt.date.fromisoformat(parsed["date"])
            if day > utc_today() + dt.timedelta(days=1):
                fails.append(f"the date in the file name ({parsed['date']}) is in the future")
        except ValueError:
            fails.append(f"the date in the file name ({parsed['date']}) is not a calendar date")
        if not o.solution_name_ok(rel, data):
            fails.append(f"the file name must end in the first 7 hex characters of its SHA-256 "
                         f"({hashlib.sha256(data).hexdigest()[:7]}); `opp submit` names it for you")
        fails += _numeric_content(repo, base_sha, family, parsed["instance"], data)
    else:
        try:
            o.parse_lean_header(data.decode("utf-8", "replace"), family, parsed["version"])
        except o.ContractError as exc:
            fails.append(msgs["header-mismatch"] if "the path names" in str(exc) else str(exc))
    blob = git(repo, "hash-object", "--stdin", input=data).stdout.decode("ascii").strip()
    folder = f"problems/{family}/solutions/{parsed.get('instance') or 'v' + parsed['version']}/"
    listing = git(repo, "ls-tree", "-r", "-z", base_sha, "--", folder).stdout.split(b"\0")
    for entry in listing:
        if entry and entry.split(b"\t", 1)[0].split()[2].decode("ascii") == blob:
            other = entry.split(b"\t", 1)[1].decode("utf-8", "replace")
            fails.append(f"{msgs['duplicate-content']} ({safe(other)})")
    return fails


def _numeric_content(repo: Path, base_sha: str, family: str, instance: str, data: bytes) -> list[str]:
    try:
        doc = o.load_untrusted_json(data, len(data))
    except o.ContractError as exc:
        return [f"the file is not acceptable JSON: {exc}"]
    if o.validate(doc, "solution"):
        return ["the file does not match the solution schema (run `opp verify` for the details)"]
    if doc["problem"] != f"{family}/{instance}":
        return [f"the file names problem {safe(doc['problem'])} but its path is for {family}/{instance}"]
    raw = _show(repo, base_sha, f"problems/{family}/schema.json")
    if raw is None:
        return [f"problems/{family}/schema.json is missing on the base commit"]
    if o.validate_with(doc["payload"], json.loads(raw)):
        return [f"the payload does not match problems/{family}/schema.json (run `opp verify` for the details)"]
    return []


def gate(repo: Path, base: str, login: str | None, committed: bool = False) -> dict:
    ref, base_sha = resolve_base(repo, base)
    raw = _show(repo, base_sha, "contracts/path-policy.yaml")
    if raw is None:
        raise Fail(f"contracts/path-policy.yaml is missing on {ref}")
    policy = o.load_yaml_text(raw.decode("utf-8"), f"{ref}:contracts/path-policy.yaml")
    if committed:      # exactly what a push of HEAD would put in the PR, as the CI gate reads it
        changes, clean = o.git_changes(repo, base_sha, "HEAD"), True
    else:
        changes, clean = working_changes(repo, base_sha)
    route = o.classify(changes, policy)
    fails = [] if route.ok else [route.message]
    if route.ok and route.route in ("solution-numeric", "solution-formal"):
        fails += solution_checks(repo, base_sha, changes[0].path, route.solution, policy, login, committed)
    return {"base": ref, "base_sha": base_sha, "clean": clean, "changes": changes, "route": route,
            "failures": fails, "ok": not fails}


def cmd_check_pr(a) -> int:
    repo = check_repo(a.repo)
    g = gate(repo, a.base, a.login, a.committed)
    route = g["route"]
    print(f"base: {g['base']} ({g['base_sha'][:12]})"
          + ("  (committed changes only)" if a.committed else
             "" if g["clean"] else "  (includes uncommitted and untracked files)"))
    for c in g["changes"][:50]:
        print(safe(f"  {c.status} {c.path}"))
    if len(g["changes"]) > 50:
        print(f"  ... and {len(g['changes']) - 50} more")
    print(f"route: {route.route}")
    if route.message and route.ok:
        print(f"message: {route.message}")
    for f in g["failures"]:
        print(safe(f"FAIL: {f}"))
    if route.route in ("solution-numeric", "solution-formal"):
        print("not checked locally (CI reads them from the API): the PR author's login, the open-PR limit, "
              "copies of this file in other open PRs" + (", and the judge" if g["ok"] else ""))
    print(f"gate: {'pass' if g['ok'] else 'fail'}")
    return 0 if g["ok"] else 1


# ---------------------------------------------------------------------------
# submit
# ---------------------------------------------------------------------------

def gh_signed_in() -> str:
    gh = shutil.which("gh")
    if not gh:
        raise Fail("opp submit needs the GitHub CLI (gh), signed in; it is not installed "
                   "(https://cli.github.com/), then run `gh auth login`")
    r = subprocess.run([gh, "auth", "token", "--hostname", "github.com"], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False)
    if r.returncode != 0:
        raise Fail("opp submit needs a signed-in gh; gh is not signed in to github.com: run `gh auth login`")
    return gh


def origin_repo(repo: Path) -> str | None:
    r = git(repo, "remote", "get-url", "origin", check=False)
    url = r.stdout.decode("utf-8", "replace").strip()
    m = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+?)(?:\.git)?/?",
                     url)
    return m.group(1) if m and _UPSTREAM.fullmatch(m.group(1)) else None


def submit_plan(repo: Path, src: Path, inst: o.Instance, login: str, upstream: str, base: str) -> dict:
    policy = o.load_path_policy(repo)
    prob = inst.problem
    family = inst.family
    if prob["track"] == "numeric":
        if src.suffix != ".json":
            raise Fail(f"{inst.problem_id} is a numeric problem; its solution is a .json file")
        data = read_capped(src, prob["verifier"]["max_solution_bytes"])
        try:
            doc = o.load_untrusted_json(data, len(data))
        except o.ContractError as exc:
            raise Fail(f"{src}: {exc}") from None
        errs = o.validate(doc, "solution")
        if errs:
            raise Fail(f"{src} does not match the solution schema: {safe(errs[0])}")
        if doc["problem"] != inst.problem_id:
            raise Fail(f"{src} names problem {safe(doc['problem'])}, not {inst.problem_id}")
        digest = hashlib.sha256(data).hexdigest()
        current = rel_to(repo, src)
        parsed = o.parse_solution_path(current, policy) if current else None
        keep = (parsed and parsed["track"] == "numeric" and parsed["family"] == family
                and parsed["instance"] == inst.id and parsed["login"] == login and o.solution_name_ok(current, data))
        dest = current if keep else (f"problems/{family}/solutions/{inst.id}/{login}/"
                                     f"{utc_today().isoformat()}-{digest[:7]}.json")
        branch = f"opp/{family}-{inst.id}-{digest[:7]}"
    else:
        if src.suffix != ".lean":
            raise Fail(f"{inst.problem_id} is a formal problem; its solution is a .lean file")
        data = read_capped(src, prob["formal"]["max_solution_bytes"])
        version = prob["statement"]["version"]
        try:
            o.parse_lean_header(data.decode("utf-8", "replace"), family, version)
        except o.ContractError as exc:
            raise Fail(f"{src}: {exc}") from None
        digest = hashlib.sha256(data).hexdigest()
        dest = f"problems/{family}/solutions/v{version}/{login}.lean"
        branch = f"opp/{family}-v{version}-{digest[:7]}"
    parsed = o.parse_solution_path(dest, policy)
    if not parsed or (prob["track"] == "numeric" and not o.solution_name_ok(dest, data)):
        raise Fail(f"internal error: {dest} does not match the solution path contract")
    owner, name = upstream.split("/")
    same_repo = owner.lower() == login.lower()
    title = "Add a solution for " + inst.problem_id      # constant text plus a validated id only
    stage = (SUBMIT_STAGE / f"{digest[:16]}{src.suffix}").as_posix()
    body = (SUBMIT_STAGE / f"pr-body-{digest[:16]}.md").as_posix()
    src_text = rel_to(repo, src) or str(src)
    opp_text = rel_to(repo, Path(__file__))
    check_tail = [] if opp_text else ["--repo", str(repo)]     # opp.py lives outside this clone
    opp_text = opp_text or str(Path(__file__).resolve())
    push_url = f"https://github.com/{owner if same_repo else login}/{name}.git"
    steps: list[list[str]] = []
    if not same_repo:
        steps.append(["gh", "repo", "fork", upstream, "--clone=false", "--remote=false"])
    steps += [
        ["mkdir", "-p", SUBMIT_STAGE.as_posix()],
        ["cp", "--", src_text, stage],
        ["git", "switch", "--create", branch, base],
        ["mkdir", "-p", dest.rsplit("/", 1)[0]],
        ["cp", "--", stage, dest],
        ["git", "add", "--", dest],
        ["git", "commit", "--only", "--message", title, "--", dest],
        ["uv", "run", opp_text, "check-pr", "--committed", "--base", base, "--login", login, *check_tail],
        ["git", "push", push_url, f"HEAD:refs/heads/{branch}"],
        ["gh", "pr", "create", "--repo", upstream, "--base", "main", "--head",
         branch if same_repo else f"{login}:{branch}", "--title", title, "--body-file", body],
    ]
    return {"problem": inst.problem_id, "dest": dest, "branch": branch, "title": title, "body": body,
            "sha256": digest, "steps": steps, "same_repo": same_repo}


def pr_body(repo: Path, plan: dict) -> str:
    lines = ["One solution file, prepared by `opp submit`.", "",
             f"- problem: `{plan['problem']}`", f"- file: `{plan['dest']}`", f"- sha256: `{plan['sha256']}`", ""]
    receipt = None
    folder = repo / RECEIPTS
    for p in sorted(folder.glob("*.json"), key=lambda q: q.stat().st_mtime, reverse=True) if folder.is_dir() else []:
        try:
            doc = o.load_untrusted_json(read_capped(p, 1_000_000), 1_000_000)
        except (o.ContractError, Fail):
            continue
        if (isinstance(doc, dict) and doc.get("submission_sha256") == "sha256:" + plan["sha256"]
                and not o.validate(doc, "receipt")):
            receipt = doc
            break
    if receipt:
        intro = ("Local receipt from `opp verify` (diagnostic only, never authoritative; CI judges the "
                 "current revision):")
        # `host` describes the solver's machine (paths, platform); only the run id goes into a public PR.
        receipt = dict(receipt, host={"run_id": (receipt.get("host") or {}).get("run_id")},
                       seconds=float(receipt["seconds"]))     # parsed as an exact Decimal; a JSON number again
        lines += [intro, "", "```json", dumps(receipt).rstrip("\n"), "```"]
    else:
        lines += ["No local receipt for these bytes was found (`opp verify` writes one)."]
    return "\n".join(lines) + "\n"


def run_steps(repo: Path, steps: list[list[str]], gh: str) -> int:
    for argv in steps:
        print("+ " + shlex.join(argv))
        if argv[0] == "mkdir":
            (repo / argv[2]).mkdir(parents=True, exist_ok=True)
            continue
        if argv[0] == "cp":
            src = Path(argv[2]) if Path(argv[2]).is_absolute() else repo / argv[2]
            shutil.copyfile(src, repo / argv[3])
            continue
        if argv[0] == "uv" and argv[3] == "check-pr":
            g = gate(repo, argv[argv.index("--base") + 1], argv[argv.index("--login") + 1], committed=True)
            if not g["ok"]:
                for f in g["failures"]:
                    warn(f"FAIL: {f}")
                raise Fail("the local gate failed; nothing was pushed", 1)
            print(f"route: {g['route'].route}; gate: pass")
            continue
        exe = gh if argv[0] == "gh" else tool(argv[0], "opp submit --run needs it")
        r = subprocess.run([exe, *argv[1:]], cwd=repo, stdin=subprocess.DEVNULL, timeout=600, check=False)
        if r.returncode != 0:
            raise Fail(f"`{shlex.join(argv)}` failed with exit status {r.returncode}; stopped there")
    return 0


def cmd_submit(a) -> int:
    repo = check_repo(a.repo)
    gh = gh_signed_in()
    policy = o.load_path_policy(repo)
    pid, src = split_target(a.target)
    src = src.resolve()
    if not src.is_file():
        raise Fail(f"{src}: no such file")
    login = resolve_login(a.login, policy)
    inst = o.get_instance(repo, pid or infer_problem(repo, src, policy))
    upstream = a.upstream or origin_repo(repo)
    if not upstream or not _UPSTREAM.fullmatch(upstream):
        raise Fail("cannot tell the upstream repository from `origin`; pass --upstream OWNER/REPO")
    base, _ = resolve_base(repo, a.base)
    plan = submit_plan(repo, src, inst, login, upstream, base)
    body = repo / plan["body"]
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text(pr_body(repo, plan), encoding="utf-8")
    if not a.run:
        print(f"# Run these from {repo} to open the PR (or rerun with --run):")
        for argv in plan["steps"]:
            print(shlex.join(argv))
        warn(f"opp submit: the PR adds exactly one file, {plan['dest']}; its title is {plan['title']!r}")
        return 0
    return run_steps(repo, plan["steps"], gh)


# ---------------------------------------------------------------------------
# setup
# ---------------------------------------------------------------------------

def _version(argv: list[str]) -> str | None:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = (r.stdout or r.stderr).strip().splitlines()
    return safe(lines[0]) if r.returncode == 0 and lines else None


def cmd_setup(a) -> int:
    repo = check_repo(a.repo)
    problems = []

    def line(ok: bool, what: str, required: bool = True) -> None:
        print(f"{'ok     ' if ok else ('MISSING' if required else 'absent ')}  {what}")
        if required and not ok:
            problems.append(what)

    git_v = _version(["git", "--version"]) if shutil.which("git") else None
    line(bool(git_v), f"git: {git_v or 'not installed'}")
    uv_v = _version(["uv", "--version"]) if shutil.which("uv") else None
    line(bool(uv_v), f"uv: {uv_v or 'not installed'}")
    line((TOOLS / "judge_numeric.py").is_file(), "numeric judge: tools/judge_numeric.py"
         + ("" if (TOOLS / "judge_numeric.py").is_file() else f" ({NOT_INSTALLED})"))
    gh = shutil.which("gh")
    signed = gh and subprocess.run([gh, "auth", "token", "--hostname", "github.com"], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
                                   check=False).returncode == 0
    line(bool(signed), "gh (only `opp submit` needs it): "
         + ("signed in" if signed else ("installed, not signed in" if gh else "not installed")), required=False)
    if a.lean:
        toolchain_file = repo / "formal" / "lean-toolchain"
        pinned = toolchain_file.read_text(encoding="utf-8").strip() if toolchain_file.is_file() else None
        line(bool(pinned), f"pinned Lean toolchain (formal/lean-toolchain): {safe(pinned) if pinned else 'missing'}")
        want = pinned.rsplit(":v", 1)[-1] if pinned else None
        lake_v = _version(["lake", "--version"]) if shutil.which("lake") else None
        line(bool(lake_v and want and want in lake_v),
             f"lake: {lake_v or 'not installed'}" + (f" (needs {want})" if want else ""))
        missing = sandbox_problem()
        line(missing is None, "sandbox: Bubblewrap can start" if missing is None else f"sandbox: {missing}")
        free = shutil.disk_usage(repo).free
        line(free >= 10 * 1024 ** 3, f"disk: {free // 1024 ** 3} GiB free (Lean needs about 10 GB)")
        line((TOOLS / "judge_lean.py").is_file(), "Lean judge: tools/judge_lean.py"
             + ("" if (TOOLS / "judge_lean.py").is_file() else f" ({NOT_INSTALLED})"))
        if not (lake_v and want and want in lake_v):
            print(f"Install the pinned toolchain {safe(pinned or '?')} and Lake, then fetch the prebuilt "
                  "dependencies with `lake exe cache get` in formal/ before any solution file exists. "
                  "opp does not install the toolchain itself yet.")
    if problems:
        print(f"setup: not ready ({len(problems)} missing)")
        return 2
    print("setup: ready")
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo", type=Path, default=DEFAULT_REPO,
                        help="the clone to work in (default: the one this file is in)")
    ap = argparse.ArgumentParser(prog="opp", description="Open Physics Problems: list, get, solve, verify, submit.",
                                 epilog="verify exits 0 accepted, 1 rejected, 2 error, 3 inconclusive.")
    sub = ap.add_subparsers(dest="command", required=True, metavar="<command>")

    p = sub.add_parser("list", parents=[common], help="the grouped list of problems")
    p.add_argument("--kind", choices=("record", "object", "theorem", "formalize", "warmup"))
    p.add_argument("--field")
    p.add_argument("--track", choices=("numeric", "formal"))
    p.add_argument("--open", action="store_true", help="only problems that accept submissions now")
    p.add_argument("--drafts", action="store_true", help="include draft problems")
    p.add_argument("--index", default=os.environ.get("OPP_INDEX"), help="a problems.json for current records")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", parents=[common], help="statement, parameters, spec id, record, file paths")
    p.add_argument("id")
    p.add_argument("--index", default=os.environ.get("OPP_INDEX"), help="a problems.json for current records")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("get", parents=[common], help="copy a problem's statement, schema, starter and verifier")
    p.add_argument("id")
    p.add_argument("--dir", default=".", help="where to write <family>/ (default: the current directory)")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("setup", parents=[common], help="check what the local loop needs")
    p.add_argument("--lean", action="store_true", help="also check the Lean toolchain and the sandbox")
    p.set_defaults(func=cmd_setup)

    p = sub.add_parser("new", parents=[common], help="create a solution file at its contract path")
    p.add_argument("id")
    p.add_argument("--agent", help="default: $OPP_AGENT")
    p.add_argument("--model", help="default: $OPP_MODEL")
    p.add_argument("--human-role", required=True, choices=LEAN_HEADER_ROLES)
    p.add_argument("--derived-from")
    p.add_argument("--login", help="your GitHub login (default: `gh api user`)")
    p.add_argument("--payload", help="numeric: a JSON payload (or solution file) to start from")
    p.add_argument("--method", help="numeric: how the solution was found")
    p.add_argument("--notes")
    p.add_argument("--claimed-score")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("verify", parents=[common], help="run the judge locally and write a diagnostic receipt")
    p.add_argument("target", nargs="+", metavar="[<id>] <file>")
    p.add_argument("--unsandboxed", action="store_true",
                   help="Lean only: run outside the sandbox (only for a file you wrote yourself)")
    p.add_argument("--budget", type=int, help="numeric: wall-clock budget in seconds")
    p.add_argument("--receipt", help="where to write the receipt (default: .opp/receipts/)")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("submit", parents=[common], help="print (or --run) the commands that open the PR")
    p.add_argument("target", nargs="+", metavar="[<id>] <file>")
    p.add_argument("--login", help="your GitHub login (default: `gh api user`)")
    p.add_argument("--upstream", help="OWNER/REPO to open the PR against (default: from origin)")
    p.add_argument("--base", default="main", help="the branch to start from (default: main, else origin/main)")
    p.add_argument("--run", action="store_true", help="run the commands instead of printing them")
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("check-pr", parents=[common], help="run the PR gate locally on this working tree")
    p.add_argument("--base", default="main", help="the PR's base branch (default: main, else origin/main)")
    p.add_argument("--login", help="also check that the solution path names this login")
    p.add_argument("--committed", action="store_true",
                   help="check only the commits (what a push would send), not the working tree")
    p.set_defaults(func=cmd_check_pr)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.func(a)
    except Fail as exc:
        warn(f"opp {a.command}: {exc}")
        return exc.code
    except o.ContractError as exc:
        warn(f"opp {a.command}: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
