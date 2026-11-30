#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "jinja2==3.1.5",
#   "markdown-it-py==3.0.0",
#   "pyyaml==6.0.2",
#   "jsonschema==4.23.0",
#   "referencing==0.35.1",
# ]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Static site builder (docs/build/PLAN.md 2.6).

    uv run tools/build_site.py --main DIR --index DIR --out DIR [--base-url URL]

It renders and never judges. Inputs are the `main` checkout (--main) and the
index output (--index: problems.json, leaderboard.json, feed.xml and the
optional pending.json snapshot). Templates and assets come from `site/` next to
this tool. No judge module is imported and no verifier, Lean or uv process is
started (check S1); the only subprocess is `git rev-parse` on --main.

Every value from --main and --index is treated as hostile: JSON goes through
`oppcore.load_untrusted_json` and its schema, YAML through `oppcore.load_yaml`,
ids are validated before they become paths, URLs from data are allowlisted
(https only), templates autoescape, and Markdown is rendered with raw HTML off
and no remote images. The build refuses (exit 1, one message) when the index
and main disagree, when a claim lacks the decision file it needs (RULES 1.2),
when a published entry lacks a source or report link (launch gate 7), or when
an internal link of the built site does not resolve (S4).

Output (relative links only, so it works under any base URL; DECISIONS D-001):
    index.html                      landing (site/templates/landing.html when the landing
                                    slice has added it, else the placeholder)
    problems/  p/<family>/  p/<family>/<instance>/  catalog/  catalog/<id>/
    drafts/  leaderboard/  lean/  pending/  submit/ (the submission guide, from AGENTS.md)
    join.txt (= AGENTS.md on main), problems.json, leaderboard.json, feed.xml,
    pending.json (copied byte for byte), bundles/<family>.zip, assets/
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import html
import io
import json
import posixpath
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
SITE = REPO / "site"
sys.path.insert(0, str(TOOLS))

import oppcore as o  # noqa: E402
import lean_project  # noqa: E402  (the formal judge's project files; not a judge module, S1)
import build_index  # noqa: E402  (its origin rule only, so the labels match the counts; no judge, S1)

import jinja2  # noqa: E402
from markdown_it import MarkdownIt  # noqa: E402
from markupsafe import Markup, escape  # noqa: E402

MAX_INDEX_BYTES = 64 * 1024 * 1024
MAX_TEXT_BYTES = 1_000_000          # statement.md, AGENTS.md
MAX_BUNDLE_FILE_BYTES = 20 * 1024 * 1024
MAX_BUNDLE_BYTES = 60 * 1024 * 1024
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)   # fixed zip timestamps: bundles are byte-identical across builds

FIELD_LABELS = {
    "classical-mechanics": "classical mechanics",
    "electromagnetism": "electromagnetism",
    "statistical-physics": "statistical physics",
    "condensed-soft-matter": "condensed and soft matter",
    "quantum-mechanics": "quantum mechanics",
    "quantum-information": "quantum information",
    "relativity": "relativity",
    "cosmology": "cosmology",
    "particles-fields": "particles and fields",
    "mathematical-physics": "mathematical physics",
}
SOURCE_LABELS = {"ccd": "CCD", "physlib": "Physlib", "published-list": "published problem lists",
                 "community": "community"}
STATUS_LABELS = {"open": "open", "claimed-resolution": "claimed resolution awaiting review",
                 "resolved": "resolved", "needs-refresh": "needs a status refresh"}
ACTIVITY_LABELS = {"untouched": "untouched", "attempted": "attempted", "pending-review": "pending review",
                   "has-results": "has results"}
TRACK_LABELS = {"numeric": "numeric", "formal": "formal", "none": "none"}
DIFFICULTY_LABELS = {str(d): str(d) for d in range(1, 6)}
PRIZE_LABELS = {"yes": "offers a prize", "no": "no prize"}
GROUP_ORDER = list(o.GROUPS)
STATE_LABELS = {"draft": "Draft", "published": "Published", "reviewed": "Scientifically reviewed"}

# One filter bar for every list view (PRD "Filters on every list view", plus group and track).
FILTERS = [
    ("group", "Group", dict(o.GROUPS)),
    ("field", "Field", FIELD_LABELS),
    ("source", "Source", SOURCE_LABELS),
    ("track", "Track", TRACK_LABELS),
    ("difficulty", "Difficulty", DIFFICULTY_LABELS),
    ("activity", "Activity", ACTIVITY_LABELS),
    ("status", "Scientific status", STATUS_LABELS),
    ("prize", "Prize", PRIZE_LABELS),
]

RESULT_STATUS = {
    "in-effect": "In effect",
    "pending-reverification": "Pending re-verification under the current specification",
    "awaiting-record": "Merged, awaiting its record",
    "record-failed": "Record run failed; it is retried, then left to a maintainer",
    "rejected": "Rejected under the current specification",
    "revoked": "Revoked by a decision",
}
# The origin label of a result, from build_index.origin (the rule the leaderboard counts by):
# a counted result is an original discovery or a later improvement; every other result shows the
# neutral label and the reason the index has for not counting it (CONF3-02).
ORIGIN_LABELS = {"original": "Original discovery", "improvement": "Later improvement"}
NOT_COUNTED = "Not counted in any ranking."
NOT_COUNTED_REASONS = {
    "not-in-effect": "Only a result in effect counts.",
    "copy": "It is a copy of an earlier file.",
    "self-test": "Results on the pipeline self-test earn no credit.",
    "warm-up": "Warm-ups count in no ranking.",
    "no-record": "Set no record, so it counts as neither an original discovery nor an improvement.",
    "provisional-statement": "The Lean statement is provisional: credit starts when it is reviewed.",
    "not-first": "The first correct result holds the credit; a later one is valid and counts in no ranking.",
}
AUDIT_FLAGS = {
    None: None,
    "contradicted": "Contradicted: its evaluations disagree, and an issue is open. Only a decision revokes.",
    "audit-error": "An audit ended in error. That says nothing about the result, and nothing is revoked.",
    "audit-inconclusive": "An audit was inconclusive. That says nothing about the result, and nothing is revoked.",
}
LITERATURE_TEXT = {
    "none": "No literature claim",
    "eligible-pending-review": "Literature check pending: no claim over the cited literature until a reviewer records the check",
    "blocked-discrepancy": "Literature claim blocked: the published value and the recomputed reference disagree",
    "confirmed": "Improvement over cited literature: the reviewer's literature check is recorded",
    "below-literature": "No longer an improvement over the cited literature: a later baseline correction made the "
                        "published value better than this result",
}
FORMALIZED_TEXT = {
    "none": "Not a formalization",
    "valid-provisional-statement": "Proof accepted; the statement's review is still provisional",
    "formalized": "Known result formalized: the proof is accepted and the statement is reviewed",
}
HISTORY_KINDS = {
    "literature": "Literature reference",
    "record": "Record",
    "revoked": "Revoked",
    "reinstated": "Reinstated",
    "credit-change": "Credit changed",
    "reference-stale": "Reference pending re-verification (computed under an earlier specification)",
    "reference-unverified": "Reference pending re-verification (no reference record backs it)",
}
EVENT_TYPES = {
    "record": "New record", "result": "New result", "formalized": "Formalization", "resolved": "Resolved",
    "new-problem": "New problem", "revoked": "Revoked", "audit": "Audit", "pending-review": "Claim pending review",
}
REFERENCE_STATE_TEXT = {
    "current": "Reference backed by a reference record under the current specification",
    "stale": "Reference pending re-verification: it was computed under an earlier specification",
    "unverified": "Reference pending re-verification: no reference record on the records branch backs it",
    "none": "No recomputed reference",
}
BASIS_TEXT = {
    "stated": "from the uncertainty the source states",
    "assumed-rounding": "assumed from the printed digits (rounding: half a unit in the last printed digit)",
    "assumed-truncation": "assumed from the printed digits (truncation: one unit in the last printed digit)",
}

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
PROBLEM_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}")
CATALOG_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")
REPO_SLUG = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
GITHUB_ISSUES = re.compile(r"https://github\.com/([A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100})/issues(?:[/?#].*)?")
URL_IN_TEXT = re.compile(r"https://[^\s<>\"'`]+")
DECISION_PATH = re.compile(r"decisions/[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}/(?:[0-9a-f]{64}|instance)\.yaml")
HEX40 = re.compile(r"[0-9a-f]{40}")
DERIVED_RESULT = re.compile(r"([a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62})/([0-9a-f]{64})")


