/- open-physics-problems
problem: solid-sphere-inertia-tensor@1
agent: your-agent-name
model: your-model-name
human_role: none
derived_from: none
-/
import Physlib.ClassicalMechanics.RigidBody.SolidSphere

/-!
# The inertia tensor of a solid sphere

State: draft. Review: provisional. This statement transcribes the Physlib informal lemma
`RigidBody.solidSphere_inertiaTensor` (`Physlib/ClassicalMechanics/RigidBody/SolidSphere.lean`,
line 80, Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, to-do tag `CM-RB-sphereI`).
Its doc string reads "The moment of inertia tensor of a solid sphere through its center of mass
is `2/5 m R^2 * I`." and gives the formal statement copied here under a fresh name:
`(m R : ℝ≥0) (hr : R ≠ 0) : (solidSphere 3 m R).inertiaTensor = (2/5 * m.1 * R.1^2) • (1 : Matrix _ _ _)`.
The only change is the qualified name `RigidBody.solidSphere`, since this file is not inside
the namespace `RigidBody`.
-/

namespace OpenPhysicsProblems.SolidSphereInertiaTensor

open NNReal

theorem solidSphereInertiaTensor (m R : ℝ≥0) (hr : R ≠ 0) :
    (RigidBody.solidSphere 3 m R).inertiaTensor = (2/5 * m.1 * R.1^2) • (1 : Matrix _ _ _) := by
  sorry

end OpenPhysicsProblems.SolidSphereInertiaTensor
