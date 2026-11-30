"""Helpers for the tests of the public documents (README.md, AGENTS.md, CONTRIBUTING.md, LICENSE*).

The documents are parsed with a small Markdown reader that knows only what the documents use: ATX
headings, fenced code blocks, inline code spans and inline links. In a fenced block a line that
starts with `$ ` is a command, and the lines under it, up to the next command, are a sample of its
output. `<...>` stands for a value that varies, and a line `...` stands for omitted output.

Subprocesses get a minimal, explicit environment (`minimal_env`): no credentials, no OPP_* setting
and an empty gh configuration, so gh is never signed in. The environment is never printed.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DOCS = ("README.md", "AGENTS.md", "CONTRIBUTING.md")
LICENSE_FILES = ("LICENSE", "LICENSE-CC-BY-4.0")
ALL_DOCUMENTS = DOCS + LICENSE_FILES

OPP_PREFIX = ("uv", "run", "tools/opp.py")
PLACEHOLDER = re.compile(r"<[^<>\n]+>")
HEADING = re.compile(r"^(#{1,6}) +(.+?) *#*$")
FENCE = re.compile(r"^```")
LINK = re.compile(r"(?<!!)\[([^\]\n]*)\]\(([^)\s]+)(?: \"[^\"]*\")?\)")
IMAGE = re.compile(r"!\[[^\]\n]*\]\([^)]*\)")
REF_DEF = re.compile(r"^ {0,3}\[[^\]]+\]: *(\S+)")
CODE_SPAN = re.compile(r"`[^`\n]+`")

# The only environment variables a test subprocess inherits. Nothing else, and never a token.
ENV_KEEP = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TERM", "HTTP_PROXY", "HTTPS_PROXY",
            "NO_PROXY", "http_proxy", "https_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR",
            "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "XDG_CACHE_HOME", "XDG_DATA_HOME")


def read(name: str) -> str:
    path = REPO / name
    if not path.is_file():
        pytest.fail(f"{name} is missing from the repository root")
    return path.read_text(encoding="utf-8")


@dataclass
class Section:
    level: int
    title: str
    line: int                      # 1-based line number of the heading
    lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def sections(text: str) -> list[Section]:
    """ATX headings outside fenced blocks, each with the lines up to the next heading of any level."""
    out = [Section(0, "", 0)]
    fenced = False
    for n, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
        m = None if fenced else HEADING.match(line)
        if m:
            out.append(Section(len(m.group(1)), m.group(2).strip(), n))
        else:
            out[-1].lines.append(line)
    return out


def h2_sections(text: str) -> list[Section]:
    """Level-2 sections, each with everything below it up to the next level-2 or level-1 heading."""
    merged: list[Section] = []
    for s in sections(text):
        if s.level == 2:
            merged.append(Section(2, s.title, s.line, list(s.lines)))
        elif s.level > 2 and merged:
            merged[-1].lines.append(f"{'#' * s.level} {s.title}")
            merged[-1].lines.extend(s.lines)
        elif s.level in (0, 1) and merged:
            merged.append(Section(s.level, s.title, s.line, list(s.lines)))
    return [s for s in merged if s.level == 2]


def prose(text: str) -> str:
    """The text outside fenced blocks."""
    out, fenced = [], False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return "\n".join(out)


def paragraphs(text: str) -> list[str]:
    """Paragraphs and list items of the prose, each joined into one line."""
    out: list[str] = []
    cur: list[str] = []
    for line in prose(text).splitlines():
        stripped = line.strip()
        starts_item = bool(re.match(r"^(?:[-*]|\d+\.) ", stripped))
        if not stripped or starts_item or HEADING.match(line):
            if cur:
                out.append(" ".join(cur))
            cur = [] if not stripped or HEADING.match(line) else [stripped]
            continue
        cur.append(stripped)
    if cur:
        out.append(" ".join(cur))
    return out


@dataclass
class Command:
    doc: str
    line: int
    text: str                      # the command without its "$ " prompt
    section: str                   # title of the nearest heading above it
    expected: list[str] = field(default_factory=list)

    def argv(self) -> list[str]:
        return shlex.split(self.text)


def commands(name: str) -> list[Command]:
    """Every `$ ` line in the fenced blocks of a document, in document order, with its sample output."""
    out: list[Command] = []
    fenced = False
    current_title = ""
    last: Command | None = None
    for n, line in enumerate(read(name).splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
            last = None
            continue
        if not fenced:
            m = HEADING.match(line)
            if m:
                current_title = m.group(2).strip()
            continue
        if line.startswith("$ "):
            last = Command(name, n, line[2:].strip(), current_title)
            out.append(last)
        elif last is not None and line.strip():
            last.expected.append(line.rstrip())
    return out


def inline_opp_mentions(name: str) -> list[tuple[int, list[str]]]:
    """Code spans in the prose that show an opp command: `opp <sub> ...` or `uv run tools/opp.py <sub> ...`."""
    out = []
    fenced = False
    for n, line in enumerate(read(name).splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        for span in CODE_SPAN.findall(line):
            body = span.strip("`")
            if body.startswith("opp "):
                out.append((n, body.split()[1:]))
            elif body.startswith("uv run tools/opp.py "):
                out.append((n, body.split()[3:]))
    return out


def links(name: str) -> list[tuple[int, str]]:
    """Link targets in the prose (inline links, images and reference definitions), with line numbers."""
    out = []
    fenced = False
    for n, line in enumerate(read(name).splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        bare = CODE_SPAN.sub("", line)
        out += [(n, m.group(2)) for m in LINK.finditer(bare)]
        out += [(n, re.search(r"\(([^)\s]*)", m.group(0)).group(1)) for m in IMAGE.finditer(bare)]
        m = REF_DEF.match(bare)
        if m:
            out.append((n, m.group(1)))
    return out


def github_slug(title: str) -> str:
    """The anchor GitHub gives a heading: lowercase, punctuation dropped, spaces to hyphens."""
    s = title.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def expected_pattern(line: str) -> re.Pattern:
    """A sample output line as a regex: literal text, with every `<...>` matching one or more characters."""
    parts = PLACEHOLDER.split(line)
    return re.compile(".+?".join(re.escape(p) for p in parts))


def repository_slug(text: str) -> str:
    m = re.search(r"^REPOSITORY: https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9._-]+)$", text, re.M)
    if not m:
        pytest.fail("AGENTS.md has no line 'REPOSITORY: https://github.com/<owner>/<name>'")
    return m.group(1)


def tool_path(name: str) -> str:
    path = shutil.which(name)
    if not path:
        pytest.fail(f"{name} is required by the docs tests and is not on PATH")
    return path


class Env(dict):
    """A subprocess environment whose repr shows only its keys, so a failure report never prints a value."""

    def __repr__(self) -> str:
        return f"Env({sorted(self)})"


def minimal_env(scratch: Path) -> Env:
    env = Env({k: os.environ[k] for k in ENV_KEEP if k in os.environ})
    gh_config = scratch / "gh-config-empty"
    gh_config.mkdir(parents=True, exist_ok=True)
    env["GH_CONFIG_DIR"] = str(gh_config)          # gh is installed but never signed in here
    return env


def run(argv: list[str], cwd: Path, env: Env, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=timeout,
                          check=False, stdin=subprocess.DEVNULL)


def git(repo: Path, *args: str) -> str:
    r = subprocess.run([tool_path("git"), "-C", str(repo), *args], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        pytest.fail(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout


def require_committed() -> None:
    dirty = git(REPO, "status", "--porcelain", "--", "tools", "contracts", "problems", "formal")
    if dirty.strip():
        pytest.fail("this test runs the documented commands in a fresh clone, which holds only committed "
                    "files; commit tools/, contracts/, problems/ and formal/ first. Uncommitted:\n" + dirty)


def make_clone(dest: Path) -> Path:
    """A fresh clone of this checkout's HEAD, on a branch named `main`, as an agent's clone of the upstream
    repository is. `opp check-pr` and `opp submit` take `main` as the PR's base, so without the rename a
    clone of a slice branch would diff against whatever `main` the source repository holds."""
    r = subprocess.run([tool_path("git"), "clone", "--quiet", "--no-hardlinks", str(REPO), str(dest)],
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        pytest.fail(f"git clone failed: {r.stderr}")
    git(dest, "checkout", "--quiet", "-B", "main")
    return dest


_PARSER = None


def opp_parser():
    """The argparse parser of this checkout's tools/opp.py, imported under a private module name."""
    global _PARSER
    if _PARSER is None:
        spec = importlib.util.spec_from_file_location("opp_under_docs_test", REPO / "tools" / "opp.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PARSER = mod.build_parser()
    return _PARSER


_HELP: dict[tuple[str, ...], str] = {}


def help_text(argv_prefix: tuple[str, ...], cwd: Path, env: Env) -> str:
    """`<argv_prefix> --help`, which must exit 0; cached per prefix."""
    if argv_prefix not in _HELP:
        r = run([tool_path("uv"), "run", "--quiet", *argv_prefix[2:], "--help"], cwd, env, timeout=300)
        assert r.returncode == 0, f"`{' '.join(argv_prefix)} --help` exited {r.returncode}: {r.stderr[-2000:]}"
        _HELP[argv_prefix] = r.stdout
    return _HELP[argv_prefix]


def flags(tokens: list[str]) -> list[str]:
    return [t.split("=", 1)[0] for t in tokens if t.startswith("--")]