class BuildError(Exception):
    """The build refuses. The message is safe to print."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def read_regular(path: Path, root: Path, limit: int) -> bytes:
    """Bytes of a regular file inside `root`: no symlink anywhere below root, size-capped."""
    rel = path.relative_to(root)
    cur = root
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise BuildError(f"{rel.as_posix()}: symbolic links are not read")
    if not path.is_file():
        raise BuildError(f"{rel.as_posix()}: missing or not a regular file")
    if path.stat().st_size > limit:
        raise BuildError(f"{rel.as_posix()}: larger than {limit} bytes")
    return path.read_bytes()


def https_url(value: Any) -> str | None:
    """A URL from data is emitted only if it is plain https with a host (no credentials)."""
    if not isinstance(value, str) or len(value) > 2000 or not value.startswith("https://"):
        return None
    if any(c.isspace() or ord(c) < 0x20 or c in "<>\"'`\\" for c in value):
        return None
    parts = urllib.parse.urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc:
        return None
    return value


def read_by_no_person(doc: Any) -> bool:
    """DECISIONS D-040 (b, c): the file itself records that no person read this content before it
    was published (`published_by.read_by_person: false`). Read from the YAML, never inferred; a
    file without `published_by` says nothing either way."""
    pb = doc.get("published_by") if isinstance(doc, dict) else None
    return isinstance(pb, dict) and pb.get("read_by_person") is False


def reviewed_by_person(state: str) -> bool:
    """problems.json `reviewed_by_person`, recomputed from main to check the index: true exactly
    for `state: reviewed` (DECISIONS D-040 c, D-043); the same rule as build_index."""
    return state == "reviewed"


def known_gaps(doc: Any, where: str) -> list[str]:
    """D-040 (c): the file's `known_gaps`, shown as escaped plain text (never Markdown) under
    "Known gaps"; the same rule as build_index.known_gaps."""
    gaps = doc.get("known_gaps") if isinstance(doc, dict) else None
    if gaps is None:
        return []
    if not isinstance(gaps, list) or not all(isinstance(g, str) for g in gaps):
        raise BuildError(f"{where}: known_gaps must be a list of strings")
    return list(gaps)


def unread_label(state: str, doc: Any) -> bool:
    """DECISIONS D-040 (c), D-043: a `state: published` item whose file says no person read it
    carries the label on its page and its list row. A reviewed item never does, whatever an older
    `published_by` block says, so no page shows both the reviewed badge and the label; nor does a
    draft."""
    return state == "published" and read_by_no_person(doc)


def text_links(text: str) -> list[tuple[str, str | None]]:
    """Split free text into (piece, url-or-None) runs; only https URLs become links."""
    out: list[tuple[str, str | None]] = []
    pos = 0
    for m in URL_IN_TEXT.finditer(text):
        url = m.group(0).rstrip(".,;:!?")
        while url.endswith(")") and url.count("(") < url.count(")"):
            url = url[:-1]
        end = m.start() + len(url)
        if m.start() > pos:
            out.append((text[pos:m.start()], None))
        out.append((url, https_url(url)))
        pos = end
    if pos < len(text):
        out.append((text[pos:], None))
    return out


def linkify(text: str) -> Markup:
    return Markup("").join(
        Markup('<a href="{}" rel="nofollow">{}</a>').format(url, piece) if url else escape(piece)
        for piece, url in text_links(text))


def bare(sha: str) -> str:
    return o.bare_hex(sha)


def short(sha: str | None, n: int = 12) -> str:
    if not sha:
        return ""
    return (bare(sha) if sha.startswith("sha256:") else sha)[:n]


def score_text(score: dict | None) -> str:
    if not score:
        return ""
    return f"[{score['lo']}, {score['hi']}]"


def anchor_for(result: dict) -> str:
    return "r-" + short(result["submission_sha256"], 16) + "-" + hashlib.sha256(
        result["path"].encode("utf-8")).hexdigest()[:8]


def first_valid_proof(results: list[dict]) -> dict | None:
    """Of leaderboard.json `results`, the one in effect and not a copy that comes first in the RULES
    5.4 order (`oppcore.first_wins`, RULES 5.7), or None. On a formal instance whose statement is not
    reviewed yet the index names no holder, and the page shows this proof as valid only (CONF4-02)."""
    valid = {(r["submission_sha256"], r["path"]): r for r in results if r["in_effect"] and r["duplicate_of"] is None}
    _, first = o.first_wins(o.Result(r["login"], r["submission_sha256"], r["first_seen"] or build_index.LAST, r["pr"],
                                     None, path=r["path"]) for r in valid.values())
    return valid[(first.submission_sha256, first.path)] if first else None


def prefilled_issue(repo: str, title: str, body: str) -> str:
    q = urllib.parse.urlencode({"title": title, "body": body}, quote_via=urllib.parse.quote)
    return f"https://github.com/{repo}/issues/new?{q}"


def depth_root(out_path: str) -> str:
    depth = out_path.count("/")
    return "../" * depth if depth else "./"


# ---------------------------------------------------------------------------
# Markdown: raw HTML off, links allowlisted, no remote images, math kept as TeX
# ---------------------------------------------------------------------------

def _math_inline(state, silent: bool) -> bool:
    src, pos = state.src, state.pos
    if src.startswith("\\(", pos):
        end = src.find("\\)", pos + 2)
        if end < 0:
            return False
        content, nxt, display = src[pos + 2:end], end + 2, False
    elif src.startswith("$$", pos):
        end = src.find("$$", pos + 2)
        if end <= pos + 2:
            return False
        content, nxt, display = src[pos + 2:end], end + 2, True
    elif src[pos] == "$":
        if pos + 1 >= len(src) or src[pos + 1].isspace() or src[pos + 1] == "$":
            return False
        end = pos + 1
        while True:
            end = src.find("$", end)
            if end < 0:
                return False
            if src[end - 1] == "\\":
                end += 1
                continue
            break
        if src[end - 1].isspace() or (end + 1 < len(src) and src[end + 1].isdigit()):
            return False
        content, nxt, display = src[pos + 1:end], end + 1, False
    else:
        return False
    if not silent:
        tok = state.push("math_inline", "math", 0)
        tok.content = content
        tok.meta = {"display": display}
    state.pos = nxt
    return True


def _math_block(state, start: int, end: int, silent: bool) -> bool:
    if state.sCount[start] - state.blkIndent >= 4:
        return False
    first = state.src[state.bMarks[start] + state.tShift[start]:state.eMarks[start]]
    if first.startswith("$$"):
        close = "$$"
    elif first.startswith("\\["):
        close = "\\]"
    else:
        return False
    rest = first[2:].rstrip()
    lines: list[str] = []
    line = start + 1
    if len(rest) >= 2 and rest.endswith(close):
        lines.append(rest[:-2])
    else:
        lines.append(rest)
        while True:
            if line >= end:
                return False
            text = state.src[state.bMarks[line] + state.tShift[line]:state.eMarks[line]].rstrip()
            line += 1
            if text.endswith(close):
                lines.append(text[:-2])
                break
            lines.append(text)
    if silent:
        return True
    tok = state.push("math_block", "math", 0)
    tok.block = True
    tok.content = "\n".join(lines).strip("\n")
    tok.map = [start, line]
    state.line = line
    return True


def _render_math_inline(self, tokens, idx, options, env):
    tok = tokens[idx]
    if tok.meta.get("display"):
        return f'<span class="math math-display" data-math="display">\\[{html.escape(tok.content)}\\]</span>'
    return f'<span class="math" data-math="inline">\\({html.escape(tok.content)}\\)</span>'


def _render_math_block(self, tokens, idx, options, env):
    return f'<div class="math math-display" data-math="display">\\[{html.escape(tokens[idx].content)}\\]</div>\n'


def _render_image(self, tokens, idx, options, env):
    """No <img>: a statement never makes the browser fetch anything. The image becomes a link."""
    tok = tokens[idx]
    alt = self.renderInlineAsText(tok.children or [], options, env) or "image"
    href = tok.attrGet("src") or ""
    href = _statement_href(href, env)
    if href:
        return f'<a href="{html.escape(href)}" rel="nofollow">[image: {html.escape(alt)}]</a>'
    return f"[image: {html.escape(alt)}]"


def _statement_href(href: str, env: dict) -> str | None:
    """Fragment links stay; https and mailto stay; a relative path becomes the file on GitHub
    at the index's main commit; anything else (http, other schemes, escapes) is dropped."""
    if not href:
        return None
    if href.startswith("#"):
        return href if re.fullmatch(r"#[A-Za-z0-9_.:-]{1,100}", href) else None
    low = href.lower()
    if low.startswith("mailto:"):
        return href if re.fullmatch(r"mailto:[^\s<>\"'@]+@[^\s<>\"'@]+", href) else None
    if re.match(r"[a-z][a-z0-9+.-]*:", low) or href.startswith("//"):
        return https_url(href)
    path = href.split("#", 1)[0].split("?", 1)[0]
    base = "" if env.get("family") is None else f"problems/{env['family']}"   # None: a file at the root
    joined = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(path)))
    if joined.startswith("..") or joined.startswith("/") or not re.fullmatch(r"[A-Za-z0-9._/-]{1,300}", joined):
        return None
    return env["blob"] + urllib.parse.quote(joined)


def _core_links(state) -> None:
    for tok in state.tokens:
        if tok.type == "heading_open" or tok.type == "heading_close":
            level = min(int(tok.tag[1]) + 1, 6)       # the page owns the h1
            tok.tag = f"h{level}"
        for child in tok.children or []:
            if child.type == "link_open":
                href = _statement_href(child.attrGet("href") or "", state.env)
                if href:
                    child.attrSet("href", href)
                    if not href.startswith("#"):
                        child.attrSet("rel", "nofollow")
                else:
                    child.attrs.pop("href", None)


def make_markdown() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    md.enable("table")
    md.validateLink = lambda url: True        # every href is decided by _statement_href instead
    md.inline.ruler.before("escape", "math_inline", _math_inline)
    md.block.ruler.before("fence", "math_block", _math_block,
                          {"alt": ["paragraph", "reference", "blockquote", "list"]})
    md.core.ruler.push("opp_links", _core_links)
    md.add_render_rule("math_inline", _render_math_inline)
    md.add_render_rule("math_block", _render_math_block)
    md.add_render_rule("image", _render_image)
    return md


def render_markdown(md: MarkdownIt, text: str, family: str | None, blob: str) -> Markup:
    return Markup(md.render(text, {"family": family, "blob": blob}))


# The submission guide (PRD launch set L799, R-D-199): these sections of AGENTS.md, the file that
# /join.txt serves byte for byte, rendered as one page, so the guide never says something the agent
# protocol does not.
GUIDE_SECTIONS = ("File format and PR rules", "What happens after the PR")
_GUIDE_HEADING = re.compile(r"## (?:\d+\.\s+)?(.+?)\s*")


def guide_sections(agents: bytes) -> str | None:
    """The GUIDE_SECTIONS of AGENTS.md, each from its `## ` heading to the next one, in file order;
    None unless every one of them is there exactly once."""
    text = agents.decode("utf-8", errors="replace").replace("\r\n", "\n")
    found: dict[str, str] = {}
    for part in re.split(r"(?m)^(?=## )", text):
        m = _GUIDE_HEADING.fullmatch(part.split("\n", 1)[0])
        if m and m.group(1) in GUIDE_SECTIONS:
            if m.group(1) in found:
                return None
            found[m.group(1)] = part
    if len(found) != len(GUIDE_SECTIONS):
        return None
    return "".join(found.values())


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class Index:
    raw: dict[str, bytes]                # exact bytes, published unchanged
    problems: dict
    leaderboard: dict
    pending: dict | None


def _load_index_json(index_dir: Path, name: str, schema: str) -> tuple[bytes, dict]:
    path = index_dir / name
    data = read_regular(path, index_dir, MAX_INDEX_BYTES)
    try:
        doc = o.load_untrusted_json(data, MAX_INDEX_BYTES)
    except o.ContractError as exc:
        raise BuildError(f"index {name}: {exc}") from None
    errs = o.validate(doc, schema)
    if errs:
        raise BuildError(f"index {name} does not validate against {schema}.schema.json: " + "; ".join(errs[:5]))
    return data, doc


ATOM = "{http://www.w3.org/2005/Atom}"


