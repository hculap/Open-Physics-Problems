# The formal environment and the Physlib shortlist

`formal/` is the single Lean environment of the formal track (`tests/lean_judge/test_formal_env.py`). Every formal family is judged in it, and no family brings its own toolchain or manifest.

| File | What it is |
| --- | --- |
| `lean-toolchain` | The Lean version, `leanprover/lean4:v4.36.0`. |
| `lakefile.toml` | The judge project: Physlib at `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2` (tag v4.36.0), and the `Challenge` and `Solution` libraries. |
| `lake-manifest.json` | Every package at a full revision. Physlib's manifest pins Mathlib. |
| `comparator.json` | The comparator configuration template. The judge fills in the theorem and the permitted axioms of the family it judges. |
| `Challenge.lean` | The self-test challenge, kept here so the project builds on its own. At judge time the family's `Challenge.lean` replaces it. |
| `SHORTLIST.yaml` | The candidates for formal challenges from the Physlib to-do list (below). It is not an environment file and is not part of `env_id`. |

The first four files are the environment (`oppcore.FORMAL_ENV_FILES`). Changing any of them changes `env_id` and needs a `lean` approval (D-027).

## The shortlist

`SHORTLIST.yaml` is the shortlist from the PRD's family table: "Each candidate goes on a shortlist with its declaration, imports, missing work, upstream revision and reviewer". An agent wrote it, and nothing in it is reviewed.

Each entry has these fields:

