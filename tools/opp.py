# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""opp: the one command-line tool a solver's agent uses (PRD "Downloads, scripts and agent
instructions"). Run it from a clone with only uv installed:

    uv run tools/opp.py list [--kind K] [--field F] [--track T] [--open] [--drafts] [--index FILE | --site URL] [--json]
    uv run tools/opp.py show <id> [--index FILE | --site URL] [--json]
    uv run tools/opp.py get <id> [--dir D] [--site https://SITE]
    uv run tools/opp.py setup [--lean [--yes] [--lean-dir D]]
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

`get --site` downloads <site>/bundles/<family>.zip over https without git, refuses any entry a
bundle never holds (absolute paths, `..`, links, duplicates, anything outside <family>/), unpacks
it into <dir>/<family>/ and records the download's sha256 in <dir>/<family>.bundle.json.

`setup --lean` reports and changes nothing; `setup --lean --yes` installs the toolchain pinned in
formal/lean-toolchain from its release tarball (URL and sha256 from tools/judge_lean.py) into
.opp/lean/, runs the trusted prefetch (judge_lean.py prefetch) and reports the judge's check-env.
The Lean judge finds lake through OPP_LAKE, else PATH; where neither names one, opp hands it the
toolchain under .opp/lean/. The sandbox probe runs the Bubblewrap the judge will run (OPP_BWRAP,
else PATH) under `env -i`, as Lake starts it.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import http.client
import importlib
import io
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import ssl
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from decimal import Decimal
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import oppcore as o

DEFAULT_REPO = TOOLS.parent
ZERO_SHA = "0" * 40
RECEIPT_CONTRACT = o.CONTRACT_RECEIPT
RECEIPTS = Path(".opp") / "receipts"
SUBMIT_STAGE = Path(".opp") / "submit"
# Tests only: another name for OPP_BWRAP (the Bubblewrap binary the Lean judge starts), for example
# a missing one to show the refusal. opp passes it on to the judge as OPP_BWRAP, so the sandbox probe
# and the judge never use different binaries.
BWRAP_TEST_ENV = "OPP_TEST_BWRAP_PATH"
SANDBOX_PROBE = ("--ro-bind", "/", "/", "--unshare-all", "true")
ENV_I = "/usr/bin/env"                 # the probe runs as Lake runs the sandbox: `env -i bwrap ...`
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
# Downloads (`get --site`, `setup --lean --yes`): https only, with a certificate check and a size cap.
USER_AGENT = "opp-cli/1"
HTTP_TIMEOUT_S = 60
MAX_BUNDLE_DOWNLOAD = 64 * 1024 ** 2   # a bundle's files hold at most 60 MiB (build_site.MAX_BUNDLE_BYTES)
MAX_BUNDLE_CONTENT = 60 * 1024 ** 2
MAX_BUNDLE_FILE = 20 * 1024 ** 2       # build_site.MAX_BUNDLE_FILE_BYTES
MAX_BUNDLE_ENTRIES = 5000
BUNDLE_REL = re.compile(r"[A-Za-z0-9._/-]{1,200}")    # the names build_site puts in a bundle
LEAN_DIR = Path(".opp") / "lean"       # where `setup --lean --yes` installs the pinned toolchain
MAX_TOOLCHAIN_BYTES = 2 * 1024 ** 3    # the pinned Lean 4.36.0 release tarballs are well under this
# The PRD says Lean needs "about 10 GB of disk". One clean `setup --lean --yes` (Lean 4.36.0, Linux
# aarch64, 2026-11-30) used 11.7 GB (10.9 GiB), and the 0.6 GB release tarball sits beside it while it unpacks.
LEAN_DISK_BYTES = 12 * 1024 ** 3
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
# Downloads: https only, the certificate checked, a size cap, redirects refused or kept to https
# ---------------------------------------------------------------------------

class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None                 # urllib then raises the 3xx answer itself as an HTTPError


class _HttpsRedirectsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            raise Fail(f"refusing a redirect from {req.full_url} to a URL that is not https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_https(url: str, what: str) -> str:
    """`url` when it is a plain https URL naming a host (no user information, query or fragment)."""
    if (not isinstance(url, str) or not url or len(url) > 2000 or not url.isascii()
            or any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F for c in url)):
        raise Fail(f"{what} must be a plain ASCII https URL")
    try:
        u = urllib.parse.urlsplit(url)
        u.port
    except ValueError:
        raise Fail(f"{what} is not a URL: {url[:80]!r}") from None
    if u.scheme != "https":
        raise Fail(f"{what} must be an https URL, not {url[:80]!r}: opp downloads over https only")
    if not u.hostname or "@" in u.netloc or u.query or u.fragment:
        raise Fail(f"{what} must name a host, with no user information, query or fragment")
    return url


def download(url: str, sink, limit: int, *, follow_https_redirects: bool) -> tuple[str, int]:
    """GET `url` over https (certificate and host name checked) into the binary file `sink`, at
    most `limit` bytes. Redirects are refused, or followed only to https URLs. Returns the sha256
    hex digest and the size of what was written."""
    check_https(url, "the download URL")
    handler = _HttpsRedirectsOnly() if follow_https_redirects else _RefuseRedirects()
    opener = urllib.request.build_opener(handler, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    digest, total = hashlib.sha256(), 0
    try:
        with opener.open(req, timeout=HTTP_TIMEOUT_S) as resp:
            if urllib.parse.urlsplit(resp.geturl()).scheme != "https":
                raise Fail(f"{url} ended at a URL that is not https")
            declared = resp.headers.get("Content-Length") or ""
            if declared.isdigit() and int(declared) > limit:
                raise Fail(f"{url} is {declared} bytes, more than the {limit}-byte limit; nothing was written")
            while chunk := resp.read(1 << 20):
                total += len(chunk)
                if total > limit:
                    raise Fail(f"{url} is larger than {limit} bytes; refusing it")
                digest.update(chunk)
                sink.write(chunk)
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location") if exc.headers else None
        exc.close()
        if 300 <= exc.code < 400:
            raise Fail(f"{url} answered HTTP {exc.code}, a redirect"
                       + (f" to {safe(location[:200])}" if location else "")
                       + "; opp does not follow it: pass the address the site is served from") from None
        raise Fail(f"{url} answered HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        raise Fail(f"could not download {url}: {safe(exc.reason)[:200]}") from None
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise Fail(f"could not download {url}: {safe(exc)[:200] or type(exc).__name__}") from None
    return digest.hexdigest(), total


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


def load_index(text: str | None, site: str | None = None) -> dict | None:
    """problems.json, from a local file or folder (`--index`) or downloaded from <site>/problems.json
    (`--site`, https only, capped): {problem id: entry}. Records are shown only from an index that
    passes contracts/schemas/problems-index.schema.json; nothing else ever supplies one."""
    if site is not None:
        url = check_https(site, "--site").rstrip("/") + "/problems.json"
        buf = io.BytesIO()
        download(url, buf, MAX_INDEX_BYTES, follow_https_redirects=False)
        return index_entries(buf.getvalue(), url)
    if not text:
        return None
    path = Path(text)
    if path.is_dir():
        path = path / "problems.json"
    if not path.is_file():
        raise Fail(f"index file {path} not found")
    return index_entries(read_capped(path, MAX_INDEX_BYTES), str(path))


def index_entries(data: bytes, where: str) -> dict:
    try:
        doc = o.load_untrusted_json(data, MAX_INDEX_BYTES)
    except o.ContractError as exc:
        raise Fail(f"{where}: {exc}") from None
    errs = o.validate(doc, "problems-index")
    if errs:
        raise Fail(f"{where} is not a valid problems.json: {safe(errs[0])}")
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


# The site's label for a published item no person reviewed (DECISIONS D-040 c), as text.
UNREAD_LABEL = ("Not reviewed by a person. Published by the maintainer without expert review (D-040); "
                "checked by agents against its sources. Report an error: ")


def review_lines(index: dict | None, pid: str) -> list[str]:
    """The label and the known gaps problems.json carries for `pid` (D-040 c), one terminal-safe line
    each: [] without an index, for an entry it does not hold, or one not marked `reviewed_by_person:
    false`. A gap and the report URL are hostile text (the schema allows any string): their line breaks
    and tabs are folded into spaces, so neither can forge an output line (SR3-05)."""
    entry = (index or {}).get(pid)
    if not entry or entry.get("reviewed_by_person") is not False:
        return []
    return [safe(UNREAD_LABEL + " ".join(str(entry.get("report_url") or "").split()))] + \
        [safe("known gap: " + " ".join(str(g).split())) for g in entry.get("known_gaps") or []]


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
    index = load_index(a.index, a.site)
    rows = list_rows(repo, a)
    for r in rows:
        r["record"] = index_record(index, r["id"])
    if a.json:
        sys.stdout.write(dumps({"problems": [{k: v for k, v in r.items() if k != "inst"} for r in rows]}))
        return 0
    if index is None:
        print("Records: not shown (no index). Pass --site <https URL> or --index <problems.json> to see them.")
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
            for line in review_lines(index, r["id"]):
                print(f"      {line}")
    hidden = "" if a.drafts else " Drafts are hidden; pass --drafts to see them."
    print(f"\n{len(rows)} problem instance(s).{hidden}")
    return 0


def cmd_show(a) -> int:
    repo = check_repo(a.repo)
    index = load_index(a.index, a.site)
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
        print("Records: not shown (no index). Pass --site <https URL> or --index <problems.json> to see them.")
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
        for line in review_lines(index, info["id"]):
            print(line)
        print("files:")
        for k, v in info["files"].items():
            print(safe(f"  {k}: {v}"))
    print("\n--- statement.md ---")
    print(safe(statement.rstrip("\n")))
    return 0


def cmd_get(a) -> int:
    if a.site is not None:
        return get_from_site(a)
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


def get_from_site(a) -> int:
    """`get <family> --site <https URL>`: download <site>/bundles/<family>.zip (no git, no clone),
    check every entry, unpack it into <dir>/<family>/ and record the download's sha256 in
    <dir>/<family>.bundle.json."""
    m = _ID_TEXT.fullmatch(a.id or "")
    if not m:
        raise Fail(f"bad problem id {safe(str(a.id)[:80])!r}; expected <family> (or <family>/<instance>)")
    family = m.group(1)
    site = check_https(a.site, "--site")
    url = site.rstrip("/") + f"/bundles/{family}.zip"
    out_dir = Path(a.dir).resolve()
    dest, record = out_dir / family, out_dir / f"{family}.bundle.json"
    if dest.is_symlink() or (dest.exists() and (not dest.is_dir() or any(dest.iterdir()))):
        raise Fail(f"{dest} already exists and is not empty; choose another --dir")
    if record.exists() or record.is_symlink():
        raise Fail(f"{record} already exists; choose another --dir")
    buf = io.BytesIO()
    digest, size = download(url, buf, MAX_BUNDLE_DOWNLOAD, follow_https_redirects=False)
    entries, prob = bundle_entries(buf.getvalue(), family)
    built = bundle_commits(entries)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_tree(entries, dest)
    doc = {"family": family, "url": url, "bytes": size, "sha256": "sha256:" + digest,
           "retrieved": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), **built,
           "files": [rel for rel, body in entries if body is not None]}
    with open(record, "x", encoding="utf-8") as fh:
        fh.write(dumps(doc))
    print(f"Downloaded {url}: {size} bytes, sha256 {digest}")
    print(f"The site built it from main {built['main_sha'] or 'unknown'} and records "
          f"{built['records_sha'] or 'none'} (its records.json).")
    files = doc["files"]
    print(f"Wrote {len(files)} file(s) to {dest}:")
    for rel in files:
        print(f"  {rel}")
    print(f"Recorded the URL, size and sha256 of the download in {record}.")
    if prob["track"] == "numeric":
        print("The verifier copy runs on its own: "
              "echo '{\"params\": {...}, \"payload\": {...}}' | uv run --script verifier.py")
    return 0


def bundle_entries(data: bytes, family: str) -> tuple[list[tuple[str, bytes | None]], dict]:
    """Every entry of a downloaded bundle, checked before anything is written: (path under
    <family>/, its bytes, or None for a folder), and the bundle's problem.yaml. Refuses absolute
    paths, `..`, backslashes, links, duplicate names, entries outside <family>/, encrypted entries,
    and more than the caps on entries and bytes."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        infos = zf.infolist()
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError, EOFError, OSError):
        raise Fail("the download is not a zip file; nothing was written") from None
    if len(infos) > MAX_BUNDLE_ENTRIES:
        raise Fail(f"refusing the bundle: it has more than {MAX_BUNDLE_ENTRIES} entries; nothing was written")
    kinds: dict[str, bool] = {}            # casefolded path under <family>/ -> is a folder
    picked: list[tuple[zipfile.ZipInfo, str, bool]] = []
    total = 0
    for info in infos:
        name = info.filename

        def refuse(why: str, name=name) -> Fail:
            return Fail(f"refusing the bundle: entry {safe(name[:120])!r} {why}; nothing was written")

        if name.startswith("/") or "\\" in name or "\0" in name or re.match(r"[A-Za-z]:", name):
            raise refuse("is an absolute path or holds a backslash or a drive letter")
        is_dir = name.endswith("/")
        parts = (name[:-1] if is_dir else name).split("/")
        if any(p in ("", ".", "..") for p in parts):
            raise refuse("has an empty, `.` or `..` path segment")
        if parts[0] != family:
            raise refuse(f"lies outside {family}/")
        rel = "/".join(parts[1:])
        if not rel:
            if not is_dir:
                raise refuse(f"is a file named {family}")
            continue
        if not BUNDLE_REL.fullmatch(rel) or any(p.startswith(".") for p in parts[1:]):
            raise refuse("has a name a bundle never holds (only A-Z, a-z, 0-9, `.`, `_`, `-`, no hidden files)")
        ftype = stat.S_IFMT(info.external_attr >> 16)
        if ftype == stat.S_IFLNK:
            raise refuse("is a symbolic link")
        if ftype not in (0, stat.S_IFREG, stat.S_IFDIR) or (ftype and (ftype == stat.S_IFDIR) != is_dir):
            raise refuse("is not a regular file or folder")
        if info.flag_bits & 0x1:
            raise refuse("is encrypted")
        key = rel.casefold()
        if key in kinds:
            raise refuse("appears twice")
        kinds[key] = is_dir
        if not is_dir:
            if info.file_size > MAX_BUNDLE_FILE:
                raise refuse(f"is larger than {MAX_BUNDLE_FILE} bytes")
            total += info.file_size
            if total > MAX_BUNDLE_CONTENT:
                raise Fail(f"refusing the bundle: its files hold more than {MAX_BUNDLE_CONTENT} bytes; "
                           "nothing was written")
        picked.append((info, rel, is_dir))
    for key in kinds:
        parts = key.split("/")
        if any(kinds.get("/".join(parts[:i])) is False for i in range(1, len(parts))):
            raise Fail(f"refusing the bundle: entry {key[:120]!r} lies under a file; nothing was written")
    entries: list[tuple[str, bytes | None]] = []
    for info, rel, is_dir in picked:
        if is_dir:
            entries.append((rel, None))
            continue
        try:
            with zf.open(info) as fh:
                body = fh.read(MAX_BUNDLE_FILE + 1)
        except (zipfile.BadZipFile, OSError, ValueError, EOFError, NotImplementedError, RuntimeError) as exc:
            raise Fail(f"refusing the bundle: {family}/{rel} cannot be read ({type(exc).__name__}); "
                       "nothing was written") from None
        if len(body) != info.file_size:
            raise Fail(f"refusing the bundle: {family}/{rel} is not the size its zip entry says; nothing was written")
        entries.append((rel, body))
    files = {rel: body for rel, body in entries if body is not None}
    try:
        prob = o.load_yaml_text(files["problem.yaml"].decode("utf-8"), f"{family}/problem.yaml")
    except KeyError:
        raise Fail(f"refusing the bundle: it has no {family}/problem.yaml; nothing was written") from None
    except (o.ContractError, UnicodeDecodeError) as exc:
        raise Fail(f"refusing the bundle: {family}/problem.yaml does not load ({safe(exc)[:200]}); "
                   "nothing was written") from None
    if o.validate(prob, "problem") or prob.get("id") != family:
        raise Fail(f"refusing the bundle: {family}/problem.yaml is not a valid problem.yaml of {family}; "
                   "nothing was written")
    need = ["statement.md"] + (["verifier.py", "schema.json"] if prob["track"] == "numeric" else ["Challenge.lean"])
    absent = [n for n in need if n not in files]
    if absent:
        raise Fail(f"refusing the bundle: it has no {', '.join(absent)}; nothing was written")
    return entries, prob


def bundle_commits(entries: list[tuple[str, bytes | None]]) -> dict:
    """main_sha and records_sha from the bundle's records.json, when they are 40-hex commit ids."""
    out = {"main_sha": None, "records_sha": None}
    data = dict(entries).get("records.json")
    try:
        doc = o.load_untrusted_json(data, MAX_BUNDLE_FILE) if data else None
    except o.ContractError:
        doc = None
    for key in out:
        value = doc.get(key) if isinstance(doc, dict) else None
        out[key] = value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) else None
    return out


def write_tree(entries: list[tuple[str, bytes | None]], dest: Path) -> None:
    """Write checked bundle entries into a new hidden folder next to `dest`, then rename it to
    `dest` (absent or an empty folder), so a failure leaves nothing half-written behind."""
    tmp = Path(tempfile.mkdtemp(prefix=f".opp-get-{dest.name}-", dir=dest.parent))
    try:
        for rel, body in entries:
            target = tmp.joinpath(*rel.split("/"))
            if body is None:
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
            with os.fdopen(fd, "wb") as fh:
                fh.write(body)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o777 & ~mask)
        if dest.is_dir() and not dest.is_symlink():
            dest.rmdir()                     # checked empty before the download
        os.rename(tmp, dest)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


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
    jl = lean_judge()
    try:     # the judge's own template: the metadata header, then the challenge (R-D-142)
        text = jl.solution_template(repo, inst.family, agent=agent, model=model, human_role=a.human_role,
                                    derived_from=a.derived_from or "none")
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
    try:
        mod = importlib.import_module(module)
    except ImportError as exc:
        raise Fail(f"tools/{module}.py cannot be loaded on this machine ({safe(exc)})") from None
    return getattr(mod, function, None)


