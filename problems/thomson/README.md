# Thomson family: maintainer notes

The problem statement for participants is `statement.md`. This file is for the people who review the family. It records why each launch size was proposed, where each baseline number comes from, and how to check both.

The family and its eight instances are `state: published`, without a person's review (DECISIONS D-040): human gate 4, where a person confirms the launch sizes, was waived for the launch, and an agent source check stands in for it (`docs/build/evidence/content-check/families.yaml`). Human gate 5 is still open: the Cambridge Cluster Database (CCD) maintainers have not agreed to the reuse of their coordinate files, so those files stay out of the repository.

| path | owner | what it is |
| --- | --- | --- |
| `problem.yaml` | thomson slice | family definition, instances (all published, D-040) |
| `statement.md` | thomson slice | the problem as participants read it |
| `baselines/n-NNNN.yaml` | thomson slice | published value, reference configuration, `recomputed` (copied from the reference record) |
| `starter/` | thomson slice | optimizer sketch, drawing script, an example submission |
| `verifier.py`, `schema.json`, `tests/` | numeric-judge slice | the judge's family files |
| `tools/dev/baselines.py` | thomson slice | creates, re-fetches and recomputes the baselines |
| `tools/reference_convert.py` | thomson slice | turns a reference configuration into the solution document the judge runs |

## Launch instances (published as proposed, D-040; human gate 4 waived, not passed)

The PRD asks for 5 to 10 selected record instances plus warm-ups. Each one is assessed for baseline quality, the compute a participant needs, verification cost, scientific interest and a plausible chance of progress, and "a larger N is not by itself a better target". The proposal has 6 record instances and 2 warm-ups, 8 sizes in all.

All sizes come from the CCD table's contiguous range N = 10 to 400. Point groups are as the table prints them. Verification cost is the wall time of `tools/dev/baselines.py --recompute` for the linked coordinate file. It was measured on 2026-11-30 on the aarch64 build machine as a local diagnostic, and the pinned x86_64 runner will differ. Participant compute is the time of one step of `starter/optimize.py` on the same machine. A step is one force and one energy evaluation in pure Python, O(N²), and the time includes interpreter start-up spread over 10 steps.

| instance | N | kind | point group | baseline quality | compute a participant needs | verification cost | scientific interest | chance of progress |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `n-0010` | 10 | warmup | D_{4d} | 32.7169494, 7 decimals. The file's own comment line prints 32.7169494601, which truncates to the table value. The enclosure lies inside the truncation interval. | 45 pairs, about 0.006 s per step | 0.27 s | a first task that tests a setup end to end | the PRD expects small-N records to be optimal; warm-up only |
| `n-0032` | 32 | warmup | I_{h} | 412.2612746, 7 decimals. Deeter prints 412.2612746505, which truncates to the table value. Rounding would give 412.2612747. The enclosure lies inside the truncation interval. | 496 pairs, about 0.006 s per step | 0.25 s | a first optimisation task on an icosahedral configuration | as for `n-0010`; warm-up only |
| `n-0100` | 100 | record | T | 4448.3506343. It agrees with Deeter's 4448.350634331 under either convention. The enclosure lies inside the truncation interval. | 4950 pairs, about 0.011 s per step | 0.30 s | the smallest record size, cheap enough for every participant | low: two independent searches agree to 7 decimals |
| `n-0176` | 176 | record | C_{1} | 14199.3547756. It agrees with Deeter's 14199.35477563. The enclosure lies inside the truncation interval. | 15400 pairs, about 0.019 s per step | 0.29 s | a size with no symmetry, between 100 and 200 | low to moderate: in this range the table was revised after 2006 (it credits updates from Deeter's site), and for several C_{1} sizes between 149 and 309 the printed value is below the energy of the linked file |
| `n-0200` | 200 | record | D_{2} | 18438.8427175. It agrees with Deeter's 18438.84271753. The enclosure lies inside the truncation interval. | 19900 pairs, about 0.022 s per step | 0.31 s | a mid-range size with low symmetry | low: two independent searches agree to 7 decimals |
| `n-0282` | 282 | record | I | 37147.2944184. Deeter prints 37147.29441846, which truncates to the table value. Rounding would give 37147.2944185. The enclosure lies inside the truncation interval and outside the rounding interval. | 39621 pairs, about 0.039 s per step | 0.36 s | the PRD's worked example. EinsteinArena already has this size (PRD), so results can be compared | low: EinsteinArena already works on this size (PRD), and two searches agree |
| `n-0312` | 312 | record | C_{2} | 45629.3138040. It agrees with Deeter's 45629.31380400. The enclosure lies inside the truncation interval. | 48516 pairs, about 0.047 s per step | 0.40 s | a low-symmetry size above 300 | low to moderate: Deeter's value is about 2e-8 below the linked file's energy, under the margin |
| `n-0400` | 400 | record | T | 75582.4485122. It agrees with Deeter's 75582.44851221 and with the second CCD table (PRB 79, 224115). The enclosure lies inside the truncation interval. | 79800 pairs, about 0.073 s per step | 0.48 s | the largest size of the contiguous range | low: three tables agree to 7 decimals |

