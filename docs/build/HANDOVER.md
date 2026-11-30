# Handover

**Status: draft, written 2026-11-30.** Phase 7 rewrites the status column against the final commit and the final fresh-clone acceptance run. Every status below names its evidence. Anything without evidence says so.

Read this first if you are Szymon. Your decisions so far:
- **Hosting:** connected with your OK (Netlify, D-036).
- **Landing background:** `tracks` (D-037).
- **Who reviews what:** the agent reviews solution PRs during testing; project content is never reviewed by an agent (D-038).
- **Publishing:** the project content is published without a person's read, after a fresh agent source check and with a visible "Not reviewed by a person" label (D-040).
- **Launch setup:** launch today on `hculap/Open-Physics-Problems`, without the outside-account test, under the single-maintainer lock-down (D-041).
- **Landing section 00:** explains the idea (D-042).

**Waived, not passed.** A gate you waived is listed as *waived* below. It was never passed. Nothing is `reviewed` or `resolved`, and every Lean statement is `provisional`.

---

## 1. The PRD's launch gates

PRD "Launch gates": a track accepts submissions once gates 1, 3, 5 and 6 hold, plus gate 2 on the numeric track and gate 4 on the formal track. Browsing needs gate 7.

| # | Gate (PRD wording, shortened) | Status | Evidence |
| --- | --- | --- | --- |
| 1 | An outside account completes the loop | **Not shown: launched without it (D-041).** W9 is HUMAN (brief gate 1). The fork path has not run live; the first outside PRs are watched. | W9 prints the steps; see section 2, gate 1. |
| 2 | Every live verifier passes its tests, hostile inputs, duplicates, near-threshold; every baseline has provenance, kind and uncertainty basis | **Holds for the verifier that exists (Thomson).** No verifier is *live*: nothing is published. | N1–N8 PASS (`docs/build/evidence/N*/`). N8 re-fetched 12/12 baseline values from their sources. |
| 3 | Fork tests: code-owner approval, stale approval dismissed, skipped/cancelled/wrong-revision judge never satisfies `verdict`, a verifier change cannot ride an earlier green, catalog and decision PRs pass on their own route | **Partly shown; fork half is HUMAN (gate 1); settings half is Phase 7 (W10).** | W2 and W4 ran live from in-repo branches (`evidence/W2`, `W4`). W3 needs the platform-route fix (E2E-01). W10 needs lock-down. |
| 4 | The Lean judge passes Step 1 on the runner | **Holds.** The formal track stays `browse-only` until a person opens it (D-010). | W7 hosted runs 46333436457 and 46345017126, and 46350864381 with the four draft formal families (14 min of a 30 min job). |
| 5 | No job that executes submission code holds write or publish permission | **Holds statically and live.** | W6: 5 workflows, 0 violations. W5 judge job log: `Contents: read`, `Metadata: read`. |
| 6 | A person has read every live verifier and every live Lean statement | **Waived by Szymon (D-040), not passed.** No person read them. Fresh reviewer agents checked them against their sources instead, and every published page carries the "Not reviewed by a person" label. | `docs/build/evidence/content-check/`. |
| 7 | Every published entry has a source link and a "report an error" link; drafts are visibly separate | **Holds for drafts:** 0 published entries, and every draft is labelled in `/drafts/`. | S4 PASS (`evidence/S4/`). |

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

**Later, to close them:** transfer the repository to an organization (Settings → General → Transfer), name the team and the second maintainer in `.github/CODEOWNERS`, add the record automation as the only allowed pusher to `records`, and re-run step 3 with `--profile strict` (or without `--profile`). Then nobody merges their own PR alone, and W10 checks `enforce_admins` true.

### Gate 3: read every live verifier and every Lean statement; move a statement to `reviewed`
**Status:** waived for publication by Szymon (D-040), not passed. Moving a statement to `reviewed` still needs a person; until then every Lean statement stays `provisional`. The steps below are for when a reviewer exists.
- **What to read:**
  - `problems/thomson/verifier.py`, `schema.json` and `statement.md`;
  - the four draft formal families' `Challenge.lean` and `statement.md`:
    - `lorentz-restricted-connected`
    - `solid-sphere-inertia-tensor`
    - `qho-hamiltonian-essentially-self-adjoint`
    - `qho-number-operators-essentially-self-adjoint`
  - `formal/SHORTLIST.yaml`, which has 35 entries. Its absence claims rest on repo-wide greps at the pin.
- **How to approve:** each read is recorded as a decision in the format the contracts-followup slice adds, with your login and roster role, through a PR on the `decision` route. Formal families need both a `lean` and a `scientific` approval (D-027).

