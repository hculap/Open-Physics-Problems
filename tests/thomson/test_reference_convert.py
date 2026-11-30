"""tools/reference_convert.py: the reference configuration converter (RULES 3.2, D-022).

The CCD Thomson coordinate files state no reuse terms (human gate 5), so no fetched file is stored
as a fixture. SAMPLE is a synthetic file written in the same format: a count line padded with
spaces as the CCD files pad it, a comment line, `LA x y z` lines in both the fixed-point and the
exponent notation the CCD files use, and a trailing newline. Its long coordinates are arbitrary
digit strings, so the live scan for CCD coordinates in tracked files cannot match them by chance. The live test in
test_baselines_tool.py runs the converter on the real downloaded files without storing them."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402
import reference_convert as rc  # noqa: E402

SAMPLE = (b"          10\n"
          b"synthetic sample in the ccd-thomson-xyz layout (not a CCD file)\n"
          b"LA         0.1357913579       -0.2468024680        0.3692581470\n"
          b"LA        -0.4135792468        0.5246813579        0.0\n"
          b"LA         0.0000000137        0.6123456789       -0.6123456789\n"
          b"LA         9.87654321e-01 -2.46813579e-01 3.57913579e-02\n"
          b"LA -9.87654321e-01 2.46813579e-01 -3.57913579e-02\n"
          b"LA 0 0 1\n"
          b"LA 0 0 -1\n"
          b"LA 0.5 0.5 0.5\n"
          b"LA -0.5 -0.5 0.5\n"
          b"LA 0.5 -0.5 -0.5\n")
FIRST = ["0.1357913579", "-0.2468024680", "0.3692581470"]


def test_converts_to_a_valid_solution_document_with_verbatim_coordinates_in_file_order():
    doc = rc.convert("thomson", "ccd-thomson-xyz", SAMPLE)
    assert doc["problem"] == "thomson/n-0010"
    pts = doc["payload"]["points"]
    assert len(pts) == 10 and pts[0] == FIRST and pts[2] == ["0.0000000137", "0.6123456789", "-0.6123456789"]
    assert pts[3] == ["9.87654321e-01", "-2.46813579e-01", "3.57913579e-02"] and pts[5] == ["0", "0", "1"]
    assert all(isinstance(c, str) for p in pts for c in p), "no coordinate goes through a float"
    assert doc["meta"]["derived_from"] == "literature:thomson/n-0010" and doc["claimed_score"] is None
    assert o.validate(doc, "solution") == []
    assert o.validate_with(doc["payload"], json.loads((REPO / "problems/thomson/schema.json").read_text())) == []


def test_document_bytes_are_canonical_and_deterministic():
    one = rc.document_bytes(rc.convert("thomson", "ccd-thomson-xyz", SAMPLE))
    two = rc.document_bytes(rc.convert("thomson", "ccd-thomson-xyz", bytes(SAMPLE)))
    assert one == two == o.canonical_json(json.loads(one))
    assert o.load_untrusted_json(one, 1_000_000)["problem"] == "thomson/n-0010"


def test_the_judge_accepts_the_converted_document(tmp_path):
    sys.path.insert(0, str(REPO / "tools"))
    import judge_numeric as jn

    path = tmp_path / "reference.json"
    path.write_bytes(rc.document_bytes(rc.convert("thomson", "ccd-thomson-xyz", SAMPLE)))
    out = jn.run_numeric(REPO, "thomson/n-0010", path, "reference", source="https://example.org/10.xyz")
    assert out["outcome"] == "accepted", out
    assert out["submission_sha256"] == o.sha256_id(path.read_bytes())


def test_a_file_with_another_count_targets_another_instance_and_is_never_retargeted(tmp_path):
    """The count line decides the instance; the judge then rejects it for the instance referenced."""
    sys.path.insert(0, str(REPO / "tools"))
    import judge_numeric as jn

    lines = SAMPLE.split(b"\n")
    nine = b"\n".join([b"9"] + lines[1:-2] + [b""])
    doc = rc.convert("thomson", "ccd-thomson-xyz", nine)
    assert doc["problem"] == "thomson/n-0009"
    path = tmp_path / "nine.json"
    path.write_bytes(rc.document_bytes(doc))
    out = jn.run_numeric(REPO, "thomson/n-0010", path, "reference", source="https://example.org/10.xyz")
    assert (out["outcome"], out["code"]) == ("rejected", "problem-mismatch"), out


@pytest.mark.parametrize("data,message", [
    (SAMPLE.replace(b"          10\n", b"          12\n"), "fewer than the 14 it needs"),
    (SAMPLE.replace(b"          10\n", b"ten\n"), "is not a point count"),
    (SAMPLE.replace(b"          10\n", b"1\n"), "outside 2..100000"),
    (SAMPLE.replace(b"          10\n", b"0010\n"), "is not a point count"),
    (SAMPLE.replace(b"0.3692581470", b"0.3692581470D0"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 +1\n"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 .1\n"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 1e1000\n"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 NaN\n"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 0." + b"1" * 120 + b"\n"), "is not a decimal in the schema grammar"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0\n"), "is not '<label> <x> <y> <z>'"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 1 2\n"), "is not '<label> <x> <y> <z>'"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"1A 0 0 1\n"), "is not '<label> <x> <y> <z>'"),
    (SAMPLE.replace(b"LA 0 0 1\n", b"LA\t0\t0\t1\n"), "holds a control character"),
    (SAMPLE + b"LA 0 1 0\n", "has content after its 10 points"),
    (SAMPLE.replace(b"\n", b"\r\n"), "CR line ends"),
    (SAMPLE.replace(b"synthetic", "synthétique".encode()), "is not ASCII"),
    (SAMPLE.replace(b"synthetic", b"synth\x00etic"), "holds a control character"),
    (SAMPLE.replace(b"synthetic", b"x" * 600), "longer than 512 characters"),
    (b"", "is not a point count"),
], ids=["count-too-high", "count-not-a-number", "count-too-small", "count-leading-zero", "fortran-exponent",
        "plus-sign", "bare-fraction", "long-exponent", "nan", "too-long", "missing-coordinate", "extra-coordinate",
        "bad-label", "tabs", "trailing-point", "crlf", "non-ascii", "nul", "long-line", "empty"])
def test_refuses_anything_outside_the_format(data, message):
    with pytest.raises(o.ContractError, match=re.escape(message)):
        rc.convert("thomson", "ccd-thomson-xyz", data)


def test_bounds_the_input_size():
    with pytest.raises(o.ContractError, match="larger than 5000000 bytes"):
        rc.convert("thomson", "ccd-thomson-xyz", SAMPLE + b" " * rc.MAX_CONFIG_BYTES)


@pytest.mark.parametrize("family,fmt,data", [
    ("thomson", "xyz", SAMPLE), ("selftest", "ccd-thomson-xyz", SAMPLE), ("../thomson", "ccd-thomson-xyz", SAMPLE),
    ("thomson", "ccd-thomson-xyz", "text, not bytes"), (None, "ccd-thomson-xyz", SAMPLE),
], ids=["unknown-format", "other-family", "path-family", "str-input", "none-family"])
def test_refuses_unknown_formats_families_and_types(family, fmt, data):
    with pytest.raises(o.ContractError):
        rc.convert(family, fmt, data)


def test_command_line_writes_the_canonical_bytes(tmp_path):
    import shutil

    src, out = tmp_path / "sample.xyz", tmp_path / "doc.json"
    src.write_bytes(SAMPLE)
    uv = shutil.which("uv")
    assert uv, "uv is not on PATH"
    run = subprocess.run([uv, "run", "--quiet", str(REPO / "tools" / "reference_convert.py"), "thomson",
                          "ccd-thomson-xyz", str(src), "--out", str(out)], capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stderr
    assert out.read_bytes() == rc.document_bytes(rc.convert("thomson", "ccd-thomson-xyz", SAMPLE))
    src.write_bytes(SAMPLE.replace(b"LA 0 0 1\n", b"LA 0 0 x\n"))
    run = subprocess.run([uv, "run", "--quiet", str(REPO / "tools" / "reference_convert.py"), "thomson",
                          "ccd-thomson-xyz", str(src)], capture_output=True, text=True, timeout=600)
    assert run.returncode == 2 and "is not a decimal in the schema grammar" in run.stderr and not run.stdout