"Enclosure" means our judge's certified enclosure of the coordinate file the table row links. The enclosures are listed under "Reference configurations".

### Sizes considered and left out

- **N = 300, 149, 302, 303, 309 (C_{1} candidates).** The table prints a value below the energy of the coordinate file it links, by about 1.1e-7 to 1.8e-7. That is outside the truncation interval and outside the rounding interval. In each case the printed value equals the truncation of Deeter's longer value, which suggests that the value was updated and the file was not. The published interval and the recomputed reference would not overlap, and every literature claim would start `blocked-discrepancy`. N = 300 was in the first draft and was replaced by N = 176.
- **N = 263, 360, 377, 380, 381, 382, 388, 392.** Deeter's notes on the CCD table flag these sizes. They report a value that differs from its point set, an improved arrangement, or a misidentified symmetry.
- **N = 14, 361, 367, 384, 432.** The table value matches rounding, not truncation, of Deeter's longer value. That contradicts the basis used for this family.
- **N = 972.** The row links `xyz/872.xyz`, which answers HTTP 404. The baseline's configuration must be the file the row links.
- **N above 400.** The table holds only selected sizes there. The PRD's second database (Riesz s = 1, N = 512 to 9913, Amore and Wales 2026) is a separate source and is not used at launch. For N = 572, 672 and 762 the two databases print different values.

## Uncertainty basis

The table prints 7 decimals and states no error bound, so the basis is an assumption we name (RULES 5.3). These baselines use **`assumed-truncation`**: the interval is `[v, v + 1e-7]` and `half_width` is `1e-7`. Three pieces of evidence support it:

1. **The same database.** The coordinate file for N = 10 prints `Energy of minimum  1=       32.7169494601` in its comment line, and the table prints 32.7169494. Rounding would print 32.7169495.
2. **An independent table.** Wayne Deeter's table of best known minima (https://deetour.net/oppp/thomson/, retrieved 2026-11-30) prints 13 significant digits in the rows used here. The CCD table credits it for updates. Of the 395 sizes the two tables share, 183 match truncation only, 5 match rounding only (N = 14, 361, 367, 384, 432), 206 match both, and 1 matches neither (N = 482). Among the proposed instances, `n-0010`, `n-0032` and `n-0282` match truncation only. The rest match both.
3. **The linked files.** Our judge's enclosure of each proposed instance's coordinate file truncates to the printed value. For `n-0282` it is 37147.294418462253…, which lies inside `[37147.2944184, 37147.2944185]` and outside the rounding interval `[37147.29441835, 37147.29441845]`.

The PRD's baseline example shows `n-0282` with `assumed-rounding` and `half_width: "5e-8"`. Under rounding, the published interval of `n-0282` would not overlap the recomputed enclosure of the table's own file, and the instance would open with every literature claim blocked. The deviation is reported to the lead and needs a person's confirmation.

## Reference configurations

Each baseline's `reference_config` names the coordinate file that its table row links. It records the https URL, the file's `sha256`, the format `ccd-thomson-xyz`, `redistributed: false` and `path: null`. The files are not committed. The table states no terms of reuse. The CCD home page states no licence either: its only usage notice says "PLEASE NOTE THAT LINKS FROM ANY COMMERCIAL ORGANISATIONS TO THIS SITE ARE ENTIRELY UNAUTHORISED AND UNWELCOME." Redistribution therefore waits for the maintainers' consent (gate 5).

The `ccd-thomson-xyz` format, as `tools/reference_convert.py` reads it:

- The file is ASCII with LF line ends.
- Line 1 is the point count, which must equal N. Line 2 is a free comment.
- Then come exactly N lines `<label> <x> <y> <z>`, followed only by empty lines.
- Each coordinate must already match the family schema's decimal grammar. It is copied verbatim as decimal text, never through a float.
- File order is kept, because the order fixes the summation order of the enclosure.
- The count line decides the instance: the document is for `thomson/n-<N as 4 digits>`. A file with the wrong count is judged `rejected` (`problem-mismatch`) for the instance referenced, never re-targeted.

`convert(family, fmt, data)` returns the solution document, and `document_bytes(doc)` gives its canonical JSON, the bytes that are judged and whose sha256 is a reference record's `payload_sha256`. The record workflow's reference job and `--recompute` both call it, so they judge the same payload. The module is a runner file of `opp-judge-numeric/1` (RULES 11).

`recomputed` is filled only by copying a `reference` record that the `record` workflow's reference job writes on `records` (RULES 5.3, DECISIONS D-021). All eight were copied at e928b2d, on Szymon's decision (D-040), from reference runs 46377103435 to 46377175080; each baseline's comment names its record. `uv run tools/dev/baselines.py --recompute` is the local diagnostic. It downloads each file into the git-ignored `.opp/baselines/`, checks the hash before reading the file, converts it, and runs the main-branch judge with kind `reference`. It prints the outcome, the enclosure and the spec_id, and it writes nothing into the baselines. Run on 2026-11-30, local aarch64:

| instance | enclosure lo | enclosure hi | inside the truncation interval |
| --- | --- | --- | --- |
| `n-0010` | 32.716949460147588154589081705767 | 32.716949460147588154589081705768 | yes |
| `n-0032` | 412.261274650529310123319868983188 | 412.261274650529310123319868983189 | yes |
| `n-0100` | 4448.350634331272874155577671304892 | 4448.350634331272874155577671304893 | yes |
| `n-0176` | 14199.354775648023040445554210165867 | 14199.354775648023040445554210165868 | yes |
| `n-0200` | 18438.842717530407283008063771009615 | 18438.842717530407283008063771009616 | yes |
| `n-0282` | 37147.294418462253864645069586490833 | 37147.294418462253864645069586490834 | yes |
| `n-0312` | 45629.313804021627251408444937179437 | 45629.313804021627251408444937179438 | yes |
| `n-0400` | 75582.448512214003741522885299153398 | 75582.448512214003741522885299153400 | yes |

## Checking the baselines

```
uv run tools/dev/baselines.py --verify            # check N8: re-fetch every published value
uv run tools/dev/baselines.py --recompute --family thomson
```

`--verify` re-fetches the table and checks each baseline against it. The row for N must be unique, its printed value must equal `published.value` exactly, the quote must still match the row, and `reference_config.source` must be the file the row links. Decimals, basis, half-width and retrieval date must be consistent. It exits 1 on any mismatch or fetch failure.

New baselines are written with `uv run tools/dev/baselines.py --create thomson/n-NNNN` from the fetched row and file, never by hand.

## Starter

- `starter/optimize.py` is an optimizer sketch: projected gradient descent from seeded random points. Its output is deterministic across platforms.
- `starter/draw.py` draws a solution file as an SVG of both hemispheres.
- `starter/n-0010.json` is an example submission for the warm-up `n-0010`, produced by `uv run problems/thomson/starter/optimize.py 10 --steps 20 --seed 1`. It is valid and not optimal. It was generated, not copied from any table.

## Citing the source

The CCD asks for this general citation on its home page (https://www-wales.ch.cam.ac.uk/CCD.html): *The Cambridge Cluster Database, D. J. Wales, J. P. K. Doye, A. Dullweber, M. P. Hodges, F. Y. Naumkin F. Calvo, J. Hernández-Rojas and T. F. Middleton, URL http://www-wales.ch.cam.ac.uk/CCD.html*. The table page cites *David J. Wales and Sidika Ulker, Structure and Dynamics of Spherical Crystals Characterised for the Thomson Problem, Phys. Rev. B, 74, 212101 (2006)*. Both are in `problem.yaml` `references`. The home page also says: "If you can improve on any of these lowest minima or wish to deposit results then please get in contact with us".