def lean_judge():
    """tools/judge_lean.py, imported: its template, toolchain pin, environment checks and prefetch."""
    if not (TOOLS / "judge_lean.py").is_file():
        raise Fail(f"{NOT_INSTALLED}: tools/judge_lean.py (the Lean judge) is missing")
    try:
        return importlib.import_module("judge_lean")
    except ImportError as exc:
        raise Fail(f"tools/judge_lean.py cannot be loaded on this machine ({safe(exc)}); the Lean track "
                   "needs Linux") from None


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


def judge_bwrap() -> str | None:
    """The Bubblewrap the Lean judge will start, chosen as tools/judge_lean.py chooses it: OPP_BWRAP,
    else `bwrap` on PATH, and no fallback when OPP_BWRAP is set. The test-only OPP_TEST_BWRAP_PATH
    stands for OPP_BWRAP, and `use_judge_bwrap` hands it to the judge, so the probe and the judge
    always use one binary."""
    return os.environ.get(BWRAP_TEST_ENV) or os.environ.get("OPP_BWRAP") or shutil.which("bwrap")


def use_judge_bwrap() -> None:
    """Make the judge (which reads OPP_BWRAP when it runs) start the binary the probe checked."""
    if os.environ.get(BWRAP_TEST_ENV):
        os.environ["OPP_BWRAP"] = os.environ[BWRAP_TEST_ENV]


