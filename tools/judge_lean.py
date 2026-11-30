# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Lean judge runner, runner id opp-judge-lean/1 (docs/build/PLAN.md 2.3 and 2.7).

    uv run tools/judge_lean.py judge <problem_id> <solution.lean> [--kind K] [--head-sha SHA]
                                     [--out FILE] [--log-dir DIR] [--unsandboxed]
    uv run tools/judge_lean.py targets --dir DIR --kind K --out DIR   # the PLAN 2.7 judge hand-off
    uv run tools/judge_lean.py prefetch [--require-clean]             # trusted phase, before any solution
    uv run tools/judge_lean.py check-env                              # toolchain, packages, sandbox
    uv run tools/judge_lean.py toolchain                              # KEY=VALUE lines for the pinned tarball

`judge` prints one judge-output object (contracts/schemas/judge-output.schema.json) and exits
0 accepted, 1 rejected, 2 error, 3 inconclusive. A caller error exits 2 with a message on stderr.

Order for one file (`run_lean`):
  1. the cheap gate: size, encoding, then banned words anywhere in the file (comments and strings
     included), `#` commands, `set_option` names and attributes  -> rejected / gate;
  2. the metadata header (oppcore.parse_lean_header with the family and version) -> rejected / header;
  3. `lake comparator --paranoid` on a fresh copy of the trusted project (`comparator_stage`).

The trusted project for one submission is a new temporary directory holding the family's project
files from tools/lean_project.py (copies of formal/lakefile.toml, lake-manifest.json and
lean-toolchain, a comparator.json built from formal/comparator.json and the family's `formal:`
block, the family's Challenge.lean; the site's bundles hold the same files) and exactly one
Solution.lean (the submitted bytes). Its `.lake` is new and holds only `packages`, a symlink
to the prefetched dependency tree. Nothing is reused between submissions except that tree, which
untrusted code can never write: a trusted per-submission COMPARATOR_BWRAP wrapper (written here,
outside anything the sandbox can see) logs every sandbox command line and binds the tree read-only
over Lake's own mounts. Physlib is compiled from source in the trusted phase, so its build
directory is given to each submission as a fresh writable copy (a solution may import Physlib
modules the challenge does not, and Lake builds them there); that copy is deleted afterwards.

Only exit 0 of the comparator is an acceptance, and only when the trusted wrapper log shows that
the Solution build ran inside the sandbox. A non-zero exit after Lake announced the Solution build
is `rejected` / comparator, with the comparator's own last `error:` line as the reason (Lake
prints it after every sandboxed process has ended, so the solution cannot print after it). A
failure before that point ran no untrusted code and is `error`. A sandbox that cannot start is
`error` / sandbox. The time limit is the family's `time_limit_s` (at most 1800 s, PRD "30
minutes"); the memory limit is 7 GB of resident anonymous memory summed over the comparator's
whole process tree (PRD "about 7 GB"), checked four times a second. A run over either limit is
killed and is `inconclusive` / budget, never accepted.

Configuration through the environment (no GitHub-specific logic, no network call of its own):
  OPP_LAKE           lake executable (default: `lake` on PATH)
  OPP_BWRAP          bubblewrap executable (default: `bwrap` on PATH)
  OPP_LEAN_PACKAGES  prefetched dependency tree (default: <repo>/formal/.lake/packages)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o
import lean_project as lp

# tools/lean_project.py decides which files the judge stages and the comparator configuration, so it is
# runner code of opp-judge-lean/1. contracts/runners.json fingerprints this file, not that one, so this
# file pins that one's sha256: a change there must change this constant (RULES 11, D-024).
LEAN_PROJECT_SHA256 = "55eed4ce39e0c3b29484090780e8c0df30a8efe64fa6ba30995797c0a90ac669"
if hashlib.sha256(Path(lp.__file__).read_bytes()).hexdigest() != LEAN_PROJECT_SHA256:
    raise ImportError("tools/lean_project.py is not the version tools/judge_lean.py pins (LEAN_PROJECT_SHA256); "
                      "update the pin and confirm the runner fingerprint (RULES 11)")

CONTRACT = o.CONTRACT_JUDGE_OUTPUT
KINDS = ("pr-check", "record", "reverify", "audit")
GIT_SHA = re.compile(r"[0-9a-f]{40}")
ZERO_SHA = "0" * 40
MAX_REASON = 200
MAX_PATH = 300

# Limits (PRD Formal track: "30 minutes of checking and about 7 GB of memory").
MAX_TIME_LIMIT_S = 1800
MEMORY_LIMIT_BYTES = 7_000_000_000
FILE_SIZE_LIMIT_BYTES = 4 * 1024 ** 3
OUTPUT_TAIL_BYTES = 64 * 1024
LOG_CAP_BYTES = 8 * 1024 ** 2
SMOKE_TIMEOUT_S = 60
ENV_TIMEOUT_S = 120

# Packages whose build directory is produced by the trusted phase rather than downloaded whole.
# Each submission gets a fresh writable copy of `<packages>/<name>/.lake`; every other package
# directory is read-only inside the sandbox.
COMPILED_PACKAGES = ("Physlib",)

# Pinned Lean release tarballs: version -> machine -> (asset name, sha256). The version itself is
# read from formal/lean-toolchain, the single source of truth; tests/lean_judge checks that this
# table, the workflow and the toolchain file agree. Digests from
# `gh api repos/leanprover/lean4/releases/tags/v4.36.0` (asset digests, prerelease false).
LEAN_TARBALLS = {
    "4.36.0": {
        "x86_64": ("lean-4.36.0-linux.tar.zst",
                   "2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb"),
        "aarch64": ("lean-4.36.0-linux_aarch64.tar.zst",
                    "35471998152191ef809418ce5bf61f8fc5f209e5e3be05b48bdc4949fdb3e726"),
    },
}
TOOLCHAIN_RE = re.compile(r"leanprover/lean4:v(?P<v>[0-9]+\.[0-9]+\.[0-9]+)\n?")
LAKE_VERSION_RE = re.compile(r"\(Lean version (?P<v>[0-9]+\.[0-9]+\.[0-9]+)\)")

# ---------------------------------------------------------------------------
# The cheap gate (PRD "Keeping the Lean judge from eating that capacity", PLAN 2.3)
# ---------------------------------------------------------------------------

