# Frozen contracts: rules

Status: **frozen at Phase 2** (PRD Step 0). A change goes through an entry in `docs/build/DECISIONS.md`, a reviewer's confirmation, and a re-run of every slice that depends on it. The machine-readable parts are the JSON Schemas in `contracts/schemas/`, the route policy in `contracts/path-policy.yaml`, and the reference implementation in `tools/oppcore.py`. Where this file and the code disagree, this file wins and the code is a bug.

PRD sections: Verification model; Repository structure and data contracts; Submission by PR; Leaderboard; Plan, Step 0.

## 1. Outcomes, claims, states, statuses

### 1.1 Judge outcomes
Every judge run returns exactly one of:

| outcome | meaning | numeric exit code of `opp verify` |
| --- | --- | --- |
| `accepted` | the object or proof passes | 0 |
| `rejected` | it fails, with a concrete `reason` | 1 |
| `error` | the judge or the infrastructure failed; says nothing about the object | 2 |
| `inconclusive` | precision ladder or budget ran out before a decision; says nothing about the object | 3 |

A verifier crash, a timeout of the process supervisor, malformed verifier output or a missing dependency is `error`. Exhausting the time budget inside the verifier, or exhausting the precision ladder, is `inconclusive`. `rejected` always carries a `reason` (a short English sentence, at most 200 characters) and a machine `code` (see 1.5).

### 1.2 Claims on a result (separate fields, never merged)
| claim field | values | established by |
| --- | --- | --- |
| `valid` | `true` / `false` | an `accepted` evaluation in effect under the current `spec_id` |
| `platform_record` | `true` / `false` | the index, replaying in-effect results (section 5) |
| `literature` | `none`, `eligible-pending-review`, `blocked-discrepancy`, `confirmed`, `below-literature` | the index from scores and the baseline, plus a `decisions/` file for `confirmed` |
| `formalized` | `none`, `valid-provisional-statement`, `formalized` | the formal judge and the statement's review state |
| `resolved` | `false` / `true` | a `decisions/` file of kind `resolved`, naming a domain reviewer |

The site never shows a stronger claim than the field says. `literature` is never `confirmed` without a decision file. `resolved` is never set by automation.

### 1.3 Publication states (problems, families, catalog entries)
`draft` → `published` → `reviewed`. Agents write only `draft`, except `published` with `published_by` on a maintainer's recorded instruction (D-040). Drafts appear only in the labeled draft queue and in no counter. A family with `state: published` (its `published_by` also covers every instance with `state: published`) and a catalog entry with `state: published` carry `published_by`: `login`, a GitHub login that holds the roster role `maintainer` on the base commit; `decision`, the `docs/build/DECISIONS.md` entry that records the instruction; `read_by_person`, false when no person read the content before it was published; `agent_check`, the path of the agents' source check under `docs/build/evidence/content-check/`, which exists. A draft carries no `published_by`. `reviewed` on a family, on an instance (`instances[].state`) or on a catalog entry stands only together with a person's `reviewed` decision for exactly that target (3.3), by a person with the roster role `scientific` (PRD L135).

### 1.4 Scientific statuses (catalog entries and problems)
`open`, `claimed-resolution`, `resolved`, `needs-refresh`. Every catalog entry carries `status`, `status_checked` (a date) and may carry `status_note`. A problem family may carry `scientific_status`; when it does, it carries `status_checked` too, and neither appears without the other (both schemas enforce it).

A catalog entry's `status: resolved` stands only together with a `resolved` decision on that entry by a person with the roster role `scientific` (3.3).

Lean statement review: `provisional` → `reviewed`. Agents write only `provisional`. `statement.review: reviewed` stands only together with a `statement-reviewed` decision by a person with the roster role `lean` that names the current `statement.version` (PRD L252, L851, L875).