def sandbox_problem() -> str | None:
    """None when Bubblewrap can start a sandbox here, else what is missing. The probe runs the
    binary the judge will use under `env -i`, as Lake starts the sandbox."""
    if not sys.platform.startswith("linux"):
        return (f"the Lean sandbox (Bubblewrap) runs only on Linux, and this machine is {sys.platform}. Routes "
                "for a machine without Linux (WSL2 on Windows, a Linux virtual machine on macOS, or check-pr "
                "started by hand in the Actions of your own fork) are planned but not confirmed yet")
    bwrap = judge_bwrap()
    if not bwrap:
        return "Bubblewrap (bwrap) is not installed; install it, for example `sudo apt install bubblewrap`"
    if not (os.path.isfile(bwrap) and os.access(bwrap, os.X_OK)):
        return f"Bubblewrap was not found at {bwrap}"
    bwrap = os.path.abspath(bwrap)
    try:
        r = subprocess.run([ENV_I, "-i", bwrap, *SANDBOX_PROBE], stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=60, check=False)
    except OSError as exc:
        return f"Bubblewrap at {bwrap} could not be started under {ENV_I} -i ({exc.strerror})"
    except subprocess.TimeoutExpired:
        return f"Bubblewrap at {bwrap} did not start a sandbox within 60 s"
    if r.returncode != 0:
        lines = r.stderr.decode("utf-8", "replace").strip().splitlines()
        detail = f": {safe(lines[0][:200])}" if lines else ""
        return (f"Bubblewrap at {bwrap} could not start a sandbox (`bwrap {' '.join(SANDBOX_PROBE)}` exited "
                f"{r.returncode}{detail}), run under `env -i` as Lake runs it. Where unprivileged user "
                "namespaces are restricted (Ubuntu 24.04), give bwrap an AppArmor profile that allows "
                "`userns`; see the Lean track page")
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
    use_judge_bwrap()                 # the judge starts the Bubblewrap the probe checked
    use_installed_lake(repo)          # and the toolchain `opp setup --lean --yes` installed, if no other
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
    route = o.classify(changes, policy)      # the CI gate's own classification (oppcore, the single source)
    fails = [] if route.ok else [route.message]
    if route.ok and route.route in ("solution-numeric", "solution-formal"):
        fails += solution_checks(repo, base_sha, changes[0].path, route.solution, policy, login, committed)
    fails = list(dict.fromkeys(fails))        # one line per failure, however many rules found it
    return {"base": ref, "base_sha": base_sha, "clean": clean, "changes": changes, "route": route,
            "failures": fails, "ok": not fails}