### Gate 4: catalog entries and launch Thomson sizes
**Status:** waived by Szymon (D-040). An entry that passed the agent source check is published with `published_by` and the label. An entry that failed it stays a draft and is listed in section 6. The Thomson sizes are published as proposed.
- **Catalog:** 25 draft entries, each with a source fetched in-session. Three report a claimed resolution: MUBs in dimension 6, Euler's 36 entangled officers, and two-copy distillability of Werner states. Read each against its source before publishing.
- **Thomson sizes:** the launch sizes proposed in `problems/thomson/problem.yaml` are 8 instances, 6 record and 2 warm-up. Confirm them or change them through a reviewed PR.

### Gate 5: data-source permissions
**Status:** not asked of any source. Szymon publishes on his own decision (D-040). Each source is linked and attributed on its page.
- The Thomson baselines read the CCD table as truncated (D-026, confirm).
- Confirm that reusing the CCD table values and the catalog sources' quoted facts is permitted. The URLs and dates are recorded in `problems/thomson/baselines/*.yaml` and `catalog/*.yaml`.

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
- **Pending on a scientific reviewer:**
  - Copying the recomputed Thomson reference values into `problems/thomson/baselines/*.yaml`. The lead dispatches the reference chain; the copy PR is on the problem route and needs a scientific approval.
  - Every later problem-route merge.
- **Publishing:** only you decide to publish a family or a catalog entry, recorded as a decision (section 2, gate 3).

## 3. Deviations from the PRD

Every deviation has a DECISIONS entry. The ones marked **confirm** wait for Szymon.

| ID | Deviation | Why |
| --- | --- | --- |
| D-001 (confirm) | Netlify instead of GitHub Pages | Szymon's instruction: private repo first |
| D-002 (confirm) | Private personal repository; the organization comes later | Szymon's instruction |
| D-008 (confirm) | `first_seen` fallbacks | When no check run exists |
| D-014 (confirm) | The record holder is the last record-setter | PRD silent on ties over time |
| D-020, D-023 | No caches in any workflow | Stricter than the PRD (cache poisoning) |
| D-022 | Record paths carry a path discriminator; reference records have their own folder | Two files with the same bytes are two results |
| D-024 (confirm) | Runner fingerprints re-pinned without a runner-id bump, each move listed | Fixes landed after the freeze |
| D-026 (confirm) | Thomson baselines read the CCD table as truncated | n-0010, n-0032, n-0282 |
| D-027 | Formal families need a Lean and a scientific reviewer | — |
| D-028 (confirm) | CLI receipt fields; the bundle download (`opp get --site`) | — |
| D-029 | KaTeX not vendored; EinsteinArena links not built; feed format | Scope; see D-034/CONF-12 for the feed |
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
| D-044 | Answers to the sec-fixes contract questions (version decrease refused; split problem route; RULES 2.1 wording; unpinned Chromium download accepted) | Contract questions |

**Other known gaps, to be closed or recorded by Phase 7:**
- **Lean:** a wrong proof's judge reason is only `error: Child exited with 1`, with no Lean message. The memory cap is enforced by polling. `opp setup --lean` asks for 12 GiB, against the brief's "about 10 GB"; one measured install took 11.7 GB.
- **Formal-env PRs are not merged until a `lean` reviewer is on the roster (D-046(5) amendment, SR2-04).** Never bypass a red `verdict` on the formal-env route, even as the single maintainer: a merged environment runs with sudo in the authoritative Lean judge.
- **Formal-env route (E2E-03, D-046):** the route now builds the PR head's environment and runs the judge fixtures in it, in about 14 minutes per run. Each review event re-runs it. PR-named code runs in that job without a token or secret, so a green result there is evidence for the `lean` approver, never an authorization by itself. Deferred: Lean error text in the judge reason (`reason` is capped at 200 characters) and a prefetch scoped to the targeted families.
- **Catalog live test:** it can flake on third-party outages. It passes on rerun.
- **Review times (R-E-167):** measured by `tools/dev/review_times.py`, not shown on the site.
- **Browser download without a hash pin (D-044(5)):** Playwright's Chromium and the `--with-deps` apt packages are fetched without a hash pin. They run only in `platform-checks`, a job with a read-only token and no secret, which never writes or deploys.

## 4. Landing variants (gate 7, chosen: tracks, D-037)

The three variants are selectable with `?bg=orbits|tracks|lensing`. The design critic, a fresh read-only subagent, ranked them in `docs/build/evidence/landing/critic.yaml`:

1. **tracks: chosen by Szymon (D-037), and the critic's first choice.** A slow, sparse bubble-chamber plate with the faintest grid. It is the cheapest to run: p95 11.1 ms at 1440×900, DPR 2. Weaknesses: gravity barely visible, pair marks frequent, the mobile strip sparse.
2. **orbits.** The strongest gravity read, but the densest; whirlpools ring the text. p95 13.4 ms.
3. **lensing.** The most literal lensing and the best on mobile, but the heaviest grid, which reads as graph paper. p95 12.2 ms.

- **Evidence:** screenshots at 390×844, 1440×900 and 1920×1080 per variant, plus recordings, under `docs/build/evidence/landing/<variant>/`. The landing-polish slice adds DPR 2 stills and recordings of 10 s or more.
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