### 1.5 Outcome codes (stable)
- `rejected`, numeric track: `schema`, `size`, `encoding`, `number-format`, `non-finite`, `wrong-count`, `zero-vector`, `duplicate-direction`, `problem-mismatch`, `constraint` (family-specific). Lean track: `gate` (cheap gate), `comparator` (comparator rejected), `header` (metadata header). A `rejected` result always has a non-empty `code` and `reason` (schemas enforce it).
- `inconclusive`: `precision` (ladder exhausted), `budget` (time or memory budget exhausted).
- `error`: `environment` (dependency resolution or toolchain setup failed), `verifier` (crash, non-zero exit, extra or malformed output, or a code this list does not give for that outcome), `params` (the verifier rejects the instance parameters), `request` (the verifier received a malformed request), `judge-output` (the runner's own output failed validation), `sandbox` (the Lean sandbox could not start), `infrastructure` (anything else outside the object).
- A verifier may return only the `rejected`, `inconclusive` and `params`/`request` codes above; the runner turns any other code into `error`/`verifier` (`judge_numeric.VERIFIER_CODES`).

### 1.6 Problem fields
- `bound` is `null` or `{kind: lower | upper, value, source}`, and `value` is exact decimal text in the `defs` decimal grammar (3.4), never a JSON number.
- `proposer` and `verifier_author` are GitHub logins (the path policy's `login_pattern`) or `null`, and every `reviewers` item is a login. Section 9 credits them.
- An instance's `kind` is its family's kind or `warmup`: `record` or `warmup` in a `record` family, `object` or `warmup` in an `object` family (PRD "Open · object" is a numeric group that accepts submissions), and `warmup` in a `warmup` family.
- The family id `catalog` is reserved for the catalog's decision files (3.3).

## 2. Identities

All hashes are SHA-256, written `sha256:<64 lowercase hex>` inside JSON and as the bare 64-hex string inside file paths (no colon in paths).

**Canonical JSON** (used for every hashed manifest): UTF-8, keys sorted, separators `,` and `:`, no insignificant whitespace, no NaN/Infinity, strings NFC as stored, integers as integers, every non-integer number written as a string. Implemented once in `oppcore.canonical_json`.

### 2.1 Submission hash and result identity
The submission hash is the SHA-256 of the solution file's exact bytes as committed. A **result** is identified by its solution path *and* that hash: records carry `submission.path`, the record target set, `first_seen`, priority and the index all work per (path, hash). Two files with the same bytes are two results; the later one by priority is a copy (`duplicate_of` names the earlier path). A copy can never set or hold a record and is never credited, also after the earlier result is revoked by path (3.3); it stays visible as an evaluation (D-033). The gate rejects a new solution file whose bytes equal (a) a file already under that instance's `solutions/` on the base commit whose priority is not later than this PR's `earliest_run` (5.6), the base file's priority being the `first_seen` of its record on `records`, or (b) a file in another open solution PR whose `earliest_run` is earlier than this PR's (read from the API; an API error fails the gate), with "this exact file was already submitted at <path>". A base file with those bytes and no record yet fails the gate with "an identical file at <path> is waiting for its record; re-run the check once it is written", never as a pass. A later copy never blocks the original: when the base file's `first_seen` is later than this PR's `earliest_run`, the gate passes, and replay marks the base file as the copy. A decision entry may carry `path` to scope it to one solution path; without `path` it applies to every path with those bytes (3.3).

### 2.2 `env_id`
- Numeric: sha256 of canonical JSON
  `{"contract":"opp-env/1","track":"numeric","python":<verifier.python, an exact x.y.z CPython version run through uv>,"dependencies":<sorted list of the verifier's PEP 723 dependency strings, exact == pins only>,"exclude_newer":<the PEP 723 [tool.uv] exclude-newer timestamp>}`. The uv version is not part of `env_id`; the judge workflow pins it separately.
  A dependency without an exact `==` pin, or a verifier without `[tool.uv] exclude-newer` (which freezes transitive resolution), is a validation error.
- Formal: sha256 of canonical JSON
  `{"contract":"opp-env/1","track":"formal","inputs":{<path>:<sha256>}}` over `formal/lean-toolchain`, `formal/lake-manifest.json`, `formal/lakefile.toml` and `formal/comparator.json`.

### 2.3 `spec_id` and its manifest
`spec_id` = sha256 of the canonical JSON of the **hashed manifest**:

```json
{
  "contract": "opp-spec/1",
  "problem": "<family>/<instance>",
  "track": "numeric | formal",
  "statement_version": <problem.yaml version, integer>,
  "params": <instance params object, numeric only; {} for formal>,
  "judge": <judge configuration, see below>,
  "inputs": {"<repo path>": "sha256:<hex>", ...},
  "env_id": "sha256:<hex>"
}
```

- Numeric `judge`: `{"runner": "opp-judge-numeric/1", "entry": "verifier.py", "time_limit_s": int, "max_solution_bytes": int, "python": "<x.y.z>"}` from `problem.yaml` `verifier:` plus the runner id (section 11). The precision ladder lives in `verifier.py` and is covered by its hash. The runner copies the verifier file alone into an empty directory and runs it there, so no other file in the family folder can be imported.
- Numeric `inputs`: `problems/<family>/schema.json`, `problems/<family>/<verifier.entry>`.
- Formal `judge`: `{"runner": "opp-judge-lean/1", "time_limit_s": int, "max_solution_bytes": int, "permitted_axioms": [<sorted>], "theorem": "<declaration name>"}` from `problem.yaml` `formal:` plus the runner id.
- Formal `inputs`: `problems/<family>/Challenge.lean`.
- Formal instance id is `v<statement version>`, so formal problem ids are `<family>/v<n>`.

Nothing else is hashed. In particular `statement.md`, `difficulty`, `reviewers`, `state`, baselines and anything under `site/`, `docs/` leave every `spec_id` unchanged, and so does code under `tools/` except through the runner id: any change to judge code that can change an outcome bumps the runner id (section 11), which changes every `spec_id` of that track. A commit that changes only `site/` changes no `spec_id` (fixture F7).

The **stored manifest** `specs/<spec hex>.json` on `records` is the hashed manifest plus three unhashed fields: `"env"` (the env preimage, which must hash to `env_id`), `"spec_id"` and `"main_sha"` (the `main` commit the judge ran from the first time the spec was used). It is written once, never rewritten.

### 2.4 `policy_id`
sha256 of canonical JSON
`{"contract":"opp-policy/1","objective":"minimize|maximize|satisfy","min_improvement":"<decimal string, the instance override or the family value>","baseline":"sha256:<hex of the baseline file bytes, or null>","priority_rule":"opp-priority/1"}`.
A `policy_id` change re-derives claims from stored scores and needs no judge run.

### 2.5 `run_id` and evaluation identity
`run_id` = `gh-<GITHUB_RUN_ID>-<GITHUB_RUN_ATTEMPT>` for GitHub runs; `local-<16 hex>` for local diagnostics (never stored on `records`). One evaluation is identified by `(submission sha256, spec_id, run_id)`.

## 3. Files and paths

### 3.1 Solution paths (the only files a solution PR may add)
- Numeric: `problems/<family>/solutions/<instance>/<login>/<YYYY-MM-DD>-<h7>.json`, where `<h7>` is the first 7 hex characters of the file's SHA-256 and the date is a valid calendar date not later than the PR's first check run (UTC) plus one day.
- Formal: `problems/<family>/solutions/v<version>/<login>.lean`, where `<version>` is the family's current statement version.
- `<family>` and `<instance>` must exist on `main` and the family's track must match the extension. `<login>` matches `^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$` and must equal the PR author's login exactly as the API returns it (case included).
- Path segments are ASCII only; no `..`, no leading `.`, no symlinks (git mode `120000` is rejected), no submodules.
- Solution files are immutable once on `main`. A PR that modifies, renames or deletes any file under a `solutions/` folder fails the gate.

### 3.2 Records branch layout (append-only)
```
specs/<spec hex>.json
records/<family>/<instance>/<submission hex>/<spec hex>.<run_id>.<p12>.json
records/<family>/<instance>/reference/<spec hex>.<run_id>.json
```
`<p12>` is the first 12 hex characters of the SHA-256 of the solution path (UTF-8), so two paths with the same bytes judged in the same run never collide. A `reference` record (kind `reference`, `submission: null`, `reference: {config_sha256, config_source, payload_sha256}`) is our judge's run on the configuration named by the baseline's `reference_config`. A read-only plan job downloads it from `reference_config.source` and checks its sha256. `tools/reference_convert.py` (a runner file of `opp-judge-numeric/1`, so its code is fingerprinted, RULES 11) turns it into a solution-format payload; `convert` is a pure, deterministic function of the configuration bytes, and `document_bytes` gives the exact payload bytes, whose sha256 is `payload_sha256`. The judge job runs it with kind `reference`: in that judge output, `path` is the configuration's source URL, `submission_sha256` is `payload_sha256` and `head_sha` is null. The write job independently re-downloads the configuration, checks its sha256, re-runs the converter (trusted main-branch code on data; it runs no verifier) and requires the judge output's `submission_sha256` to equal the recomputed payload hash before it stores the record at `oppcore.reference_record_path`; it never edits a baseline file (DECISIONS D-022).
A record's `result.score` is the enclosure of an `accepted` numeric evaluation of a `minimize` or `maximize` problem (the numeric runner must report it, judge-output schema) and of an `accepted` `reference` evaluation (required there). An accepted `satisfy` result (5.1), every other outcome and every formal evaluation (a `.lean` solution) have `score: null`. The record does not name its objective, so the record schema enforces only this: no score unless `accepted`, none on a formal evaluation, and a score on an accepted `reference` evaluation. A `rejected` result carries a non-empty `code` and `reason` (1.1). `review` is the review of the PR that merged the solution file: `approved_by` lists logins, `merged_by` is a login or null, `merged_at` is UTC. It is null on a `reference` record and when no PR exists (5.6). A `reverify` or `audit` evaluation repeats the review of the file's merge (every such record on `records` does), so the schema allows it on those kinds; it is never the review of a later event.
Only the `record` and `audit` workflows' writing jobs add files. No file is ever modified or deleted (check I4). The branch is never force-pushed; at lock-down both `main` and `records` get branch protection that forbids force-pushes and deletion. If a manifest for a `spec_id` already exists, the writing job recomputes it and compares the hashed fields and `env` (never `main_sha`); on any difference it fails instead of rewriting. Before committing a record the writing job validates it against the schema and parses its score with `oppcore.Enclosure.of`; the index reports an unparseable record as an error on that result instead of failing the build. At lock-down, pushes to `records` are restricted to the automation where the repository plan allows it (organisation repositories); otherwise the handover names the gap.

### 3.3 Decision files
`decisions/<family>/<instance>/<submission hex>.yaml` — one per submission; `decisions/<family>/<instance>/instance.yaml` (its entries have `path: null`; the `decision` route rejects a path there) for a decision that names no submission (for example `resolved` reached by a set of results, or a `correction` of the instance). A later decision is a new entry appended to the file's `entries` list, merged by a reviewed PR; earlier entries are never edited. Kinds: `literature-confirmed`, `resolved`, `derivative`, `shared-credit`, `revocation`, `reinstatement`, `correction`, `bug-credit` (names the `login` credited in the "reported bugs" count). An entry with `path` set applies only to that solution path, which must be a solution path of the file's instance whose bytes on the base commit hash to the file's `submission_sha256` (the `decision` route checks it); an entry with `path: null` applies to every path with those bytes. For a result (path, sha256), the applicable entries are those with `path` null or equal to its path, and the latest applicable `revocation`/`reinstatement`, in list order, decides whether it is revoked; `bug-credit` requires `login`; a revocation stays in force across specification changes until a `reinstatement`. The `decision` route checks that the file's entries on the base commit are an exact prefix of the new list, that the file is not deleted or renamed, and that its path matches its content (`problem` and `submission_sha256`).

A person's review decisions (1.3, 1.4) live in two more files, with the same append-only entries and the same `reviewer` (a GitHub login) and `reason`. Publication is not among them: it is recorded by `published_by` in the file that holds the state (1.3, D-040).
- `decisions/<family>/family.yaml` — `problem: <family>`, `submission_sha256: null`. Kinds: `reviewed` (with `instance: <instance id>` for that instance's `state`, or `instance` null or absent for the family's own `state`) and `statement-reviewed` (with `statement_version`, the version reviewed).
- `decisions/catalog/<entry>.yaml` — `problem: catalog/<entry>`, `submission_sha256: null`. Kinds: `reviewed`, and `resolved` (the entry's `status: resolved`).
Every entry in these two files carries `role`, the roster role it is made in: `scientific` for `reviewed` and for a catalog `resolved`, `lean` for `statement-reviewed`. It is valid only while that login holds that role in `contracts/roster.yaml` (`people`), and, where `decision_roles` names the kind, only when the role is that one. None of these kinds appears in a submission's file or in `instance.yaml`, and these two files hold no other kind. The family id `catalog` is reserved for this folder (1.6).

### 3.4 Solution payloads
Every number inside a numeric `payload` is decimal text (a JSON string). A family's `schema.json` must type every numeric leaf as a string with a decimal pattern; a bare JSON number in `payload` fails schema validation. `claimed_score` is the author's text and is never used as a score.

### 3.5 Formal problems
`problem.yaml` top-level `version` equals `statement.version`. That number is the `v<n>` in solution paths and the `@<n>` in the Lean header. A released statement is never weakened in place: changing `Challenge.lean` requires a version bump (a new statement version), and earlier solutions stay attached to the version they were written for.

## 4. In effect, pending, historical

- A record counts only if `submission.path` exists on `main` with that sha256.
- Under the current `spec_id`, a result is **in effect** once it has an `accepted` evaluation of kind `record` or `reverify` (PRD), and until a decision file revokes it (a later `reinstatement` restores it). Its **deciding evaluation** is the earliest such one by run order (`gh-<run>-<attempt>` compared as integers) and supplies the score; later evaluations never replace it. Without an accepted one, the earliest `rejected` record/reverify makes it **rejected** (`oppcore.reconcile`, DECISIONS D-021).
- An `audit` evaluation never puts a result into effect and never takes it out. An audit ending `error` or `inconclusive` is shown next to the result and replaces nothing. Any decisive disagreement among the result's current-spec evaluations — both `accepted` and `rejected` present, or two accepted enclosures that do not overlap — flags the result (`audit_flag: contradicted`) and opens an issue; only a decision file revokes.
- A result whose `record`/`reverify` runs under the current spec all ended `error` or `inconclusive` is **record failed**; the `record` workflow retries it on its next run, at most 3 attempts per spec, then leaves it for a maintainer (an issue is opened).
- When the instance's current `spec_id` has no `record`/`reverify` evaluation for a submission that has one under an earlier `spec_id`, the submission is **pending re-verification**: its earlier score is shown as historical and it holds no record.
- A merged solution with no evaluation at all is **awaiting record**.
- Every evaluation ever written stays retrievable (fixture F4: one submission, two spec versions, both kept).

## 5. Comparison policy and priority (`opp-priority/1`)

### 5.1 Scores
A score is an enclosure `{"lo": "<decimal>", "hi": "<decimal>"}` with `lo <= hi`, decimals as strings, compared exactly as rationals. `satisfy` problems have no score.

### 5.2 Certified improvement
For `minimize`, candidate C beats incumbent I iff `C.hi + δ < I.lo`. For `maximize`, iff `C.lo - δ > I.hi`. δ is `min_improvement` (a non-negative decimal string). If neither holds, C is valid with no certified improvement. Comparisons are exact rational arithmetic on the decimal strings.

### 5.3 Baselines
- `published` describes the publication: `value`, `decimals`, `uncertainty.basis` (`stated` | `assumed-rounding` | `assumed-truncation`), `uncertainty.half_width`, `source`, `url`, `retrieved`. The published interval is `[value - hw, value + hw]` for `stated` and `assumed-rounding`; for `assumed-truncation` see the sign rule below. It is never presented as a certified bound.
- `decimals` must equal the number of fractional digits printed in `value`, and `value` is written as printed (no exponent). For `assumed-rounding`, `half_width` must be `5·10^-(decimals+1)`; for `assumed-truncation`, it must be `10^-decimals`; for `stated`, it must be positive. Truncation is toward zero, so the interval depends on the sign of the value, never on the objective: `[value, value + 10^-decimals]` for a value printed without a leading minus and `[value - 10^-decimals, value]` for a value printed with one (so `-0.000` truncates on the negative side).
- `reference_config` names the configuration our judge recomputes: `source` (https URL the trusted job downloads it from), `sha256`, `format`, `redistributed` and `path` (a repository path only when redistribution is permitted; launch gate 5).
- `recomputed` copies a `reference` record (3.2): `lo`, `hi`, `spec_id`, `run_id`, `config_sha256`. It is the starting incumbent for platform records only while (a) its `spec_id` equals the instance's current `spec_id`, and (b) a `reference` record on `records` with that spec, run id, configuration hash, configuration source (equal to `reference_config.source`) and enclosure (compared by value) exists and is `accepted`, and no other current-spec `reference` record of the same configuration (hash and source) disagrees with it (a `rejected` one, or an accepted enclosure that does not overlap); records of an earlier configuration, kept after a baseline correction, are ignored. If (a) fails the reference is `stale`; if (b) fails it is `unverified` (`oppcore.reference_state`). In both cases the instance shows "reference pending re-verification", no result sets a record, and no literature claim is made, until the `record` workflow's reference job has recomputed it under the new spec and a maintainer has copied the new values into the baseline file.
- If the published interval and the recomputed enclosure do not overlap and `discrepancy_note` is null, literature claims on the instance are `blocked-discrepancy`.

### 5.4 Replay (records set and held are computed, never stored)
Per instance, under its current `spec_id` and `policy_id`:
1. Take every in-effect result. Order by `first_seen` ascending (UTC strings compare as times), then PR number ascending (no PR sorts last), then submission sha256 as lowercase hex ascending, then path.
2. The frontier starts at the recomputed reference (shown in history as `literature`). If the baseline names no reference configuration at all (`reference_config` and `recomputed` both null: `reference_state: none`), the first in-effect result seeds the frontier without setting a record (DECISIONS D-015). A baseline that names a `reference_config` but has no `recomputed` yet is `unverified`, never `none`. If the reference is `stale` or `unverified` (5.3), no record is set (`oppcore.replay(..., reference_state=...)`).
3. Walk the order. A result **sets a record** iff it beats (5.2), by the certified margin, the best bound among the reference and *every* earlier valid result, whether or not that earlier result set a record (for `minimize`: `C.hi + δ < min(lo of all earlier)`; for `maximize`: `C.lo - δ > max(hi of all earlier)`). Every valid result then joins the frontier. A result that does not clear the margin stays valid with no record.
4. The last record-setter **holds** the record; before any record is set, the literature reference holds it.
5. `records_set` for a login counts distinct instances where the login set at least one record. `records_held` counts instances where the login holds the record now. Improving your own record does not raise either.
6. Warm-up instances and the self-test families are replayed for their own pages and counted in no ranking.
7. A held record is `provisional: true` while any open solution PR on the same instance has a file whose `earliest_run` in the published `pending.json` snapshot (computed under the 5.6 conditions: a commit still in the PR whose tree has that path with that hash) is earlier than the holder's `first_seen`.

Review order cannot change the outcome: with the reference at 100, an earlier 98 merged after a later 99 replays as 100, 98, 99 and the 99 holds no record (fixture F8).

### 5.5 Literature claim
For a submission S on an instance with published interval P and recomputed reference R, under minimization: S is literature-eligible iff `S.hi + δ < P.lo` and `S.hi + δ < R.lo` (mirror for maximize). While the reference is `stale` or `unverified`, `literature` is `none`. Otherwise, evaluated in this order: if S is not eligible, `literature` is `below-literature` when a `literature-confirmed` decision exists for S (a later baseline correction made P better than a confirmed result) and `none` otherwise; if S is eligible and P and R do not overlap with no `discrepancy_note`, it is `blocked-discrepancy` (a decision does not override it: the explanation must be recorded in the baseline file); else `confirmed` when a `literature-confirmed` decision exists, else `eligible-pending-review` (`oppcore.literature_claim`).

### 5.6 `first_seen`
The `created_at` of the earliest `check-pr` workflow run (any event `pull_request`, any conclusion, including runs awaiting approval) whose `head_sha` is a commit that is still part of the merged PR and whose tree contains the submission path with the merged file hash. Read from the GitHub API by the `write` job; an API error fails the job (it is retried on the next run) and never falls back. A `reverify` record repeats the `first_seen`, `first_seen_basis` and the rest of `submission`, and the `review`, of the result's earliest `record` or `reverify` record file (by run order), as an `audit` record does; only a `record` reads them from the API. Commit dates are ignored. The index uses the `first_seen` of a result's earliest record file (by run order), so a later computation can never move it. If no such run exists, `first_seen` is the PR's `merged_at` (`first_seen_basis: "merged_at"`); if the file reached `main` without a PR, it is the `created_at` of the `record` run (`first_seen_basis: "record-run"`); otherwise `first_seen_basis: "check-run"`. Both fallbacks are GitHub timestamps that can only be later than any qualifying check run, so they never gain priority.

### 5.7 Formal track and `satisfy` problems
For proofs and constructions the first correct submission wins: order in-effect results by the 5.4 key; the first holds the credit (`formalized`, or the instance's `open_resolved` count once a `resolved` decision exists), later ones are valid and counted in no ranking (`oppcore.first_wins`).

## 6. Routes and `verdict`

`gate` classifies a PR from its changed paths (with git status A/M/D/R) using `contracts/path-policy.yaml` **as it is on the base commit** (`main`), never from labels, titles or checkboxes. Routes:

| route | matched paths | `verdict` requires |
| --- | --- | --- |
| `solution-numeric` | exactly one changed file relative to the base, status `A`, matching 3.1 numeric | gate rules (one file, path, author, size, schema) and `numeric-judge` success on this head SHA with matching file hash and outcome `accepted` |
| `solution-formal` | exactly one changed file relative to the base, status `A`, matching 3.1 formal | gate rules (one file, path, author, size, header, banned tokens) and `lean-judge` success on this head SHA, triggered by the `judge` label on this revision, outcome `accepted` |
| `problem` | anything under `problems/` that is not under a `solutions/` folder | spec validation; the family root holds only `problem.yaml`, `statement.md`, `verifier.py` or `Challenge.lean`, `schema.json`, `README.md` and the folders `baselines/`, `tests/`, `starter/`, `solutions/` (no other `.py`); if any hashed input (`schema.json`, the verifier or `Challenge.lean`, the judge block, instance params) changed, `version` must have increased; the family's tests and fixtures; the re-verification list (every in-effect result whose `spec_id` changes, and every reference that becomes stale); an approval from a roster reviewer with role `scientific`, plus one with role `lean` for a formal family, besides the code owner (PRD route table: a maintainer and a scientific reviewer) |
| `formal-env` | `formal/**` | environment builds, judge fixtures pass in it, re-verification list, an approval from a roster reviewer with role `lean` besides the code owner |
| `catalog` | `catalog/**` | catalog schema validation, unique ids, every source a well-formed `https` URL (publication state is a reviewer's call, not the gate's) |
| `decision` | `decisions/**` | decision schema validation, append-only and path binding (3.3), the referenced submission and record exist, and an approving review on the head commit from every reviewer named in the new entries, each on the roster with the role the decision kind needs (`contracts/roster.yaml`) |
| `platform` | everything else (`tools/`, `site/`, `.github/`, `contracts/`, `docs/`, `tests/`, root files) | lint, unit tests, a site build |
| `mixed-solution` | a solution path together with any other change | **fails** with: "This PR mixes a solution with other changes. Split it: one PR for the solution file only, one for everything else." |
| `invalid` | any change that modifies, renames or deletes a file under `solutions/`, or any path that breaks 3.1 hygiene | **fails** with the reason |

A PR whose paths match several non-solution routes takes the union of their requirements. The gate also enforces the participant limits: at most 3 open PRs per author who is not on the roster, at most one of them a formal solution (counted from the API at gate time, excluding the PR itself); a PR over the limit fails with the limit named (DECISIONS D-016). A track whose switch in `contracts/path-policy.yaml` (`tracks:`) is `browse-only` accepts no solution PR except for self-test families; the formal track stays `browse-only` until the Lean judge has passed its Step 1 demonstrations on the hosted runner (check W7). A solution PR for a family or instance that does not exist on `main`, or for a catalog entry, fails. A solution PR is accepted only for an instance whose `instances[].state` is not `draft` (default `published`), in a family whose `state` on `main` is `published` or `reviewed` (a person has read its verifier or statement, launch gate 6) or that is a self-test family (`selftest: true`); for a `draft` family it fails with "this problem is not open for submissions yet". This is the switch by which a track opens: an agent can never flip it. `verdict` always runs (`if: always()`) and never skips. It passes only if every requirement of the route succeeded **in the same workflow run** on `github.event.pull_request.head.sha`, each judge reports that same head SHA and the gate's file hash, and no required job is `skipped`, `cancelled`, `failure` or `neutral`. A new push starts a new run on the new SHA, so an earlier green never satisfies the required check for a new revision. The Lean judge runs only on the `labeled` event whose label is `judge`; after a push a maintainer removes and re-adds the label. A `labeled` event for any other label, and a `pull_request_review` event, never cancel a run (they use their own concurrency group) and never weaken the verdict: for a formal route `verdict` then accepts a `lean-judge` success from an earlier run of `check-pr` on the same head SHA, looked up through the API, whose judge report names that head SHA and the gate's file hash. `check-pr` also runs on `pull_request_review` so that a decision or problem PR's verdict sees the approvals it needs. Every judge report of kind `pr-check` carries `head_sha` (the commit whose tree was judged) and the runner id.

## 7. Index contract

`build_index.py` reads `main` and `records` checkouts (and an optional `pending.json` snapshot of open PRs fetched from the API) and runs no judge. Outputs `problems.json`, `leaderboard.json`, `feed.xml`, each naming `main_sha` and `records_sha`; `leaderboard.json` also names the sha256 of the `pending.json` it used, and the site publishes that `pending.json` next to it, so anyone can rebuild the same tables. `generated` is the commit time of `records_sha` (UTC), so two builds from the same commits and the same pending snapshot are byte-identical (I1). All shared formats are frozen in `contracts/schemas/` (`pending`, typed `leaderboard` and `problems-index` items, shared `defs`). Derived claims are output only and are never read back as input. Drafts (draft families and draft instances) and self-test families are excluded from every list, counter and ranking unless the test-only switch `--include-selftest` is given; self-test pages are still built and not linked. `problems.json` never lists a draft family, self-test or not. `leaderboard.json` always carries self-test instances, flagged `selftest: true`, so their pages can be built; people, agent and event counts include them only with the switch. Built without a `records` checkout, `records_sha` is null and `generated` is the commit time of `main_sha`. A record file that fails to parse or validate is shown on its result as an evaluation with outcome `error`, code `unparseable-record`, an empty `url`, and kind taken from the file when readable, else `audit`, so it never puts a result in effect.

`build_index.py` and `build_site.py` both take `--base-url`, the deployed address as `https://host[/path]/` with a DNS host name: no IP address, port, userinfo, query or fragment (DECISIONS D-032, D-039). `build-deploy` passes the repository variable `OPP_SITE_URL` as that input to both and builds nothing when it is unset. Under it, the agent lines, canonical links, feed links and every `problems.json` `url` are absolute; without it they are relative to the site root. Feed ids and `leaderboard.json` never depend on it.

## 8. Lean metadata header

A formal solution file starts with exactly:

```
/- open-physics-problems
problem: <family>@<version>
agent: <text>
model: <text>
human_role: none | prompt-only | guided | co-author
derived_from: none | <family>/<instance>/<submission sha256> | literature:<family>/<instance>
-/
```
`agent` and `model` are printable ASCII without `-/`. The header's `<family>@<version>` must equal the family and version in the solution path. The header is the author's declaration and is labeled self-reported on the site. `literature:<family>/<instance>` names the published configuration of that instance's baseline (also allowed in a numeric solution's `meta.derived_from`).

The gate checks only the format of `derived_from` (the solution schema's pattern and this header). The index resolves it, on `main` at index time (D-031): `<family>/<instance>/<sha256 hex>` resolves when a solution file of that instance on `main` has that sha256; `literature:<family>/<instance>` resolves when that instance exists and its baseline names a `reference_config`. An unresolved value still counts as a declared derivation, so an in-effect result that counts at all counts as an improvement (D-039(a), D-047), and it never fails the gate or the index; it stays the author's self-reported declaration.

## 9. Attribution of curation counts

The index attributes curation and infrastructure contributions from files on `main` only: `problems` from `problem.yaml` `proposer` of a non-draft family; `verifiers` from `verifier_author` of a non-draft numeric family; `statements` from `proposer` of a non-draft formal family; `catalog` from `added_by` of a `published`/`reviewed` catalog entry; `bugs` from `bug-credit` decision entries. Drafts and self-test families count for nothing.

## 10. Unlisted paths

A changed path that matches no specific route (`docs/`, `contracts/`, `tests/` and root files) takes the `platform` route: lint, unit tests, a site build and a code owner's review.

## 11. Runner ids

The runner id names the judge code that turns a file into an outcome: for `opp-judge-numeric/1` the runner `tools/judge_numeric.py`, the hostile-input parsing in `tools/oppcore.py`, `contracts/schemas/solution.schema.json`, `defs.schema.json`, `judge-output.schema.json`, the reference converter `tools/reference_convert.py` and the RULES 1.5 codes; for `opp-judge-lean/1` `tools/judge_lean.py`, its cheap-gate banned-token list and the comparator invocation. `contracts/runners.json` records, per runner id, the sha256 of those files; a unit test fails when they change until either the runner id is bumped (every `spec_id` of that track changes, and results become pending re-verification) or a maintainer confirms in the same PR that no outcome can change and updates the fingerprint.

## 12. Caches

No job in any workflow saves or restores an Actions cache, whatever its trigger or permissions: no `actions/cache*`, `setup-uv` with `enable-cache: false`, no `cache` input on any step, and no local step action (`uses: ./...`) that the W6 scan cannot see into. A job that executes submission code (every `check-pr` job, the `record` judge, the audit rejudge, the reference judge, any job that downloads the `targets` artifact or runs a verifier or Lean) uses only the actions `actions/checkout`, `actions/upload-artifact`, `actions/download-artifact` and `astral-sh/setup-uv` (with `enable-cache: false`), and downloads artifacts only from its own run (W6 rule R11; DECISIONS D-023). Every workflow uses only those four actions. The one cross-run read is `verdict`'s lookup, required by RULES 6, of an earlier `check-pr` run's judge report for the same PR and head SHA. It lives inside `tools/ci.py verdict` (`earlier_lean_report`), never in a workflow step. A run counts only when it is a `pull_request` run of `.github/workflows/check-pr.yml` on the same head SHA, lists this PR when the API lists PRs, its `gate` and `lean-judge` jobs succeeded, exactly one unexpired `gate` artifact names this PR, head SHA, problem, path and file hash with routes `["solution-formal"]`, and exactly one `lean-reports` report is an accepted `opp-judge-lean/1` `pr-check` for that head SHA, problem, path and hash. Any API error fails the verdict. W6 checks that no other function of `tools/ci.py` reads another run's artifacts or jobs. This is stricter than the PRD, which lets PR runs read caches written on `main` (DECISIONS D-020). Dependencies reach those jobs as downloads: Python packages through uv's resolution under `==` pins and `exclude-newer` (versions pinned, wheel hashes not); the Lean toolchain as a release tarball pinned by sha256; Lean packages as git revisions pinned in `formal/lake-manifest.json` (covered by `env_id`); and Mathlib's prebuilt files through `lake exe cache get` from Mathlib's cache server, which is a trust assumption (the comparator documentation allows it "if you trust the cache"), not something `env_id` covers.
