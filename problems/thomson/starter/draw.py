# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Draw a Thomson configuration as an SVG: both hemispheres in orthographic projection.

    uv run problems/thomson/starter/draw.py mine.json --out mine.svg

The left disc shows the points with z >= 0 seen from +z, the right disc the points with z < 0
seen from -z (mirrored, so the two discs read like the two halves of a globe). A point nearer the
rim is drawn smaller and lighter. Coordinates are read as floats; this is a picture, not a score.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

R = 160.0          # disc radius in SVG units
PAD = 20.0


def directions(doc: dict) -> list[tuple[float, float, float]]:
    out = []
    for p in doc["payload"]["points"]:
        x, y, z = (float(c) for c in p)
        r = math.sqrt(x * x + y * y + z * z)
        if r == 0.0:
            raise ValueError("zero vector: not a point on the sphere")
        out.append((x / r, y / r, z / r))
    return out


def svg(points: list[tuple[float, float, float]], title: str) -> str:
    w, h = 4 * R + 3 * PAD, 2 * R + 2 * PAD + 24
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}">',
             f"<title>{title}</title>",
             '<rect width="100%" height="100%" fill="#FAFAF7"/>']
    centres = ((PAD + R, PAD + R), (2 * PAD + 3 * R, PAD + R))
    for cx, cy in centres:
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R:.1f}" fill="none" stroke="#E4E2DC" stroke-width="1.5"/>')
    for x, y, z in points:
        if z >= 0:
            (cx, cy), px, depth = centres[0], x, z
        else:
            (cx, cy), px, depth = centres[1], -x, -z
        size = 2.0 + 3.0 * depth
        shade = 0.35 + 0.65 * depth
        parts.append(f'<circle cx="{cx + R * px:.2f}" cy="{cy - R * y:.2f}" r="{size:.2f}" '
                     f'fill="#0E1116" fill-opacity="{shade:.2f}"/>')
    parts.append(f'<text x="{PAD:.0f}" y="{h - 8:.0f}" font-family="monospace" font-size="13" fill="#5B6470">'
                 f"{title}: z &gt;= 0 from +z (left), z &lt; 0 from -z (right)</text>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Draw a Thomson solution file as an SVG.")
    ap.add_argument("solution", help="a solution file (JSON)")
    ap.add_argument("--out", help="write the SVG here (default: stdout)")
    a = ap.parse_args(argv)
    with open(a.solution, encoding="utf-8") as fh:
        doc = json.load(fh)
    title = f"{doc.get('problem', '?')}, {len(doc['payload']['points'])} points"
    text = svg(directions(doc), title.replace("&", "&amp;").replace("<", "&lt;"))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