- `declaration`: the to-do item (`TODO`, `informal_lemma`, `informal_definition` or `semiformal_result`), with its file, the line of the command and the text quoted verbatim from Physlib at the pin, doc comment included;
- `upstream`: the repository, the pinned revision and a link of the form `…/blob/<40 hex>/<path>#L<n>`;
- `todo_page`: whether [physlib.io/todo](https://physlib.io/todo) lists the item and with which tag;
- `imports`: the module that holds the item;
- `existing`: related declarations at the pin, each with a link to its line;
- `missing_work`: what the source shows is still missing;
- `kind`: `proof` when the statement exists upstream or can be written with declarations that exist at the pin, `formalize` when a definition, a hypothesis or the statement itself is still missing;
- `status`: `candidate`, or `excluded` with a `reason`;
- `reviewer: null`, until a Lean reviewer takes the entry;
- `family`: the family made from the entry (published under D-040), or `null`.

The to-do page follows Physlib's `master` branch, while the shortlist quotes the pinned files. The page's line numbers, and some module paths, differ from the pin. Two pinned TODOs (the spectrum of multiplication operators) are proved on `master` and no longer listed. Their entries say so, with links to the `master` lemmas.

Two checks keep the shortlist honest:

- `uv run pytest tests/formal` runs offline. It checks the fields, that every revision equals `lake-manifest.json` and `lakefile.toml`, the link form and its agreement with file and line, the lean slice's leads, and the link between entries and families.
- `uv run tests/formal/check_upstream.py` fetches the pinned files from GitHub, or reads a checkout given with `--physlib <dir>`. It checks that every quote is a verbatim run of lines holding the command at the recorded line, and that every `existing` link points at a line declaring that name.

## Families from the shortlist

Four entries became families, published on Szymon's decision (D-040) without a person's read. Each is a faithful transcription: the statement exists in Physlib at the pin, or uses only declarations that exist there.

| Family | Shortlist source | Statement |
| --- | --- | --- |
| `lorentz-restricted-connected` | semiformal result `LorentzGroup.restricted_isConnected`, `Restricted/Basic.lean:62` | the upstream signature, unchanged |
| `solid-sphere-inertia-tensor` | informal lemma `RigidBody.solidSphere_inertiaTensor`, `SolidSphere.lean:80` | the formal statement in its doc string, with `RigidBody.solidSphere` qualified |
| `qho-hamiltonian-essentially-self-adjoint` | informal lemma `hamiltonian_essentially_self_adjoint`, `HarmonicOscillator/Basic.lean:336` | its dependency `hamiltonian` and `LinearPMap.IsEssentiallySelfAdjoint` |
| `qho-number-operators-essentially-self-adjoint` | TODO, `HarmonicOscillator/NumberOperator.lean:298` | `numberOperator` and `LinearPMap.IsEssentiallySelfAdjoint`, for every `i : Fin d` |

Every family has the same state:

- `state: published` with `published_by` (D-040, `read_by_person: false`), `statement.review: provisional`, `kind: formalize` (Known result · formalize) and `source: physlib`;
- `difficulty: 3` as a placeholder, which the curator sets at review.

The self-test `selftest-lean` stays a hidden self-test, and the formal track has no public warm-up (DECISIONS D-048).

The fidelity and capacity entries in `QuantumInfo` are faithful and elaborate at the pin, but they were held back for cost. The trusted prefetch compiles every formal family's imports from source inside the 30-minute `lean-judge` job. `QuantumInfo.States.Mixed.Fidelity` alone compiled 45 QuantumInfo modules, 390 s of wall time on 8 cores.

To make another family from an entry:

1. Write `Challenge.lean` with one theorem in the `OpenPhysicsProblems.` namespace, proved by `sorry`. Keep the doc comment free of the gate's banned words, and of URLs with `#L` anchors, which read as `#` commands.
2. Write `problem.yaml` and `statement.md` following an existing family.
3. Generate `starter/template.lean` with `judge_lean.solution_template`.
4. Set `family` in the entry.
5. Run `uv run pytest tests/formal tests/lean_judge`, and run the prefetch (`uv run tools/judge_lean.py prefetch`) with a toolchain. The prefetch builds each challenge.

## Build record

Every challenge was compiled against the pinned environment by the judge's trusted prefetch, `uv run tools/judge_lean.py prefetch`. For each formal family, the prefetch stages the judge project and runs `lake build Challenge` in it.

The run used an 8-core ARM64 machine on 2026-11-30, with Lean 4.36.0 and Lake 5.0.0 installed outside the repository (`OPP_LAKE`), the Mathlib cache already downloaded, and Physlib's build directory and Lake's artifact cache (`$XDG_CACHE_HOME/lake`) emptied first. That is the state of a CI run, since the `lean-judge` job writes no cache.

The families build in alphabetical order and share Physlib modules, so each time is the extra cost given the families before it.

| Family | `lake build Challenge` exit | Time | Physlib modules compiled | Module-seconds |
| --- | --- | --- | --- | --- |
| `lorentz-restricted-connected` | 0 | 184 s | 55 | 407 |
| `qho-hamiltonian-essentially-self-adjoint` | 0 | 83 s | 16 | 156 |
| `qho-number-operators-essentially-self-adjoint` | 0 | 93 s | 13 | 105 |
| `selftest-lean` | 0 | 33 s | 10 | 43 |
| `solid-sphere-inertia-tensor` | 0 | 21 s | 3 | 13 |

The whole prefetch exited 0 in 439 s: 22 s for `lake exe cache get` and 414 s for the five builds. No Mathlib module was rebuilt. Each build warns only that the challenge uses `sorry`.

The hosted runner has 2 CPUs, against 8 here, and the compile work is 724 module-seconds. The hosted cost is an estimate until a hosted run measures it.

With Lake's artifact cache filled, the same five builds took 10 to 21 s each and compiled nothing.

## Review

The four families are published under D-040 with the "Not reviewed by a person" label. A statement stays `provisional`, and a family short of `reviewed`, until people review it (PRD "Admitting a problem"):

- a Lean reviewer reads the statement: assumptions, domains and definitions, that it is not vacuously true, and how it compares with the cited result;
- a `scientific` reviewer approves the family;
- a `problem` PR on a formal family needs both approvals (D-027);
- a decision file records each review (`docs/build/HANDOVER.md` section 9).

Each `statement.md` ends with the points a reviewer should read for that statement.