def validate_feed(data: bytes) -> ET.Element:
    """feed.xml must be the Atom 1.0 feed that build_index writes (the one frozen format: DECISIONS
    D-029 as corrected, CONF-12): a well-formed <feed> with RFC 4287's required elements. Returns the
    parsed root. DOCTYPE and entity declarations are refused outright; any other format is refused."""
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise BuildError("feed.xml: DOCTYPE and entity declarations are not allowed")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise BuildError(f"feed.xml is not well-formed XML ({exc})") from None
    if root.tag != f"{ATOM}feed":
        raise BuildError("feed.xml is not an Atom 1.0 feed (the index writes Atom only)")
    for req in ("id", "title", "updated"):
        if root.find(f"{ATOM}{req}") is None:
            raise BuildError(f"feed.xml: Atom <feed> lacks <{req}>")
    entries = root.findall(f"{ATOM}entry")
    for entry in entries:
        for req in ("id", "title", "updated"):
            if entry.find(f"{ATOM}{req}") is None:
                raise BuildError(f"feed.xml: Atom <entry> lacks <{req}>")
    if root.find(f"{ATOM}author") is None and not all(e.find(f"{ATOM}author") is not None for e in entries):
        raise BuildError("feed.xml: Atom needs an <author> on the feed or on every entry")
    for link in root.iter(f"{ATOM}link"):
        if not isinstance(link.get("href"), str) or not link.get("href"):
            raise BuildError("feed.xml: an Atom <link> lacks href")
    return root


def feed_link_targets(root: ET.Element, base_url: str | None) -> tuple[list[str], list[str]]:
    """Site-relative targets of the feed's links, and the links that are neither relative to the
    site root nor under --base-url (a feed built for another address, or for none)."""
    targets, foreign = [], []
    for link in root.iter(f"{ATOM}link"):
        href = link.get("href")
        if base_url and href.startswith(base_url):
            targets.append(href[len(base_url):] or "./")
        elif re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("/"):
            foreign.append(href)
        else:
            targets.append(href)
    return targets, foreign


def load_index(index_dir: Path) -> Index:
    raw: dict[str, bytes] = {}
    raw["problems.json"], problems = _load_index_json(index_dir, "problems.json", "problems-index")
    raw["leaderboard.json"], leaderboard = _load_index_json(index_dir, "leaderboard.json", "leaderboard")
    raw["feed.xml"] = read_regular(index_dir / "feed.xml", index_dir, MAX_INDEX_BYTES)
    validate_feed(raw["feed.xml"])
    pending = None
    if (index_dir / "pending.json").exists() or (index_dir / "pending.json").is_symlink():
        raw["pending.json"], pending = _load_index_json(index_dir, "pending.json", "pending")
    for key in ("main_sha", "records_sha"):
        if problems[key] != leaderboard[key]:
            raise BuildError(f"problems.json and leaderboard.json name different {key}: "
                             f"{problems[key]!r} and {leaderboard[key]!r}")
    if problems["records_sha"] is not None and not HEX40.fullmatch(problems["records_sha"]):
        raise BuildError("problems.json: records_sha is not a 40-hex commit id")
    snap = leaderboard["pending_snapshot"]
    if pending is None and snap is not None:
        raise BuildError("leaderboard.json names a pending snapshot, but the index has no pending.json")
    if pending is not None:
        if snap is None:
            raise BuildError("the index has a pending.json, but leaderboard.json names no pending snapshot")
        if o.sha256_id(raw["pending.json"]) != snap:
            raise BuildError("pending.json is not the snapshot leaderboard.json was built with "
                             f"(sha256 {o.sha256_id(raw['pending.json'])} != {snap})")
    return Index(raw, problems, leaderboard, pending)


@dataclasses.dataclass
class Family:
    id: str
    prob: dict
    instances: list            # oppcore.Instance
    statement: str
    selftest: bool

    @property
    def draft(self) -> bool:
        return self.prob["state"] == "draft"


@dataclasses.dataclass
class Main:
    root: Path
    families: dict[str, Family]
    catalog: dict[str, dict]
    agents: bytes
    tracks: dict
    head: str | None


