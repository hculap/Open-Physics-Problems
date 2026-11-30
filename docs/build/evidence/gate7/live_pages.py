"""PRD launch gate 7 on the live site: every published page has an external source link and a
"Report an error" link; drafts have no page and are listed, labelled, on /drafts/.
Usage: python3 live_pages.py <site base URL>. Reads only public pages."""
import json, re, sys, urllib.error, urllib.parse, urllib.request

base = sys.argv[1].rstrip("/") + "/"
host = urllib.parse.urlparse(base).netloc

def get(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""

_, raw = get(base + "problems.json"); idx = json.loads(raw)
print("problems.json main_sha", idx["main_sha"], "counts", idx["counts"])
pages = [("instance", p["url"]) for p in idx["problems"]]
pages += [("family", base + f"p/{f}/") for f in sorted({p["family"] for p in idx["problems"]})]
pages += [("catalog", c["url"]) for c in idx["catalog"]]
bad = 0
for kind, url in pages:
    code, html = get(url)
    hrefs = re.findall(r'<a [^>]*href="(https?://[^"]+)"', html)
    external = [h for h in hrefs if urllib.parse.urlparse(h).netloc not in (host,)
                and "/issues/new" not in h and not h.startswith("https://github.com/hculap/")]
    report = re.search(r'<a [^>]*href="https://github\.com/hculap/Open-Physics-Problems/issues/new[^"]*"[^>]*>\s*Report an error', html)
    label = "Not reviewed by a person" in html
    ok = code == 200 and external and report and label
    bad += not ok
    print(f"{'ok ' if ok else 'BAD'} {kind:8} {code} external={len(external)} report={bool(report)} label={label} {url}")
for draft in ("kochen-specker-3d-minimum", "physlib-restricted-lorentz-group-connected"):
    code, _ = get(base + f"catalog/{draft}/")
    print(f"{'ok ' if code == 404 else 'BAD'} draft    {code} no public page catalog/{draft}/"); bad += code != 404
code, html = get(base + "drafts/")
for draft in ("kochen-specker-3d-minimum", "physlib-restricted-lorentz-group-connected"):
    listed = draft in html
    print(f"{'ok ' if listed else 'BAD'} drafts/  {code} lists {draft}"); bad += not listed
print(f"{len(pages)} published pages checked; {bad} problem(s)")
sys.exit(1 if bad else 0)
