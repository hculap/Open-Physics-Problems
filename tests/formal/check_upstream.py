# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2"]
# ///
"""Re-check formal/SHORTLIST.yaml against Physlib itself at the pinned revision.

For every entry: the quoted `declaration.text` is a verbatim run of lines of `declaration.file`
that holds the to-do command at `declaration.line`; each `existing` link points at a line that
declares the named declaration; and the module in `imports` is the declaration's own file.

    uv run tests/formal/check_upstream.py                      # fetch files at the pin from GitHub
    uv run tests/formal/check_upstream.py --physlib <checkout>  # use a local checkout at the pin

Not collected by pytest (it needs the network or a Physlib checkout); tests/formal checks the
shortlist's shape offline. Exit status 0 when every entry checks out, 1 otherwise, 2 on usage or
fetch errors."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

RAW = "https://raw.githubusercontent.com/leanprover-community/physlib/{rev}/{path}"
PATH_RE = re.compile(r"(?:Physlib|PhyslibAlpha|QuantumInfo)(?:/[A-Za-z0-9_]+)+\.lean")
LINK_RE = re.compile(r"https://github\.com/leanprover-community/physlib/blob/([0-9a-f]{40})/(" + PATH_RE.pattern
                     + r")#L([1-9][0-9]*)")
MAX_FILE = 2_000_000
DECL = (r"^\s*(?:@\[[^\]]*\]\s*)?(?:(?:noncomputable|protected|private|public)\s+)*(?:def|lemma|theorem|abbrev|"
        r"structure|class|instance|inductive|informal_lemma|informal_definition|semiformal_result\s+\"[^\"]*\")\s+")


class Source:
    def __init__(self, rev: str, checkout: Path | None):
        self.rev, self.checkout, self.cache = rev, checkout, {}

    def lines(self, rel: str) -> list[str]:
        if not PATH_RE.fullmatch(rel):
            raise o.ContractError(f"not a Physlib source path: {rel[:80]!r}")
        if rel not in self.cache:
            if self.checkout is not None:
                path = (self.checkout / rel).resolve()
                if not path.is_relative_to(self.checkout):
                    raise o.ContractError(f"{rel}: outside the checkout")
                data = path.read_bytes()
            else:
                req = urllib.request.Request(RAW.format(rev=self.rev, path=rel),
                                             headers={"User-Agent": "opp-check-upstream"})
                with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 (fixed https host)
                    data = resp.read(MAX_FILE + 1)
            if len(data) > MAX_FILE:
                raise o.ContractError(f"{rel}: larger than {MAX_FILE} bytes")
            self.cache[rel] = data.decode("utf-8").split("\n")
        return self.cache[rel]


def check_entry(c: dict, src: Source, rev: str) -> list[str]:
    errs: list[str] = []
    d = c["declaration"]
    lines = src.lines(d["file"])
    quoted = d["text"].split("\n")
    keyword = [i for i, ln in enumerate(quoted) if ln.split(None, 1)[:1] == [d["item"]]]
    if not keyword:
        return [f"the quoted text has no line starting with `{d['item']}`"]
    start = d["line"] - 1 - keyword[0]
    if start < 0 or lines[start:start + len(quoted)] != quoted:
        errs.append(f"the quoted text is not lines {start + 1}-{start + len(quoted)} of {d['file']} verbatim")
    if d["name"] is not None and not re.search(rf"\b{re.escape(d['name'].rsplit('.', 1)[-1])}\b",
                                               lines[d["line"] - 1]):
        errs.append(f"line {d['line']} does not name {d['name']}")
    m = LINK_RE.fullmatch(c["upstream"]["link"])
    if not m or m.groups() != (rev, d["file"], str(d["line"])):
        errs.append("upstream.link does not name the pin, the file and the line")
    if c["imports"][:1] != [d["file"].removesuffix(".lean").replace("/", ".")]:
        errs.append("imports[0] is not the declaration's module")
    for e in c["existing"]:
        m = LINK_RE.fullmatch(e["link"])
        if not m or m.group(1) != rev:
            errs.append(f"existing {e['name']}: link does not name the pin")
            continue
        target = src.lines(m.group(2))
        n = int(m.group(3))
        short = e["name"].rsplit(".", 1)[-1]
        if n > len(target) or not re.search(DECL + r"(?:[\w.']*\.)?" + re.escape(short) + r"(?![\w'!?.])",
                                            target[n - 1]):
            errs.append(f"existing {e['name']}: {m.group(2)}:{n} does not declare it")
    return errs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--physlib", type=Path, help="a Physlib checkout at the pinned revision")
    ap.add_argument("--shortlist", type=Path, default=REPO / "formal" / "SHORTLIST.yaml")
    args = ap.parse_args(argv)
    doc = o.load_yaml(args.shortlist)
    manifest = o.load_untrusted_json((REPO / "formal" / "lake-manifest.json").read_bytes(), 1_000_000)
    pins = [p["rev"] for p in manifest["packages"] if p["name"] == "Physlib"]
    rev = doc["environment"]["physlib_revision"]
    if pins != [rev]:
        print(f"the shortlist names Physlib {rev}, formal/lake-manifest.json pins {pins}", file=sys.stderr)
        return 1
    checkout = None
    if args.physlib is not None:
        checkout = args.physlib.resolve()
        head = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=False).stdout.strip()
        if head != rev:
            print(f"{checkout} is at {head or 'no revision'}, the pin is {rev}", file=sys.stderr)
            return 2
    src = Source(rev, checkout)
    bad = 0
    for c in doc["candidates"]:
        try:
            errs = check_entry(c, src, rev)
        except (OSError, UnicodeDecodeError, o.ContractError) as exc:
            print(f"{c['id']}: cannot read a source file: {exc}", file=sys.stderr)
            return 2
        if errs:
            bad += 1
            for err in errs:
                print(f"FAIL {c['id']}: {err}")
        else:
            print(f"ok   {c['id']}: {c['declaration']['file']}:{c['declaration']['line']}, "
                  f"{len(c['existing'])} existing declarations")
    where = f"checkout {checkout}" if checkout else "raw.githubusercontent.com"
    print(f"{len(doc['candidates']) - bad} of {len(doc['candidates'])} entries match Physlib {rev} ({where})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