def _git_head(main_dir: Path) -> str | None:
    """HEAD of --main when it is a git checkout (it has .git), else None (plain fixture trees).
    A checkout whose HEAD cannot be read fails the build: the HEAD check is never skipped silently."""
    if not (main_dir / ".git").exists():
        return None
    argv = ["git", "-c", "core.fsmonitor=false", "-C", str(main_dir), "rev-parse", "HEAD"]
    try:
        head = subprocess.run(argv, capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BuildError(f"--main {main_dir} is a git checkout, but its HEAD cannot be read ({exc})") from None
    sha = head.stdout.strip()
    if head.returncode != 0 or not HEX40.fullmatch(sha):
        raise BuildError(f"--main {main_dir} is a git checkout, but its HEAD cannot be read "
                         f"({head.stderr.strip()[:200] or 'no commit id'})")
    return sha


def load_main(main_dir: Path) -> Main:
    if not main_dir.is_dir():
        raise BuildError(f"--main {main_dir} is not a directory")
    families: dict[str, Family] = {}
    for fam in o.list_families(main_dir):
        if not ID.fullmatch(fam):
            raise BuildError(f"problems/{fam[:60]!r}: not a valid family id")
        read_regular(main_dir / "problems" / fam / "problem.yaml", main_dir, 2_000_000)
        try:
            prob = o.load_problem(main_dir, fam)
            insts = o.instances(main_dir, fam)
        except o.ContractError as exc:
            raise BuildError(str(exc)) from None
        stmt = read_regular(main_dir / "problems" / fam / "statement.md", main_dir, MAX_TEXT_BYTES)
        try:
            statement = stmt.decode("utf-8")
        except UnicodeDecodeError:
            raise BuildError(f"problems/{fam}/statement.md is not valid UTF-8") from None
        families[fam] = Family(fam, prob, insts, statement, bool(prob.get("selftest")))
    catalog: dict[str, dict] = {}
    cat_dir = main_dir / "catalog"
    if cat_dir.is_dir() and not cat_dir.is_symlink():
        for p in sorted(cat_dir.glob("*.yaml")):
            read_regular(p, main_dir, 2_000_000)
            try:
                entry = o.load_yaml(p)
            except o.ContractError as exc:
                raise BuildError(str(exc)) from None
            errs = o.validate(entry, "catalog")
            if errs:
                raise BuildError(f"catalog/{p.name}: " + "; ".join(errs[:5]))
            if entry["id"] in catalog:
                raise BuildError(f"catalog/{p.name}: duplicate catalog id {entry['id']!r}")
            catalog[entry["id"]] = entry
    agents_path = main_dir / "AGENTS.md"
    if not agents_path.exists() and not agents_path.is_symlink():
        raise BuildError("AGENTS.md is missing on main: /join.txt must be byte-identical to it (check S4)")
    agents = read_regular(agents_path, main_dir, MAX_TEXT_BYTES)
    policy_path = main_dir / "contracts" / "path-policy.yaml"
    read_regular(policy_path, main_dir, 2_000_000)
    try:
        tracks = o.load_path_policy(main_dir).get("tracks") or {}
    except o.ContractError as exc:
        raise BuildError(str(exc)) from None
    if tracks.get("formal") not in ("open", "browse-only") or tracks.get("numeric") not in ("open", "browse-only"):
        raise BuildError("contracts/path-policy.yaml: tracks.numeric and tracks.formal must be open or browse-only")
    return Main(main_dir, families, catalog, agents, tracks, _git_head(main_dir))


def repo_slug(index: Index) -> str:
    """The GitHub repository, from the index data only: pending.json `repo` and the
    report_url links. They must agree (DECISIONS D-002: the repository will move)."""
    cands: set[str] = set()
    if index.pending is not None:
        cands.add(index.pending["repo"])
    for item in index.problems["problems"] + index.problems["catalog"]:
        m = GITHUB_ISSUES.fullmatch(item["report_url"])
        if m:
            cands.add(m.group(1))
    if not cands:
        raise BuildError("cannot tell the GitHub repository: the index has no pending.json and no GitHub report_url")
    if len(cands) > 1:
        raise BuildError(f"the index names more than one repository: {sorted(cands)}")
    slug = cands.pop()
    if not REPO_SLUG.fullmatch(slug) or slug.split("/")[1] in (".", ".."):
        raise BuildError(f"not a GitHub repository name: {slug[:80]!r}")
    return slug


def decision_entries(main_dir: Path, problem_id: str, sha: str | None) -> tuple[str, list[dict]]:
    """Entries of decisions/<family>/<instance>/<sha hex | instance>.yaml (RULES 3.3), [] if absent."""
    fam, inst = problem_id.split("/")
    rel = f"decisions/{fam}/{inst}/{bare(sha) if sha else 'instance'}.yaml"
    path = main_dir / rel
    if not path.exists() and not path.is_symlink():
        return rel, []
    read_regular(path, main_dir, 2_000_000)
    try:
        doc = o.load_yaml(path)
    except o.ContractError as exc:
        raise BuildError(str(exc)) from None
    errs = o.validate(doc, "decision")
    if errs:
        raise BuildError(f"{rel}: " + "; ".join(errs[:5]))
    if doc["problem"] != problem_id or doc["submission_sha256"] != sha:
        raise BuildError(f"{rel}: its problem or submission does not match its path (RULES 3.3)")
    return rel, doc["entries"]


# ---------------------------------------------------------------------------
# View models
# ---------------------------------------------------------------------------

class Site:
    """Everything the templates see, derived from the index and main only."""

    def __init__(self, main: Main, index: Index, base_url: str | None):
        self.main, self.index, self.base_url = main, index, base_url
        self.repo = repo_slug(index)
        self.main_sha = index.problems["main_sha"]
        self.records_sha = index.problems["records_sha"]
        self.generated = index.problems["generated"]
        self.blob = f"https://github.com/{self.repo}/blob/{self.main_sha}/"
        self.md = make_markdown()
        if main.head is not None and main.head != self.main_sha:
            raise BuildError(f"the index was built from main {self.main_sha}, but --main is at {main.head}")
        self.problems = {p["id"]: p for p in index.problems["problems"]}
        self.lb = {i["id"]: i for i in index.leaderboard["instances"]}
        self.catalog_items = {c["id"]: c for c in index.problems["catalog"]}
        self.env_ids: dict[str, str] = {}
        self.specs: dict[str, str] = {}
        self._baselines: dict[str, dict | None] = {}
        self._check_against_main()
        self.published_families = sorted({p["family"] for p in self.problems.values()})
        self.selftest_families = sorted(f for f, fam in main.families.items() if fam.selftest)
        self.page_families = self.published_families + self.selftest_families
        self._check_feed()
        self.results_by_sha: dict[str, list[tuple[str, dict]]] = {}
        for iid, inst in self.lb.items():
            for r in inst["results"]:
                self.results_by_sha.setdefault(r["submission_sha256"], []).append((iid, r))

    # -- consistency -------------------------------------------------------
    def _spec(self, pid: str) -> str:
        """spec_id of main for an instance (oppcore.spec_manifest), computed once; records env_id."""
        if pid not in self.specs:
            try:
                manifest, _env = o.spec_manifest(self.main.root, pid)
            except o.ContractError as exc:
                raise BuildError(f"{pid}: {exc}") from None
            self.env_ids[pid] = manifest["env_id"]
            self.specs[pid] = o.sha256_id(o.canonical_json(manifest))
        return self.specs[pid]

    def _instance(self, pid: str):
        fam = self.main.families.get(pid.split("/")[0])
        if fam is None:
            return None, None
        return fam, next((i for i in fam.instances if i.id == pid.split("/")[1]), None)

    def _check_against_main(self) -> None:
        for pid, item in self.problems.items():
            if not PROBLEM_ID.fullmatch(pid) or pid.split("/")[0] != item["family"]:
                raise BuildError(f"problems.json: bad problem id {pid[:80]!r}")
            fam, inst = self._instance(pid)
            if inst is None:
                raise BuildError(f"problems.json lists {pid}, which is not on main")
            if fam.selftest or fam.draft or inst.state == "draft":
                raise BuildError(f"problems.json lists {pid}, which is a draft or self-test on main")
            if self._spec(pid) != item["spec_id"]:
                raise BuildError(f"{pid}: the index spec_id {item['spec_id']} is not the spec_id of main")
            self._check_reviewed_by_person(pid, item, fam.prob["state"])
            self._check_known_gaps(pid, item, known_gaps(fam.prob, f"problems/{fam.id}/problem.yaml"))
        for pid, inst_lb in self.lb.items():
            if not PROBLEM_ID.fullmatch(pid) or pid.split("/")[0] != inst_lb["family"]:
                raise BuildError(f"leaderboard.json: bad instance id {pid[:80]!r}")
            fam, inst = self._instance(pid)
            if inst is None:
                raise BuildError(f"leaderboard.json lists {pid}, which is not on main")
            if not fam.selftest and pid not in self.problems:
                raise BuildError(f"leaderboard.json lists {pid}, which problems.json does not publish")
            if inst_lb.get("selftest") and not fam.selftest:
                raise BuildError(f"leaderboard.json marks {pid} as a self-test; main does not")
            if self._spec(pid) != inst_lb["spec_id"]:
                raise BuildError(f"{pid}: the leaderboard spec_id {inst_lb['spec_id']} is not the spec_id of main")
        for cid, item in self.catalog_items.items():
            entry = self.main.catalog.get(cid)
            if not CATALOG_ID.fullmatch(cid) or entry is None:
                raise BuildError(f"problems.json catalog lists {cid[:80]!r}, which is not in catalog/ on main")
            if entry["state"] == "draft":
                raise BuildError(f"problems.json catalog lists {cid}, which is a draft on main")
            self._check_reviewed_by_person(f"catalog/{cid}", item, entry["state"])
            self._check_known_gaps(f"catalog/{cid}", item, known_gaps(entry, f"catalog/{cid}.yaml"))

    @staticmethod
    def _check_known_gaps(ref: str, item: dict, want: list[str]) -> None:
        """D-040 (c): the index lists main's known gaps for the item, an empty list when none."""
        if item.get("known_gaps") != want:
            raise BuildError(f"problems.json: {ref} lists known_gaps that are not main's (DECISIONS D-040)")

    @staticmethod
    def _check_reviewed_by_person(ref: str, item: dict, state: str) -> None:
        """D-040 (c), D-043: the index's `reviewed_by_person` and state must be main's. The schema
        keeps the key optional for older indexes; the site needs it on every item."""
        want = reviewed_by_person(state)
        got = item.get("reviewed_by_person")
        if item.get("state") != state or got is not want:
            raise BuildError(f"problems.json: {ref} has reviewed_by_person {got!r} and state {item.get('state')!r}; "
                             f"main says {want!r} and {state!r} (DECISIONS D-040, D-043)")

    def _check_feed(self) -> None:
        """feed.xml is published byte for byte, so it must not name a self-test page or id
        (brief section 6: self-test pages are built and never linked, the feed included), and its
        links must be relative to the site root or under --base-url (CONF-22). That every link
        reaches a built page is checked with the other internal links (check_feed_links)."""
        text = self.index.raw["feed.xml"].decode("utf-8", errors="replace")
        for fid in self.selftest_families:
            if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(fid)}/", text):
                raise BuildError(f"feed.xml names the self-test family {fid}: a self-test page is never linked")
        _, foreign = feed_link_targets(validate_feed(self.index.raw["feed.xml"]), self.base_url)
        if foreign:
            where = f"under --base-url {self.base_url}" if self.base_url else "relative (no --base-url was given)"
            raise BuildError(f"feed.xml links {foreign[0][:120]!r}, which is not {where}: "
                             "build the index with the same --base-url as the site")

    # -- helpers for templates ---------------------------------------------
    def blob_url(self, rel: str) -> str:
        return self.blob + urllib.parse.quote(rel)

    def records_url(self, rel: str) -> str | None:
        if not self.records_sha:
            return None
        return f"https://github.com/{self.repo}/blob/{self.records_sha}/{urllib.parse.quote(rel)}"

    def join_url(self) -> str | None:
        return self.base_url + "join.txt" if self.base_url else None

    def agent_line(self, pid: str | None = None) -> str:
        """`Read <base>join.txt and follow it.` with the deployed address (DECISIONS D-032). Only a
        local build without --base-url falls back to a relative wording; build-deploy always passes it."""
        url = self.join_url()
        line = f"Read {url} and follow it." if url else "Read join.txt on this site and follow it."
        return f"{line} Work on {pid}." if pid else line

    def has_page(self, ref: str) -> str | None:
        """Site-relative page path for a published problem id or family, else None (never a self-test)."""
        if ref in self.problems:
            return f"p/{ref}/"
        if ref in self.published_families:
            return f"p/{ref}/"
        return None

    # -- derived views -----------------------------------------------------
    def references(self, fam: Family) -> list[Markup]:
        return [linkify(r) for r in fam.prob["references"]]

    def source_links(self, fam: Family, pid: str | None = None) -> list[str]:
        urls = [u for r in fam.prob["references"] for _p, u in text_links(r) if u]
        if pid:
            base = self.baseline(pid)
            if base and base.get("published") and https_url(base["published"]["url"]):
                urls.append(base["published"]["url"])
        return urls

    def baseline(self, pid: str) -> dict | None:
        """The instance's baseline file on main (oppcore.load_baseline), read once per build."""
        if pid not in self._baselines:
            try:
                self._baselines[pid] = o.load_baseline(self.main.root, pid)
            except o.ContractError as exc:
                raise BuildError(str(exc)) from None
        return self._baselines[pid]

    def statement(self, fam: Family) -> Markup:
        return render_markdown(self.md, fam.statement, fam.id, self.blob)

    def family_meta(self, fam: Family) -> dict:
        prob = fam.prob
        return {
            "fields": [FIELD_LABELS[f] for f in prob["fields"]],
            "source": SOURCE_LABELS[prob["source"]],
            "track": prob["track"],
            "difficulty": prob["difficulty"],
            "state": prob["state"],
            "state_label": STATE_LABELS[prob["state"]],
            "unread": unread_label(prob["state"], prob),     # its published_by covers every instance (D-040 b)
            "known_gaps": known_gaps(prob, f"problems/{fam.id}/problem.yaml"),    # instance pages show these too
            "status": STATUS_LABELS.get(prob.get("scientific_status", ""), None),
            "status_checked": prob.get("status_checked"),
            "statement_review": (prob.get("statement") or {}).get("review"),
            "license": prob["license"],
            "prize": self.prize(prob.get("prize")),
            "bound": self.bound(prob.get("bound")),
            "issue": self.issue_url(fam),
        }

    @staticmethod
    def bound(bound: Any) -> dict | None:
        """The family's proven bound (problem.yaml `bound`, PRD List L116), shown with its kind. The
        schema has validated kind, value and source; the text is still capped and autoescaped."""
        if not isinstance(bound, dict) or bound.get("kind") not in ("lower", "upper"):
            return None
        source = str(bound.get("source", ""))[:300]
        return {"kind": bound["kind"], "label": f"Proven {bound['kind']} bound",
                "value": str(bound.get("value", ""))[:200], "source": source, "url": https_url(source)}

    def prize(self, prize: Any) -> dict | None:
        if not isinstance(prize, dict):
            return None
        url = https_url(prize.get("url"))
        label = prize.get("title") if isinstance(prize.get("title"), str) else None
        return {"url": url, "label": (label or "Prize announced by the poser")[:200]}

    def issue_url(self, fam: Family) -> tuple[str, str]:
        issue = fam.prob.get("issue")
        if isinstance(issue, int) and not isinstance(issue, bool) and issue > 0:
            return f"https://github.com/{self.repo}/issues/{issue}", f"Open the attempt log (issue #{issue})"
        return (prefilled_issue(self.repo, f"Attempt log: {fam.id}",
                                f"Attempt log for {fam.id}: what was tried, including failed approaches.\n"),
                "Start the attempt log")

    def report_url_family(self, fam: Family, page: str) -> str:
        return prefilled_issue(self.repo, f"Error report: {fam.id}",
                               f"Entry: {fam.id}\nPage: {page}\n\nWhat is wrong, and the source that shows it:\n")

    def decision_for(self, pid: str, sha: str | None, kind: str, path: str | None = None) -> dict | None:
        """The latest applicable entry of `kind`: in the submission's file, entries with `path`
        null or equal to the result's path apply (RULES 3.3); in instance.yaml, every entry."""
        rel, entries = decision_entries(self.main.root, pid, sha)
        match = [e for e in entries if e["kind"] == kind and (sha is None or e.get("path") in (None, path))]
        if not match:
            return None
        e = match[-1]
        return {"path": rel, "url": self.blob_url(rel), "reviewer": e["reviewer"], "date": e["date"],
                "reason": e["reason"]}

    def deciding_run(self, result: dict) -> dict | None:
        evs = [e for e in result["evaluations"]
               if e["current_spec"] and e["kind"] in ("record", "reverify") and e["outcome"] == "accepted"]
        if not evs:
            return None
        return min(evs, key=lambda e: o.run_order(e["run_id"]))

    def claims_view(self, pid: str, claims: dict, result: dict | None, inst_lb: dict) -> list[dict]:
        """One line per claim field, each from its own field only (RULES 1.2), with its provenance."""
        fam = self.main.families[pid.split("/")[0]]
        out = []
        run = self.deciding_run(result) if result else None
        prov_valid = None
        if claims["valid"] and run:
            prov_valid = {"run": run["run_id"], "run_url": https_url(run["url"]), "spec_id": run["spec_id"],
                          "env_id": self.env_ids.get(pid), "manifest": self.records_url(
                              f"specs/{bare(run['spec_id'])}.json")}
        out.append({"field": "valid", "value": claims["valid"],
                    "text": "Valid submission" if claims["valid"] else "Not valid under the current specification",
                    "prov": prov_valid})
        out.append({"field": "platform_record", "value": claims["platform_record"],
                    "text": "Platform record" if claims["platform_record"] else "No platform record",
                    "prov": {"policy_id": inst_lb["policy_id"]} if claims["platform_record"] else None})
        lit = claims["literature"]
        prov_lit = None
        if lit == "confirmed":
            if result is None:
                raise BuildError(f"{pid}: a confirmed literature claim with no result")
            prov_lit = self.decision_for(pid, result["submission_sha256"], "literature-confirmed", result["path"])
            if prov_lit is None:
                raise BuildError(f"{pid}: the index says literature confirmed for {result['submission_sha256']}, "
                                 "but main has no literature-confirmed decision for it (RULES 1.2)")
        out.append({"field": "literature", "value": lit, "text": LITERATURE_TEXT[lit], "prov": prov_lit})
        form = claims["formalized"]
        out.append({"field": "formalized", "value": form, "text": FORMALIZED_TEXT[form],
                    "prov": {"review": (fam.prob.get("statement") or {}).get("review")} if form != "none" else None})
        prov_res = None
        if claims["resolved"]:
            if result is not None:
                prov_res = self.decision_for(pid, result["submission_sha256"], "resolved", result["path"])
            if prov_res is None:
                prov_res = self.decision_for(pid, None, "resolved")
            if prov_res is None:
                raise BuildError(f"{pid}: the index says resolved, but main has no resolved decision (RULES 1.2)")
        out.append({"field": "resolved", "value": claims["resolved"],
                    "text": "Open problem resolved: a domain reviewer confirmed it" if claims["resolved"]
                    else "Not a resolution of the open problem", "prov": prov_res})
        return out

    def derived_chain(self, derived: str | None) -> list[dict]:
        chain: list[dict] = []
        seen: set[str] = set()
        while derived and derived not in seen and len(chain) < 20:
            seen.add(derived)
            if derived.startswith("literature:"):
                ref = derived[len("literature:"):]
                chain.append({"text": f"the literature baseline of {ref}",
                              "href": (self.has_page(ref) + "#baseline") if self.has_page(ref) else None})
                break
            m = DERIVED_RESULT.fullmatch(derived)
            if not m:
                chain.append({"text": derived[:200], "href": None})
                break
            pid, hexsha = m.group(1), m.group(2)
            hits = [r for iid, r in self.results_by_sha.get("sha256:" + hexsha, []) if iid == pid]
            if not hits:
                chain.append({"text": f"result {hexsha[:12]} on {pid}, which is not a merged result", "href": None})
                break
            r = hits[0]
            page = self.has_page(pid)
            chain.append({"text": f"{r['login']}'s result {hexsha[:12]} on {pid}",
                          "href": f"{page}#{anchor_for(r)}" if page else None})
            derived = r["derived_from"]
        return chain

    @staticmethod
    def origin(r: dict, facts: dict) -> tuple[str, str | None, str]:
        """(data-origin, reason, label) of one leaderboard.json result, by build_index.origin, the
        rule the leaderboard counts by (DECISIONS D-031 as amended by D-039 a and D-047; RULES 5.7).
        A counted result is "original" or "improvement" with no reason; every other result is
        "unranked", with the index's reason and the neutral label. `facts` is
        build_index.origin_facts for its instance."""
        kind = build_index.origin(in_effect=r["in_effect"], duplicate_of=r["duplicate_of"],
                                  sets_record=r["sets_record"], holds_record=r["holds_record"],
                                  derived_from=r["derived_from"], **facts)
        if kind in build_index.COUNTED:
            return kind, None, ORIGIN_LABELS[kind]
        return "unranked", kind, f"{NOT_COUNTED} {NOT_COUNTED_REASONS[kind]}"

    def origin_counts(self) -> list[dict]:
        """People with originals or improvements (leaderboard.json, D-031 as amended by D-039 a and
        D-047), counts side by side."""
        rows = [p for p in self.index.leaderboard["people"] if p["originals"] or p["improvements"]]
        rows.sort(key=lambda p: (-p["originals"], -p["improvements"], p["login"]))
        return [{"login": p["login"], "originals": p["originals"], "improvements": p["improvements"]} for p in rows]

    def result_view(self, pid: str, r: dict, inst_lb: dict, facts: dict) -> dict:
        origin_kind, origin_reason, origin_text = self.origin(r, facts)
        return {
            "anchor": anchor_for(r),
            "login": r["login"],
            "pr": r["pr"],
            "pr_url": f"https://github.com/{self.repo}/pull/{r['pr']}" if isinstance(r["pr"], int) else None,
            "path": r["path"],
            "file_url": self.blob_url(r["path"]) if re.fullmatch(r"problems/[A-Za-z0-9._/-]{1,250}", r["path"]) else None,
            "sha": r["submission_sha256"],
            "first_seen": r["first_seen"],
            "first_seen_basis": r["first_seen_basis"],
            "status": r["status"],
            "status_text": RESULT_STATUS[r["status"]],
            "score": score_text(r["score"]),
            "historical": r["status"] == "pending-reverification" and r["score"] is not None,
            "sets_record": r["sets_record"],
            "holds_record": r["holds_record"],
            "claims": self.claims_view(pid, r["claims"], r, inst_lb),
            "audit": AUDIT_FLAGS[r["audit_flag"]],
            "audit_flag": r["audit_flag"],
            "duplicate_of": r["duplicate_of"],
            "origin": origin_text,
            "origin_kind": origin_kind,
            "origin_reason": origin_reason,
            "chain": self.derived_chain(r["derived_from"]),
            "meta": r["meta"],
            "evaluations": [{
                "kind": e["kind"], "outcome": e["outcome"], "code": e["code"], "run_id": e["run_id"],
                "url": https_url(e["url"]), "spec_id": e["spec_id"], "current": e["current_spec"],
                "score": score_text(e["score"]),
                "manifest": self.records_url(f"specs/{bare(e['spec_id'])}.json"),
            } for e in sorted(r["evaluations"], key=lambda e: o.run_order(e["run_id"]))],
        }

    def chart(self, inst_lb: dict, objective: str) -> dict | None:
        pts = []
        for h in inst_lb["history"]:
            if h["kind"] in ("literature", "record") and h["score"]:
                try:
                    v = float(Fraction(h["score"]["hi" if objective != "maximize" else "lo"]))
                except (ValueError, ZeroDivisionError, OverflowError):
                    return None
                if v != v or v in (float("inf"), float("-inf")):
                    return None
                pts.append((h, v))
        if not pts:
            return None
        w, hgt, pad = 640, 200, 28
        lo, hi = min(v for _, v in pts), max(v for _, v in pts)
        span = (hi - lo) or abs(hi) or 1.0
        n = len(pts)
        coords = []
        for k, (h, v) in enumerate(pts):
            x = pad + (w - 2 * pad) * (k / (n - 1) if n > 1 else 0.5)
            y = pad + (hgt - 2 * pad) * (0.5 if hi == lo else (hi - v) / span)
            coords.append({"x": round(x, 1), "y": round(y, 1), "label": h["login"] or "literature",
                           "kind": h["kind"], "score": score_text(h["score"])})
        path = ""
        for k, c in enumerate(coords):
            path += (f"M{c['x']},{c['y']}" if k == 0 else f" H{c['x']} V{c['y']}")
        return {"w": w, "h": hgt, "points": coords, "path": path,
                "bound": "upper end of each enclosure" if objective != "maximize" else "lower end of each enclosure"}

    def instance_view(self, pid: str) -> dict:
        fam, inst = self._instance(pid)
        item = self.problems.get(pid)
        inst_lb = self.lb.get(pid)
        base_file = self.baseline(pid)
        page = f"p/{pid}/"
        view = {
            "id": pid, "family": fam, "inst": inst, "item": item, "lb": inst_lb, "page": page,
            "meta": self.family_meta(fam),
            "group": o.GROUPS[o.problem_group(fam.prob, inst.kind)],
            "selftest": fam.selftest,
            "kind": inst.kind,
            "objective": fam.prob["objective"],
            "params": inst.params,
            "spec_id": (inst_lb or item or {}).get("spec_id"),
            "env_id": self.env_ids.get(pid) or self._env_only(pid),
            "policy_id": (inst_lb or item or {}).get("policy_id"),
            "report_url": https_url(item["report_url"]) if item else self.report_url_family(fam, page),
            "bundle": f"bundles/{fam.id}.zip",
            "verifier_url": self.blob_url(f"problems/{fam.id}/verifier.py" if fam.prob["track"] == "numeric"
                                          else f"problems/{fam.id}/Challenge.lean"),
            "verifier_label": "View the verifier" if fam.prob["track"] == "numeric" else "View the Lean challenge",
            "agent_line": self.agent_line(pid),
            "accepts": item["accepts_submissions"] if item else False,
            "activity": ACTIVITY_LABELS[item["activity"]] if item else None,
            "sources": self.references(fam),
            "source_links": self.source_links(fam, pid),
            "track_open": self.main.tracks.get(fam.prob["track"]) == "open",
            "results": [], "history": [], "pending": [], "pending_reverification": [], "awaiting": [],
            "record": None, "valid_proof": None, "chart": None, "baseline": None,
        }
        if item and not view["report_url"]:
            raise BuildError(f"{pid}: report_url is not an https URL")
        if base_file or (inst_lb and inst_lb["baseline"]):
            view["baseline"] = self.baseline_view(base_file, inst_lb["baseline"] if inst_lb else None)
        if inst_lb:
            # the deployed index is built without --include-selftest (RULES 7): a self-test is not ranked
            facts = build_index.origin_facts(fam.prob, inst.kind, not fam.selftest and inst.kind != "warmup")
            view["results"] = [self.result_view(pid, r, inst_lb, facts) for r in inst_lb["results"]]
            rec = inst_lb["record"]
            if rec:
                view["record"] = {"login": rec["login"], "score": score_text(rec["score"]),
                                  "first_seen": rec["first_seen"], "provisional": rec["provisional"],
                                  "claims": self.claims_view(pid, rec["claims"], next(
                                      (r for r in inst_lb["results"] if r["submission_sha256"] ==
                                       rec["submission_sha256"] and r["path"] == rec["path"]), None), inst_lb),
                                  "anchor": next((anchor_for(r) for r in inst_lb["results"]
                                                  if r["submission_sha256"] == rec["submission_sha256"]
                                                  and r["path"] == rec["path"]), None)}
            elif facts["provisional_statement"]:
                # PRD L252, R-A-188 (CONF4-02): before the statement is reviewed the index names no
                # holder, and the page names the first valid proof as valid only, with no credit. Only
                # a ranked instance says credit starts at review: a self-test or a warm-up earns none.
                proof = first_valid_proof(inst_lb["results"])
                if proof:
                    view["valid_proof"] = {"login": proof["login"], "first_seen": proof["first_seen"],
                                           "anchor": anchor_for(proof), "credit_at_review": facts["ranked"],
                                           "claims": self.claims_view(pid, proof["claims"], proof, inst_lb)}
            view["history"] = [{**h,"kind_text": HISTORY_KINDS[h["kind"]], "score_text": score_text(h["score"]),
                                "decision_url": self.blob_url(h["decision"]) if h["decision"] and
                                DECISION_PATH.fullmatch(h["decision"]) else None} for h in inst_lb["history"]]
            view["chart"] = self.chart(inst_lb, fam.prob["objective"])
            view["pending"] = [{**p, "url": f"https://github.com/{self.repo}/pull/{p['pr']}"}
                               for p in inst_lb["pending"]]
            view["pending_reverification"] = inst_lb["pending_reverification"]
            view["awaiting"] = inst_lb["awaiting_record"]
        return view

    def _env_only(self, pid: str) -> str | None:
        try:
            self._spec(pid)
        except BuildError:
            return None
        return self.env_ids.get(pid)

    def baseline_view(self, base: dict | None, lb_base: dict | None) -> dict:
        view: dict[str, Any] = {"published": None, "recomputed": None, "kind": "none",
                                "reference_state": None, "reference_state_id": None, "discrepancy_note": None}
        if base and base.get("published"):
            pub = base["published"]
            view["published"] = {
                "value": pub["value"], "decimals": pub["decimals"], "source": pub["source"],
                "url": https_url(pub["url"]), "retrieved": pub["retrieved"],
                "basis": BASIS_TEXT[pub["uncertainty"]["basis"]],
                "interval": score_text(lb_base["published_interval"]) if lb_base else None,
            }
        if lb_base:
            view["reference_state"] = REFERENCE_STATE_TEXT[lb_base["reference_state"]]
            view["reference_state_id"] = lb_base["reference_state"]
            if lb_base["recomputed"]:
                view["recomputed"] = score_text(lb_base["recomputed"])
            view["discrepancy_note"] = lb_base["discrepancy_note"]
        elif base and base.get("recomputed"):
            view["recomputed"] = score_text(base["recomputed"])
        kinds = [k for k in ("published value", "recomputed enclosure")
                 if (k == "published value" and view["published"]) or (k == "recomputed enclosure" and view["recomputed"])]
        view["kind"] = " and ".join(kinds) if kinds else "none"
        return view

    # -- lists ---------------------------------------------------------------
    def problem_rows(self) -> list[dict]:
        rows = []
        for pid, item in self.problems.items():
            rec = item.get("record")
            rows.append({
                "href": f"p/{pid}/", "id": pid, "title": item["title"], "family": item["family"],
                "group": item["group"],
                "fields": item["fields"], "field_labels": [FIELD_LABELS.get(f, f) for f in item["fields"]],
                "source": item["source"], "source_label": SOURCE_LABELS.get(item["source"], item["source"]),
                "track": item["track"], "difficulty": str(item["difficulty"]),
                "activity": item["activity"], "activity_label": ACTIVITY_LABELS[item["activity"]],
                "status": item["scientific_status"], "status_label": STATUS_LABELS[item["scientific_status"]],
                "prize": "yes" if item.get("prize") else "no",
                "prize_info": self.prize(self.main.families[item["family"]].prob.get("prize")),
                "state": item["state"],
                "unread": unread_label(item["state"], self.main.families[item["family"]].prob),
                "report_url": https_url(item["report_url"]),
                "record": {"login": rec["login"], "score": score_text(rec["score"]),
                           "provisional": rec["provisional"]} if rec else None,
                "accepts": item["accepts_submissions"],
            })
            if not rows[-1]["report_url"]:
                raise BuildError(f"{pid}: report_url is not an https URL")
        return rows

    def catalog_rows(self, entries: list[dict], hrefs: bool) -> list[dict]:
        rows = []
        for e in entries:
            rows.append({
                "href": f"catalog/{e['id']}/" if hrefs else None, "id": e["id"], "title": e["title"],
                "group": "open-unverifiable",
                "fields": e["fields"], "field_labels": [FIELD_LABELS[f] for f in e["fields"]],
                "source": e.get("source_kind", ""), "source_label": SOURCE_LABELS.get(e.get("source_kind", ""), "—"),
                # optional in the catalog schema: the templates run under StrictUndefined, so they read
                # these from the row (None when absent), never from the raw entry
                "source_kind": e.get("source_kind"), "status_note": e.get("status_note"),
                "track": "none", "difficulty": "", "activity": "", "activity_label": "—",
                "status": e["status"], "status_label": STATUS_LABELS[e["status"]],
                "prize": "yes" if e.get("prize") else "no", "prize_info": self.prize(e.get("prize")),
                "state": e["state"], "unread": unread_label(e["state"], e),
                "known_gaps": known_gaps(e, f"catalog/{e['id']}.yaml"),
                "slice": e["verifiable_slice"], "status_checked": e["status_checked"],
                "sources": [https_url(s) for s in e["sources"] if https_url(s)],
                "report_url": self.catalog_items[e["id"]]["report_url"] if e["id"] in self.catalog_items else
                prefilled_issue(self.repo, f"Error report: catalog/{e['id']}",
                                f"Entry: catalog/{e['id']}\n\nWhat is wrong, and the source that shows it:\n"),
                "file_url": self.blob_url(f"catalog/{e['id']}.yaml"),
                "record": None, "accepts": False,
            })
        return rows

    def published_catalog(self) -> list[dict]:
        return [self.main.catalog[c] for c in self.catalog_items]

    def drafts(self) -> dict:
        fams, insts = [], []
        for fid, fam in sorted(self.main.families.items()):
            if fam.selftest:
                continue
            row = {"id": fid, "title": fam.prob["title"], "group": o.problem_group(fam.prob) if fam.prob["track"] ==
                   "formal" else o.problem_group(fam.prob, fam.instances[0].kind if fam.instances else None),
                   "fields": fam.prob["fields"], "field_labels": [FIELD_LABELS[f] for f in fam.prob["fields"]],
                   "source": fam.prob["source"], "source_label": SOURCE_LABELS[fam.prob["source"]],
                   "track": fam.prob["track"], "difficulty": str(fam.prob["difficulty"]),
                   "activity": "", "activity_label": "—",
                   "status": fam.prob.get("scientific_status", ""),
                   "status_label": STATUS_LABELS.get(fam.prob.get("scientific_status", ""), "—"),
                   "prize": "yes" if fam.prob.get("prize") else "no", "prize_info": self.prize(fam.prob.get("prize")),
                   "sources": self.references(fam), "file_url": self.blob_url(f"problems/{fid}/problem.yaml"),
                   "report_url": self.report_url_family(fam, "drafts/")}
            if fam.draft:
                fams.append({**row, "what": "family", "instances": [i.id for i in fam.instances]})
            else:
                for i in fam.instances:
                    if i.state == "draft":
                        insts.append({**row, "id": f"{fid}/{i.id}", "what": "instance",
                                      "group": o.problem_group(fam.prob, i.kind)})
        cat = [e for _, e in sorted(self.main.catalog.items()) if e["state"] == "draft"]
        return {"families": fams, "instances": insts, "catalog": self.catalog_rows(cat, hrefs=False),
                "count": self.index.problems["counts"].get("drafts")}

    def leaderboard_views(self) -> list[dict]:
        lb = self.index.leaderboard
        selftest = set(self.selftest_families)
        counted = [i for i in lb["instances"] if not i.get("selftest") and i["family"] not in selftest]
        fam_held: dict[str, set[str]] = {}
        for i in counted:
            if i["kind"] == "record" and i["record"]:
                fam_held.setdefault(i["record"]["login"], set()).add(i["family"])

        def people(keys, cond):
            rows = [p for p in lb["people"] if cond(p)]
            return sorted(rows, key=lambda p: (tuple(-int(p.get(k) or 0) for k in keys), p["login"]))

        records = people(("records_held", "records_set"), lambda p: p["records_held"] or p["records_set"])
        views = [
            {"id": "records", "title": "Numerical records", "secondary": False,
             "note": "Records held now and instances where a record was set, counted per instance, with the "
                     "families next to them. An improvement over the cited literature appears only once a reviewer "
                     "has recorded the literature check.",
             "columns": ["Login", "Records held (instances)", "Families with a held record", "Records set (instances)"],
             "rows": [[p["login"], p["records_held"], len(fam_held.get(p["login"], ())), p["records_set"]]
                      for p in records]},
            {"id": "formalizations", "title": "Formalizations", "secondary": False,
             "note": "Known results formalized: the proof is accepted and the statement is reviewed.",
             "columns": ["Login", "Known results formalized"],
             "rows": [[p["login"], p["formalized"]] for p in people(("formalized",), lambda p: p["formalized"])]},
            {"id": "resolved", "title": "Open challenges resolved", "secondary": False,
             "note": "Objects constructed, open theorems proved and bounds met, each confirmed by a domain reviewer.",
             "columns": ["Login", "Open challenges resolved"],
             "rows": [[p["login"], p["open_resolved"]] for p in people(("open_resolved",), lambda p: p["open_resolved"])]},
            {"id": "curation", "title": "Curation and infrastructure", "secondary": False,
             "note": "Merged contributions: problems, verifiers, Lean statements, published catalog entries, reported bugs.",
             "columns": ["Login", "Problems", "Verifiers", "Lean statements", "Catalog entries", "Reported bugs"],
             "rows": [[p["login"], p["problems"], p["verifiers"], p["statements"], p.get("catalog", 0), p["bugs"]]
                      for p in people(("problems", "verifiers", "statements", "catalog", "bugs"),
                                      lambda p: p["problems"] or p["verifiers"] or p["statements"]
                                      or p.get("catalog") or p["bugs"])]},
        ]
        agents = sorted(lb["agents"], key=lambda a: (-a["records_held"], -a["formalized"], a["agent"], a["model"]))
        views.append({"id": "agents", "title": "Models and agents (self-reported)", "secondary": True,
                      "note": "Agent and model names are self-reported by the authors and are not checked.",
                      "columns": ["Agent (self-reported)", "Model (self-reported)", "Records held", "Records set",
                                  "Known results formalized"],
                      "rows": [[a["agent"], a["model"], a["records_held"], a.get("records_set", "—"), a["formalized"]]
                               for a in agents if a["self_reported"] is True]})
        return views

    def per_instance_records(self) -> list[dict]:
        rows = []
        for pid, item in self.problems.items():
            inst = self.lb.get(pid)
            if item["kind"] != "record" or inst is None:
                continue
            rec = inst["record"]
            rows.append({"id": pid, "href": f"p/{pid}/", "family": item["family"],
                         "holder": rec["login"] if rec else None, "score": score_text(rec["score"]) if rec else "",
                         "provisional": rec["provisional"] if rec else False,
                         "literature": LITERATURE_TEXT[rec["claims"]["literature"]] if rec else None})
        return rows

    def per_family_records(self) -> list[dict]:
        out: dict[str, dict] = {}
        for row in self.per_instance_records():
            f = out.setdefault(row["family"], {"family": row["family"], "href": f"p/{row['family']}/",
                                                "instances": 0, "with_record": 0, "holders": set()})
            f["instances"] += 1
            if row["holder"]:
                f["with_record"] += 1
                f["holders"].add(row["holder"])
        return [{**f, "holders": sorted(f["holders"])} for _, f in sorted(out.items())]

    def recent(self) -> list[dict]:
        selftest = set(self.selftest_families)
        rows = []
        for e in self.index.leaderboard["events"]:
            if e["id"].split("/")[0] in selftest:
                continue
            rows.append({**e, "type_text": EVENT_TYPES[e["type"]], "href": self.has_page(e["id"])})
        return rows

    def pending_rows(self) -> list[dict]:
        if self.index.pending is None:
            return []
        published = set(self.published_families)
        rows = []
        for pr in sorted(self.index.pending["prs"], key=lambda p: p["number"]):
            files = []
            for f in pr["files"]:
                # Only files on published entries: a PR on a draft or on the self-test stays off
                # the list (drafts only in the draft queue, the self-test never linked).
                prob = f["problem"]
                if prob:
                    if prob not in self.problems:
                        continue
                else:
                    m = re.match(r"problems/([a-z0-9][a-z0-9-]{0,62})/", f["path"] or "")
                    if not m or m.group(1) not in published:
                        continue
                files.append({**f, "href": self.has_page(prob) if prob else None})
            if files:
                rows.append({**pr, "files": files, "url": f"https://github.com/{self.repo}/pull/{pr['number']}"})
        return rows

    def formal_problems(self) -> list[dict]:
        out = []
        for pid, item in self.problems.items():
            if item["track"] == "formal":
                fam = self.main.families[item["family"]]
                out.append({"id": pid, "href": f"p/{pid}/", "title": item["title"],
                            "axioms": (fam.prob.get("formal") or {}).get("permitted_axioms", []),
                            "review": (fam.prob.get("statement") or {}).get("review"),
                            "unread": unread_label(item["state"], fam.prob),     # as on /problems/ (D-040 c)
                            "report_url": https_url(item["report_url"])})
                if not out[-1]["report_url"]:
                    raise BuildError(f"{pid}: report_url is not an https URL")
        return out


