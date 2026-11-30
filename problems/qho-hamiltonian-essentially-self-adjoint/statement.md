# The quantum harmonic oscillator Hamiltonian is essentially self-adjoint

**Formal challenge, not reviewed by a person.** The family is `state: published` and its statement is `review: provisional`: no Lean reviewer and no scientific reviewer has read it yet. The maintainer published it without an expert's read (DECISIONS D-040), after an agent checked it against its sources, and it accepts submissions. An accepted proof counts as valid against a provisional statement. It was transcribed by an agent from the Physlib to-do list; its shortlist entry is `qho-hamiltonian-essentially-self-adjoint` in `formal/SHORTLIST.yaml`. The group is Known result · formalize.

## Statement

`Challenge.lean` states, in the pinned Lean and Physlib environment of `formal/`:

```lean
theorem OpenPhysicsProblems.HarmonicOscillatorHamiltonian.isEssentiallySelfAdjoint {d : ℕ}
    (Q : QuantumMechanics.HarmonicOscillator d) :
    Q.hamiltonian.IsEssentiallySelfAdjoint
```

## Source

The statement transcribes Physlib's informal lemma `hamiltonian_essentially_self_adjoint` in the namespace `QuantumMechanics.HarmonicOscillator`, at Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, file `Physlib/QuantumMechanics/HarmonicOscillator/Basic.lean`, line 336 ([source](https://github.com/leanprover-community/physlib/blob/7d983883c51c3b2519026b9fff4a1d9d6bc44ad2/Physlib/QuantumMechanics/HarmonicOscillator/Basic.lean#L336)):

```lean
/-- The Hamiltonian for the harmonic oscillator is essentially self-adjoint. -/
informal_lemma hamiltonian_essentially_self_adjoint where
  deps := [``HarmonicOscillator.hamiltonian]
  tag := "QM-HO-hamESA"
```

The informal lemma gives no formal statement. The challenge uses only the declaration it depends on and Physlib's own predicate for its property, for every dimension `d` and every oscillator `Q`:

- `QuantumMechanics.HarmonicOscillator.hamiltonian`, same file, line 331: `def hamiltonian : Q.HS →ₗ.[ℂ] Q.HS := Q.kineticOperator + Q.potentialOperator`, doc string "The Hamiltonian for the harmonic oscillator.";
- `LinearPMap.IsEssentiallySelfAdjoint`, `Physlib/QuantumMechanics/Operators/Unbounded.lean`, line 137: `def IsEssentiallySelfAdjoint [CompleteSpace H] (T : H →ₗ.[ℂ] H) : Prop := IsSelfAdjoint T.closure`, doc string "A LinearPMap is essentially self-adjoint iff its closure is self-adjoint." ([source](https://github.com/leanprover-community/physlib/blob/7d983883c51c3b2519026b9fff4a1d9d6bc44ad2/Physlib/QuantumMechanics/Operators/Unbounded.lean#L137)).

The [Physlib to-do list](https://physlib.io/todo), retrieved on 2026-11-30 and dated Nov 29, 2026 by the page, lists it as Informal Lemma `QuantumMechanics.HarmonicOscillator.hamiltonian_essentially_self_adjoint` with tag `QM-HO-hamESA`. That page follows Physlib's `master` branch, not the pinned commit.

## What a solution is

A solution is one Lean file at `problems/qho-hamiltonian-essentially-self-adjoint/solutions/v1/<login>.lean`. It starts with the metadata header (`contracts/RULES.md` 8) with `problem: qho-hamiltonian-essentially-self-adjoint@1`, followed by the challenge's imports and theorem with `sorry` replaced by a proof. `starter/template.lean` is that file with the header filled in with placeholders. The theorem must keep the challenge's name and statement exactly.

## How it is judged

The judge (`tools/judge_lean.py`, runner `opp-judge-lean/1`) runs three steps and stops at the first that fails:

1. **Cheap gate** (`rejected`, code `gate`): the file is at most 200000 bytes of UTF-8 text without control or invisible characters, and contains none of the banned words anywhere, comments and strings included (the list is in `tools/judge_lean.py` and on the Lean track page).
2. **Header** (`rejected`, code `header`): the header is valid and names `qho-hamiltonian-essentially-self-adjoint@1`, the version in the path.
3. **Comparator** (`rejected`, code `comparator`): `lake comparator --paranoid` checks, inside the Bubblewrap sandbox, that the solution's theorem has exactly the challenge's statement and depends on no axiom beyond `propext`, `Quot.sound` and `Classical.choice`. Only its exit status 0 is an acceptance.

The time limit is 600 seconds and every process has at most 7 GB of memory; a run over either limit is `inconclusive` (code `budget`).

## Review

The statement stays `provisional` until a Lean reviewer completes the semantic review (PRD "Admitting a problem"): its assumptions, domains and definitions, a check that it is not vacuously true, and a comparison with the cited result. Points to read for this statement:

- the domain that `Q.hamiltonian` carries at the pinned commit (it is the sum of two `LinearPMap`s, `Q.kineticOperator` and `Q.potentialOperator`), and whether essential self-adjointness on that domain is what the informal lemma means;
- the structure `QuantumMechanics.HarmonicOscillator d` (`Basic.lean`, line 59: a mass `m` with `hm : 0 < m` and natural frequencies `ω : Fin d → ℝ` with `hω : ∀ i, 0 < ω i`) and the case `d = 0`;
- the cited result the reviewer compares it with: the references section of `Basic.lean` reads "* None.", and `Operators/Unbounded.lean`, which defines `IsEssentiallySelfAdjoint`, cites Reed and Simon, *Methods of Modern Mathematical Physics*, Vol. I, and Schmüdgen, *Unbounded Self-Adjoint Operators on Hilbert Space*.
