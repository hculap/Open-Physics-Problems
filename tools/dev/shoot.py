#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "playwright==1.64.1",
#   "jinja2==3.1.5",
#   "markdown-it-py==3.0.0",
#   "pyyaml==6.0.2",
#   "jsonschema==4.23.0",
#   "referencing==0.35.1",
# ]
# ///
"""Landing screenshots and measurements in a real browser (docs/BUILD_BRIEF.md sections 6 and 7).

    uv run tools/dev/shoot.py evidence [--out docs/build/evidence/landing]
    uv run tools/dev/shoot.py check --json FILE [--site rich=DIR] [--site empty=DIR]

Browser: Playwright for Python 1.64.1 with its headless Chromium, installed once with
    uv run --with playwright==1.64.1 playwright install chromium
A missing browser is an error (non-zero exit, with this install command), never a skip.

Both commands build the landing from a fixture index unless --site gives a built site: the
Step 0 fixture main plus the synthetic overlay and index of tests/site (fixture_data.py), with
its stand-in AGENTS.md. Nothing there is a real problem or value. The site is served from
127.0.0.1 on a free port; every request to another origin is recorded and aborted.

`evidence` writes, per variant (orbits, tracks, lensing) and viewport (390x844, 1440x900,
1920x1080), under <out>/<variant>/:
    <w>x<h>.png               full page after the field has run for a while
    <w>x<h>-rec-NN.png        a short recording of the hero (a frame sequence)
    <w>x<h>.json              console errors, third-party requests, page weight, contrast
                              results, layout shift, field stats, and at 1440x900 the
                              frame-time samples
and <out>/summary.json with the numbers per variant and viewport.

`check` runs every browser measurement the S2 and S3 checks and tests/landing assert on, and
writes them to one JSON file. It exits 0 when it could measure, whatever the numbers are; the
tests judge them. Frame time is the work of one animation frame including the canvas raster,
forced by a one-pixel read from the harness (the product never reads back), at 1440x900 and
device pixel ratio 2, plus the share of late frames at the display's own rate.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import gzip
import http.server
import json
import os
import platform
import shutil
import socketserver
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VIEWPORTS = [(390, 844), (1440, 900), (1920, 1080)]
VARIANTS = ["orbits", "tracks", "lensing"]
PLAYWRIGHT_PIN = "1.64.1"
INSTALL_CMD = f"uv run --with playwright=={PLAYWRIGHT_PIN} playwright install chromium"
FRAME_BUDGET_MS = 16.7
BASE_URL = "https://example.invalid/opp-site/"   # tests/site/sitecheck.py BASE_URL


# ---------------------------------------------------------------------------
# Site and server
# ---------------------------------------------------------------------------

def build_rich_site(dst: Path) -> Path:
    """The tests/site fixture: step0 main plus overlay, committed index, stand-in AGENTS.md."""
    for p in (REPO / "tools", REPO / "tests" / "site", REPO / "tests" / "fixtures" / "step0"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import build_site  # noqa: PLC0415
    import fixture_data as fd  # noqa: PLC0415
    main, _records, _ms, _rs = fd.make_repos(dst / "repos")
    out = dst / "site"
    build_site.build(main, fd.DATA, out, base_url=BASE_URL)
    return out


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):   # quiet
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


@contextlib.contextmanager
def serve(root: Path):
    handler = lambda *a, **kw: _Handler(*a, directory=str(root), **kw)  # noqa: E731
    httpd = _Server(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    finally:
        httpd.shutdown()
        httpd.server_close()


# ---------------------------------------------------------------------------
# In-page probes (run in Playwright's utility world, so they also work with JS off)
# ---------------------------------------------------------------------------

JS_COLOR = r"""
const parseColor = (c) => {
  let m = /rgba?\(([^)]+)\)/.exec(c);
  if (m) { const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
  m = /color\(srgb ([^)]+)\)/.exec(c);
  if (m) { const p = m[1].split(/[\s\/]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
  return null;
};
const over = (top, bottom) => { const a = top[3]; return [top[0] * a + bottom[0] * (1 - a), top[1] * a + bottom[1] * (1 - a), top[2] * a + bottom[2] * (1 - a), 1]; };
const backdrop = (el) => {
  const layers = [];
  for (let e = el; e; e = e.parentElement) {
    const c = parseColor(getComputedStyle(e).backgroundColor);
    if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
  }
  let col = [255, 255, 255, 1];
  for (let i = layers.length - 1; i >= 0; i--) col = over(layers[i], col);
  return col;
};
const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const TOKENS = { paper: [250, 250, 247], ink: [14, 17, 22], muted: [91, 100, 112], line: [228, 226, 220], accent: [43, 75, 255], energy: [255, 77, 46] };
const tokenOf = (c) => { for (const k in TOKENS) { const t = TOKENS[k]; if (Math.abs(c[0] - t[0]) <= 1 && Math.abs(c[1] - t[1]) <= 1 && Math.abs(c[2] - t[2]) <= 1) return k; } return null; };
const describe = (el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '');
"""

JS_CONTRAST = "() => {" + JS_COLOR + r"""
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const t = walker.currentNode, text = t.textContent.trim();
    if (!text) continue;
    const el = t.parentElement, cs = getComputedStyle(el);
    if (cs.visibility !== 'visible' || el.closest('[hidden]')) continue;
    const range = document.createRange(); range.selectNodeContents(t);
    const rects = Array.from(range.getClientRects()).filter((r) => r.width > 1 && r.height > 1);
    if (!rects.length) continue;
    const bg = backdrop(el), fg = over(parseColor(cs.color), bg);
    const size = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10);
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    out.push({ text: text.slice(0, 60), el: describe(el), ratio: Math.round(ratio(fg, bg) * 100) / 100,
               need: large ? 3 : 4.5, size, weight, color: cs.color, background: bg.slice(0, 3).map(Math.round) });
  }
  return out;
}"""

JS_STYLE = "() => {" + JS_COLOR + r"""
  const colours = [], borders = [], links = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.tagName === 'CANVAS' || el.tagName === 'SCRIPT') continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none') continue;
    const props = [['color', cs.color], ['background-color', cs.backgroundColor]];
    for (const side of ['Top', 'Right', 'Bottom', 'Left']) {
      const w = parseFloat(cs['border' + side + 'Width']), st = cs['border' + side + 'Style'];
      if (w > 0 && st !== 'none' && st !== 'hidden') {
        const c = parseColor(cs['border' + side + 'Color']);
        props.push(['border-' + side.toLowerCase() + '-color', cs['border' + side + 'Color']]);
        borders.push({ el: describe(el), side, width: w, token: c ? tokenOf(c) : null, alpha: c ? c[3] : null,
                       interactive: !!el.closest('a,button,input,select,textarea,summary') });
      }
    }
    if (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) props.push(['outline-color', cs.outlineColor]);
    if (cs.textDecorationLine && cs.textDecorationLine !== 'none') props.push(['text-decoration-color', cs.textDecorationColor]);
    for (const [p, v] of props) {
      const c = parseColor(v);
      if (!c || c[3] === 0) continue;
      colours.push({ el: describe(el), prop: p, value: v, token: tokenOf(c), alpha: c[3] });
    }
    if (el.matches('a, button')) {
      const c = parseColor(cs.color), b = parseColor(cs.backgroundColor);
      links.push({ el: describe(el), text: el.textContent.trim().slice(0, 40), color: c ? tokenOf(c) : null,
                   background: b && b[3] > 0 ? tokenOf(b) : null, hidden: el.hidden });
    }
  }
  return { colours, borders, links };
}"""

JS_FOCUS = "() => {" + JS_COLOR + r"""
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const cs = getComputedStyle(el), c = parseColor(cs.outlineColor);
  const bg = backdrop(el.parentElement || el);
  return { el: describe(el), idx: Array.prototype.indexOf.call(document.querySelectorAll('*'), el),
           style: cs.outlineStyle, width: parseFloat(cs.outlineWidth),
           ratio: c ? Math.round(ratio(over(c, bg), bg) * 100) / 100 : null, token: c ? tokenOf(c) : null };
}"""

JS_FONTS = r"""async () => {
  await document.fonts.ready;
  const fam = (el) => el ? getComputedStyle(el).fontFamily.split(',')[0].trim().replace(/["']/g, '') : null;
  const all = (sel) => Array.from(document.querySelectorAll(sel)).map(fam);
  const faces = Array.from(document.fonts).map((f) => ({ family: f.family.replace(/["']/g, ''), weight: f.weight, status: f.status }));
  const css = new Set();
  for (const sheet of document.styleSheets) for (const rule of sheet.cssRules) if (rule.type === CSSRule.FONT_FACE_RULE) css.add(rule.style.getPropertyValue('font-family').replace(/["']/g, '').trim());
  return { faces, css: Array.from(css), body: fam(document.body), headings: all('h1, h2, h3'), text: all('main p, main li'),
           mono: { counters: all('[data-count]'), agent_line: all('[data-agent-line]'), ids: all('main code') },
           check: { sans: document.fonts.check('16px "IBM Plex Sans"'), sans600: document.fonts.check('600 16px "IBM Plex Sans"'),
                    mono: document.fonts.check('16px "IBM Plex Mono"') } };
}"""

JS_LAYOUT = r"""() => {
  const box = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const q = (s) => document.querySelector(s);
  const c = q('canvas[data-field]');
  const sections = Array.from(document.querySelectorAll('main > section[id]')).map((s) => s.id);
  const footer = q('body > footer');
  const order = Array.from(document.querySelectorAll('main > section[id], body > footer')).map((e) => e.id || e.tagName.toLowerCase());
  return {
    vw: innerWidth, vh: innerHeight, client: document.documentElement.clientWidth, scroll_w: document.documentElement.scrollWidth,
    scroll_y: scrollY, dpr: devicePixelRatio,
    boxes: { h1: box(q('.hero h1')), line: box(q('.hero-line')), chip: box(q('.agent-chip')), counts: box(q('.hero-counts')) },
    hero: box(q('#hero')), h1_count: document.querySelectorAll('h1').length,
    hero_lines: Array.from(q('#hero .hero-inner').children).map((e) => e.tagName.toLowerCase() + '.' + e.className),
    canvas: c ? { box: box(c), cw: c.clientWidth, ch: c.clientHeight, bw: c.width, bh: c.height,
                  aria_hidden: c.getAttribute('aria-hidden'), tabindex: c.getAttribute('tabindex'), role: c.getAttribute('role'),
                  pointer_events: getComputedStyle(c).pointerEvents, position: getComputedStyle(c).position,
                  text: c.textContent, children: c.children.length } : null,
    order, sections, footer: !!footer,
    counts: Object.fromEntries(Array.from(document.querySelectorAll('[data-count]')).map((e) => [e.dataset.count, e.textContent.trim()])),
    agent_line: (q('[data-agent-line]') || {}).textContent || null,
    agent_user_select: q('[data-agent-line]') ? getComputedStyle(q('[data-agent-line]')).userSelect : null,
    copy_hidden: q('[data-copy]') ? q('[data-copy]').hidden : null,
    recent_items: document.querySelectorAll('#recent li[data-event]').length,
    recent_empty: Array.from(document.querySelectorAll('#recent .empty')).map((e) => e.textContent.trim()),
    preview_rows: document.querySelectorAll('#leaderboard li[data-row]').length,
    preview_cards: document.querySelectorAll('#leaderboard .view-card').length,
    tiles: document.querySelectorAll('#groups .tile').length,
    scripts: Array.from(document.scripts).map((s) => ({ src: s.getAttribute('src'), defer: s.defer, async: s.async, type: s.type })),
    loading: Array.from(document.querySelectorAll('[aria-busy="true"], .loading, .skeleton')).length,
    body_bg: getComputedStyle(document.body).backgroundColor, body_color: getComputedStyle(document.body).color,
    visible_text: document.body.innerText.length,
  };
}"""

# Canvas reads. The canvas is same-origin, so getImageData works; this is the harness reading
# the page, the product itself never reads back.
JS_CANVAS = r"""async (boxes) => {
  const c = document.querySelector('canvas[data-field]');
  const ctx = c.getContext('2d');
  const img = ctx.getImageData(0, 0, c.width, c.height);
  const digest = await crypto.subtle.digest('SHA-256', img.data);
  const hash = Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('');
  let inked = 0;
  for (let i = 3; i < img.data.length; i += 4) if (img.data[i]) inked++;
  const r0 = c.getBoundingClientRect(), sx = c.width / r0.width, sy = c.height / r0.height, inside = {};
  for (const [name, b] of Object.entries(boxes || {})) {
    if (!b) continue;
    const x0 = Math.max(0, Math.floor((b[0] - r0.left) * sx)), y0 = Math.max(0, Math.floor((b[1] - r0.top) * sy));
    const x1 = Math.min(c.width, Math.ceil((b[2] - r0.left) * sx)), y1 = Math.min(c.height, Math.ceil((b[3] - r0.top) * sy));
    let n = 0;
    if (x1 > x0 && y1 > y0) { const d = ctx.getImageData(x0, y0, x1 - x0, y1 - y0).data; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; }
    inside[name] = n;
  }
  return { hash, inked, total: c.width * c.height, inside, w: c.width, h: c.height };
}"""

JS_STATS = "() => window.OPPField && window.OPPField.page ? window.OPPField.page.stats() : null"

INIT_FLUSH = r"""(() => {
  const raf = window.requestAnimationFrame.bind(window);
  window.__ft = [];
  window.requestAnimationFrame = (cb) => raf((ts) => {
    const t0 = performance.now();
    cb(ts);
    const c = document.querySelector('canvas[data-field]');
    if (c && c.width) c.getContext('2d').getImageData(0, 0, 1, 1);
    window.__ft.push(performance.now() - t0);
  });
})();"""

INIT_INTERVALS = r"""(() => {
  window.__iv = []; let last = 0;
  const tick = (ts) => { if (last) window.__iv.push(ts - last); last = ts; requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
})();"""

JS_HIDE = r"""(hidden) => {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => hidden ? 'hidden' : 'visible' });
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event('visibilitychange'));
}"""


def pct(values: list[float], p: float) -> float:
    v = sorted(values)
    if not v:
        return float("nan")
    k = (len(v) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


# ---------------------------------------------------------------------------
# Browser session
# ---------------------------------------------------------------------------

class Session:
    def __init__(self, pw, base: str):
        self.base = base
        self.origin = base.rstrip("/")
        try:
            self.browser = pw.chromium.launch()
        except Exception as exc:   # the browser is a prerequisite: fail loudly
            raise SystemExit(f"shoot: Chromium did not start ({str(exc).splitlines()[0][:300]}). "
                             f"Install it with: {INSTALL_CMD}") from None
        self.version = self.browser.version

    def context(self, w: int, h: int, dpr: float = 1, **kw):
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr, **kw)
        ctx.__dict__["opp_third_party"] = []

        def guard(route):
            url = route.request.url
            if url.startswith(self.origin + "/") or url.startswith(("data:", "blob:", "about:")):
                route.continue_()
            else:
                ctx.__dict__["opp_third_party"].append(url)
                route.abort("blockedbyclient")

        ctx.route("**/*", guard)
        return ctx

    def open(self, ctx, path: str, ready: bool = True, settle_ms: int = 300):
        page = ctx.new_page()
        log = {"console_errors": [], "page_errors": [], "responses": []}
        page.on("console", lambda m: log["console_errors"].append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda e: log["page_errors"].append(str(e)[:300]))
        page.on("response", lambda r: log["responses"].append(r))
        page.goto(self.base + path, wait_until="load")
        if ready:
            page.wait_for_function("window.OPPField && window.OPPField.ready", timeout=15000)
            page.evaluate("window.OPPField.ready")
        page.wait_for_timeout(settle_ms)
        return page, log

    def requests(self, log) -> list[dict]:
        out = []
        for r in log["responses"]:
            try:
                size = len(r.body())
            except Exception:
                size = None
            out.append({"url": r.url.replace(self.origin, ""), "status": r.status, "type": r.request.resource_type,
                        "bytes": size})
        return out

    def close(self):
        self.browser.close()


def load_report(sess: Session, page, log, ctx, js: bool = True) -> dict:
    layout = page.evaluate(JS_LAYOUT)
    reqs = sess.requests(log)
    rep = {
        "console_errors": log["console_errors"] + log["page_errors"],
        "third_party": list(ctx.__dict__["opp_third_party"]),
        "requests": reqs,
        "weight": sum(r["bytes"] or 0 for r in reqs),
        "layout": layout,
        "contrast": page.evaluate(JS_CONTRAST),
        "style": page.evaluate(JS_STYLE),
        "cls": layout_shift(ctx, page),
    }
    if js:
        rep["fonts"] = page.evaluate(JS_FONTS)
        rep["stats"] = page.evaluate(JS_STATS)
    return rep


def layout_shift(ctx, page) -> dict:
    """Cumulative layout shift since navigation, from Chromium's performance timeline over CDP.

    CDP and not an in-page PerformanceObserver: with JavaScript disabled the page runs no timers
    or observer callbacks, while PerformanceTimeline.enable reports the buffered entries itself."""
    cdp = ctx.new_cdp_session(page)
    seen: list[dict] = []
    cdp.on("PerformanceTimeline.timelineEventAdded", lambda e: seen.append(e["event"]))
    cdp.send("PerformanceTimeline.enable", {"eventTypes": ["layout-shift"]})
    page.wait_for_timeout(250)
    cdp.detach()
    shifts = [{"value": e["layoutShiftDetails"]["value"], "input": e["layoutShiftDetails"]["hadRecentInput"],
               "t": e.get("time"), "sources": len(e["layoutShiftDetails"].get("sources", []))}
              for e in seen if e.get("type") == "layout-shift"]
    return {"cls": sum(x["value"] for x in shifts if not x["input"]), "shifts": shifts,
            "method": "CDP PerformanceTimeline layout-shift"}


def canvas(page, boxes=None) -> dict:
    return page.evaluate(JS_CANVAS, boxes or {})


def canvas_ax(ctx, page) -> dict:
    """The canvas in Chromium's accessibility tree: ignored, and absent from the full tree."""
    cdp = ctx.new_cdp_session(page)
    doc = cdp.send("DOM.getDocument", {"depth": -1})
    node = cdp.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": "canvas[data-field]"})
    backend = cdp.send("DOM.describeNode", {"nodeId": node["nodeId"]})["node"]["backendNodeId"]
    part = cdp.send("Accessibility.getPartialAXTree", {"backendNodeId": backend, "fetchRelatives": False})["nodes"]
    full = cdp.send("Accessibility.getFullAXTree")["nodes"]
    exposed = [n.get("role", {}).get("value") for n in full
               if n.get("backendDOMNodeId") == backend and not n.get("ignored")]
    cdp.detach()
    return {"ignored": [bool(n.get("ignored")) for n in part], "roles": [n.get("role", {}).get("value") for n in part],
            "exposed_in_full_tree": exposed}


def focus_rings(page, limit: int = 80) -> list[dict]:
    rings, seen = [], set()
    for _ in range(limit):
        page.keyboard.press("Tab")
        r = page.evaluate(JS_FOCUS)
        if r is None:
            continue
        key = r["idx"]
        if key in seen:   # focus came round to an element already visited
            break
        seen.add(key)
        rings.append(r)
    return rings


# ---------------------------------------------------------------------------
# check: every browser measurement for S2, S3 and tests/landing
# ---------------------------------------------------------------------------

def frame_time(sess: Session, variant: str, w: int = 1440, h: int = 900, dpr: float = 2,
               frames: int = 300, seed: int = 1) -> dict:
    """Per-frame work incl. raster (harness flush) and the late-frame share at the display rate.

    Live mode with a fixed seed, so both halves and repeated runs draw the same scene."""
    out = {"variant": variant, "viewport": [w, h], "dpr": dpr, "frames": frames, "seed": seed,
           "load_avg": list(os.getloadavg()), "cpus": os.cpu_count()}
    ctx = sess.context(w, h, dpr)
    ctx.add_init_script(INIT_FLUSH)
    page, _log = sess.open(ctx, f"?bg={variant}&seed={seed}", settle_ms=1000)
    before = page.evaluate(JS_STATS)
    page.evaluate("window.__ft = []")
    page.wait_for_function(f"window.__ft.length >= {frames}", timeout=60000)
    work = page.evaluate(f"window.__ft.slice(0, {frames})")
    after = page.evaluate(JS_STATS)
    ctx.close()
    out["work_ms"] = {"p50": pct(work, 0.5), "p95": pct(work, 0.95), "max": max(work), "mean": statistics.fmean(work)}
    out["work_samples"] = [round(v, 2) for v in work]
    out["particles"] = [before["particles"], after["particles"]]
    out["shed"] = [before["shed"], after["shed"]]
    ctx = sess.context(w, h, dpr)
    ctx.add_init_script(INIT_INTERVALS)
    page, _log = sess.open(ctx, f"?bg={variant}&seed={seed}", settle_ms=1000)
    page.evaluate("window.__iv = []")
    page.wait_for_function(f"window.__iv.length >= {frames}", timeout=60000)
    iv = page.evaluate(f"window.__iv.slice(0, {frames})")
    after2 = page.evaluate(JS_STATS)
    ctx.close()
    med = statistics.median(iv)
    out["interval_ms"] = {"median": med, "p95": pct(iv, 0.95), "max": max(iv),
                          "late_share": sum(1 for v in iv if v > 1.5 * med) / len(iv)}
    out["interval_samples"] = [round(v, 2) for v in iv]
    out["interval_shed"] = after2["shed"]
    out["pass"] = (out["work_ms"]["p95"] < FRAME_BUDGET_MS and out["interval_ms"]["late_share"] <= 0.05
                   and after["shed"] == 0 and after2["shed"] == 0)
    return out


def progress(step: str, t_start: float) -> None:
    print(f"shoot: {time.monotonic() - t_start:6.1f} s  {step}", file=sys.stderr, flush=True)


def check(sites: dict[str, Path], dst: Path) -> dict:
    from playwright.sync_api import sync_playwright  # noqa: PLC0415
    res: dict = {"playwright": PLAYWRIGHT_PIN, "machine": platform.machine(), "system": platform.platform(),
                 "viewports": VIEWPORTS, "variants": VARIANTS}
    field_js = (sites["rich"] / "assets" / "field.js").read_bytes()
    res["script"] = {"bytes": len(field_js), "gzip6": len(gzip.compress(field_js, compresslevel=6, mtime=0)),
                     "gzip9": len(gzip.compress(field_js, compresslevel=9, mtime=0))}
    t_start = time.monotonic()
    with sync_playwright() as pw, serve(sites["rich"]) as base:
        sess = Session(pw, base)
        res["browser"] = sess.version

        # Every variant at every viewport: load, layout, contrast, styles, weight, animation.
        progress("loads", t_start)
        shots = dst.parent / "shots"
        shots.mkdir(parents=True, exist_ok=True)
        loads = {}
        for v in VARIANTS:
            for (w, h) in VIEWPORTS:
                ctx = sess.context(w, h)
                page, log = sess.open(ctx, f"?bg={v}")
                rep = load_report(sess, page, log, ctx)
                boxes = rep["layout"]["boxes"]
                c0 = canvas(page, boxes)
                page.wait_for_timeout(700)
                c1 = canvas(page, boxes)
                rep["animates"] = {"hash0": c0["hash"], "hash1": c1["hash"], "inked": [c0["inked"], c1["inked"]],
                                   "inside": [c0["inside"], c1["inside"]]}
                rep["stats_after"] = page.evaluate(JS_STATS)
                shot = shots / f"{v}-{w}x{h}.png"
                page.screenshot(path=str(shot))
                rep["screenshot"] = str(shot)
                if v == "orbits":
                    rep["focus"] = focus_rings(page)
                    rep["ax"] = canvas_ax(ctx, page)
                loads[f"{v}|{w}x{h}"] = rep
                ctx.close()
        res["loads"] = loads

        # JavaScript off: the page is complete.
        progress("jsoff", t_start)
        jsoff = {}
        for (w, h) in VIEWPORTS:
            ctx = sess.context(w, h, java_script_enabled=False)
            page, log = sess.open(ctx, "", ready=False)
            jsoff[f"{w}x{h}"] = load_report(sess, page, log, ctx, js=False)
            ctx.close()
        res["jsoff"] = jsoff

        # Deterministic frames: same seed and freeze give identical pixels, on a slowed CPU too.
        progress("freeze", t_start)
        freeze = {}
        ctx = sess.context(1440, 900)
        for key, path in (("orbits_s7_f600", "?bg=orbits&seed=7&freeze=600"),
                          ("orbits_s7_f600_again", "?bg=orbits&seed=7&freeze=600"),
                          ("orbits_s8_f600", "?bg=orbits&seed=8&freeze=600"),
                          ("default_s7_f600", "?seed=7&freeze=600"),
                          ("tracks_s7_f600", "?bg=tracks&seed=7&freeze=600"),
                          ("lensing_s7_f600", "?bg=lensing&seed=7&freeze=600"),
                          ("unknown_s7_f600", "?bg=nebula&seed=7&freeze=600"),
                          ("proto_s7_f600", "?bg=__proto__&seed=7&freeze=600"),
                          ("ctor_s7_f600", "?bg=constructor&seed=7&freeze=600")):
            page, log = sess.open(ctx, path)
            boxes = page.evaluate(JS_LAYOUT)["boxes"]
            freeze[key] = {**canvas(page, boxes), "stats": page.evaluate(JS_STATS),
                           "errors": log["console_errors"] + log["page_errors"]}
            page.wait_for_timeout(400)
            freeze[key]["hash_later"] = canvas(page)["hash"]
            page.close()
        ctx.close()
        ctx = sess.context(1440, 900)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 6})
        page.goto(base + "?bg=orbits&seed=7&freeze=600", wait_until="load")
        page.wait_for_function("window.OPPField && window.OPPField.ready", timeout=30000)
        page.evaluate("window.OPPField.ready")
        freeze["orbits_s7_f600_cpu6"] = {**canvas(page), "stats": page.evaluate(JS_STATS)}
        ctx.close()
        # The calm zone at several frames, every variant.
        progress("calm zone", t_start)
        calm = {}
        for v in VARIANTS:
            for f in (60, 300, 900, 2400):
                for (w, h) in VIEWPORTS:
                    ctx = sess.context(w, h)
                    page, _log = sess.open(ctx, f"?bg={v}&seed=3&freeze={f}", settle_ms=50)
                    boxes = page.evaluate(JS_LAYOUT)["boxes"]
                    calm[f"{v}|f{f}|{w}x{h}"] = canvas(page, boxes)["inside"]
                    ctx.close()
        res["freeze"] = freeze
        res["calm_frozen"] = calm

        # The pointer over the hero text (the pointer is a mass), live, every variant.
        progress("pointer", t_start)
        pointer = {}
        for v in VARIANTS:
            ctx = sess.context(1440, 900)
            page, _log = sess.open(ctx, f"?bg={v}")
            boxes = page.evaluate(JS_LAYOUT)["boxes"]
            hx, hy = (boxes["h1"][0] + boxes["h1"][2]) / 2, (boxes["h1"][1] + boxes["h1"][3]) / 2
            page.mouse.move(hx, hy)
            samples = []
            for _ in range(6):
                page.wait_for_timeout(300)
                samples.append(canvas(page, boxes)["inside"])
            pointer[v] = {"samples": samples, "pointer_set": page.evaluate("!!(window.OPPField.sim && window.OPPField.sim.pointer)")}
            ctx.close()
        res["calm_pointer"] = pointer

        # Reduced motion: one still, seeded frame that pointer moves and clicks do not change.
        progress("reduced motion", t_start)
        reduced = {}
        for v in VARIANTS + [None]:
            for attempt in (1, 2):
                ctx = sess.context(1440, 900, reduced_motion="reduce")
                page, log = sess.open(ctx, f"?bg={v}" if v else "")
                c0 = canvas(page)
                s0 = page.evaluate(JS_STATS)
                hero = page.evaluate(JS_LAYOUT)["hero"]
                page.mouse.move(hero[2] - 200, (hero[1] + hero[3]) / 2)
                page.mouse.click(hero[2] - 180, (hero[1] + hero[3]) / 2 + 20)
                page.mouse.move(hero[2] - 400, hero[1] + 120, steps=8)
                page.wait_for_timeout(900)
                c1 = canvas(page)
                reduced[f"{v or 'default'}|{attempt}"] = {
                    "hash0": c0["hash"], "hash1": c1["hash"], "inked": c0["inked"], "stats0": s0,
                    "stats1": page.evaluate(JS_STATS), "errors": log["console_errors"] + log["page_errors"]}
                ctx.close()
        res["reduced"] = reduced

        # Device pixel ratio cap, and particle count per area.
        progress("dpr", t_start)
        dpr = {}
        for d in (1, 2, 3):
            ctx = sess.context(1440, 900, d)
            page, _log = sess.open(ctx, "")
            lay = page.evaluate(JS_LAYOUT)
            dpr[str(d)] = {"canvas": lay["canvas"], "stats": page.evaluate(JS_STATS)}
            ctx.close()
        res["dpr"] = dpr

        # Pausing: off-screen (scrolled away) and hidden (Page Visibility API).
        progress("pause", t_start)
        pause = {}
        ctx = sess.context(1440, 900)
        page, _log = sess.open(ctx, "")
        f0 = page.evaluate(JS_STATS)["frames"]
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(500)
        s1 = page.evaluate(JS_STATS)
        page.wait_for_timeout(1000)
        s2 = page.evaluate(JS_STATS)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        s3 = page.evaluate(JS_STATS)
        pause["offscreen"] = {"frames": [f0, s1["frames"], s2["frames"], s3["frames"]],
                              "running": [s1["running"], s2["running"], s3["running"]]}
        # Headless Chromium keeps every page visible (window minimise and background tabs were
        # tried), so the hidden state is emulated through the Page Visibility API itself.
        page.wait_for_timeout(300)
        f0 = page.evaluate(JS_STATS)["frames"]
        raf_alive = page.evaluate("() => new Promise((r) => { let n = 0; const t = () => { n++; if (n < 5) requestAnimationFrame(t); else r(n); }; requestAnimationFrame(t); })")
        page.evaluate(JS_HIDE, True)
        page.wait_for_timeout(300)
        s1 = page.evaluate(JS_STATS)
        page.wait_for_timeout(1000)
        s2 = page.evaluate(JS_STATS)
        browser_raf = page.evaluate("() => new Promise((r) => { let n = 0; const t = () => { n++; if (n < 5) requestAnimationFrame(t); else r(n); }; requestAnimationFrame(t); })")
        page.evaluate(JS_HIDE, False)
        page.wait_for_timeout(700)
        s3 = page.evaluate(JS_STATS)
        pause["hidden"] = {"frames": [f0, s1["frames"], s2["frames"], s3["frames"]],
                           "running": [s1["running"], s2["running"], s3["running"]],
                           "browser_raf_while_hidden": browser_raf, "raf_before": raf_alive,
                           "method": "document.visibilityState and document.hidden overridden, visibilitychange dispatched"}
        ctx.close()
        res["pause"] = pause

        # Load shedding: CPU throttling pushes frames over budget.
        progress("shedding", t_start)
        ctx = sess.context(1440, 900, 2)
        page, _log = sess.open(ctx, "", settle_ms=1500)
        s0 = page.evaluate(JS_STATS)
        cdp = ctx.new_cdp_session(page)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 10})
        page.wait_for_timeout(9000)
        s1 = page.evaluate(JS_STATS)
        cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
        ctx.close()
        res["shed"] = {"before": s0, "after": s1, "rate": 10}

        # Copy control (clipboard) and pointer events through the canvas.
        progress("copy", t_start)
        ctx = sess.context(1440, 900)
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=sess.origin)
        page, log = sess.open(ctx, "")
        btn = page.locator("[data-copy]").bounding_box()
        line = page.locator("[data-agent-line]").inner_text().strip()
        hit_copy = page.evaluate("([x, y]) => { const e = document.elementFromPoint(x, y); return e ? e.matches('[data-copy]') : false; }",
                                 [btn["x"] + btn["width"] / 2, btn["y"] + btn["height"] / 2])
        page.mouse.click(btn["x"] + btn["width"] / 2, btn["y"] + btn["height"] / 2)
        page.wait_for_timeout(200)
        clip = page.evaluate("navigator.clipboard.readText()")
        label = page.locator("[data-copy]").inner_text()
        link = page.locator("#hero a").first.bounding_box()
        hit_link = page.evaluate("([x, y]) => { const e = document.elementFromPoint(x, y); return e ? !!e.closest('a') : false; }",
                                 [link["x"] + link["width"] / 2, link["y"] + link["height"] / 2])
        h1 = page.locator("#hero h1").bounding_box()
        page.mouse.click(10, 10)
        page.mouse.move(h1["x"] + 2, h1["y"] + h1["height"] / 4)
        page.mouse.down()
        page.mouse.move(h1["x"] + h1["width"] - 4, h1["y"] + h1["height"] / 4, steps=10)
        page.mouse.up()
        selected = page.evaluate("window.getSelection().toString()")
        canvas_hit = page.evaluate("([x, y]) => document.elementFromPoint(x, y).tagName", [h1["x"] + 4, h1["y"] + 4])
        res["copy"] = {"clipboard": clip, "agent_line": line, "label_after": label, "hit_copy": hit_copy,
                       "hit_link": hit_link, "selected": selected, "h1_hit": canvas_hit,
                       "errors": log["console_errors"] + log["page_errors"]}
        ctx.close()

        # A click (mouse) and a tap (touch) each send a ripple centred on the point.
        progress("click", t_start)
        click = {}
        for kind, (w, h), kw in (("mouse", (1440, 900), {}), ("touch", (390, 844), {"has_touch": True, "is_mobile": True})):
            ctx = sess.context(w, h, **kw)
            page, _log = sess.open(ctx, "")
            hero = page.evaluate(JS_LAYOUT)["hero"]
            px, py = (hero[2] - 120, hero[3] - 90) if kind == "mouse" else (w / 2, hero[3] - 60)
            n0 = page.evaluate("window.OPPField.sim.ripples.length")
            if kind == "mouse":
                page.mouse.click(px, py)
            else:
                page.touchscreen.tap(px, py)
            page.wait_for_timeout(60)
            info = page.evaluate("""([px, py]) => { const s = window.OPPField.sim, c = window.OPPField.page.canvas.getBoundingClientRect();
                return { ripples: s.ripples.map((r) => ({ x: r.x + c.left, y: r.y + c.top, a: r.a })), t: s.t }; }""", [px, py])
            page.wait_for_timeout(700)
            ring = page.evaluate("""([px, py]) => {
                const F = window.OPPField, s = F.sim, cv = F.page.canvas, b = cv.getBoundingClientRect();
                const off = document.createElement('canvas'); off.width = cv.width; off.height = cv.height;
                const ctx = off.getContext('2d'), sc = cv.width / b.width;
                s.render(ctx, sc, { grid: false, particles: false, tracks: false });
                const mine = s.ripples.filter((q) => Math.abs(q.x + b.left - px) < 1 && Math.abs(q.y + b.top - py) < 1);
                const r = mine.length ? F.constants.RIP_C * (s.t - mine[0].t0) : 0;
                const d = ctx.getImageData(0, 0, off.width, off.height).data; let near = 0, far = 0;
                for (let y = 0; y < off.height; y += 2) for (let x = 0; x < off.width; x += 2) {
                  if (!d[(y * off.width + x) * 4 + 3]) continue;
                  const dist = Math.hypot(x / sc + b.left - px, y / sc + b.top - py);
                  if (Math.abs(dist - r) < 70) near++; else far++; }
                return { radius: r, near, far, frames: F.page.stats().frames, at_point: mine.length };
            }""", [px, py])
            click[kind] = {"point": [px, py], "before": n0, **info, "ring": ring}
            ctx.close()
        res["click"] = click

        # Simulation probes: the functions the renderer itself uses.
        progress("sim", t_start)
        ctx = sess.context(1440, 900)
        page, _log = sess.open(ctx, "?seed=5&freeze=10")
        res["sim"] = page.evaluate(JS_SIM)
        ctx.close()

        # Frame time per variant at 1440x900, DPR 2.
        progress("frame time", t_start)
        res["frame_time"] = {v: frame_time(sess, v) for v in VARIANTS}
        sess.close()

    if "empty" in sites:
        progress("empty site", t_start)
        with sync_playwright() as pw, serve(sites["empty"]) as base:
            sess = Session(pw, base)
            empty = {}
            for (w, h) in VIEWPORTS:
                for js in (True, False):
                    ctx = sess.context(w, h, java_script_enabled=js)
                    page, log = sess.open(ctx, "", ready=js)
                    empty[f"{w}x{h}|{'js' if js else 'nojs'}"] = load_report(sess, page, log, ctx, js=js)
                    ctx.close()
            res["empty"] = empty
            sess.close()
    res["seconds"] = round(time.monotonic() - t_start, 1)
    return res


JS_SIM = r"""() => {
  const F = window.OPPField, C = F.constants, out = { constants: C, variants: F.variants, default: F.defaultVariant };
  const W = 1440, H = 768, calm = [[160, 90, 820, 560]];
  out.mass_counts = {};
  for (const v of F.variants) {
    const c = [];
    for (let s = 0; s < 300; s++) c.push(F.create({ w: W, h: H, seed: s, variant: v, calm }).masses.length);
    for (let s = 0; s < 100; s++) c.push(F.create({ w: 390, h: 760, seed: s, variant: v, calm: [[20, 40, 370, 430]] }).masses.length);
    out.mass_counts[v] = c;
  }
  // Force law: sampled acceleration around one fixed mass, and two masses superposed.
  const g = F.create({ w: 1000, h: 800, seed: 3, variant: 'orbits', masses: [{ x: 500, y: 400, gm: 2e5 }], particles: 0 });
  const g2 = F.create({ w: 1000, h: 800, seed: 3, variant: 'orbits', masses: [{ x: 300, y: 400, gm: 2e5 }, { x: 700, y: 300, gm: 1.2e5 }], particles: 0 });
  out.gravity = { mass: [500, 400, 2e5], soft: g.params.soft * g.scale, samples: [], pair: { masses: [[300, 400, 2e5], [700, 300, 1.2e5]], samples: [] } };
  for (const r of [1, 3, 6, 9, 11, 15, 25, 50, 100, 200, 400]) for (const th of [0, 1.1, 2.7, 4.4]) {
    const x = 500 + r * Math.cos(th), y = 400 + r * Math.sin(th), a = g.accel(x, y); out.gravity.samples.push([x, y, a[0], a[1]]);
  }
  for (const [x, y] of [[100, 100], [500, 350], [650, 500], [900, 700], [320, 410]]) { const a = g2.accel(x, y); out.gravity.pair.samples.push([x, y, a[0], a[1]]); }
  // A trajectory: one particle around one fixed mass, every step.
  const tj = F.create({ w: 1000, h: 800, seed: 4, variant: 'orbits', masses: [{ x: 500, y: 400, gm: 2e5 }], particles: 1 });
  tj.nextPair = 1e12;
  const p = tj.particles[0]; p.x = 640; p.y = 400; p.vx = 0; p.vy = Math.sqrt(2e5 / 140) * 0.92;
  const traj = [];
  for (let i = 0; i < 900 && tj.particles[0] === p; i++) { traj.push([p.x, p.y]); tj.step(); }
  out.trajectory = { mass: [500, 400, 2e5], dt: C.DT, points: traj };
  // Orbits, flybys and captures: positions of every particle every 3 steps for 90 s.
  const run = (variant, seed, steps, every) => {
    const s = F.create({ w: W, h: H, seed, variant, calm });
    const tracks = {}, masses = [], parents = new Set(), core = s.params.core * s.scale;
    for (let n = 0; n <= steps; n++) {
      if (n % every === 0) {
        const t = n / every;
        masses.push(s.masses.map((m) => [Math.round(m.x * 100) / 100, Math.round(m.y * 100) / 100]));
        for (const q of s.particles) {
          let tr = tracks[q.id]; if (!tr) tr = tracks[q.id] = { first: t, pts: [] };
          tr.pts.push(Math.round(q.x * 100) / 100, Math.round(q.y * 100) / 100); tr.last = t;
        }
      }
      for (const k of s.tracks) parents.add(k.parent);
      s.step();
    }
    return { variant, seed, steps, every, dt: C.DT, w: W, h: H, core, gm: s.masses.map((m) => m.gm), masses, tracks, pair_parents: Array.from(parents),
             end: Math.floor(steps / every) };
  };
  out.orbits = run('orbits', 11, 5400, 3);
  // Pair events: every track's points, charge and lifetime, with the parent's last position.
  const pr = F.create({ w: W, h: H, seed: 21, variant: 'tracks', calm });
  const seenTracks = new Map(), lastPos = {};
  for (let n = 0; n < 3600; n++) {
    for (const q of pr.particles) lastPos[q.id] = [q.x, q.y, n];
    pr.step();
    for (const k of pr.tracks) {
      let rec = seenTracks.get(k); if (!rec) { rec = { parent: k.parent, q: k.q, x0: k.x0, y0: k.y0, born: n + 1, alpha: [] }; seenTracks.set(k, rec); }
      rec.last = n + 1; rec.pts = k.pts.slice(); rec.age = k.age; rec.alpha.push(F.trackAlpha(k.age));
    }
  }
  const alive = new Set(pr.particles.map((q) => q.id));
  out.pairs = { life: C.PAIR_LIFE, dt: C.DT, end: 3600, tracks: Array.from(seenTracks.values()).map((r) => ({ ...r, alpha: r.alpha.filter((_, i) => i % 6 === 0) })),
                parent_last: Object.fromEntries(Array.from(new Set(Array.from(seenTracks.values()).map((r) => r.parent))).map((id) => [id, lastPos[id] || null])),
                parents_alive_at_end: Array.from(new Set(Array.from(seenTracks.values()).map((r) => r.parent))).filter((id) => alive.has(id)),
                pair_count: pr.pairs, alpha_at_life: F.trackAlpha(C.PAIR_LIFE) };
  // Trail alpha against age in steps.
  out.trail_alpha = []; for (let a = 0; a <= C.TRAIL_STEPS + 12; a++) out.trail_alpha.push(F.trailAlpha(a));
  out.track_alpha = []; for (let a = 0; a <= C.PAIR_LIFE + 0.2; a += 0.05) out.track_alpha.push([a, F.trackAlpha(a)]);
  // Lensing grid around one mass.
  const ls = F.create({ w: 2000, h: 2000, seed: 2, variant: 'lensing', masses: [{ x: 1000, y: 1000, gm: 2.2e5 }], particles: 0 });
  out.lens = { mass: [1000, 1000], E: ls.masses[0].E, samples: [] };
  for (const r of [0.5, 2, 5, 10, 20, 35, 50, 80, 120, 180, 260, 400, 600, 900]) for (const th of [0, 0.8, 2.2, 3.9, 5.5]) {
    const x = 1000 + r * Math.cos(th), y = 1000 + r * Math.sin(th), q = ls.lens(x, y); out.lens.samples.push([x, y, q[0], q[1]]);
  }
  // Ripples: one, then two overlapping.
  const rp = F.create({ w: 1200, h: 800, seed: 9, variant: 'orbits', masses: [{ x: 1150, y: 750, gm: 1e5 }], particles: 0 });
  rp.nextPair = 1e12; rp.addRipple(400, 400, 1);
  out.ripple = { series: [], circle: [] };
  for (let n = 0; n < 400; n++) { rp.step(); if (n % 20 === 0 && rp.ripples.length) out.ripple.series.push([rp.t, rp.rippleRadius(0), rp.rippleAmp(0)]); }
  const rr = rp.rippleRadius(0);
  for (const dd of [-20, -8, 0, 8, 20]) { const row = []; for (let k = 0; k < 16; k++) { const th = k * Math.PI / 8; row.push(rp.rippleField(400 + (rr + dd) * Math.cos(th), 400 + (rr + dd) * Math.sin(th))); } out.ripple.circle.push([dd, row]); }
  const two = F.create({ w: 1200, h: 800, seed: 9, variant: 'orbits', masses: [{ x: 1150, y: 750, gm: 1e5 }], particles: 0 });
  two.nextPair = 1e12; two.addRipple(450, 400, 1); two.addRipple(650, 400, 1);
  for (let n = 0; n < 150; n++) two.step();
  out.superposition = { samples: [] };
  for (let y = 200; y <= 600; y += 7) for (let x = 400; x <= 700; x += 7) {
    const w0 = two.rippleWave(0, x, y), w1 = two.rippleWave(1, x, y);
    if (Math.abs(w0) > 0.02 || Math.abs(w1) > 0.02) out.superposition.samples.push([x, y, w0, w1, two.rippleField(x, y)]);
  }
  // Rendered ripples: two together against each alone, on a ripple-only layer.
  const cells = (sim) => { const cv = document.createElement('canvas'); cv.width = 1200; cv.height = 800; const ctx = cv.getContext('2d');
    sim.render(ctx, 1, { grid: false, particles: false, tracks: false }); const d = ctx.getImageData(0, 0, 1200, 800).data, on = new Set();
    for (let i = 3; i < d.length; i += 4) if (d[i]) on.add((i - 3) / 4); return on; };
  const mk = (pts) => { const s = F.create({ w: 1200, h: 800, seed: 9, variant: 'orbits', masses: [{ x: 1150, y: 750, gm: 1e5 }], particles: 0 }); s.nextPair = 1e12;
    for (const [x, y] of pts) s.addRipple(x, y, 1); for (let n = 0; n < 150; n++) s.step(); return s; };
  const both = cells(mk([[450, 400], [650, 400]])), a0 = cells(mk([[450, 400]])), a1 = cells(mk([[650, 400]]));
  let onlyBoth = 0, droppedInBoth = 0, overlapA = 0;
  for (const k of both) if (!a0.has(k) && !a1.has(k)) onlyBoth++;
  for (const k of a0) if (a1.has(k)) overlapA++;
  for (const k of a0) if (!both.has(k)) droppedInBoth++;
  out.superposition.render = { both: both.size, alone0: a0.size, alone1: a1.size, only_in_both: onlyBoth, dropped_in_both: droppedInBoth };
  // The pointer is a mass: the same seed with and without it.
  const P = [1100, 420];
  const A = F.create({ w: W, h: H, seed: 31, variant: 'orbits', calm: [] }), B = F.create({ w: W, h: H, seed: 31, variant: 'orbits', calm: [] });
  A.nextPair = B.nextPair = 1e12;
  B.pointer = { x: P[0], y: P[1], gm: B.masses[0].gm * 0.9, soft: 34 * B.scale };
  const near = {}; for (const q of A.particles) { const d = Math.hypot(q.x - P[0], q.y - P[1]); if (d < 220) near[q.id] = d; }
  for (let n = 0; n < 90; n++) { A.step(); B.step(); }
  const pos = (s) => Object.fromEntries(s.particles.map((q) => [q.id, [q.x, q.y]]));
  const pa = pos(A), pb = pos(B), cmp = [];
  for (const id of Object.keys(near)) if (pa[id] && pb[id]) cmp.push([Number(id), near[id], Math.hypot(pa[id][0] - P[0], pa[id][1] - P[1]), Math.hypot(pb[id][0] - P[0], pb[id][1] - P[1])]);
  out.pointer = { point: P, compare: cmp };
  // Layers: masses alone draw nothing; the grid alone leaves the lens hole empty; colours per layer.
  const L = F.create({ w: 900, h: 600, seed: 12, variant: 'orbits', calm: [] });
  for (let n = 0; n < 400; n++) L.step();
  const layer = (opts) => { const cv = document.createElement('canvas'); cv.width = 900; cv.height = 600; const ctx = cv.getContext('2d');
    L.render(ctx, 1, opts); const d = ctx.getImageData(0, 0, 900, 600).data; let inked = 0, colours = {}; const holes = L.masses.map(() => 0);
    for (let i = 0; i < d.length; i += 4) { if (!d[i + 3]) continue; inked++; if (d[i + 3] >= 128) { const k = d[i] + ',' + d[i + 1] + ',' + d[i + 2]; colours[k] = (colours[k] || 0) + 1; }
      const x = (i / 4) % 900, y = Math.floor(i / 4 / 900);
      L.masses.forEach((m, j) => { if (Math.hypot(x + 0.5 - m.x, y + 0.5 - m.y) < m.E * 0.5) holes[j]++; }); }
    return { inked, colours, holes }; };
  out.layers = { masses: L.masses.map((m) => [m.x, m.y, m.E]), none: layer({ grid: false, ripples: false, particles: false, tracks: false }),
                 grid: layer({ ripples: false, particles: false, tracks: false }), particles: layer({ grid: false, ripples: false, tracks: false }) };
  const T = F.create({ w: 900, h: 600, seed: 12, variant: 'tracks', calm: [] });
  for (let n = 0; n < 1200 && T.tracks.length === 0; n++) T.step();
  for (let n = 0; n < 30; n++) T.step();
  const cvT = document.createElement('canvas'); cvT.width = 900; cvT.height = 600; const ctT = cvT.getContext('2d');
  T.render(ctT, 1, { grid: false, ripples: false, particles: false });
  const dT = ctT.getImageData(0, 0, 900, 600).data, colT = {};
  for (let i = 0; i < dT.length; i += 4) if (dT[i + 3] >= 128) { const k = dT[i] + ',' + dT[i + 1] + ',' + dT[i + 2]; colT[k] = (colT[k] || 0) + 1; }
  out.layers.tracks = { colours: colT, count: T.tracks.length };
  return out;
}"""


# ---------------------------------------------------------------------------
# evidence: screenshots, recordings and numbers for the design critic
# ---------------------------------------------------------------------------

def source_state() -> dict:
    """The commit the evidence was taken from, and whether the landing's files differed from it."""
    def git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    paths = ["site", "tools/build_site.py", "tools/dev/shoot.py"]
    return {"commit": git("rev-parse", "HEAD") or None,
            "uncommitted_changes_in": [line[3:] for line in git("status", "--porcelain", "--", *paths).splitlines()]}


def evidence(site: Path, out: Path, frames: int = 6, gap_ms: int = 450) -> dict:
    from playwright.sync_api import sync_playwright  # noqa: PLC0415
    summary: dict = {"command": "uv run tools/dev/shoot.py evidence", "source": source_state(),
                     "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "playwright": PLAYWRIGHT_PIN, "machine": platform.machine(), "install": INSTALL_CMD,
                     "fixture": "tests/site fixture index (synthetic data, not real problems)", "variants": {}}
    field_js = (site / "assets" / "field.js").read_bytes()
    summary["script_gzip6_bytes"] = len(gzip.compress(field_js, compresslevel=6, mtime=0))
    with sync_playwright() as pw, serve(site) as base:
        sess = Session(pw, base)
        summary["browser"] = sess.version
        for v in VARIANTS:
            vdir = out / v
            if vdir.exists():
                shutil.rmtree(vdir)
            vdir.mkdir(parents=True)
            summary["variants"][v] = {}
            for (w, h) in VIEWPORTS:
                name = f"{w}x{h}"
                ctx = sess.context(w, h)
                page, log = sess.open(ctx, f"?bg={v}", settle_ms=2500)
                rep = load_report(sess, page, log, ctx)
                hero = rep["layout"]["hero"]
                clip = {"x": 0, "y": max(0, hero[1]), "width": w, "height": min(h, hero[3]) - max(0, hero[1])}
                recs = []
                for i in range(frames):
                    path = vdir / f"{name}-rec-{i:02d}.png"
                    page.screenshot(path=str(path), clip=clip)
                    recs.append(path.relative_to(REPO).as_posix())
                    page.wait_for_timeout(gap_ms)
                shot = vdir / f"{name}.png"
                page.screenshot(path=str(shot), full_page=True)
                fails = [c for c in rep["contrast"] if c["ratio"] < c["need"]]
                metrics = {
                    "variant": v, "viewport": [w, h], "url": f"/?bg={v}",
                    "console_errors": rep["console_errors"], "third_party_requests": rep["third_party"],
                    "page_weight_bytes": rep["weight"], "requests": rep["requests"],
                    "contrast": {"texts": len(rep["contrast"]), "failures": fails,
                                 "min_ratio": min((c["ratio"] for c in rep["contrast"]), default=None)},
                    "cls": rep["cls"]["cls"], "field": page.evaluate(JS_STATS),
                    "screenshot": shot.relative_to(REPO).as_posix(), "recording": recs, "recording_gap_ms": gap_ms,
                }
                ctx.close()
                if (w, h) == (1440, 900):
                    ft = frame_time(sess, v)
                    metrics["frame_time"] = ft
                (vdir / f"{name}.json").write_text(json.dumps(metrics, indent=1) + "\n", encoding="utf-8")
                summary["variants"][v][name] = {
                    "screenshot": metrics["screenshot"], "recording": recs[0].rsplit("-rec-", 1)[0] + "-rec-NN.png",
                    "page_weight_bytes": metrics["page_weight_bytes"], "console_errors": len(metrics["console_errors"]),
                    "third_party_requests": len(metrics["third_party_requests"]),
                    "contrast_failures": len(fails), "min_contrast": metrics["contrast"]["min_ratio"], "cls": metrics["cls"],
                    "particles": metrics["field"]["particles"],
                    **({"frame_work_p95_ms": round(metrics["frame_time"]["work_ms"]["p95"], 2),
                        "frame_work_p50_ms": round(metrics["frame_time"]["work_ms"]["p50"], 2),
                        "late_frame_share": round(metrics["frame_time"]["interval_ms"]["late_share"], 4),
                        "frame_time_pass": metrics["frame_time"]["pass"],
                        "load_avg_during_frame_time": [round(x, 2) for x in metrics["frame_time"]["load_avg"]],
                        "cpus": metrics["frame_time"]["cpus"]} if "frame_time" in metrics else {}),
                }
        sess.close()
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Landing screenshots and measurements in headless Chromium.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evidence", help="screenshots, recordings and numbers per variant and viewport")
    e.add_argument("--out", type=Path, default=REPO / "docs" / "build" / "evidence" / "landing")
    e.add_argument("--site", type=Path, help="a built site (default: build the fixture site)")
    c = sub.add_parser("check", help="every browser measurement for S2, S3 and tests/landing, as JSON")
    c.add_argument("--json", type=Path, required=True)
    c.add_argument("--site", action="append", default=[], help="NAME=DIR, NAME in rich, empty")
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="opp-shoot-") as tmp:
        if a.cmd == "evidence":
            site = a.site or build_rich_site(Path(tmp))
            summary = evidence(site, a.out)
            for v, per in summary["variants"].items():
                for vp, m in per.items():
                    print(f"{v:8s} {vp:9s} weight={m['page_weight_bytes']}B errors={m['console_errors']} "
                          f"third-party={m['third_party_requests']} contrast-fail={m['contrast_failures']} cls={m['cls']:.4f}"
                          + (f" work-p95={m['frame_work_p95_ms']}ms late={m['late_frame_share']}" if "frame_work_p95_ms" in m else ""))
            print(f"shoot: wrote {a.out}")
            return 0
        sites = {}
        for item in a.site:
            name, _, path = item.partition("=")
            if name not in ("rich", "empty") or not path:
                print(f"shoot: --site wants rich=DIR or empty=DIR, got {item[:80]!r}", file=sys.stderr)
                return 2
            sites[name] = Path(path)
        if "rich" not in sites:
            sites["rich"] = build_rich_site(Path(tmp))
        res = check(sites, a.json)
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(res) + "\n", encoding="utf-8")
        print(f"shoot: measured in {res['seconds']} s, wrote {a.json}")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"shoot: {type(exc).__name__}: {str(exc)[:500]}", file=sys.stderr)
        sys.exit(2)
