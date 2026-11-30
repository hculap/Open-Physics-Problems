# Pipeline self-test (Thomson verifier)

**This is a pipeline self-test, not a scientific problem.** It exists so the judge, the record pipeline and the index can be exercised on real records without touching a real leaderboard. The family is `state: draft` and `selftest: true`: it is excluded from every list, counter and ranking, its page is built but not linked, and results on it earn no credit. It stays in the repository as the canary for audits.

The verifier is a byte-identical copy of `problems/thomson/verifier.py`, and `schema.json` is a copy of the Thomson schema. The family has its own copy so that a version bump made to test re-verification never touches the real Thomson family.

## Represented object

A submission for instance `n-000N` is a list of N non-zero vectors in three dimensions. Each vector stands for a point on the unit sphere: its direction `v/|v|`. The verifier projects every vector onto the sphere itself, so vectors need not have unit length.

## Equivalent inputs

- Two vectors that are positive multiples of each other, such as `(1, 0, 0)` and `(2, 0, 0)`, are the same point. A file that contains both is rejected as a duplicate direction.
- Antipodal vectors, such as `(1, 0, 0)` and `(-1, 0, 0)`, are two different points.
- Equivalence is decided exactly, on the decimal inputs read as rational numbers, never on floating-point or interval values.
- The order of the points does not matter, and any rotation or reflection of a configuration has the same energy (allowed symmetries: the orthogonal group O(3) and permutations of the points).

## Number format

Every coordinate is a JSON string holding a decimal number: an optional minus sign, an integer part without leading zeros, an optional fraction and an optional exponent of at most three digits, at most 120 characters in all, matched against the whole string (a trailing newline is rejected). Examples: `"0"`, `"-0.25"`, `"1.5e-3"`. Bare JSON numbers, `NaN`, `Infinity`, whitespace, underscores and fractions such as `1/3` are rejected.

## Units and normalization

The charges are unit charges on the unit sphere, and the energy is dimensionless: `E = Σ_{i<j} 1 / |u_i − u_j|`, the Riesz s = 1 energy of the unit vectors `u_i = v_i / |v_i|`. Normalization is done by the verifier, never by a tolerance test on `|v| = 1`.

## Score and outcomes

The verifier returns a certified enclosure `{"lo", "hi"}` of the energy, computed with Arb ball arithmetic through python-flint using only addition, subtraction, multiplication, division and square roots, and rounded outward to decimal text. Each pair distance is computed from the componentwise differences of the unit vectors, `sqrt(Σ (u_i − u_j)²)`. Lower is better (`objective: minimize`). Outcomes:

- `accepted`: every pair of points is certified apart, and the score encloses the exact energy.
- `rejected`: wrong number of points, a zero vector, a duplicate direction, or a coordinate in the wrong format, with the reason named.
- `inconclusive`: a pair could not be certified apart at the last rung of the precision ladder (128, 192, 256 bits), or the time or memory budget ran out. This says nothing about the configuration.
- `error`: the judge or its environment failed.

## Instances and baselines

| instance | N | published energy (Wikipedia, as printed) |
| --- | --- | --- |
| `n-0002` | 2 | 0.500000000 |
| `n-0003` | 3 | 1.732050808 |
| `n-0004` | 4 | 3.674234614 |
| `n-0006` | 6 | 9.985281374 |

The self-test baselines have no recomputed reference (`recomputed: null`), so the first result on an instance seeds the frontier and a later, strictly better result sets a record. `starter/` holds one example file per instance.

## Physics context

The family reuses the Thomson problem: place N unit point charges on the unit sphere so that their Coulomb energy is as small as possible (`problems/thomson/statement.md`). The Thomson family takes its baselines from the Cambridge Cluster Database's table of global minima for the Thomson problem, and that table page cites Wales and Ulker (2006). The four self-test instances, N = 2, 3, 4 and 6, are here to exercise the pipeline. No result on this family is a scientific claim.

## References

These are the sources the Thomson family cites (`problems/thomson/problem.yaml`). The self-test's baseline values come from the source named in each file under `baselines/`.

- David J. Wales and Sidika Ulker, Structure and Dynamics of Spherical Crystals Characterised for the Thomson Problem, Phys. Rev. B, 74, 212101 (2006).
- The Cambridge Cluster Database, D. J. Wales, J. P. K. Doye, A. Dullweber, M. P. Hodges, F. Y. Naumkin F. Calvo, J. Hernández-Rojas and T. F. Middleton, URL http://www-wales.ch.cam.ac.uk/CCD.html
- Global Minima for the Thomson Problem (Cambridge Cluster Database table): https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