# PRD tokens: banned as a substring of any word, so `sorryAx`, `axioms` and `unsafeBaseIO` count.
PRD_TOKENS = ("sorry", "axiom", "native_decide", "unsafe")
# Exact words. The comparator accepts a valid proof whatever code its file runs while it is
# built (lean spike, case 5), so everything that runs code at build time is banned here.
BANNED_WORDS = {
    "admit": "a proof escape",
    "ofReduceBool": "trusts compiled code",
    "ofReduceNat": "trusts compiled code",
    "trustCompiler": "trusts compiled code",
    "native": "trusts compiled code",
    "implemented_by": "replaces a definition by other code",
    "extern": "replaces a definition by native code",
    "run_cmd": "runs code at build time",
    "run_tac": "runs code at build time",
    "run_elab": "runs code at build time",
    "run_meta": "runs code at build time",
    "by_elab": "runs code at build time",
    "elab": "defines an elaborator",
    "elab_rules": "defines an elaborator",
    "macro": "defines a macro",
    "macro_rules": "defines a macro",
    "syntax": "defines syntax",
    "declare_syntax_cat": "defines syntax",
    "initialize": "runs code when loaded",
    "builtin_initialize": "runs code when loaded",
    "simproc": "runs code inside simp",
    "dsimproc": "runs code inside simp",
    "simproc_decl": "runs code inside simp",
    "dsimproc_decl": "runs code inside simp",
    "register_option": "runs code when loaded",
    "register_builtin_option": "runs code when loaded",
    "register_simp_attr": "runs code when loaded",
    "IO": "input and output",
    "EIO": "input and output",
    "BaseIO": "input and output",
    "eval": "runs code at build time",
    "test_extern": "runs compiled code",
}
# Command families that expand to `initialize` or register code (register_label_attr,
# declare_aesop_rule_sets, ...): every word with one of these prefixes is banned.
BANNED_PREFIXES = ("register_", "declare_")
ALLOWED_HASH_COMMANDS = frozenset({"#check", "#print"})
ALLOWED_OPTIONS = frozenset({"maxHeartbeats", "maxRecDepth", "autoImplicit", "relaxedAutoImplicit",
                             "synthInstance.maxHeartbeats", "synthInstance.maxSize", "simprocs"})
ALLOWED_OPTION_PREFIXES = ("pp.", "linter.", "trace.")
# Attributes that only mark a declaration for existing, trusted automation. Anything else
# (command_elab, term_elab, tactic, norm_num, positivity, init, env_linter, delab, ...) can register
# the file's own code to run during elaboration and is rejected.
ALLOWED_ATTRIBUTES = frozenset({
    "simp", "reducible", "irreducible", "semireducible", "instance", "inline", "noinline", "specialize",
    "ext", "norm_cast", "push_cast", "simps", "reassoc", "elab_as_elim", "refl", "symm", "trans",
    "continuity", "measurability", "fun_prop", "gcongr", "mono", "bound", "field_simps", "nontriviality",
    "coe", "default_instance", "match_pattern", "inherit_doc", "deprecated", "nolint",
    "induction_eliminator", "cases_eliminator", "grind", "congr", "to_additive",
})

_WORD = re.compile(r"#?[\w'!?]+")
_SET_OPTION = re.compile(r"(?<![\w'!?.])set_option(?![\w'!?])\s*(\S*)")
_ATTR_OPEN = re.compile(r"@\[|(?<![\w'!?.])attribute(?![\w'!?])\s*\[")
_ESCAPE = re.compile(r"\\x([0-9A-Fa-f]{2})|\\u\{([0-9A-Fa-f]{1,6})\}|\\u([0-9A-Fa-f]{4})")
_INVISIBLE = ("Cc", "Cf", "Co", "Cs", "Zl", "Zp")


class _Finished(Exception):
    """Internal: the run ends early with this outcome."""

    def __init__(self, outcome: str, code: str | None, reason: str, summary: dict | None = None):
        super().__init__(reason)
        self.outcome, self.code, self.reason, self.summary = outcome, code, reason, summary


def _clip(text: str | None, limit: int = MAX_REASON) -> str | None:
    if text is None:
        return None
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _unescape(text: str) -> str:
    def rep(m: re.Match) -> str:
        cp = int(next(g for g in m.groups() if g), 16)
        return chr(cp) if cp <= 0x10FFFF and not 0xD800 <= cp <= 0xDFFF else "�"
    return _ESCAPE.sub(rep, text)


def _views(text: str) -> list[str]:
    """The text as written, NFKC-normalized (look-alike letters fold to ASCII) and with string
    escapes decoded, so a banned word spelled through any of them is still found."""
    un = _unescape(text)
    out = []
    for v in (text, unicodedata.normalize("NFKC", text), un, unicodedata.normalize("NFKC", un)):
        if v not in out:
            out.append(v)
    return out


def _split_top(body: str) -> list[str]:
    """Split an attribute list at top-level commas, skipping brackets and string literals."""
    items, depth, cur, i = [], 0, [], 0
    while i < len(body):
        c = body[i]
        if c == '"':
            j = i + 1
            while j < len(body) and body[j] != '"':
                j += 2 if body[j] == "\\" else 1
            cur.append(body[i:j + 1])
            i = j + 1
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            items.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    items.append("".join(cur))
    return items


def _attributes(text: str) -> list[str]:
    """Names of every attribute applied with `@[...]` or `attribute [...]`."""
    names = []
    for m in _ATTR_OPEN.finditer(text):
        i, depth, in_str = m.end(), 1, False
        start = i
        while i < len(text) and depth:
            c = text[i]
            if in_str:
                if c == "\\":
                    i += 1
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
            i += 1
        body = text[start:i - 1] if depth == 0 else text[start:]
        for item in _split_top(body):
            words = item.strip().lstrip("-").split()
            while words and words[0] in ("local", "scoped"):
                words = words[1:]
            if not words:
                names.append("")
                continue
            m2 = re.match(r"[\w.'!?]+", words[0])
            names.append(m2.group() if m2 else words[0])
    return names


def gate_reason(data: bytes, max_bytes: int) -> str | None:
    """The cheap gate. Returns the rejection reason (the offending token named), or None.

    Strict reading of the PRD list (R-B-40): a banned word anywhere in the file counts, in
    comments and strings too. Words are maximal runs of identifier characters, so `ξsorry` is one
    unknown identifier, while `«sorry»`, `"sorry"`, `-- sorry` and `\\x73orry` all count."""
    if len(data) > max_bytes:
        return f"the file is {len(data)} bytes; the limit for this problem is {max_bytes}"
    if data.startswith(b"\xef\xbb\xbf"):
        return "the file starts with a byte order mark; save it as UTF-8 without one"
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return "the file is not valid UTF-8"
    for lineno, line in enumerate(text.split("\n"), 1):
        for ch in line:
            if ch != "\t" and unicodedata.category(ch) in _INVISIBLE:
                return (f"line {lineno} contains the control or invisible character U+{ord(ch):04X}; "
                        "use plain UTF-8 text with LF line endings")
    for view in _views(text):
        for m in _WORD.finditer(view):
            word = m.group()
            if word.startswith("#") and len(word) > 1:
                if (word[1].isalpha() or word[1] == "_") and word not in ALLOWED_HASH_COMMANDS:
                    return (f"the file contains `{word}`: `#` commands other than "
                            f"{' and '.join(sorted(ALLOWED_HASH_COMMANDS))} are banned in formal solutions")
                word = word[1:]
            for tok in PRD_TOKENS:
                if tok in word:
                    return (f"the file contains `{tok}` (in `{_clip(word, 40)}`); it is banned anywhere in "
                            "a formal solution, comments and strings included")
            if word in BANNED_WORDS:
                return (f"the file contains `{word}` ({BANNED_WORDS[word]}); it is banned anywhere in a "
                        "formal solution, comments and strings included")
            if word.startswith(BANNED_PREFIXES):
                return (f"the file contains `{_clip(word, 40)}` (a command that registers code); it is banned "
                        "anywhere in a formal solution, comments and strings included")
        for m in _SET_OPTION.finditer(view):
            name = m.group(1)
            if not (name in ALLOWED_OPTIONS or name.startswith(ALLOWED_OPTION_PREFIXES)):
                return f"the file sets the option `{_clip(name, 60) or '?'}`, which formal solutions may not set"
        for name in _attributes(view):
            if name not in ALLOWED_ATTRIBUTES:
                return f"the attribute `{_clip(name, 60) or '?'}` is not allowed in formal solutions"
    return None


