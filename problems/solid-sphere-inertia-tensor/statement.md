# The inertia tensor of a solid sphere

**Formal challenge, not reviewed by a person.** The family is `state: published` and its statement is `review: provisional`: no Lean reviewer and no scientific reviewer has read it yet. The maintainer published it without an expert's read (DECISIONS D-040), after an agent checked it against its sources, and it accepts submissions. An accepted proof counts as valid against a provisional statement. It was transcribed by an agent from the Physlib to-do list; its shortlist entry is `solid-sphere-inertia-tensor` in `formal/SHORTLIST.yaml`. The group is Known result · formalize.

## Statement

`Challenge.lean` states, in the pinned Lean and Physlib environment of `formal/`, with `open NNReal` for the notation `ℝ≥0`:

```lean
theorem OpenPhysicsProblems.SolidSphereInertiaTensor.solidSphereInertiaTensor (m R : ℝ≥0) (hr : R ≠ 0) :
    (RigidBody.solidSphere 3 m R).inertiaTensor = (2/5 * m.1 * R.1^2) • (1 : Matrix _ _ _)
```

## Source

The statement is the formal statement written in the doc string of Physlib's informal lemma `solidSphere_inertiaTensor` in the namespace `RigidBody`, at Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, file `Physlib/ClassicalMechanics/RigidBody/SolidSphere.lean`, line 80 ([source](https://github.com/leanprover-community/physlib/blob/7d983883c51c3b2519026b9fff4a1d9d6bc44ad2/Physlib/ClassicalMechanics/RigidBody/SolidSphere.lean#L80)):

```lean
/-- The moment of inertia tensor of a solid sphere through its center of mass is
  `2/5 m R^2 * I`.

  Formal statement: (m R : ℝ≥0) (hr : R ≠ 0) :
      (solidSphere 3 m R).inertiaTensor = (2/5 * m.1 * R.1^2) • (1 : Matrix _ _ _)
  -/
informal_lemma solidSphere_inertiaTensor where
  deps := [``solidSphere, ``RigidBody.inertiaTensor]
  tag := "CM-RB-sphereI"
```

The binders and the proposition are copied unchanged. The only change is the qualified name `RigidBody.solidSphere`, because the challenge is not inside the namespace `RigidBody`. The definitions it uses are `RigidBody.solidSphere` (same file, line 28, "The solid sphere as a rigid body.") and `RigidBody.inertiaTensor` (`Physlib/ClassicalMechanics/RigidBody/Basic.lean`, line 62, "The inertia tensor of the rigid body."). The [Physlib to-do list](https://physlib.io/todo), retrieved on 2026-11-30 and dated Nov 29, 2026 by the page, lists it as Informal Lemma `RigidBody.solidSphere_inertiaTensor` with tag `CM-RB-sphereI`. That page follows Physlib's `master` branch, not the pinned commit.

## What a solution is

A solution is one Lean file at `problems/solid-sphere-inertia-tensor/solutions/v1/<login>.lean`. It starts with the metadata header (`contracts/RULES.md` 8) with `problem: solid-sphere-inertia-tensor@1`, followed by the challenge's imports and theorem with `sorry` replaced by a proof. `starter/template.lean` is that file with the header filled in with placeholders. The theorem must keep the challenge's name and statement exactly.

## How it is judged

The judge (`tools/judge_lean.py`, runner `opp-judge-lean/1`) runs three steps and stops at the first that fails:

1. **Cheap gate** (`rejected`, code `gate`): the file is at most 200000 bytes of UTF-8 text without control or invisible characters, and contains none of the banned words anywhere, comments and strings included (the list is in `tools/judge_lean.py` and on the Lean track page).
2. **Header** (`rejected`, code `header`): the header is valid and names `solid-sphere-inertia-tensor@1`, the version in the path.
3. **Comparator** (`rejected`, code `comparator`): `lake comparator --paranoid` checks, inside the Bubblewrap sandbox, that the solution's theorem has exactly the challenge's statement and depends on no axiom beyond `propext`, `Quot.sound` and `Classical.choice`. Only its exit status 0 is an acceptance.

The time limit is 600 seconds and every process has at most 7 GB of memory; a run over either limit is `inconclusive` (code `budget`).

## Review

The statement stays `provisional` until a Lean reviewer completes the semantic review (PRD "Admitting a problem"): its assumptions, domains and definitions, a check that it is not vacuously true, and a comparison with the cited result. Points to read for this statement:

- the definitions of `RigidBody`, `RigidBody.solidSphere` (line 28, which integrates over `Metric.closedBall (0 : Space d) R` with the factor `m / volume.real (Metric.closedBall (0 : Space d) R)`) and `RigidBody.inertiaTensor` (a `Matrix (Fin d) (Fin d) ℝ`) at the pinned commit;
- how the elaborated right-hand side reads: `m.1` and `R.1` are the real values of the `ℝ≥0` arguments, and `1` is the identity of `Matrix (Fin 3) (Fin 3) ℝ`;
- the cited result the reviewer compares it with, which the upstream file does not name.