def ci_module():
    """tools/ci.py next to this file: `check-pr` classifies a change with the CI gate's code."""
    if not (TOOLS / "ci.py").is_file():
        raise Fail("tools/ci.py (the CI gate) is missing next to opp.py; check-pr needs it")
    return importlib.import_module("ci")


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
        setup_lean(repo, a, line, problems)
    elif a.yes or a.lean_dir:
        raise Fail("--yes and --lean-dir apply only with --lean")
    if problems:
        print(f"setup: not ready ({len(problems)} missing)")
        return 2
    print("setup: ready")
    return 0


def installed_lake(repo: Path, jl, lean_dir: Path | None = None) -> Path | None:
    """bin/lake of the pinned toolchain as `setup --lean --yes` installs it (default .opp/lean/)."""
    try:
        info = jl.tarball(repo, platform.machine())
    except o.ContractError:
        return None
    return (lean_dir or repo / LEAN_DIR) / info["LEAN_DIRNAME"] / "bin" / "lake"


def judge_lake(repo: Path, jl, lean_dir: Path | None = None) -> tuple[str | None, str]:
    """(the lake a Lean run will use, where it comes from). The judge takes OPP_LAKE, else `lake` on
    PATH (judge_lean._exe), and an OPP_LAKE that names no executable is never replaced. When
    OPP_LAKE is unset, opp prefers a lake on PATH of the pinned version (elan's picks the version
    from formal/lean-toolchain), then the toolchain `setup --lean --yes` installed, which opp hands
    to the judge as OPP_LAKE (`use_installed_lake`), then a lake on PATH of another version, so
    that its version is what gets reported."""
    found = jl._exe("OPP_LAKE", "lake")
    if os.environ.get("OPP_LAKE"):
        return found, "OPP_LAKE"
    if found and lake_problem(repo, jl, found) is None:
        return found, "on PATH"
    p = installed_lake(repo, jl, lean_dir)
    if p is not None and p.is_file() and os.access(p, os.X_OK):
        return str(p), f"installed by opp setup --lean in {p.parent.parent}"
    return (found, "on PATH") if found else (None, "none")