def header_reason(text: str, family: str, version: int) -> str | None:
    try:
        o.parse_lean_header(text, family, str(version))
    except o.ContractError as exc:
        return str(exc)
    return None


# ---------------------------------------------------------------------------
# Challenge lint (theorem holes only; R-A-166, R-A-183, R-E-159)
# ---------------------------------------------------------------------------

def strip_comments(text: str) -> str:
    """The text with `--` line comments and (nested) `/- -/` block comments blanked out,
    string literals kept. Newlines are kept so line structure survives."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/-", i):
            depth, i = 1, i + 2
            while i < n and depth:
                if text.startswith("/-", i):
                    depth, i = depth + 1, i + 2
                elif text.startswith("-/", i):
                    depth, i = depth - 1, i + 2
                else:
                    out.append("\n" if text[i] == "\n" else " ")
                    i += 1
            out.append(" ")
        elif text.startswith("--", i):
            while i < n and text[i] != "\n":
                i += 1
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


CHALLENGE_COMMANDS = ("import", "namespace", "end", "open", "theorem")


def challenge_problems(text: str, theorem: str) -> list[str]:
    """Why a Challenge.lean is not a theorems-only challenge for `theorem`; [] when it is
    (R-A-166, R-A-183, R-E-159). Outside comments it holds only `import`, `namespace`, `end`,
    `open` (never `open ... in`) and exactly one `theorem`, the named one, whose proof is
    `sorry`. A definition, instance, axiom, new type, option or attribute is a hole or a change
    of the environment and is refused."""
    problems: list[str] = []
    code = strip_comments(text)
    commands: list[str] = []
    for line in code.split("\n"):
        if not line.strip():
            continue
        if line[0].isspace() and commands:
            commands[-1] += "\n" + line
        else:
            commands.append(line)
    stack: list[str] = []
    theorems = []
    for cmd in commands:
        word = cmd.split(None, 1)[0]
        if word not in CHALLENGE_COMMANDS:
            problems.append(f"contains `{_clip(word, 40)}`; a challenge holds only imports, namespaces, "
                            "`open` and one theorem")
            continue
        rest = cmd.split(None, 1)[1].strip() if len(cmd.split(None, 1)) > 1 else ""
        if word == "namespace":
            stack.append(rest)
        elif word == "end" and stack and rest == stack[-1]:
            stack.pop()
        elif word == "end":
            problems.append(f"`end {_clip(rest, 40)}` closes no open namespace")
        elif word == "open" and re.search(r"(?<![\w.])in(?![\w.])", rest):
            problems.append("`open ... in` is not allowed in a challenge")
        elif word == "theorem":
            name = re.match(r"[^\s:({\[]*", rest).group()
            theorems.append((".".join(stack + [name]), cmd))
    if stack:
        problems.append(f"namespace `{stack[-1]}` is not closed")
    if len(theorems) != 1:
        problems.append(f"declares {len(theorems)} theorems; a challenge declares exactly one")
    else:
        full, cmd = theorems[0]
        if full != theorem:
            problems.append(f"declares `{full}`, but problem.yaml names `{theorem}`")
        proof = cmd.rsplit(":=", 1)[-1] if ":=" in cmd else ""
        if " ".join(proof.split()) not in ("by sorry", "sorry"):
            problems.append("the theorem's proof must be exactly `sorry`")
    if len(re.findall(r"(?<![\w'!?.])sorry(?![\w'!?])", code)) != 1:
        problems.append("`sorry` must appear exactly once, as the theorem's proof")
    return problems


TEMPLATE_HEADER = ("/- open-physics-problems\nproblem: {family}@{version}\nagent: {agent}\nmodel: {model}\n"
                   "human_role: {human_role}\nderived_from: {derived_from}\n-/\n")


def solution_template(repo: Path, family: str, *, agent: str = "your-agent-name", model: str = "your-model-name",
                      human_role: str = "none", derived_from: str = "none") -> str:
    """The solution template of a formal family (R-D-142): the metadata header (RULES 8) followed
    by the challenge itself. `opp new` writes it; the author replaces `sorry` with a proof."""
    prob = o.load_problem(repo, family)
    if prob["track"] != "formal":
        raise o.ContractError(f"{family} is not a formal problem")
    version = prob["statement"]["version"]
    header = TEMPLATE_HEADER.format(family=family, version=version, agent=agent, model=model,
                                    human_role=human_role, derived_from=derived_from)
    text = header + (o.problem_dir(repo, family) / "Challenge.lean").read_text(encoding="utf-8")
    o.parse_lean_header(text, family, str(version))
    return text


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

def toolchain_version(repo: Path) -> str:
    text = (Path(repo) / "formal" / "lean-toolchain").read_text(encoding="utf-8")
    m = TOOLCHAIN_RE.fullmatch(text)
    if not m:
        raise o.ContractError(f"formal/lean-toolchain is not `leanprover/lean4:vX.Y.Z`: {text[:60]!r}")
    return m.group("v")


def tarball(repo: Path, machine: str | None = None) -> dict:
    """The pinned release tarball for formal/lean-toolchain on this machine."""
    version = toolchain_version(repo)
    machine = machine or platform.machine()
    try:
        name, sha = LEAN_TARBALLS[version][machine]
    except KeyError:
        raise o.ContractError(f"no pinned Lean {version} tarball for {machine}; add its digest to "
                              "LEAN_TARBALLS") from None
    return {"LEAN_VERSION": version, "LEAN_TARBALL": name, "LEAN_SHA256": sha,
            "LEAN_URL": f"https://github.com/leanprover/lean4/releases/download/v{version}/{name}",
            "LEAN_DIRNAME": name.removesuffix(".tar.zst")}


def packages_dir(repo: Path) -> Path:
    env = os.environ.get("OPP_LEAN_PACKAGES")
    return Path(env) if env else Path(repo) / "formal" / ".lake" / "packages"


def _exe(var: str, name: str) -> str | None:
    path = os.environ.get(var) or shutil.which(name)
    if not path:
        return None
    p = Path(path)
    return str(p.absolute()) if p.is_file() and os.access(p, os.X_OK) else None


_SAFE_PATH = re.compile(r"/[A-Za-z0-9_./+-]*")


def _safe(path: Path | str) -> str:
    """A path embedded in the wrapper script: absolute, no quotes, spaces or shell characters."""
    s = str(path)
    if not _SAFE_PATH.fullmatch(s) or "/../" in s + "/":
        raise _Finished("error", "environment", f"path {s[:80]!r} cannot be used by the judge")
    return s


def _manifest_packages(repo: Path) -> list[dict]:
    data = (Path(repo) / "formal" / "lake-manifest.json").read_bytes()
    man = o.load_untrusted_json(data, 1_000_000)
    pkgs = man.get("packages") if isinstance(man, dict) else None
    if not isinstance(pkgs, list) or not pkgs:
        raise o.ContractError("formal/lake-manifest.json lists no packages")
    for p in pkgs:
        if not (isinstance(p, dict) and isinstance(p.get("name"), str) and re.fullmatch(r"[A-Za-z0-9_-]+", p["name"])
                and isinstance(p.get("rev"), str) and GIT_SHA.fullmatch(p["rev"])):
            raise o.ContractError("formal/lake-manifest.json: every package needs a name and a 40-hex rev")
    return pkgs


def check_lake(repo: Path, lake: str) -> str:
    """`lake --version` must name the Lean version of formal/lean-toolchain. Returns it."""
    want = toolchain_version(repo)
    try:
        r = subprocess.run([lake, "--version"], cwd=Path(repo) / "formal", capture_output=True, text=True,
                           timeout=ENV_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise _Finished("error", "environment", f"cannot run lake: {exc}") from None
    m = LAKE_VERSION_RE.search(r.stdout)
    if r.returncode != 0 or not m:
        raise _Finished("error", "environment", "`lake --version` did not report a Lean version")
    if m.group("v") != want:
        raise _Finished("error", "environment",
                        f"lake is Lean {m.group('v')}; formal/lean-toolchain pins {want}")
    return want


def check_packages(repo: Path, packages: Path) -> None:
    """Every manifest package is present at its pinned revision, and the compiled ones are built."""
    if not packages.is_dir():
        raise _Finished("error", "environment",
                        f"the prefetched dependency tree {packages} is missing; run `judge_lean.py prefetch`")
    for p in _manifest_packages(repo):
        d = packages / p["name"]
        try:
            r = subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True,
                               timeout=ENV_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.SubprocessError):
            r = None
        if r is None or r.returncode != 0 or r.stdout.strip() != p["rev"]:
            raise _Finished("error", "environment",
                            f"package {p['name']} is not at its pinned revision {p['rev'][:12]}; run prefetch again")
    for name in COMPILED_PACKAGES:
        if not (packages / name / ".lake" / "build").is_dir():
            raise _Finished("error", "environment", f"{name} is not prebuilt; run `judge_lean.py prefetch`")


def comparator_config(repo: Path, prob: dict) -> dict:
    """formal/comparator.json with the family's theorem and axioms (tools/lean_project.py). Theorem holes only."""
    try:
        return lp.comparator_config((Path(repo) / "formal" / lp.CONFIG).read_bytes(), prob)
    except o.ContractError as exc:
        raise _Finished("error", "environment", str(exc)) from None


