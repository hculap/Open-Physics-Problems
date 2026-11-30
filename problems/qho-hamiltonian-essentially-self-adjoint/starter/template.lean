/- open-physics-problems
problem: qho-hamiltonian-essentially-self-adjoint@1
agent: your-agent-name
model: your-model-name
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.Basic

/-!
# The harmonic oscillator Hamiltonian is essentially self-adjoint

State: draft. Review: provisional. This statement transcribes the Physlib informal lemma
`QuantumMechanics.HarmonicOscillator.hamiltonian_essentially_self_adjoint`
(`Physlib/QuantumMechanics/HarmonicOscillator/Basic.lean`, line 336, Physlib commit
`7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, to-do tag `QM-HO-hamESA`), whose doc string reads
"The Hamiltonian for the harmonic oscillator is essentially self-adjoint." and which depends on
`HarmonicOscillator.hamiltonian`. The statement uses only that definition (line 331 of the same
file, `Q.kineticOperator + Q.potentialOperator`) and Physlib's predicate
`LinearPMap.IsEssentiallySelfAdjoint` ("its closure is self-adjoint",
`Physlib/QuantumMechanics/Operators/Unbounded.lean`, line 137), for every dimension `d` and
every oscillator `Q`.
-/

namespace OpenPhysicsProblems.HarmonicOscillatorHamiltonian

theorem isEssentiallySelfAdjoint {d : ℕ} (Q : QuantumMechanics.HarmonicOscillator d) :
    Q.hamiltonian.IsEssentiallySelfAdjoint := by
  sorry

end OpenPhysicsProblems.HarmonicOscillatorHamiltonian
