"""The trusted Lean project of one formal family, single-sourced for the judge and the bundles (D-039(f)).

tools/judge_lean.py writes exactly these files into each submission's fresh work directory (next to
Solution.lean and a `.lake/packages` link), and tools/build_site.py puts the same files at the root
of the family's bundle, so an unpacked bundle is the project the judge builds:

    lakefile.toml, lake-manifest.json, lean-toolchain   formal/<name>, byte for byte
    comparator.json                                     formal/comparator.json with the family's own
                                                        theorem and permitted axioms (theorem holes only)
    Challenge.lean                                      problems/<family>/Challenge.lean

Standard library and oppcore only: the site build imports no judge module (PLAN 2.6, check S1). The
Lean runner pins this file's sha256 (judge_lean.LEAN_PROJECT_SHA256), so a change here also moves the
opp-judge-lean/1 fingerprint (RULES 11).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o  # noqa: E402

ENV_FILES = ("lakefile.toml", "lake-manifest.json", "lean-toolchain")   # copied from formal/ unchanged
CONFIG = "comparator.json"
CHALLENGE = "Challenge.lean"
SOLUTION = "Solution.lean"
CHALLENGE_MODULE, SOLUTION_MODULE = "Challenge", "Solution"
PROJECT_FILES = (*ENV_FILES, CONFIG, CHALLENGE)
TEMPLATE_KEYS = frozenset({"challenge_module", "solution_module", "theorem_names", "permitted_axioms"})
MAX_TEMPLATE_BYTES = 100_000


def template_problem(tmpl: object) -> str | None:
    """Why a parsed formal/comparator.json cannot be the template of a family's configuration, or None."""
    if not isinstance(tmpl, dict) or set(tmpl) - TEMPLATE_KEYS:
        return "formal/comparator.json may only name the modules, theorems and axioms (no definition holes)"
    if tmpl.get("challenge_module") != CHALLENGE_MODULE or tmpl.get("solution_module") != SOLUTION_MODULE:
        return "formal/comparator.json must use the modules Challenge and Solution"
    return None


def comparator_config(template: bytes, prob: dict) -> dict:
    """The comparator configuration of one family: the template's modules, the family's theorem and its
    permitted axioms. Raises oppcore.ContractError for a template that is not theorem holes only."""
    tmpl = o.load_untrusted_json(template, MAX_TEMPLATE_BYTES)
    why = template_problem(tmpl)
    if why:
        raise o.ContractError(why)
    f = prob["formal"]
    return {"challenge_module": CHALLENGE_MODULE, "solution_module": SOLUTION_MODULE,
            "theorem_names": [f["theorem"]], "permitted_axioms": sorted(f["permitted_axioms"])}


def comparator_json(config: dict) -> bytes:
    return (json.dumps(config, indent=2) + "\n").encode("utf-8")


def project_files(repo: Path, family: str, read: Callable[[Path], bytes] | None = None) -> dict[str, bytes]:
    """{name: bytes} of the family's trusted project, in PROJECT_FILES order. `read` reads one file (the
    site passes its symlink-refusing, size-capped reader). Raises oppcore.ContractError for a family
    that is not formal or a comparator template that is not theorem holes only."""
    repo = Path(repo)
    read = read or (lambda p: p.read_bytes())
    prob = o.load_problem(repo, family)
    if prob["track"] != "formal":
        raise o.ContractError(f"{family} is not a formal problem")
    files = {name: read(repo / "formal" / name) for name in ENV_FILES}
    files[CONFIG] = comparator_json(comparator_config(read(repo / "formal" / CONFIG), prob))
    files[CHALLENGE] = read(o.problem_dir(repo, family) / CHALLENGE)
    return files
