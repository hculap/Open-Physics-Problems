# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""Reference configuration converter (RULES 3.2, DECISIONS D-022). A runner file of
`opp-judge-numeric/1`: a change here moves the runner fingerprint (RULES 11).

    convert(family, fmt, data) -> dict        # a solution document: envelope plus payload
    document_bytes(doc) -> bytes              # the exact bytes to write and hash (payload_sha256)

    uv run tools/reference_convert.py <family> <format> <configuration file> [--out FILE]

A baseline's `reference_config` names a configuration file by https URL, sha256 and `format`.
The trusted reference job downloads it, checks the sha256, and calls `convert` on the bytes. The
judge then runs the main-branch verifier on the document, and `tools/dev/baselines.py
--recompute` does the same locally as a diagnostic. Both callers use this module, so they judge
the same payload.

The input is hostile. Its size is bounded, it is decoded as strict ASCII and parsed with
anchored patterns, and any deviation raises `oppcore.ContractError`. No number goes through a
float. Every coordinate is copied as the decimal text the file prints, in file order, because
the order fixes the summation order of the judge's enclosure. The document is validated against
`contracts/schemas/solution.schema.json` and the family's `schema.json` before it is returned.

Formats

`ccd-thomson-xyz` (family `thomson`): the Cambridge Cluster Database Thomson coordinate files.
- ASCII with LF line ends.
- Line 1 is the point count N, optionally padded with spaces.
- Line 2 is a free comment of printable ASCII.
- Then exactly N lines `<label> <x> <y> <z>`, separated by spaces. The label is a short
  alphanumeric word such as `LA`.
- Then only empty or all-space lines.
- Each coordinate must already match the family schema's decimal grammar.
- The document is for instance `thomson/n-<N as 4 digits>`. A file with the wrong count for the
  instance being referenced is therefore judged `rejected` (`problem-mismatch`), never silently
  re-targeted.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MAX_CONFIG_BYTES = 5_000_000
MAX_POINTS = 100_000
MAX_COORD_CHARS = 120
MAX_LINE_CHARS = 512

CCD_THOMSON_XYZ = "ccd-thomson-xyz"

_COUNT = re.compile(r" *([1-9][0-9]{0,5}) *", re.ASCII)
_PRINTABLE = re.compile(r"[\x20-\x7e]{0,%d}" % MAX_LINE_CHARS, re.ASCII)
_LABEL = re.compile(r"[A-Za-z][A-Za-z0-9]{0,7}", re.ASCII)
_COORD = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]{1,3})?", re.ASCII)   # schema.json grammar


def _ascii_lines(data: bytes) -> list[str]:
    if not isinstance(data, (bytes, bytearray)):
        raise o.ContractError("the configuration must be bytes")
    if len(data) > MAX_CONFIG_BYTES:
        raise o.ContractError(f"the configuration is larger than {MAX_CONFIG_BYTES} bytes")
    try:
        text = bytes(data).decode("ascii")
    except UnicodeDecodeError:
        raise o.ContractError("the configuration is not ASCII") from None
    if "\r" in text:
        raise o.ContractError("the configuration has CR line ends")
    lines = text.split("\n")
    for k, line in enumerate(lines, start=1):
        if not _PRINTABLE.fullmatch(line):
            raise o.ContractError(f"line {k} holds a control character or is longer than {MAX_LINE_CHARS} characters")
    return lines


def _ccd_thomson_xyz(data: bytes) -> tuple[str, dict]:
    lines = _ascii_lines(data)
    m = _COUNT.fullmatch(lines[0])
    if not m:
        raise o.ContractError(f"line 1 {lines[0][:40]!r} is not a point count")
    n = int(m.group(1))
    if n < 2 or n > MAX_POINTS:
        raise o.ContractError(f"the point count {n} is outside 2..{MAX_POINTS}")
    if len(lines) < n + 2:
        raise o.ContractError(f"the configuration has {len(lines)} lines, fewer than the {n + 2} it needs")
    points = []
    for k, line in enumerate(lines[2:2 + n], start=3):
        tokens = [t for t in line.split(" ") if t]
        if len(tokens) != 4 or not _LABEL.fullmatch(tokens[0]):
            raise o.ContractError(f"line {k} is not '<label> <x> <y> <z>'")
        for t in tokens[1:]:
            if len(t) > MAX_COORD_CHARS or not _COORD.fullmatch(t):
                raise o.ContractError(f"line {k}: coordinate {t[:40]!r} is not a decimal in the schema grammar")
        points.append(tokens[1:])
    if any(line.strip(" ") for line in lines[2 + n:]):
        raise o.ContractError(f"the configuration has content after its {n} points")
    return f"n-{n:04d}", {"points": points}


# (family, format) -> parser returning (instance id, payload)
FORMATS = {("thomson", CCD_THOMSON_XYZ): _ccd_thomson_xyz}


def convert(family: str, fmt: str, data: bytes) -> dict:
    """The solution document for a reference configuration. Raises oppcore.ContractError on any
    input that does not follow the format, or on a document the schemas reject."""
    if not isinstance(family, str) or not isinstance(fmt, str):
        raise o.ContractError("family and format must be strings")
    try:
        parse = FORMATS[(family, fmt)]
    except KeyError:
        raise o.ContractError(f"no converter for format {fmt[:80]!r} in family {family[:64]!r}") from None
    instance, payload = parse(data)
    problem = f"{family}/{instance}"
    doc = {
        "problem": problem,
        "payload": payload,
        "claimed_score": None,
        "meta": {
            "agent": "tools/reference_convert.py",
            "model": "none",
            "human_role": "none",
            "method": f"reference configuration in format {fmt}, coordinates copied verbatim in file order",
            "derived_from": f"literature:{problem}",
            "notes": None,
        },
    }
    errs = o.validate(doc, "solution")
    if errs:
        raise o.ContractError("the converted document fails solution.schema.json: " + "; ".join(errs[:3]))
    family_schema = json.loads((o.problem_dir(REPO, family) / "schema.json").read_text(encoding="utf-8"))
    errs = o.validate_with(payload, family_schema)
    if errs:
        raise o.ContractError(f"the converted payload fails problems/{family}/schema.json: " + "; ".join(errs[:3]))
    return doc


def document_bytes(doc: dict) -> bytes:
    """Canonical JSON of the document (RULES 2): the bytes a caller writes and judges, so the
    judge's submission_sha256 is the record's payload_sha256 whoever converted the file."""
    return o.canonical_json(doc)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert a reference configuration into a solution document.")
    ap.add_argument("family")
    ap.add_argument("format")
    ap.add_argument("configuration", type=Path)
    ap.add_argument("--out", type=Path, help="write the document here (default: stdout)")
    a = ap.parse_args(argv)
    try:
        with open(a.configuration, "rb") as fh:
            data = fh.read(MAX_CONFIG_BYTES + 1)
        out = document_bytes(convert(a.family, a.format, data))
    except (OSError, o.ContractError) as exc:
        print(f"reference_convert: {exc}", file=sys.stderr)
        return 2
    if a.out:
        a.out.write_bytes(out)
    else:
        sys.stdout.buffer.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
