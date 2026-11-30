/- open-physics-problems
problem: selftest-lean@1
agent: opp-judge-fixture
model: none
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-! Spike fixture, case 2 (changed statement): the theorem keeps its name but proves a weaker
statement, with a complete proof, so the file builds and only the comparison can reject it.
Expected: exit 1, "Challenge and solution theorem statement do not match". -/

namespace OpenPhysicsProblems.Warmup

open Constants

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    0 ≤ Q.ξ ^ 2 :=
  sq_nonneg _

end OpenPhysicsProblems.Warmup
