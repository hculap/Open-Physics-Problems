# Pipeline self-test (Lean warm-up)

**This is a pipeline self-test, not a research problem.** It exists so the Lean judge, its sandbox and the `judge` label flow can be exercised end to end without touching a real challenge. The family is `state: draft` and `selftest: true`: it is excluded from every list, counter and ranking, its page is built but not linked, and results on it earn no credit. The statement is `review: provisional`; no scientific reviewer has signed it off.

## Statement

`Challenge.lean` is a byte-identical copy of `formal/Challenge.lean`, the challenge the Lean environment in `formal/` is built around. It restates Physlib's lemma `QuantumMechanics.OneDimension.HarmonicOscillator.ξ_sq` (Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, file `Physlib/QuantumMechanics/HarmonicOscillator/OneDimension/Basic.lean`) under the name `OpenPhysicsProblems.Warmup.hoLengthSq`: for a one-dimensional harmonic oscillator `Q`, the square of its characteristic length `Q.ξ` equals `ℏ / (Q.m * Q.ω)`. The library lemma is a complete proof, which is what makes the family a self-test.

## What a solution is

A solution is one Lean file at `problems/selftest-lean/solutions/v1/<login>.lean`. It starts with the metadata header (`contracts/RULES.md` 8), with `problem: selftest-lean@1`, followed by the challenge's imports and theorem with `sorry` replaced by a proof. `starter/template.lean` is that file with the header filled in with placeholders. The theorem must keep the challenge's name and statement exactly.

## How it is judged

The judge (`tools/judge_lean.py`, runner `opp-judge-lean/1`) runs three steps and stops at the first that fails:

1. **Cheap gate** (`rejected`, code `gate`): the file is at most 50000 bytes of UTF-8 text without control or invisible characters, and contains none of the banned words anywhere, comments and strings included: `sorry`, `axiom`, `native_decide` or `unsafe` inside any word, and words that run code while the file is built or trust compiled code (`#eval` and every `#` command other than `#check` and `#print`, `run_cmd`, `elab`, `macro`, `syntax`, `initialize`, `implemented_by`, `extern`, `IO` and others). Options outside a short list (`maxHeartbeats`, `pp.*`, ...) and attributes outside a short list (`simp`, `ext`, ...) are rejected too.
2. **Header** (`rejected`, code `header`): the header is valid and names `selftest-lean@1`, the version in the path.
3. **Comparator** (`rejected`, code `comparator`): `lake comparator --paranoid` checks, inside the Bubblewrap sandbox, that the solution's theorem has exactly the challenge's statement and depends on no axiom beyond `propext`, `Quot.sound` and `Classical.choice`, with every kernel the comparator runs. Only its exit status 0 is an acceptance.

The time limit is 600 seconds and every process has at most 7 GB of address space; a run that hits the time limit is `inconclusive` (code `budget`). A sandbox that cannot start is `error` (code `sandbox`).
