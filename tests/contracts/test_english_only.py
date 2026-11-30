"""R-A-13: repository text is in English. What this checks, and what it does not:

1. No tracked text file holds a letter outside ASCII, except
   - a proper name in NAMES,
   - a maths or physics symbol in SYMBOLS (a run of four or more Greek letters is a word, not a
     symbol, and fails),
   - a deliberate hostile test input in TEST_INPUTS, at the one file that uses it.
2. No tracked text file holds a word of POLISH, a short list of common Polish words that are not
   English words. Polish is the language the maintainer writes in.

Both skip the maintainer's own words in docs/build/DECISIONS.md, quoted verbatim in a
"Szymon's words" bullet. Each such quote must carry a plain English translation.

It does not catch other text in ASCII: a German or French sentence without accents, or Polish
written without diacritics in words that are not in POLISH. It does not judge the quality of the
English. A text file is a tracked file that is not a symlink, has no NUL byte in its first 8 KiB and
decodes as UTF-8. Every other file is binary and is not read. Site pages are covered only as far
as their text comes from tracked files: the generated site is not tracked."""
from __future__ import annotations

import re
import subprocess
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SELF = "tests/contracts/test_english_only.py"   # this file lists the words it looks for

NAMES = {
    "Życzkowski": "co-author of the five open problems in quantum information (Horodecki, Rudnicki and "
                  "Życzkowski), which the catalog and the PRD cite",
    "Hernández": "J. Hernández-Rojas, a co-author of the Cambridge Cluster Database that problems/thomson cites",
    "Mieldzioć": "Rajchel-Mieldzioć, a co-author of arXiv 2104.05122 in catalog/euler-36-entangled-officers.yaml",
    "Pavičić": "M. Pavičić, first author of the 2005 Kochen-Specker paper (with Merlet, McKay and Megill) the "
               "catalog source re-check cites",
    "Schmüdgen":"author of Unbounded Self-Adjoint Operators on Hilbert Space, cited by Physlib and quoted in "
                 "formal/SHORTLIST.yaml and the QHO statements",
}
SYMBOLS = {
    "ℂ": "the complex numbers, in Lean and maths notation",
    "ℕ": "the natural numbers, in Lean and maths notation",
    "ℝ": "the real numbers, in Lean and maths notation",
    "Γ": "the partial transpose ρ^Γ in a catalog entry's formula",
    "Δ": "the Laplacian in the agent source check's notes on the QHO Hamiltonian",
    "η": "the Minkowski metric η = diag(1,-1,…,-1) in the agent source check's Lorentz group notes",
    "ᵀ": "the transpose superscript (Λᵀ) in the agent source check's Lorentz group notes",
    "Λ": "a quantum channel in quoted Physlib statements",
    "Ω": "an open set (a domain) in quoted Physlib statements",
    "Σ": "the sum in the Thomson energy formula",
    "α": "a state parameter, as in the Werner state ρ(d, α)",
    "δ": "the improvement margin min_improvement (RULES 2.2)",
    "ε": "epsilon in quoted Physlib identifiers (εApproximates)",
    "μ": "a measure in quoted Physlib statements",
    "ω": "the harmonic oscillator's angular frequency",
    "φ": "an angle in the pendulum period derivation",
    "π": "the number pi",
    "ψ": "a state vector",
    "ρ": "a density matrix",
    "σ": "σ-finite, and a second density matrix",
    "θ": "an angle: the pendulum amplitude θ₀, and the polar angle in quoted CCD headers",
    "ξ": "the oscillator length scale in the Physlib QHO statement",
    "ℏ": "the reduced Planck constant",
    "ℓ": "the pendulum length",
    "ₗ": "Mathlib's linear map arrow →ₗ (and →ₗ.[ℂ] for partial maps), in quoted Lean",
    "𝓜": "Physlib's multiplication operator notation, quoted",
    "𝐩": "Physlib's momentum operators, quoted",
    "𝐫": "position vectors in the CCD table header the baselines quote",
    "𝐱": "Physlib's position operators, quoted",
    "ℹ": "a status glyph in recorded GitHub Actions logs under docs/build/evidence",
}
TEST_INPUTS = {
    ("tests/lean_judge/test_gate.py", "ｓｏｒｒｙ"): "fullwidth letters the Lean gate folds by NFKC",
    ("tests/lean_judge/test_gate.py", "ｕｎｓａｆｅ"): "fullwidth letters the Lean gate folds by NFKC",
    ("tests/lean_judge/test_gate.py", "ｅval"): "a fullwidth e the Lean gate must not read as #eval",
    ("tests/lean_judge/test_gate.py", "𝐚𝐱𝐢𝐨𝐦"): "mathematical bold letters the Lean gate folds by NFKC",
    ("tests/contracts/test_oppcore.py", "alicé"): "a login with a non-ASCII letter, which oppcore rejects",
    ("tests/contracts/test_oppcore.py", "é"): "a lone non-ASCII letter in an oppcore input test",
    ("tests/contracts/test_contract_schemas.py", "Bób"): "a non-ASCII reviewer name the decision schema rejects",
    ("tests/catalog/test_catalog_check.py", "exämple"): "a non-ASCII catalog id the check rejects",
    ("tests/ci/test_gate.py", "äl"): "a non-ASCII path segment the gate rejects",
    ("tests/thomson/test_reference_convert.py", "synthétique"): "a non-ASCII label the converter must handle",
    ("tests/contracts/test_contract_schemas.py", "é"): "a non-ASCII letter in a known_gaps item, which the schema allows",
}
POLISH = {
    "jest", "nie", "się", "sie", "żeby", "zeby", "czyli", "albo", "tylko", "przez", "który", "która",
    "które", "może", "moze", "też", "już", "gdzie", "kiedy", "więc", "teraz", "będzie", "bedzie",
    "trzeba", "dzisiaj", "wszystko", "oraz", "jak", "chce", "chcę", "zrobić", "bardzo",
}
WORD = re.compile(r"[^\W\d_]+")
GREEK_WORD = re.compile(r"[Ͱ-Ͽ]{4,}")