def use_installed_lake(repo: Path) -> None:
    """Before a Lean run: when OPP_LAKE is unset and no lake is on PATH, let the judge run the
    toolchain `setup --lean --yes` installed under .opp/lean/."""
    if os.environ.get("OPP_LAKE") or not (TOOLS / "judge_lean.py").is_file():
        return
    jl = lean_judge()
    lake, source = judge_lake(repo, jl)
    if lake and source.startswith("installed"):
        os.environ["OPP_LAKE"] = lake


def lake_problem(repo: Path, jl, lake: str) -> str | None:
    """None when `lake --version` names exactly the Lean version of formal/lean-toolchain (the
    judge's own check_lake), else why not."""
    try:
        jl.check_lake(repo, lake)
    except jl._Finished as fin:
        return fin.reason
    except o.ContractError as exc:
        return str(exc)
    return None


def packages_problem(repo: Path, jl) -> str | None:
    """None when the prefetched dependency tree is at the pinned revisions (the judge's own check)."""
    try:
        jl.check_packages(repo, jl.packages_dir(repo))
    except jl._Finished as fin:
        return fin.reason
    except (o.ContractError, OSError) as exc:
        return safe(exc)
    return None


def free_bytes(*paths: Path) -> int:
    """Free space on the filesystems that hold `paths` (the nearest existing folder of each)."""
    free = []
    for p in paths:
        q = Path(p)
        while not q.exists() and q != q.parent:
            q = q.parent
        free.append(shutil.disk_usage(q).free)
    return min(free)