# ---------------------------------------------------------------------------
# One submission in a fresh project
# ---------------------------------------------------------------------------

TRUSTED_FILES = lp.ENV_FILES


def stage_project(repo: Path, family: str, packages: Path, work: Path, solution: bytes | None) -> Path:
    """Write the fresh project for one submission (or, with solution None, for the trusted
    prefetch build of the challenge): the family's project files (tools/lean_project.py, the same
    files its bundle holds), a `.lake/packages` link and Solution.lean. Returns its directory."""
    try:
        files = lp.project_files(Path(repo), family)
    except o.ContractError as exc:
        raise _Finished("error", "environment", str(exc)) from None
    proj = work / "project"
    proj.mkdir()
    for name, data in files.items():
        (proj / name).write_bytes(data)
    (proj / ".lake").mkdir()
    (proj / ".lake" / "packages").symlink_to(packages.resolve(), target_is_directory=True)
    if solution is not None:
        (proj / lp.SOLUTION).write_bytes(solution)
    for p in proj.iterdir():
        if p.is_file():
            p.chmod(0o444)
    return proj


def write_wrapper(work: Path, bwrap: str, packages: Path, writable: dict[Path, Path], log: Path) -> Path:
    """The trusted COMPARATOR_BWRAP wrapper. Lake starts it through `env -i`, so it uses absolute
    paths only. It inserts, just before the first `--` (after Lake's own masks and binds), a
    read-only bind of the dependency tree and a writable bind of each fresh copy over its
    package's `.lake`; refuses a command line without `--`; appends the final argument list to
    `log`; and execs bwrap with it."""
    pk = _safe(packages.resolve())
    extra = f"--ro-bind '{pk}' '{pk}'"
    for src, dst in writable.items():
        extra += f" --bind '{_safe(src)}' '{_safe(dst)}'"
    text = "\n".join([
        "#!/bin/sh",
        "reset=1; inserted=0",
        "for a do",
        '  if [ "$reset" = 1 ]; then set --; reset=0; fi',
        '  if [ "$inserted" = 0 ] && [ "$a" = "--" ]; then',
        f'    set -- "$@" {extra}',
        "    inserted=1",
        "  fi",
        '  set -- "$@" "$a"',
        "done",
        'if [ "$inserted" != 1 ]; then echo "opp bwrap wrapper: no -- in the sandbox command line" >&2; exit 125; fi',
        f"{{ printf 'bwrap-call:'; for a in \"$@\"; do printf ' %s' \"$a\"; done; printf '\\n'; }} >> '{_safe(log)}'",
        f"exec '{_safe(bwrap)}' \"$@\"",
        "",
    ])
    path = work / "bin" / "bwrap"
    path.parent.mkdir()
    path.write_text(text, encoding="ascii")
    path.chmod(0o500)
    return path


