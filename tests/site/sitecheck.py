"""Test helpers for the site tests: a small HTML reader and an independent link checker.

Independent of build_site.py on purpose: the S4 link check here does not reuse the
builder's own self-check.
"""
from __future__ import annotations

import posixpath
import re
import shutil
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

import fixture_data as fd

BASE_URL = "https://example.invalid/opp-site/"

def copy_index(dst: Path) -> Path:
    shutil.copytree(fd.DATA, dst)
    return dst


class Site:
    def __init__(self, out: Path, files: dict[str, bytes]):
        self.out, self.files = out, files

    def text(self, rel: str) -> str:
        return (self.out / rel).read_text(encoding="utf-8")

    def pages(self) -> list[str]:
        return sorted(p.relative_to(self.out).as_posix() for p in self.out.rglob("*.html"))

    def doc(self, rel: str) -> "Doc":
        return Doc(self.text(rel))


class Doc(HTMLParser):
    """A small DOM-less view of one page: tags with attributes, text per element id."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.raw = text
        self.tags: list[tuple[str, dict]] = []
        self.stack: list[tuple[str, dict, list[str]]] = []
        self.by_id: dict[str, str] = {}
        self.texts: list[str] = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        self.tags.append((tag, a))
        if tag not in ("br", "meta", "link", "input", "img", "hr", "circle", "line", "path", "source"):
            self.stack.append((tag, a, []))

    def handle_endtag(self, tag):
        while self.stack:
            t, a, buf = self.stack.pop()
            text = "".join(buf)
            if "id" in a:
                self.by_id[a["id"]] = text
            if self.stack:
                self.stack[-1][2].append(text)
            if t == tag:
                break

    def handle_data(self, data):
        self.texts.append(data)
        if self.stack:
            self.stack[-1][2].append(data)

    def all(self, tag: str, **attrs) -> list[dict]:
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())]

    def links(self) -> list[str]:
        return [a["href"] for t, a in self.tags if "href" in a and t in ("a", "link")]

    def section(self, sid: str) -> str:
        """Raw HTML of <section id=sid> ... </section> (sections do not nest in these templates)."""
        m = re.search(rf'<section[^>]*\bid="{re.escape(sid)}"[^>]*>(.*?)</section>', self.raw, re.S)
        assert m, f"no section #{sid}"
        return m.group(1)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.texts).split())


def visible_text(html_text: str) -> str:
    d = Doc(html_text)
    return d.text



ABSOLUTE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:|^//")


def local_refs(site: Site) -> list[tuple[str, str]]:
    """(page, ref) for every href/src in HTML and url() in CSS that is not absolute."""
    out = []
    for rel, data in site.files.items():
        if rel.endswith(".html"):
            d = Doc(data.decode("utf-8"))
            for _tag, a in d.tags:
                for key in ("href", "src"):
                    if key in a and not ABSOLUTE.match(a[key]):
                        out.append((rel, a[key]))
        elif rel.endswith(".css"):
            for ref in re.findall(r"url\(\s*['\"]?([^'\")]+)", data.decode("utf-8")):
                if not ABSOLUTE.match(ref):
                    out.append((rel, ref))
    return out


def target(page: str, ref: str) -> tuple[str, str]:
    """Resolve a relative reference the way a browser does under any base path."""
    url = urllib.parse.urljoin("https://host/base/" + page, ref)
    path = urllib.parse.urlsplit(url).path
    frag = urllib.parse.urlsplit(url).fragment
    assert path.startswith("/base/"), f"{page}: {ref!r} escapes the site root"
    rel = urllib.parse.unquote(path[len("/base/"):])
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return posixpath.normpath(rel), frag
