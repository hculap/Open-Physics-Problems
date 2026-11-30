# Thomson problem: N charges on a sphere

Place N unit point charges on the unit sphere so that their Coulomb energy is as small as possible. Each instance fixes N. A submission is a configuration of N points. The judge returns a certified enclosure of its energy, and a result counts as a record only when it beats the best enclosure on record by a certified margin.

**Status: published, not reviewed by a person.** The family and every instance are `state: published` and accept submissions. The maintainer published them without an expert's read (DECISIONS D-040), after an agent checked this page against its sources; human gate 4, where a person confirms the launch sizes, was waived for the launch. The gaps the check found are listed on the problem page.

## Represented object

A submission for instance `n-NNNN` is a list of exactly N non-zero vectors in three dimensions, `payload.points`, each written as `[x, y, z]`. Each vector stands for a point on the unit sphere: its direction `v/|v|`. The verifier projects every vector onto the sphere itself, so vectors need not have unit length. The verifier never tests `|v| = 1` with a tolerance.

## Equivalent inputs

- Two vectors that are positive multiples of each other, such as `(1, 0, 0)` and `(2, 0, 0)`, are the same point. A file that contains both is rejected as a duplicate direction.
- Antipodal vectors, such as `(1, 0, 0)` and `(-1, 0, 0)`, are two different points.
- Equivalence is decided exactly, on the decimal inputs read as rational numbers, never on floating-point or interval values.
- The order of the points does not matter to the energy. Any rotation or reflection of a configuration has the same energy. The allowed symmetries are the orthogonal group O(3) and permutations of the points.

## Number format

Every coordinate is a JSON string holding a decimal number. It has an optional minus sign, an integer part without leading zeros, an optional fraction and an optional exponent of at most three digits, and at most 120 characters in all. The pattern is matched against the whole string, so a trailing newline is rejected. Examples are `"0"`, `"-0.25"` and `"1.5e-3"`. Bare JSON numbers, `NaN`, `Infinity`, whitespace, underscores and fractions such as `1/3` are rejected. `schema.json` gives the exact grammar.

## Units and normalization

The charges are unit charges on the unit sphere, and the energy is dimensionless:

```
E = Σ_{i<j} 1 / |u_i − u_j|,   u_i = v_i / |v_i|
```

This is the Riesz s = 1 energy of the unit vectors. Normalization is done by the verifier.

## Score and outcomes

The verifier returns a certified enclosure `{"lo", "hi"}` of E. It computes the enclosure with Arb ball arithmetic through python-flint, using only addition, subtraction, multiplication, division and square roots, and rounds it outward to decimal text. Each pair distance is computed from the componentwise differences of the unit vectors, `sqrt(Σ (u_i − u_j)²)`. Lower is better (`objective: minimize`).

- `accepted`: every pair of points is certified apart, and the score encloses the exact energy of the configuration as written.
- `rejected`: wrong number of points, a zero vector, a duplicate direction, or a coordinate in the wrong format. The reason is named.
- `inconclusive`: either a pair could not be certified apart at the last rung of the precision ladder (128, 192, 256 bits), or the time or memory budget ran out. This says nothing about the configuration.
- `error`: the judge or its environment failed. This also says nothing about the configuration.

A precision setting alone does not make a number accurate. That is why the score is an enclosure and not a value. An enclosure that cannot separate two points proves neither that they coincide nor that they differ.

## Size limits

| limit | value |
| --- | --- |
| solution file | at most 1000000 bytes (`verifier.max_solution_bytes`) |
| one coordinate | at most 120 characters |
| points | exactly N, the instance's `params.n` |
| verifier time | 300 seconds wall clock (`verifier.time_limit_s`) on the pinned runner |
| memory | 2 GiB address space for the verifier process |

Running out of time or memory ends as `inconclusive`. The authoritative run is the `record` workflow's run on the pinned runner, and a local run is a diagnostic.

## Records and claims

The record margin is `min_improvement = 1e-6`, an absolute energy. A candidate C sets a platform record on an instance only if

```
C.hi + 1e-6 < L
```

where L is the lowest `lo` among the recomputed reference and every earlier valid result on that instance. Earlier and later are ordered by first submission, not by merge order. Every comparison is exact rational arithmetic on the decimal strings. A result inside the margin is valid and sets no record.

A result can carry these claims, each a separate field. The site never shows a stronger claim than the field says.

- **valid**: an accepted evaluation is in effect under the instance's current specification id.
- **platform record**: the result beat, by the margin, the recomputed reference and every earlier valid result.
- **literature**: an improvement over the published value. It needs a certified gap to the published interval and to the recomputed reference, plus a reviewer's decision file, before it becomes `confirmed`. Until then it is at most `eligible-pending-review`. It is `blocked-discrepancy` when the published interval and the recomputed reference do not overlap and no explanation has been recorded.
- No result on this family ever marks the problem resolved. Only a domain reviewer's decision file can do that.

Each instance's baseline holds two pieces of evidence:

- **Published**: the value as the Cambridge Cluster Database table prints it, to 7 decimals. Its interval comes from a stated assumption about the printing, truncation toward zero. It describes the publication and is never a certified bound.
- **Recomputed**: our judge's enclosure of the coordinate file the table links, with that file's SHA-256. This is the reference for platform records. Until a `reference` record exists for the current specification, no result on the instance sets a record.

## Instances

| instance | N | kind | published energy (CCD table, as printed) |
| --- | --- | --- | --- |
| `n-0010` | 10 | warmup | 32.7169494 |
| `n-0032` | 32 | warmup | 412.2612746 |
| `n-0100` | 100 | record | 4448.3506343 |
| `n-0176` | 176 | record | 14199.3547756 |
| `n-0200` | 200 | record | 18438.8427175 |
| `n-0282` | 282 | record | 37147.2944184 |
| `n-0312` | 312 | record | 45629.3138040 |
| `n-0400` | 400 | record | 75582.4485122 |

Warm-ups are small instances whose records are most likely optimal. They are for testing a setup and count in no ranking. `README.md` gives the reasons for each size and the evidence for the uncertainty basis.

## References

- David J. Wales and Sidika Ulker, Structure and Dynamics of Spherical Crystals Characterised for the Thomson Problem, Phys. Rev. B, 74, 212101 (2006). It is cited as on the table page.
- The Cambridge Cluster Database, D. J. Wales, J. P. K. Doye, A. Dullweber, M. P. Hodges, F. Y. Naumkin F. Calvo, J. Hernández-Rojas and T. F. Middleton, URL http://www-wales.ch.cam.ac.uk/CCD.html. This is the general citation the database asks for on its home page.
- Global Minima for the Thomson Problem, the table the baselines come from: https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html. It was retrieved on 2026-11-30.
