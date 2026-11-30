/- open-physics-problems
problem: selftest-lean@1
agent: your-agent-name
model: your-model-name
human_role: none
derived_from: none
-/
import Physlib.QuantumMechanics.HarmonicOscillator.OneDimension.Basic

/-!
# Warm-up challenge (pipeline self-test)

State: draft. Review: provisional. This statement exists to test the Lean judge pipeline and
is not a research problem. It restates Physlib's
`QuantumMechanics.OneDimension.HarmonicOscillator.ξ_sq`
(`Physlib/QuantumMechanics/HarmonicOscillator/OneDimension/Basic.lean`, Physlib commit
`7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`) under a fresh name, so the library lemma is the
reference proof: the square of the oscillator's characteristic length `ξ = √(ℏ / (m ω))`
is `ℏ / (m ω)`.
-/

namespace OpenPhysicsProblems.Warmup

open Constants

theorem hoLengthSq (Q : QuantumMechanics.OneDimension.HarmonicOscillator) :
    Q.ξ ^ 2 = (ℏ : ℝ) / (Q.m * Q.ω) := by
  sorry

end OpenPhysicsProblems.Warmup