def _limits() -> None:  # runs in the child between fork and exec
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _process_tree(root: int) -> list[int]:
    """`root` and every process descended from it, read from /proc. Sandboxed processes are
    included: their pid namespace is a child of ours, so they appear here under host pids."""
    children: dict[int, list[int]] = {}
    try:
        entries = os.listdir("/proc")
    except OSError:
        return [root]
    for name in entries:
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", "rb") as fh:
                data = fh.read()
            ppid = int(data[data.rfind(b")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        children.setdefault(ppid, []).append(int(name))
    out, todo = [], [root]
    while todo:
        pid = todo.pop()
        out.append(pid)
        todo.extend(children.get(pid, ()))
    return out


def _anon_bytes(pid: int) -> int:
    """Resident anonymous and shared-memory bytes of one process: the memory a build really
    uses. File-backed pages (Mathlib's memory-mapped .olean files) are shared and reclaimable."""
    total = 0
    try:
        with open(f"/proc/{pid}/status", "rb") as fh:
            for line in fh:
                if line.startswith((b"RssAnon:", b"RssShmem:")):
                    total += int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        return 0
    return total


def memory_in_use(root: int) -> int:
    """Resident anonymous memory of `root` and all its descendants, in bytes."""
    return sum(_anon_bytes(pid) for pid in _process_tree(root))


def comparator_env(lake: str, home: Path, wrapper: Path | None) -> dict:
    """The comparator's whole environment, built from nothing: no CI variable, no token."""
    env = {"PATH": f"{Path(lake).parent}:/usr/local/bin:/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8",
           "XDG_CACHE_HOME": str(home / ".cache")}
    if wrapper is not None:
        env["COMPARATOR_BWRAP"] = str(wrapper)
    return env


def comparator_command(lake: str, sandbox: bool) -> list[str]:
    cmd = [lake, "comparator", "--paranoid"]
    if not sandbox:
        cmd.append("--inadvisably-no-sandbox")   # only for `opp verify --unsandboxed` (PRD)
    return cmd


class _Reader(threading.Thread):
    """Drains one pipe: keeps a bounded tail, an optional capped log, and which marker lines appeared."""

    def __init__(self, pipe, markers: tuple[bytes, ...] = (), log: Path | None = None):
        super().__init__(daemon=True)
        self.pipe, self.markers, self.log = pipe, markers, log
        self.tail, self.total, self.seen = b"", 0, set()

    def run(self) -> None:
        carry = b""
        try:
            fh = open(self.log, "wb") if self.log else None
        except OSError:
            fh = None              # keep draining the pipe even without a log file
        try:
            while chunk := self.pipe.read(65536):
                self.total += len(chunk)
                self.tail = (self.tail + chunk)[-OUTPUT_TAIL_BYTES:]
                if fh and fh.tell() < LOG_CAP_BYTES:
                    fh.write(chunk[: LOG_CAP_BYTES - fh.tell()])
                lines = (carry + chunk).split(b"\n")
                carry = lines.pop()[-4096:]
                self.seen.update(m for m in self.markers if m in lines)
            if carry in self.markers:
                self.seen.add(carry)
        finally:
            if fh:
                fh.close()


POLL_S = 0.25


def run_supervised(cmd: list[str], cwd: Path, env: dict, timeout_s: float, markers: tuple[bytes, ...] = (),
                   log_dir: Path | None = None, memory_limit: int = MEMORY_LIMIT_BYTES) -> dict:
    """Run `cmd` in its own session under a wall-clock limit and a memory limit on the whole
    process tree (sandboxed processes included), checked every POLL_S seconds. A run over either
    limit is killed with everything it started. Returns {"exit": int | None, "timed_out": bool,
    "memory_exceeded": bool, "peak_memory": bytes, "stdout": tail, "stderr": tail, "seen": markers}.

    An address-space rlimit cannot be the memory cap: Lake inside the sandbox reserves more than
    8 GB of address space before it builds anything (measured for the lean slice on aarch64), so
    RLIMIT_AS or RLIMIT_DATA at 7 GB stops every run. The tree's resident anonymous memory is
    what a build actually uses."""
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, preexec_fn=_limits,  # noqa: PLW1509 (single-threaded)
                                start_new_session=True)
    except OSError as exc:
        raise _Finished("error", "environment", f"cannot start {Path(cmd[0]).name}: {exc.strerror}") from None
    out = _Reader(proc.stdout, markers, log_dir / "comparator.stdout" if log_dir else None)
    err = _Reader(proc.stderr, (), log_dir / "comparator.stderr" if log_dir else None)
    out.start()
    err.start()
    timed_out = exceeded = False
    peak, tree = 0, [proc.pid]
    deadline = time.monotonic() + timeout_s
    try:
        while True:
            try:
                proc.wait(timeout=POLL_S)
                break
            except subprocess.TimeoutExpired:
                pass
            tree = _process_tree(proc.pid)
            used = sum(_anon_bytes(pid) for pid in tree)
            peak = max(peak, used)
            if used > memory_limit:
                exceeded = True
                break
            if time.monotonic() > deadline:
                timed_out = True
                break
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)   # nothing it started may outlive it
        except (ProcessLookupError, PermissionError):
            pass
        for pid in tree[1:]:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        proc.wait()
    out.join(30)
    err.join(30)
    return {"exit": None if (timed_out or exceeded) else proc.returncode, "timed_out": timed_out,
            "memory_exceeded": exceeded, "peak_memory": peak,
            "stdout": out.tail, "stderr": err.tail, "seen": out.seen}


def sandbox_starts(wrapper_or_bwrap: str) -> bool:
    """The smoke test the spike used, run the way Lake runs the sandbox (`env -i`)."""
    try:
        r = subprocess.run(["/usr/bin/env", "-i", wrapper_or_bwrap, "--ro-bind", "/", "/", "--unshare-all", "--",
                            "/bin/true"],
                           capture_output=True, timeout=SMOKE_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def last_error_line(stderr: bytes) -> str | None:
    text = _ANSI.sub("", stderr.decode("utf-8", errors="replace"))
    lines = [ln for ln in text.splitlines() if ln.startswith("error: ")]
    if not lines:
        return None
    return "".join(ch if ch.isprintable() else "?" for ch in lines[-1])


def sandbox_calls(log: Path) -> list[list[str]]:
    if not log.is_file():
        return []
    calls = []
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("bwrap-call:"):
            calls.append(line[len("bwrap-call:"):].split())
    return calls


def _sandboxed_solution_build(calls: list[list[str]], solution_module: str) -> bool:
    """True when the trusted log shows `lake build <Solution>` started inside the sandbox."""
    for args in calls:
        if "--" not in args or "--unshare-all" not in args or "--die-with-parent" not in args:
            continue
        cmd = args[args.index("--") + 1:]
        if len(cmd) == 3 and Path(cmd[0]).name == "lake" and cmd[1:] == ["build", solution_module]:
            return True
    return False


def outcome_from(run: dict, solution_module: str, calls: list[list[str]] | None, time_limit_s: int) -> dict:
    """Map one comparator run to (outcome, code, reason). `calls` is the trusted wrapper log
    (None when unsandboxed). Text the solution can print never decides the outcome: only the
    exit status, our own timer, the trusted log and Lake's phase marker do; the reason quotes
    Lake's final `error:` line, which it prints after every sandboxed process has ended."""
    if run.get("memory_exceeded"):
        return {"outcome": "inconclusive", "code": "budget",
                "reason": f"the comparator used more than {MEMORY_LIMIT_BYTES / 1e9:g} GB of memory and was stopped"}
    if run["timed_out"]:
        return {"outcome": "inconclusive", "code": "budget",
                "reason": f"the comparator did not finish within the {time_limit_s} s limit"}
    code = run["exit"]
    err = last_error_line(run["stderr"])
    reached = f"Building {solution_module}".encode() in run["seen"]
    if code == 0:
        if calls is not None:
            if not _sandboxed_solution_build(calls, solution_module) or \
                    any("--inadvisably-no-sandbox" in a for a in calls):
                return {"outcome": "error", "code": "sandbox",
                        "reason": "the comparator exited 0 but the trusted log shows no sandboxed Solution build"}
        return {"outcome": "accepted", "code": None, "reason": None}
    died = re.fullmatch(r"error: Child exited with (\d+)", err or "")
    if code == 1 and died and int(died.group(1)) >= 128:
        # The sandboxed command itself (lake, a kernel or bwrap's init) was killed by a signal:
        # a crash or the system's memory killer, not a verdict on the proof.
        return {"outcome": "error", "code": "infrastructure",
                "reason": _clip(f"a sandboxed process died from signal {int(died.group(1)) - 128} ({err})")}
    if code == 1 and reached:
        return {"outcome": "rejected", "code": "comparator",
                "reason": _clip(err or "the comparator rejected the solution (exit status 1)")}
    if code in (1, 2):
        # Nothing from the submission has run yet: Lake judged its own setup.
        kind = "sandbox" if err and ("bwrap" in err or "sandbox" in err) else "environment"
        return {"outcome": "error", "code": kind,
                "reason": _clip(f"the comparator failed before building the solution: {err or f'exit status {code}'}")}
    if code is not None and code < 0:
        return {"outcome": "error", "code": "infrastructure",
                "reason": f"the comparator was killed by signal {-code}"}
    return {"outcome": "error", "code": "infrastructure", "reason": f"the comparator exited with status {code}"}


def comparator_stage(repo: Path, problem_id: str, solution: bytes, *, sandbox: bool = True,
                     log_dir: Path | None = None) -> dict:
    """Judge `solution` with `lake comparator --paranoid` in a fresh copy of the trusted project.
    run_lean calls this after the cheap gate and the header; the hosted W7 test also calls it
    directly, to show that the comparator and the sandbox hold for files the gate would stop.
    Returns {"outcome", "code", "reason", "score", "summary"}."""
    repo = Path(repo)
    inst = o.get_instance(repo, problem_id)
    prob = inst.problem
    manifest, _ = o.spec_manifest(repo, problem_id)
    f = prob["formal"]
    summary: dict = {"sandbox": "sandboxed" if sandbox else "unsandboxed"}
    try:
        if not 1 <= f["time_limit_s"] <= MAX_TIME_LIMIT_S:
            raise _Finished("error", "environment", f"time_limit_s must be at most {MAX_TIME_LIMIT_S}")
        challenge_rel = f"problems/{inst.family}/Challenge.lean"
        if o.file_sha256_id(repo / challenge_rel) != manifest["inputs"][challenge_rel]:
            raise _Finished("error", "environment", "Challenge.lean changed while the judge was reading it")
        bwrap = _exe("OPP_BWRAP", "bwrap") if sandbox else None
        if sandbox and not bwrap:
            raise _Finished("error", "sandbox", "bubblewrap (bwrap) was not found; the sandbox cannot start")
        if sandbox and not sandbox_starts(bwrap):
            raise _Finished("error", "sandbox",
                            "bubblewrap cannot start here (user namespaces unavailable or restricted)")
        lake = _exe("OPP_LAKE", "lake")
        if not lake:
            raise _Finished("error", "environment", "lake was not found (install the toolchain from formal/lean-toolchain)")
        summary["lean"] = check_lake(repo, lake)
        packages = packages_dir(repo)
        check_packages(repo, packages)
        config = comparator_config(repo, prob)
        with tempfile.TemporaryDirectory(prefix="opp-lean-") as tmp:
            work = Path(tmp)
            (work / "home").mkdir()
            proj = stage_project(repo, inst.family, packages, work, solution)
            wrapper, calls_log = None, work / "bwrap-calls.log"
            if sandbox:
                writable = {}
                for name in COMPILED_PACKAGES:
                    copy = work / "rw" / name
                    shutil.copytree(packages / name / ".lake", copy, symlinks=True)
                    writable[copy] = packages.resolve() / name / ".lake"
                calls_log.write_bytes(b"")
                wrapper = write_wrapper(work, bwrap, packages, writable, calls_log)
                if not sandbox_starts(str(wrapper)):
                    raise _Finished("error", "sandbox",
                                    "bubblewrap cannot start here (user namespaces unavailable or restricted)")
                calls_log.write_bytes(b"")
            if log_dir:
                log_dir.mkdir(parents=True, exist_ok=True)
            run = run_supervised(comparator_command(lake, sandbox), proj, comparator_env(lake, work / "home", wrapper),
                                 f["time_limit_s"], (f"Building {config['solution_module']}".encode(),), log_dir)
            calls = sandbox_calls(calls_log) if sandbox else None
            if calls is not None:
                summary["sandboxed_steps"] = len(calls)
            if log_dir:
                if sandbox:
                    shutil.copyfile(calls_log, log_dir / "bwrap-calls.log")
                listing = sorted(p.name for p in (proj / ".lake").iterdir())
                (log_dir / "project-lake-listing.txt").write_text("\n".join(listing) + "\n", encoding="utf-8")
            verdict = outcome_from(run, config["solution_module"], calls, f["time_limit_s"])
            summary["peak_memory_mb"] = run["peak_memory"] // 10 ** 6
            if run["exit"] is not None:
                summary["comparator_exit"] = run["exit"]
    except _Finished as fin:
        verdict = {"outcome": fin.outcome, "code": fin.code, "reason": _clip(fin.reason)}
    except (OSError, o.ContractError) as exc:
        verdict = {"outcome": "error", "code": "infrastructure", "reason": _clip(f"judge setup failed: {exc}")}
    verdict.update({"score": None, "summary": summary})
    return verdict


# ---------------------------------------------------------------------------
# run_lean
# ---------------------------------------------------------------------------

def _git_head(repo: Path) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=30, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    sha = out.stdout.strip()
    return sha if out.returncode == 0 and GIT_SHA.fullmatch(sha) else None


def _display_path(repo: Path, path: Path) -> str:
    try:
        text = path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        text = str(path)
    return text if len(text) <= MAX_PATH else path.name[-MAX_PATH:]


def _read_solution(path: Path, max_bytes: int) -> tuple[bytes, str, int]:
    """Read at most max_bytes + 1 bytes; hash the whole file in bounded memory."""
    try:
        st = os.stat(path)
    except OSError as exc:
        raise o.ContractError(f"cannot read the solution file: {exc.strerror}") from None
    if not stat.S_ISREG(st.st_mode):
        raise o.ContractError("the solution path is not a regular file")
    h, size, head = hashlib.sha256(), 0, bytearray()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
            size += len(chunk)
            if len(head) <= max_bytes:
                head += chunk[: max_bytes + 1 - len(head)]
    return bytes(head), "sha256:" + h.hexdigest(), size


def run_lean(repo: Path, problem_id: str, solution_path: Path, kind: str, sandbox: bool = True, *,
             head_sha: str | None = None, log_dir: Path | None = None) -> dict:
    """Judge one formal solution file. Returns a judge-output dict valid against
    contracts/schemas/judge-output.schema.json with runner opp-judge-lean/1. Never raises on
    anything inside the solution file; raises oppcore.ContractError or ValueError only for caller
    errors (unknown problem, not a formal problem, missing file, bad kind or head_sha).

    sandbox=False exists only for `opp verify --unsandboxed` and only with kind pr-check; its
    output says `summary.sandbox: unsandboxed`. head_sha names the commit whose tree is judged:
    required for pr-check (default `git rev-parse HEAD` of repo), else carried when given."""
    started = time.monotonic()
    repo, solution_path = Path(repo), Path(solution_path)
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if not isinstance(sandbox, bool):
        raise ValueError("sandbox must be True or False")
    if not sandbox and kind != "pr-check":
        raise ValueError("an unsandboxed run is a local diagnostic only (kind pr-check)")
    if head_sha is not None and not (isinstance(head_sha, str) and GIT_SHA.fullmatch(head_sha)):
        raise ValueError("head_sha must be 40 lowercase hexadecimal characters")
    inst = o.get_instance(repo, problem_id)
    prob = inst.problem
    if prob["track"] != "formal":
        raise o.ContractError(f"{problem_id} is not a formal problem")
    manifest, env_pre = o.spec_manifest(repo, problem_id)
    f = prob["formal"]
    data, submission, size = _read_solution(solution_path, f["max_solution_bytes"])
    git_head = _git_head(repo)
    if kind == "pr-check" and head_sha is None:
        if git_head is None:
            raise ValueError("a pr-check needs head_sha: pass it, or judge inside a git checkout")
        head_sha = git_head
    out = {
        "contract": CONTRACT,
        "problem": problem_id,
        "path": _display_path(repo, solution_path),
        "submission_sha256": submission,
        "spec_id": o.sha256_id(o.canonical_json(manifest)),
        "env_id": o.env_id(env_pre),
        "main_sha": git_head or ZERO_SHA,
        "head_sha": head_sha,
        "kind": kind,
        "budget_s": f["time_limit_s"],
        "runner": o.RUNNER_LEAN,
    }
    if size > f["max_solution_bytes"]:
        verdict = {"outcome": "rejected", "code": "gate", "score": None, "summary": None,
                   "reason": f"the file is {size} bytes; the limit for this problem is {f['max_solution_bytes']}"}
    elif (why := gate_reason(data, f["max_solution_bytes"])) is not None:
        verdict = {"outcome": "rejected", "code": "gate", "reason": _clip(why), "score": None, "summary": None}
    elif (why := header_reason(data.decode("utf-8"), inst.family, prob["statement"]["version"])) is not None:
        verdict = {"outcome": "rejected", "code": "header", "reason": _clip(why), "score": None, "summary": None}
    else:
        verdict = comparator_stage(repo, problem_id, data, sandbox=sandbox, log_dir=log_dir)
    out.update(verdict)
    out["seconds"] = round(time.monotonic() - started, 3)
    errs = o.validate(out, "judge-output")
    if errs:
        out.update({"outcome": "error", "code": "judge-output", "score": None, "summary": None,
                    "reason": _clip(f"the judge output failed its schema: {errs[0]}")})
        errs = o.validate(out, "judge-output")
        if errs:
            raise o.ContractError("judge output does not validate: " + "; ".join(errs[:3]))
    return out


# ---------------------------------------------------------------------------
# Trusted phase and the judge hand-off
# ---------------------------------------------------------------------------

def formal_families(repo: Path) -> list[str]:
    return [fam for fam in o.list_families(repo) if o.load_problem(repo, fam)["track"] == "formal"]


def prefetch(repo: Path, *, require_clean: bool = False) -> int:
    """Trusted phase, before any solution file exists: materialize the pinned packages and the
    Mathlib cache with `lake exe cache get` in formal/, then build every formal challenge (trusted
    code only, outside the sandbox) so Physlib's needed modules are compiled once. Prints what it
    did; returns a process exit code."""
    repo = Path(repo)
    formal = repo / "formal"
    if os.environ.get("OPP_LEAN_PACKAGES") and packages_dir(repo).resolve() != (formal / ".lake" / "packages").resolve():
        print("prefetch writes formal/.lake/packages; unset OPP_LEAN_PACKAGES", file=sys.stderr)
        return 2
    if (formal / "Solution.lean").exists():
        print("formal/Solution.lean exists: the trusted project must never hold a solution", file=sys.stderr)
        return 2
    if require_clean and (formal / ".lake").exists():
        print("formal/.lake exists: an authoritative run starts from a clean checkout", file=sys.stderr)
        return 2
    lake = _exe("OPP_LAKE", "lake")
    if not lake:
        print("lake was not found", file=sys.stderr)
        return 2
    try:
        version = check_lake(repo, lake)
    except _Finished as fin:
        print(fin.reason, file=sys.stderr)
        return 2
    print(f"prefetch: Lean {version}, lake {lake}")
    t0 = time.monotonic()
    r = subprocess.run([lake, "exe", "cache", "get"], cwd=formal, stdin=subprocess.DEVNULL, check=False)
    if r.returncode != 0:
        print(f"`lake exe cache get` failed with exit status {r.returncode}", file=sys.stderr)
        return 2
    print(f"prefetch: packages and the Mathlib cache from the committed manifest in {time.monotonic() - t0:.0f} s")
    packages = packages_dir(repo)
    for p in _manifest_packages(repo):
        head = subprocess.run(["git", "-C", str(packages / p["name"]), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=False).stdout.strip()
        print(f"prefetch: {p['name']} {head}")
        if head != p["rev"]:
            print(f"{p['name']} is at {head}, the manifest pins {p['rev']}", file=sys.stderr)
            return 2
    for fam in formal_families(repo):
        prob = o.load_problem(repo, fam)
        text = (o.problem_dir(repo, fam) / "Challenge.lean").read_text(encoding="utf-8")
        problems = challenge_problems(text, prob["formal"]["theorem"])
        if problems:
            print(f"problems/{fam}/Challenge.lean: {'; '.join(problems)}", file=sys.stderr)
            return 2
        with tempfile.TemporaryDirectory(prefix="opp-lean-prefetch-") as tmp:
            try:
                proj = stage_project(repo, fam, packages, Path(tmp), None)
            except _Finished as fin:
                print(fin.reason, file=sys.stderr)
                return 2
            t0 = time.monotonic()
            b = subprocess.run([lake, "build", "Challenge"], cwd=proj, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, check=False)
            sys.stdout.write(b.stdout[-20000:])
            sys.stderr.write(b.stderr[-20000:])
            built = (b.stdout + b.stderr).count("Built Physlib.")
            mathlib = (b.stdout + b.stderr).count("Built Mathlib.")
            print(f"prefetch: {fam}: `lake build Challenge` exit {b.returncode} in {time.monotonic() - t0:.0f} s, "
                  f"Physlib modules compiled {built}, Mathlib modules compiled {mathlib}")
            if b.returncode != 0 or mathlib:
                print(f"{fam}: the challenge must compile from the prefetched tree with no Mathlib module rebuilt",
                      file=sys.stderr)
                return 2
    print("prefetch: done; the tree is bound read-only into every sandbox, Physlib's build dir as a fresh copy")
    return 0


TARGETS_MAX_BYTES = 2_000_000
_TARGET_KEYS = {"problem_id", "path", "sha256", "track"}
_TARGET_KINDS = ("record", "reverify")     # SEC-04: per-target kinds of a record run (ci.py record_target_set)


def _error_report(repo: Path, problem_id: str, path: str, sha: str, kind: str, head: str | None,
                  reason: str) -> dict:
    """SEC-04: the report for a target the judge could not run (outcome `error`, code `infrastructure`),
    so the write job counts the attempt and its cap applies instead of the target going unjudged forever."""
    prob = o.get_instance(repo, problem_id).problem
    manifest, env_pre = o.spec_manifest(repo, problem_id)
    if kind == "pr-check" and head is None:
        head = _git_head(repo) or ZERO_SHA            # as run_lean does for a pr-check
    rep = {"contract": CONTRACT, "problem": problem_id, "path": path,
           "submission_sha256": "sha256:" + sha.removeprefix("sha256:"),
           "spec_id": o.sha256_id(o.canonical_json(manifest)), "env_id": o.env_id(env_pre),
           "main_sha": _git_head(repo) or ZERO_SHA, "head_sha": head, "kind": kind,
           "budget_s": prob["formal"]["time_limit_s"], "runner": o.RUNNER_LEAN, "outcome": "error",
           "code": "infrastructure", "reason": _clip(reason), "score": None, "summary": None, "seconds": 0.0}
    errs = o.validate(rep, "judge-output")
    if errs:
        raise o.ContractError("error report does not validate: " + "; ".join(errs[:3]))
    return rep


def judge_targets(repo: Path, targets_dir: Path, kind: str, out_dir: Path) -> int:
    """PLAN 2.7 hand-off: judge every formal target of `targets_dir/targets.json` and write
    `out_dir/reports/<n>.json` (n = the target's index in the list). A malformed artifact fails closed
    (exit 2, no reports): the verdict then sees no report and fails. A record run's target may name its
    own kind (`record` or `reverify`, SEC-04), which its report carries. A well-formed target the judge
    cannot run (its staged file is missing, not a regular file or not the planned bytes, or the run
    itself fails) gets an `error` / `infrastructure` report, so the write job's attempt cap applies."""
    repo, targets_dir, out_dir = Path(repo), Path(targets_dir), Path(out_dir)
    policy = o.load_path_policy(repo)
    try:
        doc = o.load_untrusted_json((targets_dir / "targets.json").read_bytes(), TARGETS_MAX_BYTES)
        if not isinstance(doc, dict) or set(doc) != {"head_sha", "kind", "targets"}:
            raise o.ContractError("targets.json needs exactly head_sha, kind and targets")
        if doc["kind"] != kind or kind not in KINDS:
            raise o.ContractError(f"targets.json is for kind {str(doc['kind'])[:20]!r}, this job judges {kind!r}")
        head = doc["head_sha"]
        if head is not None and not (isinstance(head, str) and GIT_SHA.fullmatch(head)):
            raise o.ContractError("head_sha must be null or 40 hex")
        if not isinstance(doc["targets"], list):
            raise o.ContractError("targets must be a list")
        jobs = []
        for n, t in enumerate(doc["targets"]):
            if not isinstance(t, dict) or not (_TARGET_KEYS <= set(t) <= _TARGET_KEYS | {"kind"}):
                raise o.ContractError(f"target {n} needs exactly {sorted(_TARGET_KEYS)} and an optional kind")
            t_kind = t.get("kind", kind)
            if "kind" in t and (kind != "record" or t_kind not in _TARGET_KINDS):
                raise o.ContractError(f"target {n}: a per-target kind is record or reverify, in a record run only")
            if t["track"] != "formal":
                continue
            path = t["path"]
            parsed = o.parse_solution_path(path, policy) if isinstance(path, str) else None
            if not parsed or parsed["track"] != "formal" or not o._hygienic(path, policy):
                raise o.ContractError(f"target {n}: not a formal solution path")
            if t["problem_id"] != f"{parsed['family']}/v{parsed['version']}":
                raise o.ContractError(f"target {n}: problem_id does not match the path")
            sha = t["sha256"]
            if not (isinstance(sha, str) and re.fullmatch(r"(sha256:)?[0-9a-f]{64}", sha)):
                raise o.ContractError(f"target {n}: sha256 is malformed")
            prob = o.get_instance(repo, t["problem_id"]).problem
            if prob["track"] != "formal":
                raise o.ContractError(f"target {n}: {t['problem_id']} is not a formal problem on this checkout")
            o.spec_manifest(repo, t["problem_id"])
            jobs.append((n, t["problem_id"], path, sha, t_kind))
    except (OSError, o.ContractError, KeyError, TypeError) as exc:
        print(f"judge_lean targets: {exc}", file=sys.stderr)
        return 2
    reports = out_dir / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    for n, problem_id, path, sha, t_kind in jobs:
        try:
            report = _judge_one(repo, targets_dir, n, problem_id, path, sha, t_kind, head, out_dir)
        except (o.ContractError, ValueError, OSError) as exc:
            print(f"judge_lean targets: target {n}: {exc}", file=sys.stderr)
            report = _error_report(repo, problem_id, path, sha, t_kind, head, f"the judge could not run: {exc}")
        (reports / f"{n}.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(f"target {n}: {problem_id} {t_kind} {report['outcome']} {report.get('code') or ''} ({report['seconds']} s)")
    print(f"judged {len(jobs)} formal target(s)")
    return 0


def _judge_one(repo: Path, targets_dir: Path, n: int, problem_id: str, path: str, sha: str, kind: str,
               head: str | None, out_dir: Path) -> dict:
    """One target: its staged file must be a regular file inside the artifact with the planned bytes."""
    file = targets_dir / "files" / path
    st = os.lstat(file)
    if not stat.S_ISREG(st.st_mode) or not file.resolve().is_relative_to(targets_dir.resolve()):
        raise o.ContractError("the staged file is not a regular file in the artifact")
    if o.sha256_id(file.read_bytes()) != "sha256:" + sha.removeprefix("sha256:"):
        raise o.ContractError("the staged file does not match its sha256")
    report = run_lean(repo, problem_id, file, kind, head_sha=head, log_dir=out_dir / "logs" / str(n))
    report["path"] = path
    errs = o.validate(report, "judge-output")
    if errs:
        raise o.ContractError(f"the report does not validate: {errs[0]}")
    return report


def check_env(repo: Path) -> int:
    """Report the toolchain, the packages and whether the sandbox can start (exit 0 only if all hold)."""
    ok = True
    lake = _exe("OPP_LAKE", "lake")
    try:
        if not lake:
            raise _Finished("error", "environment", "lake was not found")
        print(f"lean: {check_lake(repo, lake)} ({lake}), formal/lean-toolchain {toolchain_version(repo)}")
    except _Finished as fin:
        print(f"lean: {fin.reason}")
        ok = False
    try:
        check_packages(repo, packages_dir(repo))
        print(f"packages: {packages_dir(repo)} at the pinned revisions")
    except _Finished as fin:
        print(f"packages: {fin.reason}")
        ok = False
    bwrap = _exe("OPP_BWRAP", "bwrap")
    starts = bool(bwrap) and sandbox_starts(bwrap)
    print(f"sandbox: {bwrap or 'bwrap not found'} {'starts' if starts else 'cannot start'}")
    return 0 if ok and starts else 2


def main(argv: list[str] | None = None) -> int:
    # SEC-02: no option abbreviations (`--u` must never mean --unsandboxed); set on every parser
    ap = argparse.ArgumentParser(description="The Lean judge (lake comparator --paranoid in bubblewrap).",
                                 allow_abbrev=False)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("judge", help="judge one solution file", allow_abbrev=False)
    j.add_argument("problem_id", help="<family>/v<version>, for example selftest-lean/v1")
    j.add_argument("solution", type=Path)
    j.add_argument("--kind", default="pr-check", choices=KINDS)
    j.add_argument("--head-sha", default=None)
    j.add_argument("--out", type=Path)
    j.add_argument("--log-dir", type=Path)
    j.add_argument("--unsandboxed", action="store_true",
                   help="DIAGNOSTIC ONLY: the file runs with your permissions; never for a file you did not write")
    t = sub.add_parser("targets", help="judge the formal targets of a targets artifact (PLAN 2.7)", allow_abbrev=False)
    t.add_argument("--dir", type=Path, required=True)
    t.add_argument("--kind", required=True)
    t.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("prefetch", help="trusted phase: packages, Mathlib cache, challenge builds", allow_abbrev=False)
    p.add_argument("--require-clean", action="store_true")
    sub.add_parser("check-env", help="toolchain, packages and sandbox", allow_abbrev=False)
    sub.add_parser("toolchain", help="print the pinned tarball for formal/lean-toolchain as KEY=VALUE", allow_abbrev=False)
    a = ap.parse_args(argv)
    if a.cmd == "toolchain":
        try:
            for k, v in tarball(a.repo).items():
                print(f"{k}={v}")
        except o.ContractError as exc:
            print(f"judge_lean: {exc}", file=sys.stderr)
            return 2
        return 0
    if a.cmd == "prefetch":
        return prefetch(a.repo, require_clean=a.require_clean)
    if a.cmd == "check-env":
        return check_env(a.repo)
    if a.cmd == "targets":
        return judge_targets(a.repo, a.dir, a.kind, a.out)
    if a.unsandboxed:
        print("WARNING: unsandboxed: the Lean file runs with all of your permissions and the result is not "
              "trustworthy. The agent protocol forbids this for any file you did not write.", file=sys.stderr)
    try:
        result = run_lean(a.repo, a.problem_id, a.solution, a.kind, not a.unsandboxed, head_sha=a.head_sha,
                          log_dir=a.log_dir)
    except (o.ContractError, ValueError) as exc:
        print(f"judge_lean: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return o.EXIT_CODES[result["outcome"]]


if __name__ == "__main__":
    sys.exit(main())
