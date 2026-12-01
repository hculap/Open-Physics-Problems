# Handover

**Status: final, 2026-11-30 (Phase 7 done).** The repository is public since 23:47 UTC, after a fresh secret scan of every ref, and under the single-maintainer lock-down (W10 PASS). The final fresh-clone acceptance run is in `docs/build/ACCEPTANCE.md`. Every status below names its evidence. Anything without evidence says so.

Read this first if you are Szymon. Your decisions so far:
- **Hosting:** connected with your OK (Netlify, D-036).
- **Landing background:** `tracks` (D-037).
- **Who reviews what:** the agent reviews solution PRs during testing; project content is never reviewed by an agent (D-038).
- **Publishing:** the project content is published without a person's read, after a fresh agent source check and with a visible "Not reviewed by a person" label (D-040).
- **Launch setup:** launch today on `hculap/Open-Physics-Problems`, without the outside-account test, under the single-maintainer lock-down (D-041).
- **Landing section 00:** explains the idea (D-042).
- **Availability risks:** accepted (D-052). An outsider who floods PRs, runs or reviews can stop or slow the platform; it fails closed and never accepts a wrong result. The recoveries are in section 3's notes.

**Waived, not passed.** A gate you waived is listed as *waived* below. It was never passed. Nothing is `reviewed` or `resolved`, and every Lean statement is `provisional`.

---

## 1. The PRD's launch gates

PRD "Launch gates": a track accepts submissions once gates 1, 3, 5 and 6 hold, plus gate 2 on the numeric track and gate 4 on the formal track. Browsing needs gate 7.

