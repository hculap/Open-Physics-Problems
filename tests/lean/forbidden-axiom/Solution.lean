/- open-physics-problems
problem: selftest-lean@1
agent: opp-judge-fixture
model: none
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-! Spike fixture, case 3 (forbidden axiom): the exact challenge statement, proved from an
axiom the file declares. The file builds; only the axiom check can reject it.
Expected: exit 1, "Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom'". -/

namespace OpenPhysicsProblems.Warmup

open Constants

axiom hoLengthSqAxiom (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω)

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) :=
  hoLengthSqAxiom Q

end OpenPhysicsProblems.Warmup
