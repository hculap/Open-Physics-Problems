# Catalog source check: the lead's decisions (D-040)

The source of these decisions is `catalog.yaml` in this folder: a fresh reviewer agent's report on 25 entries, with 15 `pass`, 8 `gaps` and 2 `fail`. All 27 named source URLs loaded. Neither fail comes from a source that disagrees with an entry.

| Entry | Reviewer verdict | Lead decision |
| --- | --- | --- |
| kochen-specker-3d-minimum | fail | The verifiable slice said that any system smaller than 31 "does not settle the minimum". That is wrong for 24 directions, which would meet the entry's own cited lower bound of 24. The reviewer named the fix, and the sentence is corrected to say so; no source or number changed. **Published only if a second fresh reviewer passes the corrected entry** (`catalog-recheck.yaml`). The reviewer's two other points stay as known gaps: the independent 2023 lower bound, and the omitted earlier bound of 23. |
| physlib-restricted-lorentz-group-connected | fail | Every source claim checks out, but the repository already holds this as the Lean family `problems/lorentz-restricted-connected`, which is published. **Stays `draft`.** The catalog is for problems without a verifier or Lean statement (catalog/README.md). |
| lennard-jones-clusters | gaps | The only source is a page marked (c) 1997. catalog/README.md says `needs-refresh` marks an entry whose newest source is old enough that its status should be re-checked. **Status changed `open → needs-refresh`**, which says less, not more. This is checked again in `catalog-recheck.yaml`. |
| the other 7 `gaps` entries | gaps | Published with the reviewer's reader-facing gap texts as `known_gaps`, verbatim. |
| the 15 `pass` entries | pass | Published. |

The three claimed-resolution entries (mub-dimension-6, euler-36-entangled-officers and werner-state-two-copy-distillability) use the right status word, according to the reviewer. `resolved` is person-only, so they stay `claimed-resolution`.

catalog/README.md now says that a `needs-refresh` entry is published with that gap shown (D-040). Before, it said such an entry should be re-checked before publication.

## Second check (catalog-recheck.yaml)

A second fresh reviewer, which took no part in the first check, re-checked both changed entries in full. Both came back `gaps`, with no `fail`.

- **kochen-specker-3d-minimum.** The corrected sentence is logically right against the named sources. The reviewer found a newer preprint, arXiv 2611.35799v1 (Li and Ganesh, 26 November 2026), that claims a certified lower bound of 25; it is version 1 only, with no journal reference, and is not one of the entry's sources. The entry's text is not changed. The claim would be shown to readers as the first known gap. **Stays `draft`**: the entry failed the first check, and D-040(d) and the goal say a failed item stays draft. Publishing the corrected and re-checked entry needs Szymon's own word.
- **lennard-jones-clusters.** `needs-refresh` fits the README definition. **Published, with its five gaps.**

Published: 15 `pass` entries and 8 `gaps` entries (Lennard-Jones included), 23 in all. Two entries stay drafts: kochen-specker-3d-minimum and physlib-restricted-lorentz-group-connected.