| # | Gate (PRD wording, shortened) | Status | Evidence |
| --- | --- | --- | --- |
| 1 | An outside account completes the loop | **Not shown. Waived by Szymon for launch (D-041(b)), not passed.** W9 is HUMAN (brief gate 1). The fork path has not run live; the first outside PRs are watched. | W9 prints the steps; see section 2, gate 1. |
| 2 | Every live verifier passes its tests, hostile inputs, duplicates, near-threshold; every baseline has provenance, kind and uncertainty basis | **Holds for the live verifier, Thomson** (published under D-040). **The person's read that D-040(a) attaches to this gate ("the review half of 2") is waived by Szymon, not passed:** no person read the verifier. | N1–N8 PASS (`docs/build/evidence/N*/`). N8 re-fetched 12/12 baseline values from their sources. Reference runs 46377103435 to 46377175080 recomputed all eight baselines; each is `current` (CONF-07). |
| 3 | Fork tests: code-owner approval, stale approval dismissed, skipped/cancelled/wrong-revision judge never satisfies `verdict`, a verifier change cannot ride an earlier green, catalog and decision PRs pass on their own route | **Partly shown.** The in-repo half ran live. **The fork half is not shown, and it is not passed.** It needs the outside account that D-041(b) launches without (D-041 lists PRD gates 1 and 3 as its PRD sections). The settings half holds: W10 PASS after the Phase 7 lock-down (`evidence/W10`). | Final e2e on main c917751 (2026-11-30): W2 (PR #103, runs https://github.com/hculap/Open-Physics-Problems/actions/runs/46525517543 and https://github.com/hculap/Open-Physics-Problems/actions/runs/46525717126; Lean label: PR #104), W4 (PR #105, runs https://github.com/hculap/Open-Physics-Problems/actions/runs/46531143234, https://github.com/hculap/Open-Physics-Problems/actions/runs/46531325408, https://github.com/hculap/Open-Physics-Problems/actions/runs/46531513817), W3 routes (PRs #96–#101; platform run https://github.com/hculap/Open-Physics-Problems/actions/runs/46522226921 green, formal-env-checks job 142213878741 green). Evidence: `evidence/W2`, `evidence/W3`, `evidence/W4`. W10: `evidence/W10`, `evidence/phase7/lockdown-apply.txt`. |
| 4 | The Lean judge passes Step 1 on the runner | **Holds.** On it, Szymon opened the formal track (D-040(e)): `contracts/path-policy.yaml` says `formal: open`. | W7 final run https://github.com/hculap/Open-Physics-Problems/actions/runs/46532283263 (lean-judge job 142249067054: `11 passed in 330.53s`, token read-only); the lean scenario judged PR #104 twice (runs https://github.com/hculap/Open-Physics-Problems/actions/runs/46526363385 and https://github.com/hculap/Open-Physics-Problems/actions/runs/46529004511); formal-env-checks job 142213878741 built the environment and passed the judge fixtures (`8 passed`). Earlier: runs 46333436457, 46345017126, 46350864381. |
| 5 | No job that executes submission code holds write or publish permission | **Holds statically and live.** | W6: 5 workflows, 0 violations. W5 final record run https://github.com/hculap/Open-Physics-Problems/actions/runs/46531920561, judge job 142247887415 log: `Contents: read`, `Metadata: read`. |
| 6 | A person has read every live verifier and every live Lean statement | **Waived by Szymon (D-040), not passed.** No person read them. Fresh reviewer agents checked them against their sources instead, and every published page carries the "Not reviewed by a person" label. | `docs/build/evidence/content-check/`. |
| 7 | Every published entry has a source link and a "report an error" link; drafts are visibly separate | **Holds.** All 40 published pages (12 instance, 5 family, 23 catalog) carry an external source link, "Report an error" and the label. The two draft entries have no page and are listed, labelled, in `/drafts/`. | S4 (`evidence/S4/`). Live check at b29fe25: `evidence/gate7/live-pages.txt` (script `live_pages.py`, exit 0). |

## 2. Human gates (brief section 8), with exact steps

### Gate 1: outside-account loop and fork tests (W9)
**Status:** launched without it (D-041). Run these steps when a second account exists.
1. Create or use a second GitHub account that is not a collaborator.
2. While the repository is private, invite it with read access only. Once it is public, skip this step.
3. Make a fine-grained token for that account with `Contents: read/write` and `Pull requests: read/write` on its own fork only.
4. On this machine, in this checkout: `export OPP_E2E_OUTSIDE_TOKEN=<token>` (shell only, never in a file), then `uv run tools/dev/e2e.py w9`.
5. Approve the first-run workflow when GitHub asks: Actions tab, the run, "Approve and run".
6. Review and squash-merge the PR as a maintainer. Wait for `record` and `build-deploy`.
7. `uv run tools/dev/accept.py --only W9` must print PASS.

### Gate 2: repository settings (W10); organization, team and CODEOWNERS
**Status:** the repository stays at `hculap/Open-Physics-Problems` and is made public at launch (D-041). The lock-down profile is `single-maintainer` (D-041): the strict profile with `enforce_admins: false` on `main`, so you can merge platform fixes alone, while outside PRs still need `verdict` and your code-owner approval. `records` keeps `enforce_admins: true`.

**Done, 2026-11-30:** steps 1–4 below ran in this order; the scan, the visibility read-back, the lock-down read-back and W10 are in `docs/build/evidence/phase7/` and `docs/build/evidence/W10/`. Pushes of yours to `main` still go through, with the notice "Bypassed rule violations" (`enforce_admins` false). Keep `main` linear: `required_linear_history` is on, so rebase rather than merge.

**Recommended, not done (a repository setting nobody decided):** Settings → Code security → enable secret scanning and push protection, free on a public repository.

**Order (note to D-041).** Private vulnerability reporting and the first-run approval policy can be read and set only on a public repository; while private they return 404 and 422. So the lead runs, in this order:
1. a fresh secret scan of every ref;
2. make the repository public;
3. `GH_TOKEN="$(gh auth token)" uv run tools/dev/lockdown.py --apply --profile single-maintainer`. It sets:
   - squash merges only and auto-merge off;
   - `verdict` as a required check on `main`;
   - code-owner review required and stale approvals dismissed;
   - `enforce_admins` false on `main` (the profile) and true on `records`;
   - protection on `records` (no force-push, no deletion);
   - the `production` environment restricted to `main`;
   - private vulnerability reporting enabled;
   - first-run approval for outside contributors.

   It reads every setting back.
4. `uv run tools/dev/accept.py --only W10` must print PASS.

**What a user-owned repository cannot have (note to D-041).** `lockdown.py` reports these as `GAP HUMAN-2` lines, and it keeps reporting them while the repository is user-owned:
- CODEOWNERS cannot name a team (R-E-196); it names `@hculap`.
- Pushes to `records` cannot be limited to the automation (R-E-202). Branch protection still forbids force-push and deletion, and only the record job holds `contents: write`.

**Later, to close them:** transfer the repository to an organization (Settings → General → Transfer), name the team and the second maintainer in `CODEOWNERS` (at the repository root), add the record automation as the only allowed pusher to `records`, and re-run step 3 with `--profile strict` (or without `--profile`). In the same PR, change the slug in the `REPOSITORY` constant of `tools/build_index.py` and in the `REPOSITORY:` line of `AGENTS.md` (D-029); the site reads the name from `pending.json`. Then nobody merges their own PR alone, and W10 checks `enforce_admins` true.

### Gate 3: read every live verifier and every Lean statement; move a statement to `reviewed`
**Status:** waived for publication by Szymon (D-040), not passed. Moving a statement to `reviewed` still needs a person; until then every Lean statement stays `provisional`. The steps below are for when a reviewer exists.
- **What to read:**
  - `problems/thomson/verifier.py`, `schema.json` and `statement.md`;
  - the four formal families' `Challenge.lean` and `statement.md` (published under D-040, statements `provisional`):
    - `lorentz-restricted-connected`
    - `solid-sphere-inertia-tensor`
    - `qho-hamiltonian-essentially-self-adjoint`
    - `qho-number-operators-essentially-self-adjoint`
  - `formal/SHORTLIST.yaml`, which has 35 entries. Its absence claims rest on repo-wide greps at the pin.
- **How to approve:** each read is a decision file next to the change, with the reviewer's login and roster role, in the same PR. Section 9 gives the steps and the file formats. Formal families need both a `lean` and a `scientific` approval (D-027).

### Gate 4: catalog entries and launch Thomson sizes
**Status: waived by Szymon (D-040(a)), not passed.** The 23 catalog entries that passed the agent source check are published with `published_by` and the label. The two that failed stay draft (section 6). The Thomson sizes are published as proposed: 8 instances, 6 record and 2 warm-up.
- **Catalog, later:** read an entry against its sources. Then either move it to `reviewed` with a decision file (section 9), or correct it through a PR on the catalog route. Three entries report a claimed resolution: MUBs in dimension 6, Euler's 36 entangled officers, and two-copy distillability of Werner states. They stay `claimed-resolution`, because `resolved` is person-only.
- **Thomson sizes, later:** change them through a PR on the problem route. A new size needs its own baseline from a fetched source.

### Gate 5: data-source permissions
**Status: open. No source was asked, and no decision waives this gate.** D-040 covers publishing without a person's read, not permission from the sources. Every source is linked and attributed on its page. Deciding whether to ask before or after launch is yours. Steps:
1. **Cambridge Cluster Database (the Thomson baselines).** The values come from https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html. Write to the maintainers through the contact named on the CCD pages. Say which values the repository stores: the energies for the eight instances in `problems/thomson/baselines/*.yaml`, each with its URL and fetch date, each attributed and linked. Ask whether that reuse is permitted, and whether reading the table as truncated is right (D-026).
2. **Physlib (the formal families, R-E-199).** The repository is https://github.com/leanprover-community/physlib. Open an issue or a discussion there. Say that four of its to-do items and doc strings, at the pinned commit `7d98388`, are posted as challenges with links back, and ask whether the maintainers agree.
3. **Catalog sources.** Each entry states facts with its source URL and date (`catalog/*.yaml`); no text is copied. If a source objects, correct or unpublish the entry through a PR on the catalog route.
4. Record each answer as a DECISIONS entry.

### Gate 6: domain, DNS and hosting (Netlify replaces Pages, D-001)
**Status: done (D-036).**
- **Site:** `open-physics-problems` at https://open-physics-problems.netlify.app/.
- **Secrets:** in the `production` environment, which is restricted to `main`.
- **First deploy:** run 46371253161. S5 PASS.

Option B below stays as the steps for a replacement site.
- **Option A, the lead does it with your OK:** done as described.
- **Option B, you do it:**
  1. Create the site: `netlify sites:create --name <name>`, or use the Netlify web UI.
  2. Make a personal access token: Netlify → User settings → Applications.
  3. In the repository settings → Environments → `production`, add the secrets `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID`.
  4. Settings → Variables → add `OPP_SITE_URL=https://<site>.netlify.app/`.
- **Then, either way:**
  1. Run `gh workflow run build-deploy.yml --ref main`.
  2. Run `uv run tools/dev/e2e.py w5`, then `uv run tools/dev/accept.py --only W5,S5`. Both must PASS.
- A custom domain and its DNS are a later step. Point a CNAME at the Netlify site, then update `OPP_SITE_URL`.

### Gate 7: the landing background
**Decided:** Szymon chose `tracks` on 2026-11-30 (D-037). Nothing left to do.

### Gate 8: second maintainer, reviewers, and the decision to publish
**Status:** no second maintainer or reviewer is named. The decision to publish was taken by Szymon (D-040).
- **During testing (D-038):** the agent reviews solution PRs (discoveries and proofs) as the maintainer, through Szymon's account. It never reviews or publishes project content. In production, people review solution PRs.
- **Name the people:** a second maintainer, and at least one `scientific` and one `lean` reviewer. Add them to the roster file and to CODEOWNERS through a reviewed PR.
- **Done without a reviewer (D-040):** the eight recomputed Thomson reference values were copied into `problems/thomson/baselines/*.yaml` at e928b2d, directly on `main`, as project content under D-040, with no scientific approval. Each equals its reference record, and each is `current` (CONF-07).
- **Needs a person once named:** every later merge on the problem, catalog and decision routes needs the matching roster role. Formal-env PRs wait for a `lean` reviewer (D-046(5)).
- **Publishing:** only you decide to publish a family or a catalog entry. The decision is recorded in the item's own file as `published_by` (D-040(b)); publication is not a decision kind (D-045(3)).
- **The contracts' sign-off (R-E-05).** The PRD says the first step, the frozen contracts, needs a person. No gate on the brief's closed list covers it. Fresh reviewer agents reviewed the contracts (REVIEW.md, the `phase2` rows: every blocker closed), which does not stand in for a person. To sign off: read `contracts/RULES.md` and `contracts/schemas/`, then record your OK, or the changes you want, as a DECISIONS entry.

## 3. Deviations from the PRD

Every deviation has a DECISIONS entry. The ones marked **confirm** wait for Szymon.

| ID | Deviation | Why |
| --- | --- | --- |
| D-001 (confirm) | Netlify instead of GitHub Pages | Szymon's instruction: private repo first |
| D-002 (superseded by D-041) | Private personal repository first; the organization comes later | Szymon's instruction; D-041 makes it public on `hculap` at launch |
| D-008 (confirm) | `first_seen` fallbacks | When no check run exists |
| D-014 (confirm) | The record holder is the last record-setter | PRD silent on ties over time |
| D-020, D-023 | No caches in any workflow | Stricter than the PRD (cache poisoning) |
| D-022 | Record paths carry a path discriminator; reference records have their own folder | Two files with the same bytes are two results |
| D-024 (confirm) | Runner fingerprints re-pinned without a runner-id bump, each move listed | Fixes landed after the freeze |
| D-026 (confirm) | Thomson baselines read the CCD table as truncated | n-0010, n-0032, n-0282 |
| D-027 | Formal families need a Lean and a scientific reviewer | — |
| D-028 (confirm) | CLI receipt fields; the bundle download (`opp get --site`) | — |
| D-029 | KaTeX not vendored; EinsteinArena links not built; feed format (the note to D-029: Atom 1.0 with `tag:` ids) | Scope; CONF-12 |
| D-030 | Workflow, Lean and catalog contract answers, including `catalog/README.md` routing as platform | — |
| D-031 | Originals and improvements counted separately (schema extension) | PRD L643/L865 |
| D-032 | The agent line uses `OPP_SITE_URL`; the build refuses to deploy without it | — |
| D-033 | RULES 2.1 copy contradiction resolved: a later copy never blocks the original, and a copy is never credited | Red team RT-01/RT-03 |
| D-034 | Landing: two scripts (field.js on `/` only); chips have no border; pending PRs on the landing | — |
| D-035 | `platform-checks` deselects the two host-sandbox tests (run by accept C2/N5 instead); W3 allowlist; two self-test bumps merged red before lock-down | Hosted runners have no Bubblewrap |
| D-036 | Hosting is gate 6: S5 and the W5 deploy were HUMAN only until the account was connected; both are now PASS-or-FAIL | Hosting credentials are Szymon's; connected 2026-11-30 |
| D-037 | Landing background `tracks` | Szymon's choice (gate 7) |
| D-038 | The agent reviews solution PRs during testing, never project content | Szymon's instruction |
| D-039 | Declared derivations count as improvements; absolute `problems.json` urls; `/submit/` page; fixed feed tag authority | PRD L864, L706 |
| D-040 | Project content published without a person's read, after an agent source check, with a visible label; gates 3, 4 and 8 waived for it | Szymon's instruction: no team to review |
| D-041 | Public on `hculap`; launch without the outside-account test (W9 HUMAN); single-maintainer lock-down (`enforce_admins: false`) | Szymon's instruction |
| D-042 | Landing section 00 (the idea and how it works), text from the PRD | Szymon's request |
| D-041 note | User-owned repository: CODEOWNERS names `@hculap`, not a team; `records` pushes are not limited to the automation (R-E-196, R-E-202) | Follows from staying on `hculap` |
| D-043 | `reviewed_by_person` is true exactly for `state: reviewed`; the label shows only on published items with `read_by_person: false` | Label wording |
| D-044 | Answers to the sec-fixes contract questions (version decrease refused; split problem route; RULES 2.1 wording; unpinned Chromium download accepted) | Contract questions |
| D-045 | The contracts-followup amendments to the frozen contracts (problem fields, record score and review, decision files, `derived_from`, index rules) | Contract follow-up |
| D-046 | The formal-env route builds the PR head's environment; `lean_project.py` pinned; formal-env PRs not merged until a `lean` reviewer exists (amendment, SR2-04) | E2E-03 |
| D-016 | At most 3 open PRs per author, one of them formal; roster members are exempt, so platform work is not blocked | The PRD names no mechanism and no exemption |
| D-047 | A result that set no record (a baseline reproduction) counts in no ranking; on proofs and constructions only the first-wins holder counts, and on the formal track only once the statement is reviewed (amendment, CONF3-01) | PRD L674, L252; RULES 5.7; R-A-25, R-C-149 |
| D-048 | The formal track launches without a public warm-up | A new family needs Szymon's word under D-040 |
| D-049 | The gate's read limits fail closed (call budget, 20-commit cap, 40 open PRs scanned); routes check the publication record from the base | Security re-review SR3 |
| D-050 | W5 checks the deployed ids on the fetch made right after its deploy, and live only that the site is at or after them | Every push to main redeploys the site (E2E-09) |
| D-051 | Before its statement is reviewed, a formal instance has no credit holder; a proof shows as valid only | PRD L252, R-A-188 (CONF4-02) |
| D-052 | Availability-only security findings (an outsider can stop or slow the platform; it fails closed) are accepted risks, documented with their recovery (SR6-03, SR6-04, E2E-12); integrity findings are still fixed | Szymon's instruction, 2026-11-30 |
| e928b2d (under D-040) | The recomputed Thomson reference values went to `main` directly, without the problem route's scientific approval | Project content, D-040 |
| D-004 | Spike workflows ran only on spike-branch pushes, with concurrency limits and hard timeouts; measured times name their runner class (moot for minutes since the repository is public) | Metered minutes on the private repository |
| D-005 | Every workflow job runs on `ubuntu-24.04` (x86_64); local aarch64 runs are diagnostics only | Fixes `env_id`; the PRD leaves the runner open |
| D-006 | Interval enclosures use Arb (python-flint); mpmath `iv` is the independent cross-check | PRD open decision (interval library) |
| D-007 | `docs/`, `contracts/`, `tests/` and root files, which the PRD's route table does not name, take the platform route | PRD route table silent on them |
| D-009 | A result sets a record only by beating, by the certified margin, the best of the recomputed reference and every earlier valid result, record-setting or not | "Beats the best earlier one" read strictly |
| D-010 | A family accepts solution PRs only when its `state` is published or reviewed (plus self-test families); a person publishes | The PRD gives no mechanism for "a track accepts submissions" |
| D-011 | Curation counts come from `proposer`, `verifier_author`, catalog `added_by` and `bug-credit` entries; `leaderboard.json` extends the PRD's example | The PRD lists the counts, not their source files |
| D-015 | With no recomputed reference (the self-test family), the first in-effect result seeds the frontier without setting a record | The PRD assumes a literature row exists |
| D-017 | The filename date is a label bounded by the first check run plus one day; `instances[].state` hides an instance until published; `tracks.formal` was browse-only until W7 passed | Unstated choices (review P2-20) |
| D-021 | (a) In effect per the PRD, with decisive disagreements flagged `contradicted`; (b) stricter than the PRD: a recomputed reference counts only when a `reference` record on `records` backs it, otherwise it is `unverified` and sets no record | Re-reviews P2R-08, P2R-02 |

Not deviations, listed for completeness: D-003, D-019 and D-025 are build process; D-012 (actions pinned by commit) and D-018 (the Phase 2 contract answers) follow the brief and the review. The Lean spike leftovers once listed in STATE are built and shown on the hosted runner by W7: the clean start (R-A-178, `prefetch --require-clean`), the judged code runs without privileges (R-A-179: `NoNewPrivs: 1`, sudo refused, `tests/lean_judge/hosted_w7.py`), and the dependency tree is read-only (R-C-123).

**Open contacts (not gates).**
- **EinsteinArena:** ask about the shared problem format (D-013(d)). This is not a data-source permission. Its paper is https://arxiv.org/html/2606.10402.
- **Physlib:** gate 5, step 2 (R-E-199).

**Known risks and gaps:**
- **Data-source permissions (gate 5)** are not asked; see section 2.
- **The CLI label follows `reviewed_by_person`.** `opp list` and `opp show` print the "Not reviewed by a person" label for every published item, because `problems.json` does not carry `read_by_person`. The site labels only `read_by_person: false`. Today every published item is unread, so they agree. A later item read by a person would get the label in the CLI only (LATER).
- **A flood of open PRs stops solution gates (D-049).** With more than 40 open PRs, every solution gate refuses (fails closed) until a maintainer closes the flood, and about 7 copy PRs from one account can refuse one chosen PR's gate the same way (SR4-02). Close the copies, and the gate passes on a re-run. A solution PR may have at most 20 commits.
- **A flooded commit stops records on its instance (D-049, SR5-01).** If a record run fails with an alert issue titled `record write stopped: <problem> <hash>`, the issue names the read that stopped. When it is the run listing of a commit, someone has piled more check-pr runs on it than GitHub lists (1,000). Nothing is written or credited on that instance until you delete those runs: `gh run list -R hculap/Open-Physics-Problems --commit <sha> --workflow check-pr.yml --limit 1000 --json databaseId --jq '.[].databaseId' | xargs -n1 gh run delete -R hculap/Open-Physics-Problems`, repeated until the listing is short, then re-run the `record` workflow. Other instances keep being written. When it is the review listing of a PR (10 or more full pages, at least 1,000 reviews, before its merge), there is no API remedy, because submitted reviews cannot be deleted: block the account, and record a `revocation` decision if the result must not be credited. A solution PR's gate refuses at 500 reviews (SR7-01), and reviews submitted after the merge end the writer's read, so this needs a PR merged past a red or pending verdict. Never merge a solution PR past its verdict. When it is the call budget, the next run retries. Reviews posted after a merge never stop a record, and a reverify never reads the API (RULES 5.6, SR6-01).
- **Review floods and the Lean judge look-up (D-049, SR6-03, SR6-04).** A problem, formal-env or decision PR with more than 1,000 reviews fails its approval check for good: close it, open a new PR with the same change, and set the repository's interaction limits (Settings → Moderation options → Interaction limits) while it lasts. A solution PR the gate refuses for 500 or more reviews (SR7-01) is replaced the same way, but from the same branch and the same commit, with no new commit, so it keeps its earliest check run (SR9-02; CONTRIBUTING.md says so); the gate's own message does not say this yet (LATER). If a formal solution PR's verdict fails with "required job `lean-judge` is skipped" after you approve it, re-apply the `judge` label; that runs the Lean judge again on the head.
- **Publication needs its evidence on `main` first (D-049).** The routes check a new `published_by` against the base commit's roster, DECISIONS and check files (SR3-04).
- **Lean:** a wrong proof's judge reason is only `error: Child exited with 1`, with no Lean message. The memory cap is enforced by polling. `opp setup --lean` asks for 12 GiB, against the brief's "about 10 GB"; one measured install took 11.7 GB.
- **Formal-env PRs are not merged until a `lean` reviewer is on the roster (D-046(5) amendment, SR2-04).** Never bypass a red `verdict` on the formal-env route, even as the single maintainer: a merged environment runs with sudo in the authoritative Lean judge.
- **Formal-env route (E2E-03, D-046):** the route now builds the PR head's environment and runs the judge fixtures in it, in about 14 minutes per run. Each review event re-runs it. PR-named code runs in that job without a token or secret, so a green result there is evidence for the `lean` approver, never an authorization by itself. Deferred: Lean error text in the judge reason (`reason` is capped at 200 characters) and a prefetch scoped to the targeted families.
- **Catalog live test:** it can flake on third-party outages. It passes on rerun.
- **Review times (R-E-167):** measured by `tools/dev/review_times.py`, not shown on the site.
- **Browser download without a hash pin (D-044(5)):** Playwright's Chromium and the `--with-deps` apt packages are fetched without a hash pin. They run only in `platform-checks`, a job with a read-only token and no secret, which never writes or deploys.

## 4. Landing variants (gate 7, chosen: tracks, D-037)

The three variants are selectable with `?bg=`. The design critic, a fresh read-only subagent, ranked them in `docs/build/evidence/landing/critic.yaml`. Frame times are the p95 frame work at 1440×900 from `docs/build/evidence/landing/summary.json` (dd53069, budget passed for all three).

1. **tracks: chosen by Szymon (D-037), and the critic's first choice.** https://open-physics-problems.netlify.app/?bg=tracks. A slow, sparse bubble-chamber plate with the faintest grid. p95 13.5 ms, p50 7.3 ms. Weaknesses: gravity barely visible; on mobile the field lives only below the counters.
2. **lensing.** https://open-physics-problems.netlify.app/?bg=lensing. The most literal lensing; the grid reads as graph paper, and a blank disc near each core reads as a hole. p95 13.2 ms, p50 9.3 ms.
3. **orbits.** https://open-physics-problems.netlify.app/?bg=orbits. The strongest gravity read, but the densest; whirlpools ring the text. p95 14.0 ms, p50 9.3 ms.

- **Screenshots and recordings, per variant `<v>`:** `docs/build/evidence/landing/<v>/{390x844,1440x900,1920x1080}.png`, the DPR 1 and DPR 2 stills `<v>/<size>-dpr{1,2}-seed1-freeze900.png`, the frame sequences `<v>/<size>-rec-00..05.png`, and the 13 s recording `<v>/1440x900.webm`.
- **Ripples (critic D10, left for gate 7):** in `tracks` and `orbits` the field schedules no ripple on a timer (`ripple: 0` in `site/assets/field.js`). A click or a tap sends one, and so does every capture of a particle by a mass: rare in `tracks`, frequent in `orbits`. `lensing` also schedules its own about every 6.5 s. To schedule them in a variant, raise its `ripple`. The critic's re-pass (`critic.yaml`, DC2-01) notes that ripples render as a dot lattice; that is listed for a later landing round.
- **To change the variant later:** set `DEFAULT_VARIANT` in `site/assets/field.js`, and `default:` in `critic.yaml` (the test reads it). The other two stay selectable with `?bg=`.

## 5. Publishing
- **Done at 761706c (D-040):** 5 families (Thomson with 8 instances; 4 formal) and 23 catalog entries are `state: published`, each with `published_by` naming hculap and D-040, its `agent_check` file and the reviewers' `known_gaps`. Answered gaps were dropped or shortened as `families.yaml` `lead_notes` record. Two catalog entries stay draft (section 6). The formal track is open (D-040(e)).
- **Today's path (D-040):** the lead sets `state: published` with `published_by: {login: hculap, decision: D-040, read_by_person: false, agent_check: <file>}` on each item that passed the agent source check. The site shows the "Not reviewed by a person" label for each.
- **Later, the person path:** `reviewed` and `resolved` need a person, through the decision kinds in `docs/build/handover-publish.md`. No agent ever writes one.

## 6. Content left as draft after the agent source check
The source check is in `docs/build/evidence/content-check/` (`families.yaml`, `catalog.yaml`, `catalog-recheck.yaml`; the lead's decisions in `catalog-lead-notes.md`). An item that failed the check stays `draft` (D-040(d)).

| Item | Check result | Why it stays draft | To publish it |
| --- | --- | --- | --- |
| `catalog/kochen-specker-3d-minimum.yaml` | fail, then gaps after the fix (`catalog-recheck.yaml`) | Its verifiable-slice sentence was wrong for 24 directions. The sentence is fixed and a second reviewer found it right, but a failed item stays draft under D-040(d). | Your word that the corrected entry may be published; the lead then publishes it with the re-check's gaps, including the arXiv 2611.35799v1 lower-bound claim. |
| `catalog/physlib-restricted-lorentz-group-connected.yaml` | fail | Every source claim checks out, but the same problem is already the Lean family `problems/lorentz-restricted-connected`. The catalog holds problems without a verifier or Lean statement. | None needed: the Lean family is the published form. |

## 7. Measured numbers

| What | Number | Source |
| --- | --- | --- |
| Lean setup, hosted runner | Bubblewrap build 25 s, Lean toolchain 32 s, trusted prefetch 132 s (self-test only) or 413 s (with the four formal families) | Runs 46345017126 and 46350864381, step timings |
| Lean setup, local | `opp setup --lean --yes` asks for 12 GiB free; one measured install took 11.7 GB | Known gaps above |
| Lean check | 5 fixtures through `run_lean` in 235 s and 247 s, about 50 s per file, each in a fresh project | Same runs |
| Site build, hosted | Index and site in 2 s at b29fe25 | Record run 46399164409, "Build the index and the site" |
| Site build, scaled | The whole S1 check, including the 2,500-record build, 34.1 s (limit 300 s) | `docs/build/evidence/S1/run.log` |
| Page weight | Landing: 128,838 bytes over all requests, three fonts included (fixture index). Live at b29fe25: HTML 18,044 B, `site.css` 17,893 B, `field.js` 36,568 B raw; 4,981, 4,703 and 12,218 B compressed. Instance page `p/thomson/n-0282/` 19,330 B raw | `docs/build/evidence/landing/summary.json`; `curl` on the live site |
| Frame time | p95 frame work at 1440×900: tracks 13.5 ms, lensing 13.2 ms, orbits 14.0 ms | `summary.json` |

## 8. What was cut, and why

| Cut | Why | Where |
| --- | --- | --- |
| The outside-account loop and the fork tests (W9) | No second account; launch without it | D-041(b); gate 1 |
| An organization, a CODEOWNERS team, a push restriction on `records` | A user-owned repository cannot have them | Note to D-041; gate 2 |
| Data-source permissions | Not asked yet | Gate 5 |
| A person's read of the content, and the reviewers | No team; published with the label instead | D-040; gates 3, 4, 8 |
| KaTeX vendoring, EinsteinArena links | Scope | D-029 |
| Lean error text in the judge reason; a prefetch scoped to the targeted families | Deferred | D-046(2), D-046(3) |
| An upstream-reachability check for formal-env revisions | Formal-env PRs wait for a `lean` reviewer instead | D-046(5) amendment |
| Review times on the site | Needs real reviews; `tools/dev/review_times.py` measures them | R-E-167, CONF-17 |
| Routes for a machine without Linux (WSL2, a VM, `check-pr` in a fork) | Not confirmed; AGENTS.md says not to rely on them | AGENTS.md item 3 |
| Landing polish DC2-01 to DC2-14, ripples on a timer in `tracks` | Minor or nit; a later landing round | REVIEW.md DC2 rows; DC-06(e) |
| A public formal warm-up | New content needs Szymon's word under D-040; the steps are in D-048 | D-048; PRD L797 |
| Showing a baseline reproduction as "reproduction", and counting the week-1 "baseline reproductions" metric | The index cannot tell a reproduction from a near miss; such a result is labelled as counted in no ranking | R-A-25 (display half); D-047 |

## 9. Reviewing and resolving: a person's decision (copied from `docs/build/handover-publish.md`)

These need a person. Each needs a decision file next to the change, in the same PR. Steps:
1. Read what you approve:
   - the sources and the status, for a family or a catalog entry;
   - for a Lean statement, the assumptions, domains and definitions against the cited result, and that
     it is not vacuous (PRD L851).
2. Change the value in the data file:
   - `state: reviewed` on a family, or under `instances[]` for one instance;
   - `statement.review: reviewed`;
   - or, in `catalog/<entry>.yaml`, `state: reviewed` or `status: resolved`.

   An earlier `published_by` block may stay. On `reviewed` it means nothing: the item counts as read by a
   person and carries no "Not reviewed by a person" label (D-043).
3. Append one entry to the decision file. Create the file if it does not exist. Never edit or remove
   an earlier entry: the entries on `main` must stay an exact prefix.
4. Every person named as `reviewer` in a new entry approves the PR's head commit, and approves again
   after any new push.

#### Before the first use

1. **The roster names the people** (human gate 8). An agent never adds a person to
   `contracts/roster.yaml`.
2. **`decision_roles` names the new kinds:**

   ```yaml
   reviewed: scientific
   statement-reviewed: lean
   ```

   The existing `resolved: scientific` covers a catalog `resolved`. The gate rejects a kind that
   `decision_roles` does not list.
3. **The gate, the index and the site read the two new paths:**
   - `decisions/<family>/family.yaml`
   - `decisions/catalog/<entry>.yaml`

   Today these still reject or skip anything but `decisions/<family>/<instance>/<hex>.yaml` and
   `instance.yaml`:
   - `tools/ci.py` `DECISION_PATH` and `decision_route_check`;
   - `tools/build_index.py` `DECISION`;
   - `tools/build_site.py` `DECISION_PATH`.

   The route has to check:
   - `problem` matches the path (`<family>`, or `catalog/<entry>`), and `submission_sha256` is null;
   - the entries on `main` are a prefix of the new list;
   - the target exists on `main`;
   - each new reviewer holds the entry's `role` on the base commit's roster;
   - each new reviewer approved the head commit.

   Until then the gate fails closed on these paths.

#### `decisions/<family>/family.yaml`

```yaml
problem: thomson                # the family id; never `catalog`
submission_sha256: null
entries:
  - kind: reviewed              # sets the family's own `state: reviewed`
    date: 2026-12-02
    reviewer: <github login>    # a login, not a name
    role: scientific            # fixed per kind
    reason: I confirmed the scientific status from the cited literature.
  - kind: reviewed              # sets one instance's `state: reviewed`
    instance: n-0100
    date: 2026-12-02
    reviewer: <github login>
    role: scientific
    reason: The instance's baseline matches the cited source.
  - kind: statement-reviewed    # sets `statement.review: reviewed`, for this statement version only
    statement_version: 1
    date: 2026-12-03
    reviewer: <github login>
    role: lean
    reason: Assumptions, domains and definitions match the cited result and it is not vacuous (PRD L851).
```

A new statement version (RULES 3.5) is `provisional` again until an entry names it.

#### `decisions/catalog/<entry>.yaml`

```yaml
problem: catalog/dark-matter    # catalog/<the entry's id>
submission_sha256: null
entries:
  - kind: reviewed              # sets `state: reviewed`
    date: 2026-12-04
    reviewer: <github login>
    role: scientific
    reason: I confirmed the scientific status and the status-checked date.
  - kind: resolved              # sets `status: resolved`
    date: 2026-12-05
    reviewer: <github login>
    role: scientific
    reason: The cited result settles the question; see the evidence.
    evidence: [https://example.org/the-paper]
```

A family's `scientific_status: resolved` still uses a `resolved` entry under
`decisions/<family>/<instance>/` (RULES 1.2).

#### What does not count

- An entry whose reviewer does not hold its role in `contracts/roster.yaml` `people`. Where
  `decision_roles` names the kind, the role must also be that one.
- An entry for another target: another family, another instance, another statement version or
  another catalog entry.
- A file at any other path, a file whose `problem` does not match its path, a file with a
  `submission_sha256`, or a file that fails the schema. The schema rejects:
  - a name in place of a login;
  - a missing or wrong `role`;
  - `instance` on a kind other than `reviewed`;
  - the kind `published`, which D-040 replaced with `published_by`.
- `published_by` in place of any of these. It records a publication and never a review.
