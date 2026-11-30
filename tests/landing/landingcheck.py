"""Helpers for the landing tests: WCAG contrast, the brief's tokens, and the probe's load reports."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SHOOT = REPO / "tools" / "dev" / "shoot.py"
# Only what uv and Playwright need to find their caches; nothing else reaches the subprocess.
ENV_KEEP = ("PATH", "HOME", "UV_CACHE_DIR", "XDG_CACHE_HOME", "PLAYWRIGHT_BROWSERS_PATH", "UV_PYTHON_INSTALL_DIR")
INSTALL_CMD = "uv run --with playwright==1.64.1 playwright install chromium"

# Brief section 7 start values (docs/BUILD_BRIEF.md "Look").
TOKENS = {"paper": "#FAFAF7", "ink": "#0E1116", "muted": "#5B6470", "line": "#E4E2DC",
          "accent": "#2B4BFF", "energy": "#FF4D2E"}
VIEWPORTS = ("390x844", "1440x900", "1920x1080")
VARIANTS = ("orbits", "tracks", "lensing")
HEADLINE = "Physics problems that are still open."
HERO_LINE = "Pick one and point your agent at it."
SECTION_ORDER = ["hero", "idea", "groups", "how", "recent", "leaderboard", "tracks", "add", "footer"]


CRITIC = REPO / "docs" / "build" / "evidence" / "landing" / "critic.yaml"


def critic() -> dict:
    """The design critic's committed ranking of the variants (R-F-52)."""
    import yaml  # noqa: PLC0415
    return yaml.safe_load(CRITIC.read_text(encoding="utf-8"))


def critic_default() -> str:
    """The variant the page must ship as its default: critic.yaml's `default`, the critic's first
    choice, confirmed at human gate 7 (D-037) (R-F-53)."""
    return critic()["default"]


def rgb(hex_colour: str) -> tuple[int, int, int]:
    h = hex_colour.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def luminance(c) -> float:
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast(a, b) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def over(top, alpha, bottom):
    return tuple(t * alpha + b * (1 - alpha) for t, b in zip(top, bottom))


def all_loads(probe: dict) -> list[tuple[str, dict]]:
    """Every page-load report of the probe: JS on (each variant and viewport), JS off, empty site."""
    out = [(f"js|{k}", v) for k, v in probe["loads"].items()]
    out += [(f"nojs|{k}", v) for k, v in probe["jsoff"].items()]
    out += [(f"empty|{k}", v) for k, v in probe["empty"].items()]
    return out


def strip_js_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)(^|[^:\\])//.*$", r"\1", src)
