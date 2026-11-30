# Step 0 fixture data (F4, F5, F6, F8, F10)

Frozen input for the Step 0 fixtures that need repositories: F4, F5, F6, F8 and F10 in
`tests/contracts/test_step0_fixtures.py` (review finding P2-12). The data is committed
before the workstreams split, so the index builder is tested against data it did not write.

**Self-test values are fixture numbers for the pipeline, not science.** The scores in the
records were chosen to exercise the replay rules. They are not the energies of the points in
the solution files, and no verifier computed them: `verifier.py` is a stub that is never run,
and only its bytes are hashed. The logins, the run URLs (`github.com/opp-fixture/step0`) and
the run ids are placeholders. The family is `selftest: true` and `state: draft`, and its
baselines have no published value, no `reference_config` and no recomputed reference, so there are no
`reference` records and `reference_state` is `none`. This fixture family is separate from the real
`problems/selftest/` on main; nothing here reads that one.

Every hash and commit id in the data is real:
- submission hashes are the SHA-256 of the solution files' bytes;
- `spec_id` and `env_id` are computed by `tools/oppcore.py` from `main/` and `main-v2/`;
- every 40-hex commit id names a commit of the repositories `repos.py` replays.

## Files

| path | what it is |
| --- | --- |
| `main/` | the `main` tree at spec v1: `problems/selftest/` with `problem.yaml`, `statement.md`, `schema.json`, the stub `verifier.py`, two baselines and five merged solution files |
| `main-v2/` | the same tree after the verifier bump: the verifier bytes change and `version` goes from 1 to 2, so every `spec_id` changes |
| `open-pr/` | the solution file of the open PR 3 (on its PR head only, never on main) |
| `records/` | the `records` branch after the last run: `specs/<spec hex>.json` and `records/<family>/<instance>/<submission hex>/<spec hex>.<run_id>.<p12>.json` (RULES 3.2; `p12` from the solution path) |
| `pending.json` | the open-PR snapshot (`pending.schema.json`), written as canonical JSON (RULES 2) |
| `generate.py` | writes all of the above; deterministic: `uv run tests/fixtures/step0/generate.py` |
| `repos.py` | the cast and timeline, and `make_repos` / `fresh_clone`, which replay them as git repositories |
| `test_fixture_data.py` | checks on the data that run before the index exists |

## The cast

minimize, `min_improvement` 0.01, no reference on either instance, so the first in-effect result
seeds the frontier without setting a record (DECISIONS D-015).

| role | instance | login | PR | first_seen (UTC) | merged | evaluations |
| --- | --- | --- | --- | --- | --- | --- |
| F4 | n-0002 | ada | 1 | 11-01 08:00:30 | 11-01 12:00 | `record` gh-1001-1 accepted [100.000, 100.001] (v1); `reverify` gh-3001-1 accepted [100.0002, 100.0008] (v2) |
| F5 | n-0004 | eve | 2 | 11-01 09:00:30 | 11-01 13:00 | `record` gh-1002-1 accepted [50.000, 50.001]; `audit` gh-2001-1 **error** |
| open | n-0004 | pat | 3 | earliest_run 11-01 10:00:30 | open | none (in `pending.json` only) |
| F6 | n-0004 | sam | 4 | 11-01 11:00:30 | 11-01 14:00 | `record` gh-1003-1 accepted [40.000, 40.001]; `audit` gh-2001-1 **inconclusive** |
| F8 late | n-0002 | late | 5 | 11-04 08:00:30 | 11-05 09:00 | `record` gh-1004-1 accepted [99.000, 99.001] |
| F8 early | n-0002 | early | 7 | 11-03 08:00:30 | 11-06 09:00 | `record` gh-1005-1 accepted [98.995, 98.996] |

All dates are in November 2026.

- **F4.** Under v2, ada has a v1 `record` evaluation and a v2 `reverify` evaluation, and both are kept. The other four results have no v2 evaluation, so in the v2 build they are pending re-verification.
- **F5 and F6.** The audit comes later by run order. The deciding evaluation stays the `record` one, and the audit only sets `audit_flag`.
- **n-0004.** eve seeds the frontier; sam beats eve by the margin and holds the record. pat's open PR has an `earliest_run` before sam's `first_seen`, so the held record is provisional (RULES 5.4.7).
- **F8.** early has the earlier `first_seen`, but a higher PR number and the later record run. PR 5 was opened on 11-02 with another file, and its final file was pushed on 11-04.
  - In priority order (`first_seen`), the replay is ada, early, late: early holds the record and late sets none.
  - Late's result is within the margin of early's, so a builder that ordered by review (PR number, merge time or run order) would credit late instead.

## The repositories

`repos.make_repos(tmp_path, version)` builds `tmp_path/main` and `tmp_path/records` and returns
`(main_dir, records_dir, main_sha, records_sha)`.

- **main**: one commit for the family without solutions (10-31). Then, in time order, each PR's
  head commit is kept at `refs/pull/<n>/head` and each merged PR is squash-merged onto `main`.
  Version `v2` adds the bump commit (11-10).
- **records**: one commit per write job in run order, each adding the run's record files and the
  manifests of the specs it used first. Version `v1` stops after the audit run gh-2001-1
  (`generated` 2026-11-08T03:30:00Z). Version `v2` adds the reverify run gh-3001-1. Files are only
  ever added (I4).
- What the commit ids name:
  - a record's `submission.head_sha` is its PR head;
  - its `spec.main_sha` is the main commit the run checked out (the merge that triggered it, or main's tip for the audit, or the bump for the reverify);
  - a manifest's `main_sha` is that commit for the first run that used the spec;
  - the `head_sha` in `pending.json` is `refs/pull/3/head`.

Every commit has a fixed author, committer and date, and git runs with an isolated environment:
- no `GIT_*` variable of the caller reaches it;
- no global or system config, template, hook, ignore or attributes file is read;
- the repository is SHA-1 and has no hooks.

The commit ids therefore depend only on the committed trees. `repos.fresh_clone(src, dst)` clones a
made repository from scratch. A clone does not fetch `refs/pull/*`, just as a clone from GitHub does not.

F5, F6, F8 and F10 build at `v1`; F4 builds at `v2`. Every build gets the `pending.json` snapshot.

## Changing the fixture

The data is frozen with the contracts. Edit `generate.py` or the timeline in `repos.py`, rerun the
generator, and commit the result together with the change. Every hash and commit id downstream
moves with it, so a change goes through the same review as a contract change (RULES, status line).
`test_fixture_data.py` fails if the committed files differ from a fresh run.

Every `spec_id` here hashes the numeric runner id (`oppcore.RUNNER_NUMERIC`, RULES 11). A runner-id
bump therefore changes every manifest and record path in this folder: rerun the generator in the
same PR, or `test_fixture_data.py` and F4–F8 fail.

`test_fixture_data.py` reads the records with the frozen API: `oppcore.reconcile(record_files, spec)`
per result, `oppcore.reference_state(baseline, spec, reference_records)` and
`oppcore.replay(..., reference_state=...)`. It reproduces each situation above under the reference
implementation, so an index that disagrees with it disagrees with oppcore.
