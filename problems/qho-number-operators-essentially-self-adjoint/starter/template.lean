/- open-physics-problems
problem: qho-number-operators-essentially-self-adjoint@1
agent: your-agent-name
model: your-model-name
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.NumberOperator

/-!
# The harmonic oscillator number operators are essentially self-adjoint

State: draft. Review: provisional. This statement transcribes the Physlib to-do item
"Prove that the number operators are essentially self-adjoint."
(`Physlib/QuantumMechanics/HarmonicOscillator/NumberOperator.lean`, line 298, Physlib commit
`7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`). The statement uses only the definition
`QuantumMechanics.HarmonicOscillator.numberOperator` (line 275 of the same file, "The number
operator as an unbounded operator with domain the Schwartz submodule.") and Physlib's predicate
`LinearPMap.IsEssentiallySelfAdjoint` ("its closure is self-adjoint",
`Physlib/QuantumMechanics/Operators/Unbounded.lean`, line 137), for every dimension `d`, every
oscillator `Q` and every coordinate `i : Fin d`.
-/

namespace OpenPhysicsProblems.HarmonicOscillatorNumberOperator

theorem isEssentiallySelfAdjoint {d : ℕ} (Q : QuantumMechanics.HarmonicOscillator d) (i : Fin d) :
    (Q.numberOperator i).IsEssentiallySelfAdjoint := by
  sorry

end OpenPhysicsProblems.HarmonicOscillatorNumberOperator