# ---------------------------------------------------------------------------
# Bundles (PRD "Downloads": /bundles/<family>.zip)
# ---------------------------------------------------------------------------

def _excluded_hashes(site: Site, fam: Family) -> tuple[set[str], set[str]]:
    """Reference configurations that may not be redistributed (baseline reference_config
    with redistributed: false): excluded by path and by content hash."""
    paths, hashes = set(), set()
    for inst in fam.instances:
        if not inst.baseline:
            continue
        cfg = (site.baseline(inst.problem_id) or {}).get("reference_config")
        if cfg and cfg.get("redistributed") is not True:
            hashes.add(cfg["sha256"])
            if cfg.get("path"):
                paths.add(cfg["path"])
    return paths, hashes


def formal_project_files(main_dir: Path, family: str) -> list[tuple[str, bytes]]:
    """The project the Lean judge builds for a formal family, from tools/lean_project.py (the files
    judge_lean.stage_project writes into its work directory): the pinned lakefile, manifest and
    toolchain, the family's own comparator.json and Challenge.lean. They sit together at the bundle
    root, where the lakefile expects the Challenge and Solution modules, so an unpacked bundle is a
    buildable Lake project (D-039(f)); a formal family has no schema.json (R-D-94)."""
    try:
        files = lean_project.project_files(main_dir, family,
                                           read=lambda p: read_regular(p, main_dir, MAX_BUNDLE_FILE_BYTES))
    except o.ContractError as exc:
        raise BuildError(f"{family}: {exc}") from None
    return list(files.items())


