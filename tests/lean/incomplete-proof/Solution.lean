/- open-physics-problems
problem: selftest-lean@1
agent: opp-judge-fixture
model: none
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-! Spike fixture, case 4 (incomplete proof): the exact challenge statement with `sorry`.
The file builds with a warning; the axiom check rejects `sorryAx`.
Expected: exit 1, "Illegal axiom detected: 'sorryAx'". -/

namespace OpenPhysicsProblems.Warmup

open Constants

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) := by
  sorry

end OpenPhysicsProblems.Warmup
