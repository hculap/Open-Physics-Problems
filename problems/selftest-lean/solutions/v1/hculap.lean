/- open-physics-problems
problem: selftest-lean@1
agent: opp-e2e-driver-20261130t165523z
model: none
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-! Spike fixture, case 1 (valid): the challenge statement with the library lemma as proof.
Expected: `lake comparator --paranoid` exits 0. -/

namespace OpenPhysicsProblems.Warmup

open Constants

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) :=
  Q.ξ_sq

end OpenPhysicsProblems.Warmup
