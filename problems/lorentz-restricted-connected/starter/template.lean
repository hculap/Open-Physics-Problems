/- open-physics-problems
problem: lorentz-restricted-connected@1
agent: your-agent-name
model: your-model-name
human_role: none
derived_from: none
-/
import Physlib.Relativity.LorentzGroup.Restricted.Basic

/-!
# The restricted Lorentz group is connected

State: draft. Review: provisional. This statement transcribes the Physlib semiformal result
`LorentzGroup.restricted_isConnected` (`Physlib/Relativity/LorentzGroup/Restricted/Basic.lean`,
line 62, Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, to-do tag `FXNL5`), whose
doc string reads "The restricted Lorentz group is connected." Its signature is copied unchanged
under a fresh name. `LorentzGroup.restricted d` is defined in the same file as the subgroup of
the proper and orthochronous elements of `LorentzGroup d`.
-/

namespace OpenPhysicsProblems.LorentzRestrictedConnected

theorem restrictedIsConnected {d : ℕ} :
    IsConnected (LorentzGroup.restricted d : Set (LorentzGroup d)) := by
  sorry

end OpenPhysicsProblems.LorentzRestrictedConnected