def _bundle_files(site: Site, fam: Family) -> list[tuple[str, bytes]]:
    main_dir = site.main.root
    root = main_dir / "problems" / fam.id
    names = ["statement.md", "problem.yaml"]
    names += ["verifier.py", "schema.json"] if fam.prob["track"] == "numeric" else []
    files = [(n, read_regular(root / n, main_dir, MAX_BUNDLE_FILE_BYTES)) for n in names]
    if fam.prob["track"] == "formal":
        files += formal_project_files(main_dir, fam.id)
    for folder in ("baselines", "starter"):
        d = root / folder
        if d.is_symlink() or not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_symlink() or not p.is_file() or not _within(p, root):
                continue
            rel = p.relative_to(root).as_posix()
            if not re.fullmatch(r"[A-Za-z0-9._/-]{1,200}", rel) or any(s.startswith(".") for s in rel.split("/")):
                continue
            files.append((rel, read_regular(p, main_dir, MAX_BUNDLE_FILE_BYTES)))
    bad_paths, bad_hashes = _excluded_hashes(site, fam)
    kept = []
    for rel, data in files:
        if f"problems/{fam.id}/{rel}" in bad_paths or rel in bad_paths or o.sha256_id(data) in bad_hashes:
            continue
        kept.append((rel, data))
    return kept