def setup_lean(repo: Path, a, line, problems: list) -> None:
    """`setup --lean`: report the Lean track's local needs and, with --yes only, install them: the
    pinned toolchain from its release tarball (URL and sha256 from tools/judge_lean.py), then the
    trusted prefetch (judge_lean.py prefetch), then the judge's own check-env. Without --yes it says
    what it would install and where, and changes nothing."""
    if not (TOOLS / "judge_lean.py").is_file():
        line(False, f"Lean judge: tools/judge_lean.py ({NOT_INSTALLED})")
        return
    jl = lean_judge()
    line(True, "Lean judge: tools/judge_lean.py")
    try:
        version = jl.toolchain_version(repo)
    except (o.ContractError, OSError) as exc:
        line(False, f"pinned Lean toolchain (formal/lean-toolchain): {safe(exc)}")
        return
    line(True, f"pinned Lean toolchain (formal/lean-toolchain): leanprover/lean4:v{version}")
    use_judge_bwrap()
    missing = sandbox_problem()
    line(missing is None, "sandbox: Bubblewrap can start" if missing is None else f"sandbox: {missing}")
    lean_dir = Path(a.lean_dir).resolve() if a.lean_dir else repo / LEAN_DIR
    lake, source = judge_lake(repo, jl, lean_dir)
    if lake:
        lake_why = lake_problem(repo, jl, lake)
    elif source == "OPP_LAKE":
        lake_why = "OPP_LAKE does not name an executable file"
    else:
        lake_why = "lake was not found (none on PATH, and opp has not installed the pinned toolchain)"
    pkg_why = packages_problem(repo, jl)
    free = free_bytes(repo, lean_dir)
    to_install = bool(lake_why or pkg_why)
    disk_ok = free >= LEAN_DISK_BYTES
    line(disk_ok or not to_install, f"disk: {free // 1024 ** 3} GiB free (Lean needs about 10 GB; installing "
         f"asks for {LEAN_DISK_BYTES // 1024 ** 3} GiB, since a clean install used 11.7 GB)",
         required=to_install)
    if a.yes and to_install and not disk_ok:
        print("not installing anything: there is not enough free disk")
    if lake_why is None:
        line(True, f"lake: {lake} ({source}), Lean {version} as pinned")
    elif source == "OPP_LAKE":
        line(False, f"lake: OPP_LAKE={safe(os.environ['OPP_LAKE'])}: {lake_why}. opp installs nothing while "
                    "OPP_LAKE is set: point it at the pinned toolchain or unset it")
    elif source.startswith("installed"):
        line(False, f"lake: {lake} ({source}): {lake_why}. Remove {Path(lake).parent.parent} and rerun "
                    "`opp setup --lean --yes`")
    elif a.yes and disk_ok:
        print(f"lake: {lake_why}")
        lake = offer_toolchain(repo, jl, lean_dir, version, install=True)
        lake_why = lake_problem(repo, jl, lake) if lake else lake_why
        line(lake_why is None, f"lake: {lake} (installed now), Lean {version} as pinned" if lake_why is None
             else f"lake: {lake_why}")
    else:
        line(False, f"lake: {lake_why}")
        offer_toolchain(repo, jl, lean_dir, version, install=False, why=None if not a.yes else "free disk first")
    prefetch_plan = ("the trusted prefetch (tools/judge_lean.py prefetch), before any solution file exists: it "
                     "fetches the pinned packages and the prebuilt Mathlib cache into formal/.lake (most of the "
                     "10 GB), keeps about 0.5 GB of downloaded cache files in your user cache folder "
                     "($XDG_CACHE_HOME, by default ~/.cache: mathlib/ and lake/), and builds each formal challenge "
                     "once, so Mathlib is never compiled here")
    if lake_why is not None:
        if not a.yes and source in ("none", "on PATH"):
            print(f"would then run {prefetch_plan}")
    else:
        os.environ["OPP_LAKE"] = lake          # judge_lean's prefetch and check-env run this lake
        if pkg_why is None:
            line(True, f"prebuilt dependencies: {jl.packages_dir(repo)} at the pinned revisions")
        elif not a.yes:
            line(False, f"prebuilt dependencies: {pkg_why}")
            print(f"would run {prefetch_plan}. Nothing was changed; rerun with --yes to run it.")
        elif disk_ok:
            print(f"running {prefetch_plan}", flush=True)
            rc = jl.prefetch(repo)
            sys.stdout.flush()
            line(rc == 0, f"trusted prefetch (tools/judge_lean.py prefetch): exit {rc}")
        else:
            line(False, f"prebuilt dependencies: {pkg_why}")
    report = io.StringIO()
    with contextlib.redirect_stdout(report):
        rc = jl.check_env(repo)
    for text in report.getvalue().splitlines():
        print(f"check-env: {safe(text)}")
    if rc != 0 and not problems:
        line(False, "the Lean judge's own check (tools/judge_lean.py check-env) fails; see its lines above")


