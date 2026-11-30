#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.64.1"]
# ///
"""The list tables' filters and sorting, and the agent line's Copy button, in a real browser
(R-D-69, R-D-63). Run by tests/site/test_tables_browser.py; it only measures, the test judges.

    uv run tests/site/table_probe.py --site DIR --json OUT

Browser: Playwright for Python 1.64.1 with its headless Chromium, installed once with
    uv run --with playwright==1.64.1 playwright install chromium
A missing browser is an error (exit 2, with that command), never a skip.

The built site in DIR is served from 127.0.0.1 on a free port; every request to another origin
is recorded and aborted. For every page with a filter form it records, with JavaScript off, what
a reader sees (all rows, the form hidden, no sort buttons); with JavaScript on, the rows each
filter value leaves visible and the status line; and for every sortable table on the list pages
and the leaderboard, the column's cell texts after one click and after a second click, with the
header's aria-sort. On one instance page it clicks Copy and records the selection and the status.
"""
from __future__ import annotations

import argparse
import contextlib
import http.server
import json
import socketserver
import sys
import threading
from pathlib import Path

INSTALL_CMD = "uv run --with playwright==1.64.1 playwright install chromium"
FILTER_PAGES = ("problems/index.html", "catalog/index.html", "drafts/index.html")
SORT_PAGES = ("problems/index.html", "catalog/index.html", "leaderboard/index.html")

ROWS_JS = r"""(sel) => Array.from(document.querySelectorAll(sel)).map((table) =>
  Array.from(table.tBodies).flatMap((body) => Array.from(body.rows)).map((row) => ({
    key: (row.querySelector("code.id") || row.cells[0]).textContent.trim(),
    visible: !row.hidden && row.offsetParent !== null,
    attrs: Object.fromEntries(Array.from(row.attributes).filter((a) => a.name.startsWith("data-"))
                                .map((a) => [a.name.slice(5), a.value])),
    cells: Array.from(row.cells).map((c) => (c.getAttribute("data-sort") || c.textContent).trim()),
  })))"""


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


@contextlib.contextmanager
def serve(root: Path):
    httpd = _Server(("127.0.0.1", 0), lambda *a, **kw: _Handler(*a, directory=str(root), **kw))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    finally:
        httpd.shutdown()
        httpd.server_close()


def _context(browser, origin: str, blocked: list[str], js: bool):
    ctx = browser.new_context(java_script_enabled=js, viewport={"width": 1280, "height": 900})

    def guard(route):
        url = route.request.url
        if url.startswith(origin + "/") or url.startswith(("data:", "about:")):
            route.continue_()
        else:
            blocked.append(url)
            route.abort("blockedbyclient")

    ctx.route("**/*", guard)
    return ctx


def _open(ctx, base: str, path: str, errors: list[str]):
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"{path}: {str(e)[:300]}"))
    page.on("console", lambda m: errors.append(f"{path}: {m.text[:300]}") if m.type == "error" else None)
    page.goto(base + path, wait_until="load")
    return page


def probe(site: Path) -> dict:
    from playwright.sync_api import sync_playwright

    out: dict = {"filters": {}, "sorts": {}, "jsoff": {}, "copy": None, "blocked": [], "errors": []}
    with serve(site) as base, sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:  # the browser is a prerequisite: fail loudly, never skip
            print(f"table_probe: Chromium did not start ({str(exc).splitlines()[0][:300]}). "
                  f"Install it with: {INSTALL_CMD}", file=sys.stderr)
            raise SystemExit(2) from None
        out["browser"] = browser.version
        origin = base.rstrip("/")
        off = _context(browser, origin, out["blocked"], js=False)
        for path in sorted(set(FILTER_PAGES + SORT_PAGES)):
            page = _open(off, base, path, out["errors"])
            out["jsoff"][path] = {
                "tables": page.evaluate(ROWS_JS, "table[data-sortable]"),
                "forms_hidden": page.eval_on_selector_all("form[data-filter-for]", "fs => fs.map(f => f.hidden)"),
                "header_buttons": page.eval_on_selector_all("table[data-sortable] th button", "bs => bs.length"),
            }
            page.close()
        on = _context(browser, origin, out["blocked"], js=True)
        for path in FILTER_PAGES:
            page = _open(on, base, path, out["errors"])
            page.wait_for_selector("form[data-filter-for]:not([hidden])", state="attached", timeout=5000)
            runs = []
            selects = page.eval_on_selector_all(
                "form[data-filter-for] select[data-filter]",
                "ss => ss.map(s => [s.getAttribute('data-filter'), Array.from(s.options).map(o => o.value)])")
            for key, values in selects:
                for value in values:
                    page.select_option(f'select[data-filter="{key}"]', value)
                    runs.append({"key": key, "value": value,
                                 "rows": page.evaluate(ROWS_JS, "table[data-filterable]"),
                                 "status": page.text_content("[data-filter-status]")})
                page.select_option(f'select[data-filter="{key}"]', "")
            out["filters"][path] = {"form_hidden": page.eval_on_selector("form[data-filter-for]", "f => f.hidden"),
                                    "runs": runs}
            page.close()
        for path in SORT_PAGES:
            page = _open(on, base, path, out["errors"])
            sorts = []
            n_tables = page.eval_on_selector_all("table[data-sortable]", "ts => ts.length")
            for t in range(n_tables):
                table = page.locator("table[data-sortable]").nth(t)
                before = page.evaluate(ROWS_JS, "table[data-sortable]")[t]
                n_cols = table.locator("thead th").count()
                for c in range(n_cols):
                    header = table.locator("thead th").nth(c)
                    clicks = []
                    for _ in range(2):
                        header.locator("button").click()
                        clicks.append({"aria": header.get_attribute("aria-sort"),
                                       "rows": page.evaluate(ROWS_JS, "table[data-sortable]")[t]})
                    sorts.append({"table": t, "column": c, "before": before, "clicks": clicks})
                    before = clicks[-1]["rows"]
            out["sorts"][path] = sorts
            page.close()
        # the Copy button on the first public instance page (a self-test one when there is none)
        pages = [p for p in sorted(site.glob("p/*/*/index.html")) if b"data-copy" in p.read_bytes()]
        inst = next((p for p in pages if b'content="noindex"' not in p.read_bytes()), pages[0])
        inst = inst.relative_to(site).as_posix()
        page = _open(on, base, inst, out["errors"])
        page.wait_for_selector("button[data-copy]:not([hidden])", timeout=5000)
        page.click("button[data-copy]")
        out["copy"] = {"page": inst, "line": page.text_content("[data-agent-line]"),
                       "selection": page.evaluate("() => window.getSelection().toString()"),
                       "status": page.text_content("[data-copy-status]"),
                       "button": page.text_content("button[data-copy]")}
        page.close()
        page = _open(off, base, inst, out["errors"])
        out["copy"]["jsoff_button_hidden"] = page.eval_on_selector("button[data-copy]", "b => b.hidden")
        out["copy"]["jsoff_line"] = page.text_content("[data-agent-line]")
        page.close()
        browser.close()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--site", required=True, type=Path)
    ap.add_argument("--json", required=True, type=Path)
    a = ap.parse_args(argv)
    a.json.write_text(json.dumps(probe(a.site.resolve()), indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