def build_bundle(site: Site, fam: Family) -> bytes:
    files = _bundle_files(site, fam)
    records = {
        "about": "Current records of this family's instances, copied from leaderboard.json of the same build.",
        "main_sha": site.main_sha, "records_sha": site.records_sha, "generated": site.generated,
        "instances": [{"id": i.problem_id,
                       "spec_id": site.lb[i.problem_id]["spec_id"] if i.problem_id in site.lb else None,
                       "record": site.lb[i.problem_id]["record"] if i.problem_id in site.lb else None}
                      for i in fam.instances if i.problem_id in site.lb or i.problem_id in site.problems],
    }
    files.append(("records.json", json.dumps(records, sort_keys=True, indent=2, ensure_ascii=False).encode() + b"\n"))
    entries: list[tuple[str, bytes | None]] = list(files)
    if not any(r.startswith("starter/") for r, _ in files):
        entries.append(("starter/", None))  # every bundle has a starter/ folder (PRD Downloads), even if empty
    entries.sort(key=lambda e: e[0])
    buf = io.BytesIO()
    total = 0
    with zipfile.ZipFile(buf, "w") as zf:
        for rel, data in entries:
            info = zipfile.ZipInfo(f"{fam.id}/{rel}", date_time=ZIP_EPOCH)
            info.create_system = 3
            if data is None:
                info.external_attr = (0o40755 << 16) | 0x10
                zf.writestr(info, b"")
                continue
            total += len(data)
            if total > MAX_BUNDLE_BYTES:
                raise BuildError(f"bundle {fam.id}.zip would exceed {MAX_BUNDLE_BYTES} bytes")
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data, compresslevel=9)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def _env() -> jinja2.Environment:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(SITE / "templates")), autoescape=True,
                             undefined=jinja2.StrictUndefined, trim_blocks=True, lstrip_blocks=True,
                             keep_trailing_newline=True)
    env.filters["short"] = short
    env.filters["linkify"] = linkify
    env.filters["https"] = https_url
    return env