def offer_toolchain(repo: Path, jl, lean_dir: Path, version: str, *, install: bool,
                    why: str | None = None) -> str | None:
    """Say what would be installed and where; with `install`, install it. Returns the new lake."""
    try:
        info = jl.tarball(repo, platform.machine())
    except o.ContractError as exc:
        print(f"opp cannot install Lean here: {safe(exc)}")
        return None
    target = lean_dir / info["LEAN_DIRNAME"]
    plan = (f"install Lean {version} for {platform.machine()}: download {info['LEAN_URL']} over https, check "
            f"it against the pinned SHA-256 {info['LEAN_SHA256']} (tools/judge_lean.py), and unpack it into "
            f"{target}")
    if not install:
        print(f"would {plan}. Nothing was downloaded; " + (f"{why}." if why else "rerun with --yes to install."))
        return None
    print(f"installing: {plan}", flush=True)
    lake = install_toolchain(info, lean_dir)
    where = ("`opp verify` and `opp setup` find it there by themselves while OPP_LAKE is unset and no lake "
             "of the pinned version is on PATH" if lean_dir == repo / LEAN_DIR
             else "`opp verify` finds it there only through OPP_LAKE, and `opp setup` with the same --lean-dir")
    print(f"installed Lean {version} in {target}. {where}; for tools/judge_lean.py run directly, or with "
          f"another lake on PATH: export OPP_LAKE={lake}")
    return str(lake)


