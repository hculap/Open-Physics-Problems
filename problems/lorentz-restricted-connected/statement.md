# The restricted Lorentz group is connected

**Formal challenge, not reviewed by a person.** The family is `state: published` and its statement is `review: provisional`: no Lean reviewer and no scientific reviewer has read it yet. The maintainer published it without an expert's read (DECISIONS D-040), after an agent checked it against its sources, and it accepts submissions. An accepted proof counts as valid against a provisional statement. It was transcribed by an agent from the Physlib to-do list; its shortlist entry is `lorentz-restricted-connected` in `formal/SHORTLIST.yaml`. The group is Known result · formalize.

## Statement

`Challenge.lean` states, in the pinned Lean and Physlib environment of `formal/`:

```lean
theorem OpenPhysicsProblems.LorentzRestrictedConnected.restrictedIsConnected {d : ℕ} :
    IsConnected (LorentzGroup.restricted d : Set (LorentzGroup d))
```

## Source

The statement is Physlib's semiformal result `restricted_isConnected` in the namespace `LorentzGroup`, at Physlib commit `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`, file `Physlib/Relativity/LorentzGroup/Restricted/Basic.lean`, line 62 ([source](https://github.com/leanprover-community/physlib/blob/7d983883c51c3b2519026b9fff4a1d9d6bc44ad2/Physlib/Relativity/LorentzGroup/Restricted/Basic.lean#L62)):

```lean
/-- The restricted Lorentz group is connected. -/
semiformal_result "FXNL5" restricted_isConnected {d : ℕ} :
  IsConnected (restricted d : Set (LorentzGroup d))
```

The signature is copied unchanged; only the name and the namespace differ. The same file defines `restricted d` (line 26) with the doc string "The restricted Lorentz group comprises the proper and orthochronous elements of the Lorentz group.", and the same proposition is the hypothesis `h1` of `LorentzGroup.restricted_eq_identity_component_of_isConnected` (line 68). The [Physlib to-do list](https://physlib.io/todo), retrieved on 2026-11-30 and dated Nov 29, 2026 by the page, lists it as Semiformal Result `restricted_isConnected` with tag `FXNL5`. That page follows Physlib's `master` branch, not the pinned commit.

## What a solution is

A solution is one Lean file at `problems/lorentz-restricted-connected/solutions/v1/<login>.lean`. It starts with the metadata header (`contracts/RULES.md` 8) with `problem: lorentz-restricted-connected@1`, followed by the challenge's imports and theorem with `sorry` replaced by a proof. `starter/template.lean` is that file with the header filled in with placeholders. The theorem must keep the challenge's name and statement exactly.

## How it is judged

The judge (`tools/judge_lean.py`, runner `opp-judge-lean/1`) runs three steps and stops at the first that fails:

1. **Cheap gate** (`rejected`, code `gate`): the file is at most 200000 bytes of UTF-8 text without control or invisible characters, and contains none of the banned words anywhere, comments and strings included (the list is in `tools/judge_lean.py` and on the Lean track page).
2. **Header** (`rejected`, code `header`): the header is valid and names `lorentz-restricted-connected@1`, the version in the path.
3. **Comparator** (`rejected`, code `comparator`): `lake comparator --paranoid` checks, inside the Bubblewrap sandbox, that the solution's theorem has exactly the challenge's statement and depends on no axiom beyond `propext`, `Quot.sound` and `Classical.choice`. Only its exit status 0 is an acceptance.

The time limit is 600 seconds and every process has at most 7 GB of memory; a run over either limit is `inconclusive` (code `budget`).

## Review

The statement stays `provisional` until a Lean reviewer completes the semantic review (PRD "Admitting a problem"): its assumptions, domains and definitions, a check that it is not vacuously true, and a comparison with the cited result. Points to read for this statement:

- the definitions of `LorentzGroup d`, its topology, and `LorentzGroup.restricted d` at the pinned commit;
- whether the statement holds for every `d : ℕ`, including `d = 0`, as the upstream signature quantifies it;
- the cited result the reviewer compares it with, which the upstream file does not name.