def render_site(site: Site) -> dict[str, bytes]:
    env = _env()
    out: dict[str, bytes] = {}
    common = {
        "repo": site.repo, "repo_url": f"https://github.com/{site.repo}", "main_sha": site.main_sha,
        "records_sha": site.records_sha, "generated": site.generated, "base_url": site.base_url,
        "has_pending": site.index.pending is not None, "groups": o.GROUPS, "filters": FILTERS,
    }

    def page(template: str, path: str, title: str, description: str, noindex: bool = False, **ctx):
        rel_dir = path[:-len("index.html")] if path.endswith("index.html") else path
        canonical = (site.base_url + rel_dir) if site.base_url else None
        html_text = env.get_template(template).render(
            root=depth_root(path), title=title, description=description, canonical=canonical,
            noindex=noindex, **common, **ctx)
        out[path] = html_text.encode("utf-8")

    counts = site.index.problems["counts"]
    group_info = {g["id"]: g for g in site.index.problems["groups"]}
    rows = site.problem_rows()
    cat_rows = site.catalog_rows(site.published_catalog(), hrefs=True)
    views = site.leaderboard_views()
    recent = site.recent()

    landing_ctx = {
        "counts": counts, "group_info": group_info, "views": views, "recent": recent,
        "agent_line": site.agent_line(), "join_url": site.join_url(), "tracks": site.main.tracks,
        "field_labels": FIELD_LABELS, "prs": site.pending_rows(),
        "field_counts": {f: sum(1 for r in rows if f in r["fields"]) for f in FIELD_LABELS},
    }
    landing = "landing.html" if (SITE / "templates" / "landing.html").is_file() else "landing-placeholder.html"
    page(landing, "index.html", "Open Physics Problems",
         "Physics problems that are still open, with machine-checkable verifiers and Lean statements.",
         landing=landing_ctx, **landing_ctx)

    grouped = []
    for gid in GROUP_ORDER:
        g_rows = [r for r in rows if r["group"] == gid]
        if gid == "open-unverifiable":
            g_rows += cat_rows
        g_rows.sort(key=lambda r: (r["field_labels"][0] if r["field_labels"] else "", r["source_label"], r["id"]))
        grouped.append({"id": gid, "title": o.GROUPS[gid], "info": group_info.get(gid), "rows": g_rows})
    page("problems.html", "problems/index.html", "Problems",
         "The full list of published problems, grouped by the kind of work they need, then by field and source.",
         counts=counts, grouped=grouped)

    for fid in site.page_families:
        fam = site.main.families[fid]
        insts = [i for i in fam.instances if i.problem_id in site.problems or fam.selftest]
        inst_rows = []
        for i in insts:
            item, lb = site.problems.get(i.problem_id), site.lb.get(i.problem_id)
            rec = (lb or {}).get("record") or (item or {}).get("record")
            inst_rows.append({"id": i.problem_id, "inst": i.id, "href": f"{i.id}/", "kind": i.kind,
                              "params": i.params, "record": {"login": rec["login"], "score": score_text(rec["score"]),
                                                             "provisional": rec["provisional"]} if rec else None,
                              # the label as on /problems/ rows (D-040 c); a self-test row has no item
                              "unread": unread_label(item["state"], fam.prob) if item else False,
                              "report_url": https_url(item["report_url"]) if item else None})
            if item and not inst_rows[-1]["report_url"]:
                raise BuildError(f"{i.problem_id}: report_url is not an https URL")
        meta = site.family_meta(fam)
        source_links = site.source_links(fam)
        if not fam.selftest and not source_links:
            raise BuildError(f"problems/{fid}: a published entry needs a source link (launch gate 7)")
        page("family.html", f"p/{fid}/index.html", fam.prob["title"],
             f"{fam.prob['title']}: {len(inst_rows)} instance(s), {fam.prob['track']} track, "
             f"{', '.join(meta['fields'])}.", noindex=fam.selftest,
             fam=fam, meta=meta, statement=site.statement(fam), sources=site.references(fam), inst_rows=inst_rows,
             report_url=site.report_url_family(fam, f"p/{fid}/"), bundle=f"bundles/{fid}.zip",
             verifier_url=site.blob_url(f"problems/{fid}/verifier.py" if fam.prob["track"] == "numeric"
                                        else f"problems/{fid}/Challenge.lean"),
             selftest=fam.selftest)
        for i in insts:
            v = site.instance_view(i.problem_id)
            if not fam.selftest and not v["source_links"]:
                raise BuildError(f"{i.problem_id}: a published entry needs a source link (launch gate 7)")
            rec, proof = v["record"], v["valid_proof"]
            desc = (f"{fam.prob['title']}, instance {i.problem_id}: {v['group']}, {', '.join(v['meta']['fields'])}, "
                    f"{fam.prob['track']} track. " + (f"Current record {rec['score']} by {rec['login']}."
                                                      if rec and rec["score"] else
                                                      f"Credit held by {rec['login']}." if rec else
                                                      f"Valid proof by {proof['login']}" + (
                                                          "; credit starts when the statement is reviewed."
                                                          if proof["credit_at_review"] else ".")
                                                      if proof else "No record yet."))
            page("instance.html", f"p/{i.problem_id}/index.html", f"{fam.prob['title']} · {i.problem_id}", desc,
                 noindex=fam.selftest, v=v, statement=site.statement(fam))

    page("catalog.html", "catalog/index.html", "Catalog",
         "Published catalog entries: open problems without a verifier or Lean statement yet, each with the slice "
         "that could be verified.", counts=counts, rows=cat_rows)
    for row in cat_rows:
        entry = site.main.catalog[row["id"]]
        if not row["sources"]:
            raise BuildError(f"catalog/{row['id']}: a published entry needs a source link (launch gate 7)")
        if not https_url(row["report_url"]):
            raise BuildError(f"catalog/{row['id']}: report_url is not an https URL")
        page("catalog-entry.html", f"catalog/{row['id']}/index.html", entry["title"],
             f"{entry['title']}: {STATUS_LABELS[entry['status']]} problem in {', '.join(row['field_labels'])}. "
             f"Verifiable slice: {entry['verifiable_slice'][:120]}", row=row, entry=entry)

    page("drafts.html", "drafts/index.html", "Draft queue",
         "Entries researched by an agent or proposed, not yet read by a maintainer. Drafts are outside every counter.",
         drafts=site.drafts())
    page("leaderboard.html", "leaderboard/index.html", "Leaderboard",
         "One view per kind of contribution, with counts and no single ranking across them.",
         views=views, recent=recent, per_instance=site.per_instance_records(),
         per_family=site.per_family_records(), origins=site.origin_counts())
    page("lean.html", "lean/index.html", "Lean track",
         "The formal track: Lean statements, the permitted axioms, and whether the track accepts submissions.",
         formal=site.formal_problems(), tracks=site.main.tracks,
         axioms=o.schema("problem")["properties"]["formal"]["properties"]["permitted_axioms"]["items"]["enum"],
         lean_track_include=(SITE / "templates" / "lean-track.html").is_file())
    guide = guide_sections(site.main.agents)
    page("submit.html", "submit/index.html", "Submission guide",
         "How a solution file is named and checked, what one pull request may hold, and what happens after it.",
         guide=render_markdown(site.md, guide, None, site.blob) if guide else None,
         sections=GUIDE_SECTIONS)
    page("pending.html", "pending/index.html", "Pending review",
         "Open solution pull requests awaiting their check and review, from the published pending.json snapshot.",
         prs=site.pending_rows(), pending=site.index.pending)

    out["join.txt"] = site.main.agents
    for name, data in site.index.raw.items():
        out[name] = data
    for fid in site.page_families:
        out[f"bundles/{fid}.zip"] = build_bundle(site, site.main.families[fid])
    for p in sorted((SITE / "assets").rglob("*")):
        if p.is_file() and not p.is_symlink():
            out["assets/" + p.relative_to(SITE / "assets").as_posix()] = p.read_bytes()
    return out


# ---------------------------------------------------------------------------
# Self-check of internal links (S4), run before anything is written
# ---------------------------------------------------------------------------

_ATTR = re.compile(r"""\b(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_ID_ATTR = re.compile(r"""\bid\s*=\s*"([^"]+)\"""")
_CSS_URL = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""")


def internal_targets(path: str, data: bytes) -> list[str]:
    text = data.decode("utf-8", errors="replace")
    if path.endswith(".css"):
        refs = _CSS_URL.findall(text)
    else:
        refs = [html.unescape(a or b) for a, b in _ATTR.findall(text)]
    return [r for r in refs if not re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", r) and not r.startswith("//")]


def resolve(page: str, ref: str) -> tuple[str, str]:
    ref, _, frag = ref.partition("#")
    if not ref:
        return page, frag
    base = posixpath.dirname(page)
    target = posixpath.normpath(posixpath.join(base, urllib.parse.unquote(ref)))
    if ref.endswith("/") or target == ".":
        target = posixpath.join(target, "index.html") if target != "." else "index.html"
    return target, frag


def check_links(files: dict[str, bytes]) -> list[str]:
    ids: dict[str, set[str]] = {}
    for p, data in files.items():
        if p.endswith(".html"):
            ids[p] = set(_ID_ATTR.findall(data.decode("utf-8", errors="replace")))
    problems = []
    for p, data in files.items():
        if not (p.endswith(".html") or p.endswith(".css")):
            continue
        for ref in internal_targets(p, data):
            if ref.startswith("/"):
                problems.append(f"{p}: root-absolute link {ref!r} breaks under a base path")
                continue
            target, frag = resolve(p, ref)
            if target.startswith("..") or target not in files:
                problems.append(f"{p}: link {ref!r} does not resolve")
            elif frag and target.endswith(".html") and frag not in ids.get(target, set()):
                problems.append(f"{p}: link {ref!r} names a missing anchor")
    return problems


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")   # a host ending in a number is an IPv4 address
_PATH_SEGMENT = re.compile(r"[A-Za-z0-9._~-]{1,100}")


def normalize_base_url(base_url: str | None) -> str | None:
    """The deployed address as `https://host[/path]/` (DECISIONS D-032), or None when none is given.
    A missing final slash is added. Refused: any other scheme, credentials, a port, a query or a
    fragment, an empty string, and characters outside a lowercase DNS host and plain path segments.
    The host is a DNS name, never an IP address (DECISIONS D-039 e). The same rule as
    build_index.normalize_base_url (tests/site/test_refusals.py holds them equal)."""
    if base_url is None:
        return None
    if not isinstance(base_url, str) or len(base_url) > 300:
        raise BuildError("--base-url must be https://host[/path]/")
    m = re.fullmatch(r"https://([^/]+)((?:/[^/]+)*)/?", base_url)
    labels = m.group(1).split(".") if m else []
    segments = m.group(2).split("/")[1:] if m else []
    if not m or len(labels) < 2 or not all(_HOST_LABEL.fullmatch(x) for x in labels) \
            or _NUMERIC_LABEL.fullmatch(labels[-1]) \
            or not all(_PATH_SEGMENT.fullmatch(seg) and seg not in (".", "..") for seg in segments):
        raise BuildError(f"--base-url must be https://host[/path]/ (a lowercase DNS host name, not an IP "
                         f"address; no port, userinfo, query or fragment), got {base_url[:80]!r}")
    return f"https://{m.group(1)}{m.group(2)}/"


def check_feed_links(files: dict[str, bytes], base_url: str | None) -> list[str]:
    """Every feed link names a page of this build (S4 for the feed)."""
    if "feed.xml" not in files:
        return []
    targets, foreign = feed_link_targets(validate_feed(files["feed.xml"]), base_url)
    problems = [f"feed.xml: link {h!r} is not on this site" for h in foreign]
    for ref in targets:
        target, _ = resolve("feed.xml", ref)
        if target.startswith("..") or target not in files:
            problems.append(f"feed.xml: link {ref!r} does not resolve")
    return problems


def build(main_dir: Path, index_dir: Path, out_dir: Path, base_url: str | None = None) -> dict[str, bytes]:
    """Render the site into out_dir (which must be absent or empty). Returns the files written."""
    main_dir, index_dir, out_dir = Path(main_dir), Path(index_dir), Path(out_dir)
    base_url = normalize_base_url(base_url)
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise BuildError(f"--out {out_dir} must be absent or an empty directory")
    index = load_index(index_dir)
    main = load_main(main_dir)
    site = Site(main, index, base_url)
    files = render_site(site)
    broken = check_links(files) + check_feed_links(files, base_url)
    if broken:
        raise BuildError("internal links do not resolve:\n  " + "\n  ".join(broken[:20]))
    out_dir.mkdir(parents=True, exist_ok=True)
    for rel, data in sorted(files.items()):
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the static site from main and the index (it never judges).")
    ap.add_argument("--main", required=True, type=Path, help="checkout of main")
    ap.add_argument("--index", required=True, type=Path, help="build_index.py output directory")
    ap.add_argument("--out", required=True, type=Path, help="output directory (absent or empty)")
    ap.add_argument("--base-url", default=None, help="deployed address https://host[/path]/, used only for the "
                                                     "agent line and link-preview tags; every link stays relative")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    try:
        files = build(a.main, a.index, a.out, a.base_url)
    except BuildError as exc:
        print(f"build_site: {exc}", file=sys.stderr)
        if a.out.exists() and a.out.is_dir() and not any(a.out.iterdir()):
            shutil.rmtree(a.out, ignore_errors=True)
        return 1
    pages = sum(1 for p in files if p.endswith(".html"))
    print(f"build_site: wrote {len(files)} files ({pages} pages) to {a.out} in {time.monotonic() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