def install_toolchain(info: dict, lean_dir: Path) -> Path:
    """Download the pinned Lean release tarball, check its sha256 before anything else, unpack it
    into a fresh folder and move that into place. Returns its bin/lake."""
    tar = tool("tar", "unpacking the Lean release needs tar")
    tool("zstd", "the Lean release is a .tar.zst; install zstd")
    if not re.fullmatch(r"[0-9a-f]{64}", info["LEAN_SHA256"]) or not re.fullmatch(r"[A-Za-z0-9._-]+",
                                                                                     info["LEAN_DIRNAME"]):
        raise Fail("internal error: tools/judge_lean.py names an unusable tarball")
    target = lean_dir / info["LEAN_DIRNAME"]
    if target.exists() or target.is_symlink():
        raise Fail(f"{target} exists but is not the pinned toolchain; remove it and rerun")
    lean_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".opp-lean-", dir=lean_dir))
    try:
        archive = work / "lean.tar.zst"
        with open(archive, "xb") as fh:
            digest, size = download(info["LEAN_URL"], fh, MAX_TOOLCHAIN_BYTES, follow_https_redirects=True)
        if digest != info["LEAN_SHA256"]:
            raise Fail(f"the download's SHA-256 is {digest}, not the pinned {info['LEAN_SHA256']}; nothing was "
                       "installed")
        print(f"downloaded {size} bytes, SHA-256 {digest} as pinned", flush=True)
        unpacked = work / "unpacked"
        unpacked.mkdir()
        r = subprocess.run([tar, "--zstd", "--no-same-owner", "-xf", str(archive), "-C", str(unpacked)],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=3600, check=False)
        if r.returncode != 0:
            detail = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise Fail(f"tar could not unpack the Lean release (exit {r.returncode}"
                       + (f": {safe(detail[0][:200])}" if detail else "") + ")")
        archive.unlink()
        root = unpacked / info["LEAN_DIRNAME"]
        lake = root / "bin" / "lake"
        if root.is_symlink() or not lake.is_file() or not os.access(lake, os.X_OK):
            raise Fail(f"the Lean release has no executable {info['LEAN_DIRNAME']}/bin/lake")
        os.rename(root, target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return target / "bin" / "lake"


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    """No option abbreviations, in the main parser and every subparser (add_subparsers builds them
    with this class): `--u` must never mean `--unsandboxed`."""

    def __init__(self, *args, **kwargs):
        if kwargs.get("allow_abbrev", False):
            raise ValueError("opp parsers never allow abbreviated options")
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)


def index_options(p: argparse.ArgumentParser) -> None:
    where = p.add_mutually_exclusive_group()
    where.add_argument("--index", default=os.environ.get("OPP_INDEX"), help="a problems.json for current records")
    where.add_argument("--site", help="download <site>/problems.json over https for current records")


def build_parser() -> argparse.ArgumentParser:
    common = Parser(add_help=False)
    common.add_argument("--repo", type=Path, default=DEFAULT_REPO,
                        help="the clone to work in (default: the one this file is in)")
    ap = Parser(prog="opp", description="Open Physics Problems: list, get, solve, verify, submit.",
                                 epilog="verify exits 0 accepted, 1 rejected, 2 error, 3 inconclusive.")
    sub = ap.add_subparsers(dest="command", required=True, metavar="<command>", parser_class=Parser)

    p = sub.add_parser("list", parents=[common], help="the grouped list of problems")
    p.add_argument("--kind", choices=("record", "object", "theorem", "formalize", "warmup"))
    p.add_argument("--field")
    p.add_argument("--track", choices=("numeric", "formal"))
    p.add_argument("--open", action="store_true", help="only problems that accept submissions now")
    p.add_argument("--drafts", action="store_true", help="include draft problems")
    index_options(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", parents=[common], help="statement, parameters, spec id, record, file paths")
    p.add_argument("id")
    index_options(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("get", parents=[common], help="copy a problem's statement, schema, starter and verifier")
    p.add_argument("id")
    p.add_argument("--dir", default=".", help="where to write <family>/ (default: the current directory)")
    p.add_argument("--site", help="download <site>/bundles/<family>.zip over https instead of copying from a "
                                  "clone (needs no git and no clone)")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("setup", parents=[common], help="check what the local loop needs")
    p.add_argument("--lean", action="store_true", help="also check the Lean toolchain, its prebuilt "
                                                       "dependencies and the sandbox")
    p.add_argument("--yes", action="store_true", help="with --lean: install what is missing (the pinned "
                                                      "toolchain, then the trusted prefetch); without it "
                                                      "setup only says what it would install and where")
    p.add_argument("--lean-dir", help="with --lean: where to install the toolchain (default: .opp/lean/ in "
                                      "the clone)")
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
