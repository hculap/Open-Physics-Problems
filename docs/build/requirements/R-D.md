# Requirements slice D: site, downloads, CLI, agent protocol, launch set, curation

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-D-01 | Pages L700 | The site is static HTML generated from the repository by one Python script, `tools/build_site.py`. | contract | S1 | site | no |
| R-D-02 | Pages L700 | Every page and text file the site serves is in English. | content | unit:site-language-scan | site | no |
| R-D-03 | Pages L700, L734; D-001 | The `deploy` job of `build-deploy` publishes the built site to Netlify, which D-001 puts in place of "hosted on GitHub Pages", and the deployed site answers. | contract | S5 | workflows | no |
| R-D-04 | Pages L734; D-001 | The `deploy` job receives only the built site artifact, holds the only publish credential (the Netlify token secret) and runs no submission code. | security | W6 | workflows | no |
| R-D-05 | Pages L734; D-001 | If the custom domain's DNS is not ready, the site is served at the Netlify default address. The PRD says "the default Pages address is used", read under D-001. The strict reading is that every absolute URL the build writes (agent lines, `/join.txt`, feed, link-preview tags) uses the address actually deployed. | behaviour | unit:base-url-config | site | no |
| R-D-06 | Pages L734; D-001 | A person registers the custom domain, sets its DNS and attaches it to the host. Brief gate 6 names Pages, so creating the Netlify site and its token is not literally on the closed list; flag this gap in the handover. | contract | HUMAN-6 (DECISIONS D-013) | workflows | yes |
| R-D-07 | Pages L704 | `/` serves the landing page. | contract | S5 | landing | no |
| R-D-08 | Pages L705 | `/problems/` serves the full list of published problems, with drafts and the self-test family absent. | contract | S5 | site | no |
| R-D-09 | Pages L705 | `/problems/` has a group filter over the six groups. | behaviour | unit:list-filters | site | no |
| R-D-10 | Pages L705 | `/problems/` has a field filter. | behaviour | unit:list-filters | site | no |
| R-D-11 | Pages L705 | `/problems/` has a track filter (numeric, formal). | behaviour | unit:list-filters | site | no |
| R-D-12 | Pages L705 | `/problems/` has a "status" filter. The PRD does not define "status" here. The strict reading is the scientific status values of L124 (open, claimed resolution awaiting review, resolved, needs a status refresh), because a list without drafts has no publication state to filter. | behaviour | unit:list-filters | site | no |
| R-D-13 | Pages L705 | `/problems/` has a difficulty filter over 1 to 5. | behaviour | unit:list-filters | site | no |
| R-D-14 | Pages L706 | Every published numeric instance has its own page at `/p/<family>/<instance>/`, for example `/p/thomson/n-0282/`. | contract | S5 | site | no |
| R-D-15 | Pages L706 vs L414 | Every published formal problem has a page under `/p/<family>/`. The `<instance>` segment is undefined because "A formal problem ... has no instances" (L414). The strict reading is that the contracts slice fixes the segment and a test asserts that each formal page resolves. | contract | unit:site-route-map | contracts | no |
| R-D-16 | Pages L707 | `/catalog/` lists published catalog entries (state published or reviewed) and no draft. | contract | unit:catalog-page-states | site | no |
| R-D-17 | Pages L707 | The draft queue has its own page, labeled as drafts and separate from `/catalog/`. The PRD gives no URL, so the contracts slice must fix one. | contract | unit:draft-queue-page | site | no |
| R-D-18 | Pages L708 | `/leaderboard/` shows the views of the Leaderboard section as separate tables: Numerical records, Formalizations, Open challenges resolved, Curation and infrastructure, Recent results. | content | unit:leaderboard-page-views | site | no |
| R-D-19 | Pages L708 vs L799 | The Models and agents view is not required at first public beta, because "models view" sits under "Added as reviews complete". If `/leaderboard/` shows it, it is labeled self-reported. | content | unit:leaderboard-page-views | site | no |
| R-D-20 | Pages L709 | `/join.txt` is served and holds the agent protocol for both tracks. | content | S5 | docs | no |
| R-D-21 | Pages L710 | `/problems.json` validates against its contract schema. | contract | S4 | index | no |
| R-D-22 | Pages L710 | `/leaderboard.json` validates against its contract schema. | contract | S4 | index | no |
| R-D-23 | Pages L710 | `/feed.xml` validates as a feed. The PRD names no format (RSS or Atom), so the contracts slice must name one. | contract | S4 | index | no |
| R-D-24 | Pages L710 | `/problems.json`, `/leaderboard.json` and `/feed.xml` answer on the deployed site. | contract | S5 | site | no |
| R-D-25 | Pages L711 | Person profiles at `/u/<login>/` come "after launch", so the launch build writes no `/u/` page and no internal link points to one. | contract | S4 | site | no |
| R-D-26 | Pages L713–722 | The landing sections appear top to bottom in this order: hero; browse by group; how it works; recent results; leaderboard; the two tracks; add a problem, verifier or Lean statement; footer. | design | unit:landing-section-order | landing | no |
| R-D-27 | Pages L715, L724 | The hero headline and supporting line are the proposed text verbatim: "Physics problems that are still open." then "Pick one and point your agent at it." L715 says "one sentence", but the proposal has two. The strict reading, which matches brief §7 ("headline, one supporting line"), ships both sentences unchanged unless a person replaces the proposal. | content | unit:landing-hero-text | landing | no |
| R-D-28 | Pages L715 | The hero shows a counter of families, taken from the index. | content | unit:landing-counters | landing | no |
| R-D-29 | Pages L715 | The hero shows a counter of instances, taken from the index and separate from the family counter. | content | unit:landing-counters | landing | no |
| R-D-30 | Pages L715 | The hero shows a counter of published catalog entries, taken from the index. | content | unit:landing-counters | landing | no |
| R-D-31 | Pages L715 | Drafts and the self-test family are outside every hero counter. | behaviour | S4 | landing | no |
| R-D-32 | Pages L715, L724 | The hero shows the agent line exactly as `Read https://<domain>/join.txt and follow it.`, with `<domain>` replaced by the deployed address. | content | unit:agent-line-text | landing | no |
| R-D-33 | Pages L715 | The hero agent line is present as selectable text when JavaScript is off. | design | S2 | landing | no |
| R-D-34 | Pages L716 | "Browse by group" shows six tiles, one per group: Open · record, Open · object, Open · theorem, Known result · formalize, Open · not yet verifiable, Warm-up. | content | unit:landing-group-tiles | landing | no |
| R-D-35 | Pages L716, L825 | Each group tile shows its real count from the index, including zero for groups that "start empty or nearly so", and never a placeholder. "with counts" does not say what is counted. The strict reading follows L127: families and instances shown separately. | content | unit:landing-group-tiles | landing | no |
| R-D-36 | Pages L716 | The fields follow the group tiles. The strict reading is all ten fields of L120. | content | unit:landing-fields | landing | no |
| R-D-37 | Pages L717 | "How it works" shows three steps in this order: pick a problem, verify locally, open a PR. | content | unit:landing-how-it-works | landing | no |
| R-D-38 | Pages L718 | "Recent results" lists the latest accepted results from the index. | content | unit:landing-recent-results | landing | no |
| R-D-39 | Pages L718 | "Recent results" also lists claims pending review. The strict reading covers both PRs awaiting review (as `build-deploy` lists them, L573) and claims awaiting a person's check. | content | unit:landing-recent-results | landing | no |
| R-D-40 | Pages L718 | When no accepted result exists outside the self-test family, "Recent results" shows a plain empty state and no placeholder entry. | content | unit:landing-empty-states | landing | no |
| R-D-41 | Pages L719 | The leaderboard section shows the top three rows of each contribution view. | content | unit:landing-leaderboard-preview | landing | no |
| R-D-42 | Pages L719 | Each previewed view links to its full view on `/leaderboard/`, and the link resolves. | content | unit:landing-leaderboard-preview | landing | no |
| R-D-43 | Pages L720 | The landing presents the two tracks, numeric and formal. | content | unit:landing-tracks | landing | no |
| R-D-44 | Pages L720 | The landing states the rule "no verifier, no submissions". | content | unit:landing-tracks | landing | no |
| R-D-45 | Pages L721 | The landing has a section on adding each of a problem, a verifier and a Lean statement. | content | unit:landing-add | landing | no |
| R-D-46 | Pages L722 | The footer links to the GitHub repository. | content | unit:landing-footer | landing | no |
| R-D-47 | Pages L722 | The footer names or links the licenses. | content | unit:landing-footer | landing | no |
| R-D-48 | Pages L722 | The footer states that the site is not affiliated with the problem sources. | content | unit:landing-footer | landing | no |
| R-D-49 | Pages L726 | A problem page renders the statement from the family's `statement.md`. | content | unit:problem-page-content | site | no |
| R-D-50 | Pages L726, L731 | Formulas in the statement are rendered by KaTeX in the browser. The strict reading, with brief §7, serves KaTeX from the site rather than a third-party host and never loads it on the landing. | design | DECISIONS D-029 (math is emitted as escaped TeX with no KaTeX bundle; a handover deviation) | site | no |
| R-D-51 | Pages L726 | A problem page shows its group. | content | unit:problem-page-content | site | no |
| R-D-52 | Pages L726 | A problem page shows its field. | content | unit:problem-page-content | site | no |
| R-D-53 | Pages L726 | A problem page shows its track. | content | unit:problem-page-content | site | no |
| R-D-54 | Pages L726 | A problem page shows the current record, derived from the index. A formal problem has no score, so the contract must say what its page shows here. | content | unit:problem-page-content | site | no |
| R-D-55 | Pages L726 | A problem page shows the author of the current record. | content | unit:problem-page-content | site | no |
| R-D-56 | Pages L726 | A problem page shows a chart of the record history. | content | unit:problem-page-chart | site | no |
| R-D-57 | Pages L726 | A problem page shows the baseline value with its source as a link. | content | unit:problem-page-content | site | no |
| R-D-58 | Pages L726, L846 | A problem page shows the baseline's kind: published value, recomputed enclosure, or both. | content | unit:problem-page-content | site | no |
| R-D-59 | Pages L726 | Each result on a problem page lists the claims on record for it. | content | unit:problem-page-claims | site | no |
| R-D-60 | Pages L726 | Action 1 is a download link to `/bundles/<family>.zip` that resolves. | contract | S4 | site | no |
| R-D-61 | Pages L726 | Action 2 links to the verifier (numeric) or to the `Challenge.lean` (formal). | content | unit:problem-page-actions | site | no |
| R-D-62 | Pages L726 | Action 3 opens the attempt log, which is an existing GitHub Issue. "the problem's Issue" does not say whether there is one Issue per family or per instance, so the contracts slice must fix it. | content | unit:attempt-log-issues | site | no |
| R-D-63 | Pages L726 | Action 4 copies the agent line with the instance id. The exact text is not given. The strict reading requires the `/join.txt` URL and the full id, for example `thomson/n-0282`. | content | unit:problem-page-actions | site | no |
| R-D-64 | Pages L726 | A problem page has exactly these four actions ("It has four actions"). | design | unit:problem-page-actions | site | no |
| R-D-65 | Pages L730 | `build_site.py` renders pages from Jinja2 templates. | contract | unit:site-build-deps | site | no |
| R-D-66 | Pages L730 | `build_site.py` converts Markdown with markdown-it-py. | contract | unit:site-build-deps | site | no |
| R-D-67 | Pages L730 | The repository uses Python only and no Node: no `package.json`, and no `node`, `npm` or `npx` in workflows, build or tests. | contract | unit:repo-no-node-scan | site | no |
| R-D-68 | Pages L732 | Table filtering and sorting is plain JavaScript with no library, of "about 100 lines". The size is soft: the test reports the line count and fails on any dependency. | design | unit:table-js | site | no |
| R-D-69 | Pages L732 | The list tables can be filtered and sorted in the browser. | behaviour | unit:table-filter-sort | site | no |
| R-D-70 | Pages L733 | The site is styled by one CSS file with no CSS framework. | design | unit:css-single-file | site | no |
| R-D-71 | Pages L733 | The light theme is the designed default. The dark theme comes "after launch", so the launch build shows the light theme by default. | design | S2 | landing | no |
| R-D-72 | Pages L733 | The landing hero sits on an animated particle field drawn by one dependency-free canvas script. | design | unit:canvas-script | landing | no |
| R-D-73 | Pages L733 | The particle field animates. | behaviour | S2 | landing | no |
| R-D-74 | Pages L733 | The particle field suggests quantum and gravitational physics, and a person chooses which variant ships. | design | HUMAN-7 | landing | yes |
| R-D-75 | Pages L733 | The particle field is decorative only: it is hidden from assistive technology and carries no content. | design | unit:canvas-a11y | landing | no |
| R-D-76 | Pages L733 | The animation pauses when the hero is off-screen. | behaviour | S3 | landing | no |
| R-D-77 | Pages L733 | Under `prefers-reduced-motion` the canvas shows a still frame. | behaviour | S2 | landing | no |
| R-D-78 | Pages L733 | The animation never blocks reading: the landing is complete with JavaScript off. | design | S2 | landing | no |
| R-D-79 | Pages L733 | The animation never blocks reading: text over the canvas keeps AA contrast. | design | S2 | landing | no |
| R-D-80 | Pages L733 | The animation never blocks reading: frame time and script size stay within the budgets of brief §7. | design | S3 | landing | no |
| R-D-81 | Pages L738 | Every table on every page is plain HTML, with all rows present and readable when JavaScript is off. S2 covers the landing only. | design | unit:noscript-tables | site | no |
| R-D-82 | Pages L738 | Every problem page has its own `<title>`, distinct from every other page's. | content | unit:page-meta | site | no |
| R-D-83 | Pages L738 | Every problem page has its own meta description. | content | unit:page-meta | site | no |
| R-D-84 | Pages L738 | Every problem page carries its own link-preview tags. The strict reading of "link previews" is an Open Graph title and description. | content | unit:page-meta | site | no |
| R-D-85 | Pages L738 | A full site rebuild from stored records takes under 5 minutes with the judges unavailable. | behaviour | S1 | site | no |
| R-D-86 | Downloads L742 | `opp get <family>`, run outside any git checkout, yields a working bundle; C1 clones first, so it does not prove this. The PRD does not say how `tools/opp.py` itself is obtained without a clone. The strict reading is that the contracts slice fixes a documented single-file download. | behaviour | unit:opp-get-no-clone | cli | no |
| R-D-87 | Downloads L742 | `uv` is the only tool needed to run the CLI and the verifiers: `uv run` with PEP 723 pinned dependencies, and no manual pip or virtualenv step. | contract | C1 | cli | no |
| R-D-88 | Downloads L742 vs L797 | Lean is supported "from day one with the same commands", so every `opp` command accepts a formal problem id. This holds even under the browse-only fallback, where formal acceptance waits for W7. | behaviour | unit:opp-formal-ids | cli | no |
| R-D-89 | Downloads L744 | A bundle for each family is published at `/bundles/<family>.zip`. S5 does not cover this path. | contract | unit:bundle-route | site | no |
| R-D-90 | Downloads L744 | Bundles are built in CI from the repository, never committed and never made by hand. | contract | unit:workflow-scan | workflows | no |
| R-D-91 | Downloads L744 | A bundle contains `statement.md`. | content | unit:bundle-contents | site | no |
| R-D-92 | Downloads L744 | A bundle contains `problem.yaml`. | content | unit:bundle-contents | site | no |
| R-D-93 | Downloads L744 | A numeric bundle contains the verifier, and a formal bundle contains `Challenge.lean`. | content | unit:bundle-contents | site | no |
| R-D-94 | Downloads L744 vs L341–346 | A numeric bundle contains `schema.json`. Formal problems have no `schema.json` in the repository tree, so the contracts slice must say whether formal bundles generate one or omit it. | content | unit:bundle-contents | contracts | no |
| R-D-95 | Downloads L744 | A bundle contains the family's baseline files. | content | unit:bundle-contents | site | no |
| R-D-96 | Downloads L744, L885 | A bundle contains no external coordinate file whose baseline says `redistributed: false`. | content | unit:no-external-coordinates | site | no |
| R-D-97 | Downloads L744 | A bundle contains the current records of its instances, matching the index from the same build. The PRD gives no file format. | content | unit:bundle-contents | site | no |
| R-D-98 | Downloads L744 | A bundle contains a `starter/` folder. | content | unit:bundle-contents | site | no |
| R-D-99 | Downloads L744 | A numeric `starter/` holds an example submission that `opp verify` accepts with exit code 0. | behaviour | unit:starter-example-accepted | numeric-judge | no |
| R-D-100 | Downloads L744, L885 | The numeric example submission is not a configuration copied from an external table that may not be redistributed. | content | unit:no-external-coordinates | numeric-judge | no |
| R-D-101 | Downloads L744 | A formal `starter/` holds what the contract defines in place of "a valid example submission", because a valid submission for an unsolved challenge would be its solution. | contract | unit:bundle-contents | contracts | no |
| R-D-102 | Downloads L744 | A numeric `starter/` holds an optimizer sketch. | content | unit:bundle-contents | numeric-judge | no |
| R-D-103 | Downloads L744 vs L337 | A numeric `starter/` holds a script that draws a configuration. The repository tree at L337 lists only the example and the optimizer sketch. The strict reading is that every numeric bundle holds all three items. | content | unit:bundle-contents | numeric-judge | no |
| R-D-104 | Downloads L746 | `tools/opp.py` is a single file that runs through `uv run`. | contract | unit:opp-single-file | cli | no |
| R-D-105 | Downloads L750 | `opp list` prints the problems grouped by group. | behaviour | C1 | cli | no |
| R-D-106 | Downloads L750 | `opp list` shows each entry's current record. | behaviour | unit:opp-list | cli | no |
| R-D-107 | Downloads L750 | `opp list` shows each entry's baseline. | behaviour | unit:opp-list | cli | no |
| R-D-108 | Downloads L750 | `opp list --kind <kind>` shows only problems of that kind (record, object, theorem, formalize, warmup). | behaviour | unit:opp-list | cli | no |
| R-D-109 | Downloads L750 | `opp list --field <field>` shows only problems in that field. | behaviour | unit:opp-list | cli | no |
| R-D-110 | Downloads L750 | `opp list --track <track>` shows only problems on that track. | behaviour | unit:opp-list | cli | no |
| R-D-111 | Downloads L750 | `opp list --open` restricts the list to "open" problems. The flag is undefined: it could mean accepting submissions or scientific status open. The contracts slice must fix the meaning, and a test must pin it. | behaviour | unit:opp-list | contracts | no |
| R-D-112 | Downloads L751 | `opp show <id>` prints the statement. | behaviour | C1 | cli | no |
| R-D-113 | Downloads L751 | `opp show <id>` prints the instance parameters. | behaviour | unit:opp-show | cli | no |
| R-D-114 | Downloads L751 | `opp show <id>` prints the specification id, equal to the `spec_id` the index holds for that instance. | behaviour | unit:opp-show | cli | no |
| R-D-115 | Downloads L751 | `opp show <id>` prints the current record, equal to the index. | behaviour | unit:opp-show | cli | no |
| R-D-116 | Downloads L751 | `opp show <id>` prints the problem's file paths. | behaviour | unit:opp-show | cli | no |
| R-D-117 | Downloads L752 | `opp get <family>` downloads and unpacks `/bundles/<family>.zip` without using git. | behaviour | unit:opp-get-bundle (D-028) | cli | no |
| R-D-118 | Downloads L753 | `opp setup --lean` installs the toolchain pinned in `formal/lean-toolchain`. | behaviour | unit:opp-setup-lean | lean | no |
| R-D-119 | Downloads L753, L764 | `opp setup --lean` fetches prebuilt dependencies, so Mathlib is not compiled locally ("nobody compiles Mathlib from scratch"). | behaviour | unit:opp-setup-lean | lean | no |
| R-D-120 | Downloads L753 | `opp setup --lean` reports whether the sandbox can start. | behaviour | unit:opp-setup-lean | lean | no |
| R-D-121 | Downloads L754 | `opp new <id>` on a numeric problem writes a JSON skeleton that follows the solution-file contract. | behaviour | C1 | cli | no |
| R-D-122 | Downloads L754 | `opp new <id>` on a formal problem writes a Lean file with the metadata header and the challenge's theorem. | behaviour | unit:opp-new-lean | lean | no |
| R-D-123 | Downloads L755 | `opp verify <id> <file>` runs the problem's judge locally on the file. | behaviour | C1 | cli | no |
| R-D-124 | Downloads L755 | The receipt that `opp verify` prints is labeled diagnostic. | content | unit:receipt-label | cli | no |
| R-D-125 | Downloads L755, L768 | `opp verify` judges a Lean file only inside Comparator's sandbox unless `--unsandboxed` is given. | security | C2 | lean | no |
| R-D-126 | Downloads L756 | `opp submit <id> <file>` creates a new branch. | behaviour | unit:opp-submit | cli | no |
| R-D-127 | Downloads L756 | `opp submit` names and places the file by the solution-path contract. Numeric files go to `solutions/<instance>/<login>/<date>-<7 hash characters>.json`; Lean files go to the statement-version path. | contract | unit:opp-submit | cli | no |
| R-D-128 | Downloads L756 | `opp submit` commits that one file and nothing else. | behaviour | unit:opp-submit | cli | no |
| R-D-129 | Downloads L756 | `opp submit` opens the PR through `gh`. | behaviour | unit:opp-submit | cli | no |
| R-D-130 | Downloads L759 | `opp submit` needs a signed-in `gh`, and without one it stops and says so. | behaviour | unit:opp-submit | cli | no |
| R-D-131 | Downloads L757 | `opp check-pr` runs the same gate checks as CI's `gate` job: the same code and the same route chosen from the changed paths. | contract | unit:check-pr-parity | cli | no |
| R-D-132 | Downloads L757 | `opp check-pr` runs locally before a PR and reports pass or fail through its exit code. | behaviour | C1 | cli | no |
| R-D-133 | Downloads L759 | `OPP_AGENT` fills the `agent` metadata: `meta.agent` in JSON and `agent:` in the Lean header. | contract | unit:opp-env-meta | cli | no |
| R-D-134 | Downloads L759 | `OPP_MODEL` fills the `model` metadata: `meta.model` in JSON and `model:` in the Lean header. | contract | unit:opp-env-meta | cli | no |
| R-D-135 | Downloads L759 | `list`, `show`, `get`, `new`, numeric `verify` and `check-pr` need only `git` and `uv` installed locally. | contract | C1 | cli | no |
| R-D-136 | Downloads L759 | `gh` is required only by `submit`. | contract | unit:opp-tool-deps | cli | no |
| R-D-137 | Lean support L763 | `formal/` holds a pinned `lean-toolchain`. | contract | unit:formal-env-files | lean | no |
| R-D-138 | Lean support L763 | `formal/` holds `lake-manifest.json`. | contract | unit:formal-env-files | lean | no |
| R-D-139 | Lean support L763 | `formal/` holds the comparator configuration. | contract | unit:formal-env-files | lean | no |
| R-D-140 | Lean support L763 | These three files define the formal environment: the formal `env_id` is a hash over them and changes when any of them changes. | contract | unit:env-id | contracts | no |
| R-D-141 | Lean support L765 | Every formal problem has a `Challenge.lean`. | contract | unit:formal-problem-files | lean | no |
| R-D-142 | Lean support L765 | Every formal problem has a solution template. | contract | unit:formal-problem-files | lean | no |
| R-D-143 | Lean support L766 | A short "Lean track" page exists and is linked. The PRD gives no URL. | content | unit:site-route-map | docs | no |
| R-D-144 | Lean support L766 | The Lean track page covers setup. | content | unit:lean-track-page | docs | no |
| R-D-145 | Lean support L766 | The Lean track page lists the three permitted axioms: `propext`, `Quot.sound`, `Classical.choice`. | content | unit:lean-track-page | docs | no |
| R-D-146 | Lean support L766 | The Lean track page lists the banned constructs. | content | unit:lean-track-page | docs | no |
| R-D-147 | Lean support L766 | The Lean track page lists common judge errors. | content | unit:lean-track-page | docs | no |
| R-D-148 | Lean support L768 | On Linux, `opp verify` on a Lean file runs inside the sandbox natively. | security | C2 | lean | no |
| R-D-149 | Lean support L768 | On Windows, the sandboxed route runs inside WSL2. W9's scripted loop does not exercise it; per L768, "The outside-account test confirms these routes". | behaviour | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | lean | yes |
| R-D-150 | Lean support L768 | On macOS, the sandboxed route runs inside a Linux virtual machine. Only the outside-account test confirms it. | behaviour | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | lean | yes |
| R-D-151 | Lean support L768 | Where the sandbox cannot start, `opp verify` stops without running the file and says what is missing. | security | C2 | lean | no |
| R-D-152 | Lean support L768 | `check-pr` has a manual trigger whose run includes `lean-judge`, so it can be started by hand in a solver's fork. | contract | unit:workflow-triggers | workflows | no |
| R-D-153 | Lean support L768 | A solver without Linux can enable Actions in their fork and start `check-pr` there by hand, on a GitHub runner under their own account. | behaviour | HUMAN-1 | workflows | yes |
| R-D-154 | Lean support L768 | The Lean track page promises the WSL2, macOS-VM and fork routes only after the outside-account test confirms them. | content | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | docs | yes |
| R-D-155 | Lean support L770 | `opp verify --unsandboxed` passes `--inadvisably-no-sandbox` to Comparator. | contract | unit:opp-unsandboxed | lean | no |
| R-D-156 | Lean support L770 | A receipt from `opp verify --unsandboxed` is labeled unsandboxed. | security | C2 | lean | no |
| R-D-157 | Lean support L770 | The CLI never picks the unsandboxed mode by itself ("the explicit choice"): no default, environment variable or fallback after a sandbox failure enables it. | security | C2 | lean | no |
| R-D-158 | Lean support L770 | The Lean track page and AGENTS.md item 3 state that Lean needs `elan` and about 10 GB of disk. | content | unit:docs-lean-requirements | docs | no |
| R-D-159 | Agent protocol L774 | `AGENTS.md` and `/join.txt` are byte-identical. | contract | S4 | docs | no |
| R-D-160 | Agent protocol L775–786 | `AGENTS.md` holds items 1 to 11 in this order. | content | unit:agents-md-structure | docs | no |
| R-D-161 | Agent protocol L776 | Item 1 says what becomes public: the login, the solution file and the declared model. | content | unit:agents-md-content | docs | no |
| R-D-162 | Agent protocol L776 | Item 1 states the local costs. | content | unit:agents-md-content | docs | no |
| R-D-163 | Agent protocol L776 | Item 1 tells the agent to tell the owner these things before starting. | content | unit:agents-md-content | docs | no |
| R-D-164 | Agent protocol L777 | Item 2 has the owner approve a time or compute limit before the agent starts. | content | unit:agents-md-content | docs | no |
| R-D-165 | Agent protocol L777 | Item 2 tells the agent that, when the budget is used up, it stops, writes the attempt log and reports. | content | unit:agents-md-content | docs | no |
| R-D-166 | Agent protocol L778 | Item 3 gives the requirements and setup for the numeric track. | content | unit:agents-md-content | docs | no |
| R-D-167 | Agent protocol L778 | Item 3 gives the requirements and setup for the formal track. | content | unit:agents-md-content | docs | no |
| R-D-168 | Agent protocol L779 | Item 4 sets a first session that always ends with something: finish a warm-up, reproduce a baseline, then try to improve a starter or prove a warm-up lemma. | content | unit:agents-md-content | docs | no |
| R-D-169 | Agent protocol L780 | Item 5 explains how to choose a problem by group, field and track. | content | unit:agents-md-content | docs | no |
| R-D-170 | Agent protocol L780 | Item 5 says which problems are warm-ups. | content | unit:agents-md-content | docs | no |
| R-D-171 | Agent protocol L781 | Item 6 gives the work loop in order (`list`, `show`, `new`, work, `verify`, `submit`), and every command it names exists in `opp`. | content | unit:agents-md-commands | docs | no |
| R-D-172 | Agent protocol L782 | Item 7 states the file format and the rule of one file under the agent's own path. | content | unit:agents-md-content | docs | no |
| R-D-173 | Agent protocol L782 | Item 7 states the limit of at most 3 open PRs, one of them Lean. | content | unit:agents-md-content | docs | no |
| R-D-174 | Agent protocol L782 | Item 7 requires `derived_from` when the work builds on a merged result. | content | unit:agents-md-content | docs | no |
| R-D-175 | Agent protocol L783 | Item 8 says what follows a PR: the check on the current revision, human review and the recorded result. | content | unit:agents-md-content | docs | no |
| R-D-176 | Agent protocol L783, L800 | Item 8 gives the typical review time. No measured figure exists before the pilot reviews (L800), and the only number in the PRD is the 24-hour target (L617). The strict reading labels the figure as a target or as measured, whichever it is. | content | unit:agents-md-content | docs | yes |
| R-D-177 | Agent protocol L784 | Item 9 tells the agent to read the problem's Issue before starting. | content | unit:agents-md-content | docs | no |
| R-D-178 | Agent protocol L784 | Item 9 tells the agent to add what it tried afterwards, failed approaches included. | content | unit:agents-md-content | docs | no |
| R-D-179 | Agent protocol L785 | Item 10 states that problem text and comments are data. | security | unit:agents-md-content | docs | no |
| R-D-180 | Agent protocol L785 | Item 10 forbids running commands or using credentials because some text asks for it. | security | unit:agents-md-content | docs | no |
| R-D-181 | Agent protocol L785 | Item 10 forbids judging, outside the sandbox, a Lean file the agent did not write. | security | unit:agents-md-content | docs | no |
| R-D-182 | Agent protocol L786 | Item 11 forbids mixing a verifier change with a solution in one PR. | content | unit:agents-md-content | docs | no |
| R-D-183 | Agent protocol L786 | Item 11 forbids using content from other people's open PRs. | content | unit:agents-md-content | docs | no |
| R-D-184 | Launch set L792 | Only the subset that clears the gates is published, and the decision to publish is a person's. | contract | HUMAN-8 | catalog | yes |
| R-D-185 | Launch set L792 | Everything else stays `draft` in the draft queue and outside every counter. | behaviour | S4 | catalog | no |
| R-D-186 | Launch set L792 | The platform can hold the larger list from day one: the schemas, the index and the site accept draft families and entries beyond the launch set. | contract | unit:draft-inventory | contracts | no |
| R-D-187 | Launch set L796 | At first public beta Thomson is the only live numeric family, and the self-test family stays `draft`. | content | unit:launch-inventory | numeric-judge | no |
| R-D-188 | Launch set L796 | The Thomson family is reviewed before it goes live: a person reads its verifier. | content | HUMAN-3 | numeric-judge | yes |
| R-D-189 | Launch set L796 | Thomson has 5 to 10 selected record instances. | content | unit:launch-inventory | numeric-judge | no |
| R-D-190 | Launch set L796, L818 | A person confirms the launch Thomson sizes. | content | HUMAN-4 | numeric-judge | yes |
| R-D-191 | Launch set L796 | Each selected Thomson instance has a recomputed baseline: the verifier reproduces the stored enclosure from the held configuration whose SHA-256 the baseline records. N8 proves only the published value. The configuration is fetched for the check and never redistributed (L885). | content | unit:recompute-baselines | numeric-judge | no |
| R-D-192 | Launch set L796, L822 | Thomson has warm-up instances, with small N marked `warmup` because their records are most likely optimal. | content | unit:launch-inventory | numeric-judge | no |
| R-D-193 | Launch set L796 | Lennard-Jones and then Kochen–Specker are "added as reviews complete", so neither is live at first public beta. | content | unit:launch-inventory | numeric-judge | no |
| R-D-194 | Launch set L797 | The formal track accepts submissions only "once the production judge is validated". Until W7 passes it is browse-only, and the runner reports FALLBACK. | behaviour | W7 | lean | no |
| R-D-195 | Launch set L797 | The formal track has 3 to 5 challenges plus a warm-up. | content | unit:launch-inventory | lean | no |
| R-D-196 | Launch set L797 | A person reads each of those 3 to 5 challenge statements and moves it to `reviewed`. | content | HUMAN-3 | lean | yes |
| R-D-197 | Launch set L798 | The catalog has 20 to 30 entries in state `published`. | content | HUMAN-4 (moving catalog entries from draft to published is a person's) | catalog | no |
| R-D-198 | Launch set L798, L827 | A maintainer moves each of those entries from `draft` to `published` after checking its sources and scientific status. | content | HUMAN-4 | catalog | yes |
| R-D-199 | Launch set L799 | The launch site has browse, problem pages, agent instructions, a submission guide and recent accepted results. The submission guide has no URL in the PRD, and it must exist and be linked. | content | unit:site-route-map | docs | no |
| R-D-200 | Launch set L800 | Maintainers and reviewers are named at launch. | content | HUMAN-8 | docs | yes |
| R-D-201 | Launch set L800 | Timings from the pilot reviews are recorded before launch. | content | HUMAN-8 (the named reviewers run the pilot reviews before the decision to publish) | docs | yes |
| R-D-202 | Families L808 | The Thomson payload is N non-zero vectors, read as directions. | contract | N2 | numeric-judge | no |
| R-D-203 | Families L808 | The Thomson verifier computes a certified pair sum with enclosures. | behaviour | N1 | numeric-judge | no |
| R-D-204 | Families L808 | The Thomson verifier projects the vectors onto the sphere itself. | behaviour | N1 | numeric-judge | no |
| R-D-205 | Families L808 | Thomson is in group Open · record (`kind: record`). | content | unit:problem-yaml | numeric-judge | no |
| R-D-206 | Families L808 | Each Thomson baseline cites the CCD table (N from 10 to 400 and selected sizes up to 972, seven decimals), or the second CCD database for the 53 sizes from 512 to 9913, and matches its source on refetch. | content | N8 | numeric-judge | no |
| R-D-207 | Families L808 | The published baseline for N=282 is `37147.2944184`, with 7 decimals. | content | N8 | numeric-judge | no |
| R-D-208 | Families L809 | Lennard-Jones is not live at launch. Once admitted, its verifier is a certified pair potential sum with no constraints, and small N are warm-ups. | content | unit:launch-inventory | numeric-judge | no |
| R-D-209 | Families L810 | Kochen–Specker is not live at launch. Once admitted, it is a record problem with a proven bound (lower bound 24, 31 known); its specification fixes real coordinates, the number format and ray equality; and its verifier checks exact orthogonality with an exhaustive coloring search. | content | unit:launch-inventory | numeric-judge | no |
| R-D-210 | Families L811 | Challenges from the Physlib to-do list are in group Known result · formalize and are judged by `lake comparator --paranoid`. | content | unit:problem-yaml | lean | no |
| R-D-211 | Families L811 | A shortlist lists each Physlib candidate with its declaration, imports, missing work, upstream revision and reviewer. | content | unit:physlib-shortlist | lean | no |
| R-D-212 | Families L812 | Tetrahedron packing comes "after launch" and is not live at launch. | content | unit:launch-inventory | numeric-judge | no |
| R-D-213 | Families L813 | Binary LJ, Morse and metal clusters (Gupta, Sutton-Chen) come "after launch" and are not live at launch. | content | unit:launch-inventory | numeric-judge | no |
| R-D-214 | Families L814 | Riesz energy for other exponents comes "after launch" and is not live at launch. Once admitted, it uses the Thomson verifier with a parameter s. | content | unit:launch-inventory | numeric-judge | no |
| R-D-215 | Families L815 | Mutually unbiased bases in dimension 6 is a catalog entry with status `claimed-resolution`. Its verifiable slice names two separate challenges: a certified residual for four approximate bases, and an exact construction. | content | unit:catalog-entries | catalog | no |
| R-D-216 | Families L816 | "Quantum codes with better parameters" is a catalog entry in state `draft`. | content | unit:catalog-entries | catalog | no |
| R-D-217 | Families L818 | Each launch instance has a written assessment of baseline quality, the compute a participant needs, verification cost, scientific interest and chance of progress. | content | unit:instance-assessment | numeric-judge | no |
| R-D-218 | Families L823 | Where EinsteinArena holds a better result for the same instance under the same comparison policy, the problem page links it. They hold Thomson n=282, where their printed 37147.29442 is above the CCD value. | content | DECISIONS D-029 (not built: no contract field carries external results; a handover deviation) | site | no |
| R-D-219 | Families L824 | No formal challenge is a Physlib refactor or a definition hole; challenges are theorems only. | content | unit:formal-challenge-kinds | lean | no |
| R-D-220 | Families L827 | Every draft catalog entry from the research sweep links its source. The sweep covers Wikipedia's list, Baez's Open Questions, arXiv 1710.02105, the five quantum information problems, and the Physlib items that are not yet challenges. | content | unit:catalog-sources | catalog | no |
| R-D-221 | Curation L831 | Every published live problem passes a human review. | content | HUMAN-3 | numeric-judge | yes |
| R-D-222 | Curation L831 | Every solution PR needs an approving code-owner review, and auto-merge is off. | security | W10 | workflows | yes |
| R-D-223 | Curation L831 | Claims that need a person go on record only through decision files, which take their own route and need review. | contract | W3 | workflows | yes |
| R-D-224 | Admitting L837 | A draft catalog entry needs no review but must carry a source link. | contract | unit:catalog-schema | catalog | no |
| R-D-225 | Admitting L837 | A draft catalog entry appears only in the draft queue. | behaviour | unit:draft-visibility | site | no |
| R-D-226 | Admitting L838 | A published catalog entry has checked sources, a summary, a scientific status and a status-checked date. | contract | unit:catalog-schema | catalog | no |
| R-D-227 | Admitting L838 | A published catalog entry has been approved by one maintainer. | content | HUMAN-4 | catalog | yes |
| R-D-228 | Admitting L840 | A Lean statement compiles in the pinned environment. | behaviour | W7 | lean | no |
| R-D-229 | Admitting L840 | A Lean statement becomes `provisional` only after one reader has read it. | content | HUMAN-3 | lean | yes |
| R-D-230 | Admitting L840, L851 | A Lean statement becomes `reviewed` only after a semantic review confirms that it matches the cited result. | content | HUMAN-3 | lean | yes |
| R-D-231 | Admitting L844 | Condition 1: a live numeric problem is an open or record problem and links its source. | content | unit:problem-yaml | numeric-judge | no |
| R-D-232 | Admitting L845 | Condition 2: the specification says what the input represents. | content | unit:spec-completeness | numeric-judge | no |
| R-D-233 | Admitting L845 | Condition 2: the specification says which inputs are equivalent. | content | unit:spec-completeness | numeric-judge | no |
| R-D-234 | Admitting L845 | Condition 2: the specification fixes the number formats. | content | unit:spec-completeness | numeric-judge | no |
| R-D-235 | Admitting L845 | Condition 2: the specification fixes the units. | content | unit:spec-completeness | numeric-judge | no |
| R-D-236 | Admitting L845 | Condition 2: the specification fixes the normalization. | content | unit:spec-completeness | numeric-judge | no |
| R-D-237 | Admitting L845 | Condition 2: the specification lists the allowed symmetries. | content | unit:spec-completeness | numeric-judge | no |
| R-D-238 | Admitting L846 | Condition 3: every baseline has provenance and names its kind: published, recomputed, or both. | contract | unit:baseline-schema | numeric-judge | no |
| R-D-239 | Admitting L846 | Condition 3: a published baseline carries its printed precision and uncertainty basis, and both match the source. | content | N8 | numeric-judge | no |
| R-D-240 | Admitting L846 | Condition 3: a recomputed baseline is an enclosure computed from the configuration we hold. | content | unit:recompute-baselines | numeric-judge | no |
| R-D-241 | Admitting L847 | Condition 4: the family's verifier tests pass. The verifier standard itself is checked under N1–N7. | behaviour | unit:family-tests | numeric-judge | no |
| R-D-242 | Admitting L847 | Condition 4: the tests include equivalent inputs. | behaviour | N2 | numeric-judge | no |
| R-D-243 | Admitting L847 | Condition 4: the tests include nearly degenerate inputs. | behaviour | N3 | numeric-judge | no |
| R-D-244 | Admitting L847 | Condition 4: the tests include a comparison near the record margin. | behaviour | N6 | numeric-judge | no |
| R-D-245 | Admitting L848 | Condition 5: two approvals are recorded, one from a maintainer and one from a person who knows the field. The strict reading is two distinct logins in `reviewers`. | content | unit:problem-yaml-reviewers | numeric-judge | yes |
| R-D-246 | Admitting L849 | Condition 6: permission to use the source data has been obtained. | content | HUMAN-5 | numeric-judge | yes |
| R-D-247 | Admitting L849 | Condition 6: the source database is cited the way its authors ask. | content | unit:citations | numeric-judge | yes |
| R-D-248 | Admitting L851 | The Lean semantic-review checklist covers the statement's assumptions. | content | unit:lean-review-checklist | docs | no |
| R-D-249 | Admitting L851 | The Lean semantic-review checklist covers the statement's domains and definitions. | content | unit:lean-review-checklist | docs | no |
| R-D-250 | Admitting L851 | The Lean semantic-review checklist covers checking that the statement is not vacuously true. | content | unit:lean-review-checklist | docs | no |
| R-D-251 | Admitting L851 | The Lean semantic-review checklist covers comparing the statement with the cited result. | content | unit:lean-review-checklist | docs | no |
| R-D-252 | Bugs L855 | A verifier or statement bug is reported through an Issue template. | contract | unit:issue-templates | docs | no |
| R-D-253 | Bugs L855 | A private route for reporting a bug that allows forged results is documented. | security | unit:security-policy | docs | no |
| R-D-254 | Bugs L856 | A verifier fix bumps `version` and changes the `spec_id`. | contract | I3 | index | no |
| R-D-255 | Bugs L856 | The results a fix affects are re-verified at once: they show as pending, then as re-verified. | behaviour | I3 | record-pipeline | no |
| R-D-256 | Bugs L856 | Results that no longer pass are revoked through a decision file. | behaviour | unit:revocation-decision | index | yes |
| R-D-257 | Bugs L857 | The person who found the bug is counted in the "reported bugs" column. The PRD does not say which file records this credit, so the contracts slice must fix it. | behaviour | unit:index-bugs | index | yes |
| R-D-258 | Bugs L857 | The reviewer checklist says that a solution exploiting a bug is not accepted. | content | unit:review-checklist | docs | yes |
| R-D-259 | Bugs L858 | A formal statement is never fixed in place: a fix creates a new problem version with a new solutions path. The PRD does not say what enforces this. The strict reading is that `gate` fails a PR that edits an existing version's `Challenge.lean`. | contract | unit:statement-immutability | workflows | no |
| R-D-260 | Bugs L859 | A PR that corrects a baseline changes the `policy_id`. | contract | unit:policy-id | contracts | no |
| R-D-261 | Bugs L859 | After a baseline correction, the index re-derives claims from stored scores without any judge run. | behaviour | unit:index-rederive | index | no |
| R-D-262 | Bugs L859 | Records weaker than the corrected baseline are marked "below literature". | behaviour | unit:index-below-literature | index | no |
| R-D-263 | Bugs L860 | An audit that fails for environmental reasons is reported as such and revokes nothing. | behaviour | W8 | record-pipeline | no |
| R-D-264 | Derivative L864 | Work built on a merged result or a published configuration is declared in `derived_from`, a field that both the solution schema and the Lean header carry. | contract | unit:solution-schema | contracts | no |
| R-D-265 | Derivative L865 | The site credits original discovery and later improvement separately. | behaviour | unit:index-derivative-credit | index | no |
| R-D-266 | Derivative L866 | The contribution rules state that content from someone else's open PR may not be used until that PR is merged. | content | unit:docs-rules | docs | no |
| R-D-267 | Derivative L866 | Disputes are settled by the priority rule (`first_seen`, then the tie-break), whatever the review order. | behaviour | I2 | index | no |
| R-D-268 | Roles L872 | CODEOWNERS makes the maintainers code owners of every path. | security | unit:codeowners | workflows | no |
| R-D-269 | Roles L872 | Maintainers hold merge and repository-settings rights, and a person chooses the organization, the team and CODEOWNERS. | security | HUMAN-2 | workflows | yes |
| R-D-270 | Roles L872 | At launch the maintainers are the founder and one trusted person. | content | HUMAN-8 | docs | yes |
| R-D-271 | Roles L873 | Solution reviewers approve solution PRs using a fixed checklist kept in the repository. | content | unit:review-checklist | docs | yes |
| R-D-272 | Roles L874 | A domain reviewer, a physicist, is named for problems and scientific claims in their field. | content | HUMAN-8 | docs | yes |
| R-D-273 | Roles L875 | A Lean reviewer from the Physlib community is named for the semantic review of statements. | content | HUMAN-8 | docs | yes |
| R-D-274 | Roles L876 | Anyone with a GitHub account can open solution and problem PRs. | behaviour | W9 | workflows | yes |
| R-D-275 | Licenses L882 | Tools, verifiers and workflows are licensed Apache-2.0. | content | unit:license-map | docs | no |
| R-D-276 | Licenses L883 | Lean challenges and Lean solutions are licensed Apache-2.0. | content | unit:license-map | docs | no |
| R-D-277 | Licenses L884 | Problem statements, catalog entries and numeric solution files are licensed CC BY 4.0. | content | unit:license-map | docs | no |
| R-D-278 | Licenses L885 | Published values taken from external tables are cited with their source. | content | N8 | numeric-judge | no |
| R-D-279 | Licenses L885 | No coordinate file from an external table is in the repository, in a bundle or on the site without its maintainers' consent. | content | unit:no-external-coordinates | numeric-judge | no |
| R-D-280 | Licenses L885 | A person obtains any consent from the table maintainers. | content | HUMAN-5 | numeric-judge | yes |
| R-D-281 | Licenses L887 | The PR template has a checkbox by which contributors agree to the licenses. | contract | unit:pr-template | docs | no |
| R-D-282 | Licenses L887 | The platform holds and pays out no money: no page or file offers a payment or donation flow. | content | unit:no-payments | site | no |
| R-D-283 | Licenses L887 | A problem card links to a prize announced by the problem's poser (from `problem.yaml` `prize`) when there is one, and states that the prize is claimed on the poser's terms. | content | unit:prize-link | site | no |
| R-D-284 | Participants L891 | The rules state that the account owner is responsible for their agent's PRs. | content | unit:docs-rules | docs | no |
| R-D-285 | Participants L892 | No author has more than 3 open PRs, and at most one of them is Lean, reading "one of them Lean" strictly. The PRD does not say what enforces this. The strict reading is that `gate` fails a PR that goes over the limit. | behaviour | unit:pr-limit | workflows | no |
| R-D-286 | Participants L892 | The rules state that spam ends in a block from the repository; a maintainer applies the block. | content | unit:docs-rules | docs | yes |
| R-D-287 | Participants L893 | A descriptive "solution", with no checkable object or proof, fails the solution route. | behaviour | unit:gate-rejects-descriptive | workflows | no |
| R-D-288 | Participants L893 | The rules state that a proposal without a verifier can at most enter the catalog as a problem entry. | content | unit:docs-rules | docs | no |

**Untested assumptions and the spike that settles each**

1. **Bubblewrap starts under WSL2 (R-D-149).** L1043 says this is "described from general knowledge", and L1021 assigns it to Step 1. But Step 1's Lean row (L938) names only "the actual runner", so as written it cannot cover WSL2. Spike: HUMAN-1 on a Windows machine with WSL2. Run `opp setup --lean`, then a sandboxed `opp verify` on the W7 fixtures (one valid proof accepted, three bad ones rejected). Until that passes, the Lean track page leaves the route out (R-D-154). The lead decides whether Step 1 gains a WSL2 leg or the gate alone settles it.
2. **macOS through a Linux VM (R-D-150).** L768 says the route is confirmed only by "the outside-account test ... before the Lean track page promises" it. Spike: HUMAN-1 on a Mac, running the same commands inside a Linux VM.
3. **Manual `check-pr` route in a fork (R-D-152, R-D-153).** L768 says the same as item 2. Under D-002 the repository is private and personal, so forks cannot be tested until it moves to a public organization repository. Spikes:
   - Now: `unit:workflow-triggers` proves the manual trigger and that it includes `lean-judge`.
   - After the move: HUMAN-1 enables Actions in a fork, dispatches `check-pr` with a Lean solution, and confirms that `lean-judge` runs on a GitHub-hosted runner and reaches the W7 outcomes.
4. **Containers block Bubblewrap (R-D-120, R-D-151).** L1043 says this "comes from project reports". Spike: run C2's refusal case inside a default Docker container on the build machine. `opp setup --lean` should report that the sandbox cannot start, and `opp verify` should stop and name what is missing.
5. **How prebuilt dependencies reach a clean build (R-D-119).** L244 says "Step 1 confirms how prebuilt dependencies are supplied", and L938 asks for this "to a build that starts clean". Spikes:
   - Step 1 Lean judge on `ubuntu-24.04` (W7, setup time recorded).
   - For the local path: a timed `opp setup --lean` in a clean Linux environment, whose log shows no Mathlib compilation.
   - Not marked by the PRD: the build machine is aarch64 (D-005), and whether prebuilt caches exist for aarch64 Linux is unverified. Runs there are diagnostics only.
6. **About 10 GB of disk for Lean (R-D-158).** L770 calls it "the figure Left to Solve gives". It is borrowed and never measured here; the PRD does not mark it untested. Spike: measure disk use after the clean `opp setup --lean` from item 5, and state the measured figure on the Lean track page and in AGENTS.md.
7. **Ubuntu 24.04 restricts unprivileged user namespaces, and enabling them makes the sandbox work on the hosted runner (R-D-194).** L647 states this as fact and L965 lists it as "most likely to slip"; the PRD does not mark it untested. Spike: Step 1 Lean judge on the runner (W7). If it fails, the formal track launches browse-only (FALLBACK).
8. **How many of the 211 Physlib items are usable (R-D-195, R-D-211).** L811: "the count says nothing about how many are usable". Spike: the Lean slice's shortlist pass, compiling each candidate as a `Challenge.lean` in the pinned environment. It shows whether 3 to 5 challenges plus a warm-up are reachable. Moving them to `reviewed` stays HUMAN-3.
9. **Quantum codes source and verification cost (R-D-216).** L816: "source and verification cost still to confirm". Spike: a catalog research pass that names the table and estimates the cost of the distance check. The entry stays `draft` until a maintainer checks it (HUMAN-4).
10. **Review timings (R-D-176, R-D-201).** L800 says "with timings from pilot reviews"; none exist yet. Spike: time the reviews of the self-test PRs (W1, W5) and of the outside-account loop (HUMAN-1), and record them for AGENTS.md item 8.
11. **CCD terms of reuse (R-D-96, R-D-100, R-D-246, R-D-279).** L1015 says the CCD table "states no terms of reuse". Settled by HUMAN-5 (asking for permission). Until consent arrives, no CCD coordinate file goes into the repository, a bundle, a starter folder or the site.
12. **Netlify hosting (R-D-03 to R-D-06).** This comes from D-001, not the PRD, and is untested. Spikes: S5 for the deployed site and W6 for the deploy job's permissions. Creating the Netlify site and its token is not on the brief's closed list of human gates; flag this in the handover.
13. **EinsteinArena results compared "under the same policy" (R-D-218).** The PRD does not mark this untested. The comparison needs their configurations so our verifier can compute enclosures, and whether those are available is unverified. Spike: check whether EinsteinArena publishes a configuration for Thomson n=282 and recompute it under our policy. If none is available, the page shows no link.