def text_files() -> dict[str, str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    found = {}
    for rel in out.decode("utf-8").split("\0"):
        p = REPO / rel
        if not rel or rel == SELF or p.is_symlink() or not p.is_file():
            continue
        data = p.read_bytes()
        if b"\0" in data[:8192]:
            continue
        try:
            found[rel] = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
    return found


def quoted_lines(text: str) -> set[int]:
    """1-based line numbers of the "Szymon's words" bullets in DECISIONS.md, with their indented
    continuation lines."""
    lines, quoted, inside = text.splitlines(), set(), False
    for n, line in enumerate(lines, 1):
        if line.startswith("- **Szymon's words"):
            inside = True
        elif not line.startswith((" ", "\t")) or not line.strip():
            inside = False
        if inside:
            quoted.add(n)
    return quoted


def findings(files: dict[str, str]) -> list[str]:
    bad = []
    for rel, text in sorted(files.items()):
        skip = quoted_lines(text) if rel == "docs/build/DECISIONS.md" else set()
        for n, line in enumerate(text.splitlines(), 1):
            if n in skip:
                continue
            for word in WORD.findall(line):
                if word.lower() in POLISH:
                    bad.append(f"{rel}:{n}: the Polish word {word!r}")
                if word.isascii() or word in NAMES or (rel, word) in TEST_INPUTS:
                    continue
                # letters only: sub- and superscript digits and fractions (₀, ², ½) are numbers
                odd = sorted({c for c in word if not c.isascii() and unicodedata.category(c).startswith("L")
                              and c not in SYMBOLS})
                if odd:
                    names = ", ".join(f"{c} ({unicodedata.name(c, '?')})" for c in odd)
                    bad.append(f"{rel}:{n}: {word!r} holds {names}")
                elif GREEK_WORD.search(word):
                    bad.append(f"{rel}:{n}: {word!r} is a Greek word, not a symbol")
    return bad


@pytest.mark.req("R-A-13")
def test_tracked_text_is_english_apart_from_listed_names_symbols_and_test_inputs():
    files = text_files()
    assert len(files) > 100 and "docs/PRD.md" in files and "contracts/RULES.md" in files
    bad = findings(files)
    assert not bad, "\n".join(bad[:50])


@pytest.mark.req("R-A-13")
def test_every_allowlist_entry_carries_a_reason_and_is_used():
    files = text_files()
    for table in (NAMES, SYMBOLS, TEST_INPUTS):
        for key, why in table.items():
            assert isinstance(why, str) and len(why) > 3, key
    used = {w for text in files.values() for w in WORD.findall(text)}
    assert not set(NAMES) - used, "a name nobody uses stays out of the list"
    assert not {c for c in SYMBOLS if not any(c in w for w in used)}, "an unused symbol stays out of the list"
    for rel, word in TEST_INPUTS:
        assert word in WORD.findall(files[rel]), (rel, word)
    for c in SYMBOLS:
        assert unicodedata.category(c).startswith("L") and not c.isascii(), c


@pytest.mark.req("R-A-13")
def test_every_verbatim_quote_in_decisions_carries_a_plain_english_translation():
    text = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    quoted = sorted(quoted_lines(text))
    starts = [n for n in quoted if lines[n - 1].startswith("- **Szymon's words")]
    assert starts, "DECISIONS.md quotes the maintainer"
    for start in starts:
        block = [start]
        while block[-1] + 1 in quoted and not lines[block[-1]].startswith("- **Szymon's words"):
            block.append(block[-1] + 1)
        own = "\n".join(lines[n - 1] for n in block)
        after = lines[block[-1]] if block[-1] < len(lines) else ""
        assert "plain english" in own.lower() or after.startswith("- **Plain English:**"), (
            f"DECISIONS.md:{start}: a verbatim quote without a plain English translation")


@pytest.mark.parametrize("rel, text, found", [
    ("docs/x.md", "To jest test.\n", "the Polish word 'jest'"),
    ("docs/x.md", "Zrób to dzisiaj.\n", "the Polish word 'dzisiaj'"),
    ("docs/x.md", "Gdzie: będą zmiany.\n", "'będą' holds ą (LATIN SMALL LETTER A WITH OGONEK)"),
    ("docs/x.md", "Gdzie: będą zmiany.\n", "the Polish word 'Gdzie'"),
    ("docs/x.md", "A café.\n", "'café' holds é (LATIN SMALL LETTER E WITH ACUTE)"),
    ("docs/x.md", "Η φυσική είναι ωραία.\n", "'φυσική' holds ή (GREEK SMALL LETTER ETA WITH TONOS)"),
    ("docs/x.md", "Ωραίο θέμα.\n", "'Ωραίο' holds"),
    ("docs/x.md", "δρομος.\n", "'δρομος' holds ο (GREEK SMALL LETTER OMICRON)"),
    ("docs/x.md", "ρσμδ.\n", "'ρσμδ' is a Greek word, not a symbol"),
    ("tests/other.py", "x = 'ｓｏｒｒｙ'\n", "'ｓｏｒｒｙ' holds"),
    ("docs/build/DECISIONS.md", "## D-001 x\n- **Plain English:** to jest\n", "the Polish word 'jest'"),
])
def test_a_planted_non_english_word_is_found(rel, text, found):
    [msg] = [m for m in findings({rel: text}) if found in m] or [None]
    assert msg and msg.startswith(f"{rel}:"), findings({rel: text})


def test_symbols_names_and_quoted_words_pass():
    ok = {
        "docs/x.md": "C.hi + δ < I.lo, with ℏω and ρ^Γ, after Życzkowski.\n",
        "docs/build/DECISIONS.md": ("## D-001 x\n- **Szymon's words (verbatim):** \"to jest dzisiaj\"\n"
                                    "  2. \"nie wiem\"\n- **Plain English:** \"it is today\"\n"),
        "tests/lean_judge/test_gate.py": "('ｓｏｒｒｙ', 'sorry')\n",
    }
    assert findings(ok) == []
