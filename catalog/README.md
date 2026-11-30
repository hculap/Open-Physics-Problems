# Catalog

The catalog lists open physics problems that have no verifier and no Lean statement yet: the
group "Open · not yet verifiable". Each entry is one file, `catalog/<id>.yaml`, whose `id` equals
its file name. The format is fixed by `contracts/schemas/catalog.schema.json` (PRD section
"Catalog entry"): a title, a summary, sources, a scientific status with the date it was checked,
and a `verifiable_slice` field that says what a checkable piece of the problem would be. Writing
that verifier or Lean statement is a contribution in its own right.

## Publication state

Every entry here is `state: draft`. A draft appears only in the labeled draft queue and in no
counter (RULES 1.3). A maintainer moves an entry to `published` after checking its sources, its
wording and its scientific status (human gate 4); `reviewed` needs a person who knows the field.
No agent writes `published` or `reviewed`.

The entries were researched by an agent on 2026-11-30 and carry `added_by: agent`. The index
credits `added_by` of a published entry to that GitHub login (RULES 9), so a maintainer who
publishes an entry sets `added_by` to the login that should get the credit.

## Scientific status

`status` is one of `open`, `claimed-resolution`, `resolved` and `needs-refresh`. An entry is
`claimed-resolution` only where a fetched source reports a solution; the claim is described in
`status_note` and has not been reviewed. `needs-refresh` marks an entry whose newest source is
old enough that its status should be re-checked; such an entry is published with that gap shown (D-040). No entry is `resolved`.

## The draft queue

| id | status | fields |
| --- | --- | --- |
| baryon-asymmetry | open | cosmology, particles-fields |
| cosmic-censorship | open | relativity, mathematical-physics |
| dark-energy | open | cosmology |
| dark-matter | open | cosmology, particles-fields |
| euler-36-entangled-officers | claimed-resolution | quantum-information |
| glass-transition | open | condensed-soft-matter, statistical-physics |
| high-temperature-superconductivity | open | condensed-soft-matter |
| hubble-tension | open | cosmology |
| kochen-specker-3d-minimum | open | quantum-mechanics, quantum-information, mathematical-physics |
| lennard-jones-clusters | needs-refresh | condensed-soft-matter |
| mub-dimension-6 | claimed-resolution | quantum-information |
| navier-stokes-existence-smoothness | open | classical-mechanics, mathematical-physics |
| neutrino-mass | open | particles-fields |
| npt-bound-entanglement | open | quantum-information |
| physlib-circular-coil-field | open | electromagnetism |
| physlib-hydrogen-essentially-self-adjoint | open | quantum-mechanics, mathematical-physics |
| physlib-restricted-lorentz-group-connected | open | relativity, mathematical-physics |
| physlib-simple-pendulum-period | open | classical-mechanics |
| quantum-codes-better-parameters | open | quantum-information |
| quantum-gravity | open | relativity, particles-fields |
| regular-tetrahedra-packing | needs-refresh | condensed-soft-matter, mathematical-physics |
| sic-povm-existence | open | quantum-information, mathematical-physics |
| strong-cp-problem | open | particles-fields |
| werner-state-two-copy-distillability | claimed-resolution | quantum-information |
| yang-mills-mass-gap | open | particles-fields, mathematical-physics |

The research sweep covered Wikipedia's list of unsolved problems in physics, John Baez's "Open
Questions in Physics", Alan Coley's "Open problems in mathematical physics" (arXiv 1710.02105),
the five open problems in quantum information of Horodecki, Rudnicki and Życzkowski
(arXiv 2002.03233), and the Physlib to-do list. The four `physlib-*` entries ask for Lean proofs
of results Physlib lists as missing; they make no claim that the physics is open.

## Checking

    uv run tools/dev/catalog_check.py            # schema, ids, file names, source URLs
    uv run tools/dev/catalog_check.py --online   # also request every source (2xx/3xx)

The `catalog` route of `check-pr` applies the schema, unique ids and well-formed `https` sources
to every catalog PR; whether a source resolves is checked with `--online`.

## Sources fetched for the draft queue

Every source below was opened and read on 2026-11-30 while the entries were written, and every
`sources` URL of every entry is in this table. The HTTP status is the answer to a plain GET
without following redirects.

Requested on 2026-11-30 (UTC) by `uv run tools/dev/catalog_check.py --online --markdown`.

| HTTP status | URL |
| --- | --- |
| 200 | https://arxiv.org/abs/1001.0586 |
| 200 | https://arxiv.org/abs/1710.02105 |
| 200 | https://arxiv.org/abs/2002.03233v2 |
| 200 | https://arxiv.org/abs/2104.05122 |
| 200 | https://arxiv.org/abs/2306.13319v7 |
| 200 | https://arxiv.org/abs/2403.05230v2 |
| 200 | https://arxiv.org/abs/2501.03970 |
| 200 | https://arxiv.org/abs/2601.13475 |
| 200 | https://arxiv.org/abs/2607.21367 |
| 200 | https://arxiv.org/abs/2607.24309 |
| 200 | https://arxiv.org/abs/2608.08836 |
| 200 | https://arxiv.org/html/2306.13319v7 |
| 200 | https://en.wikipedia.org/wiki/List_of_unsolved_problems_in_physics |
| 200 | https://github.com/google-deepmind/formal-conjectures/issues/6918 |
| 200 | https://github.com/leanprover-community/physlib/blob/master/Physlib/ClassicalMechanics/Pendulum/SimplePendulum/PeriodFormula.lean#L140 |
| 200 | https://github.com/leanprover-community/physlib/blob/master/Physlib/Electromagnetism/Current/CircularCoil.lean#L32 |
| 200 | https://github.com/leanprover-community/physlib/blob/master/Physlib/QuantumMechanics/Hydrogen/Basic.lean#L36 |
| 200 | https://github.com/leanprover-community/physlib/blob/master/Physlib/Relativity/LorentzGroup/Restricted/Basic.lean#L61 |
| 200 | https://google-deepmind.github.io/formal-conjectures/src/FormalConjectures/OpenQuantumProblems/%C2%AB13%C2%BB/ |
| 200 | https://math.ucr.edu/home/baez/open_questions.html |
| 200 | https://physlib.io/todo |
| 200 | https://www-wales.ch.cam.ac.uk/~wales/CCD/jon/structures/LJ.html |
| 200 | https://www.claymath.org/millennium/navier-stokes-equation/ |
| 200 | https://www.claymath.org/millennium/yang-mills-the-maths-gap/ |
| 200 | https://www.codetables.de/QECC.php?q=4&n=20&k=2 |
| 200 | https://www.codetables.de/QECC/index.html |
| 200 | https://www.codetables.de/main.html |

Also read and not cited as sources: the PDF copies of arXiv 2002.03233v2 and 1710.02105 (for the
problem statements and the cosmic censorship section), and the codetables.de menu and qubit
table pages. Web searches on the same day looked for newer results on SIC-POVMs (Zauner's
conjecture), on bound entanglement with a negative partial transpose and the two-copy
distillability of Werner states, on the Kochen–Specker lower bound and on the tetrahedra
packing record; every result an entry relies on is one of the sources above.
