# Plan

Backbone: PRD Plan (Step 0 → Step 1 → three workstreams → launch gates), brief phases 0–7.
Contracts: `contracts/` (frozen at the Phase 2 exit). Reference implementation: `tools/oppcore.py`.

## 1. Slices and path ownership

Only the owner edits a path. The lead owns integration and anything not listed.

| Slice | Workstream | Owns (paths) | Depends on | Phase |
| --- | --- | --- | --- | --- |
| contracts | Step 0 (lead) | `contracts/`, `tools/oppcore.py`, `tests/contracts/test_oppcore.py`, `tests/contracts/test_step0_fixtures.py` | — | 2 |
| numeric-judge | B | `problems/selftest/` (verifier, schema, tests, starter, baselines), `problems/thomson/verifier.py`, `problems/thomson/schema.json`, `problems/thomson/tests/`, `tools/judge_numeric.py`, `tests/judge/` | contracts | 3 |
| plumbing-spike | A | `.github/workflows/spike-*.yml`, `tools/dev/spikes/` | contracts | 3 |
| lean-spike | C | `.github/workflows/spike-lean.yml`, `formal/` (draft), `tests/lean/` fixtures | contracts | 3 |
| cli | A | `tools/opp.py`, `tests/cli/` | contracts, numeric-judge | 4 |
| workflows | A | `.github/workflows/check-pr.yml`, `record.yml`, `build-deploy.yml`, `audit.yml`, `tools/ci.py`, `tests/ci/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/`, `CODEOWNERS`, `tools/dev/lockdown.py` | contracts, numeric-judge, plumbing-spike | 4 |
| thomson | B | `problems/thomson/` except verifier/schema/tests (problem.yaml, statement.md, baselines/, starter/), `tools/dev/baselines.py`, `tools/reference_convert.py`, `tests/thomson/` | numeric-judge | 4 |
| index | B | `tools/build_index.py`, `tests/index/` | contracts, step0 fixtures | 4 |
| step0-fixtures | lead (delegated) | `tests/fixtures/step0/` | contracts | 3 |
| site | B | `tools/build_site.py`, `site/templates/` (except `landing.html`), `site/assets/site.css`, `site/assets/tables.js`, `site/assets/fonts/`, `tests/site/`, bundles | index | 4 |
| landing | B | `site/templates/landing.html`, `site/assets/field.js`, landing section of `site/assets/site.css` (after site merges), `tests/landing/`, `tools/dev/shoot.py` | site | 4 |
| catalog | B | `catalog/*.yaml` (all `state: draft`), `tools/dev/catalog_check.py` | contracts | 4 |
| lean | C | `formal/`, `problems/selftest-lean/`, `problems/<formal families>/`, `tools/judge_lean.py`, `tests/lean/`, `tests/lean_judge/`, `.github/workflows/lean-judge.yml` (reusable), Lean parts of `tools/opp.py` via a patch the cli owner merges | lean-spike, cli | 4 |
| docs | lead | `README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `LICENSE*`, `docs/build/` | all | 4–7 |
| acceptance | lead | `tools/dev/accept.py`, `tools/dev/checks/` | all | 2–6 |

## 2. Interfaces (frozen with the contracts)

### 2.1 Verifier (`problems/<family>/verifier.py`)
- Single file, PEP 723 header with exact `==` pins and `requires-python`.
- Exposes `verify(params: dict, payload: dict) -> dict` returning `{"outcome", "code", "reason", "score", "summary"}` per `contracts/schemas/judge-output.schema.json` (fields `outcome`, `code`, `reason`, `score`, `summary` only).
- Run as a script it reads one JSON object `{"params": {...}, "payload": {...}}` from stdin and writes exactly one JSON object to stdout, exit 0. Anything else (non-zero exit, extra output, invalid JSON) is `error` to the runner.
- Pure: no network, clock, randomness, file writes, environment reads. Its own time budget check uses a CPU-time counter passed in `params["_budget_s"]` only if present; the runner enforces wall-clock limits from outside.

### 2.2 Numeric judge runner (`tools/judge_numeric.py`)
- `run_numeric(repo: Path, problem_id: str, solution_path: Path, kind: str, budget_s: int | None = None, *, head_sha: str | None = None) -> dict` returns a full judge-output dict (`contract: opp-judge-output/1`, `runner: opp-judge-numeric/1`), computing `submission_sha256`, `spec_id`, `env_id` via `oppcore`, `main_sha` from `git rev-parse HEAD` of `repo` (or `"0"*40` outside git), and for `pr-check` the `head_sha` of the tree judged (the argument, else `git rev-parse HEAD`).
- Order: size limit → `oppcore.load_untrusted_json` → `solution.schema.json` → `problem` field equals `problem_id` → family `schema.json` on `payload` → copy `verifier.py` alone into an empty temp dir → resolve its environment (`uv sync --script` or equivalent) under its own timeout (failure ⇒ `error`, code `environment`) → subprocess `uv run --no-project --python <verifier.python> --script verifier.py` with the request on stdin, wall-clock timeout `time_limit_s` (or `budget_s`) started only now, RLIMIT_AS 2 GiB, cwd that temp dir, environment stripped to PATH/HOME/UV_*/XDG cache → validate the verifier's output → judge-output.
- Timeout ⇒ `inconclusive` (`code: budget`). Verifier crash or bad output ⇒ `error`. Never raises on hostile input.
- CLI: `uv run tools/judge_numeric.py <problem_id> <solution> [--kind K] [--out file]`.

### 2.3 Lean judge runner (`tools/judge_lean.py`)
- `run_lean(repo, problem_id, solution_path, kind, sandbox=True) -> dict` (judge-output). Cheap gate first (size, header, banned tokens `sorry`, `axiom`, `native_decide`, `unsafe`, plus `implemented_by`, `extern`, `#eval`, `run_cmd`, `elab`, `macro`, `syntax`, `open ... in` misuse per lean-spike findings), then `lake comparator --paranoid` per the lean-spike recipe. `sandbox=False` only from `opp verify --unsandboxed`.

### 2.4 Index builder (`tools/build_index.py`)
- `build(main_dir: Path, records_dir: Path | None, pending: bytes | None = None, include_selftest: bool = False) -> dict[str, bytes]` with keys `problems.json`, `leaderboard.json`, `feed.xml`. `pending` is the exact bytes of the `pending.json` snapshot. `leaderboard.pending_snapshot` is `sha256:` of those bytes, or null without a snapshot.
- CLI: `uv run tools/build_index.py --main DIR --records DIR --out DIR [--pending FILE] [--include-selftest]`.
- `main_sha`/`records_sha` from `git -C <dir> rev-parse HEAD`; `generated` = committer time of `records_sha` (or of `main_sha` when there are no records).
- `leaderboard.json` instance objects carry, in addition to the schema's required fields, `results`: one per submission with `submission_sha256`, `login`, `path`, `pr`, `first_seen`, `in_effect`, `evaluations` (every record file: `spec_id`, `run_id`, `kind`, `outcome`, `score`, `url`), `claims`, `audit_flag`.

### 2.5 CI entry (`tools/ci.py`)
- `verdict_decision(routes: list[str], jobs: dict[str, str], head_sha: str, gate_file_sha256: str | None, judge_reports: dict | None = None) -> tuple[bool, str]`. `jobs` maps requirement names to GitHub job results (`success`, `failure`, `cancelled`, `skipped`). Requirement names per route: `solution-numeric` → `gate`, `numeric-judge`; `solution-formal` → `gate`, `lean-judge`; `problem` → `gate`, `problem-approvals`, `problem-tests` (one route split across two jobs for SEC-01: `problem-approvals` holds the token and runs no PR code, `problem-tests` runs the PR's code without a token; D-044); `formal-env` → `gate`, `formal-env-approvals`, `formal-env-checks` (the approvals job holds the token and runs no PR code; the checks job validates the PR head's four environment files as data, stages them, builds them with no token and runs the judge fixtures in them; D-046); `catalog` → `gate`, `catalog`; `decision` → `gate`, `decision`; `platform` → `gate`, `platform-checks`. A requirement not `success` fails. For judge routes, `judge_reports[<job>]` must name `head_sha` and `gate_file_sha256` and have outcome `accepted`.
- Subcommands: `gate`, `verdict`, `plan-record`, `write-records`, `first-seen`, `pending-snapshot`, `audit-plan`, `audit-report`, plus the route checks and `browser-setup` (installs the pinned Playwright Chromium for `platform-checks`). The route-check subcommands take `--no-tests` (approvals only, in the job with the token) and `problem-checks` takes `--no-approvals` (tests only, in the job without one) (D-044). `uv run tools/ci.py --help` lists them all. Every subcommand that reads contributor-controlled data takes it from files or the API, never from argv built by shell interpolation.

### 2.6 Site builder (`tools/build_site.py`)
- `uv run tools/build_site.py --main DIR --index DIR --out DIR [--base-url URL]` renders from the main checkout and the index output only. It imports no judge module (S1 runs it with `judge_numeric`/`judge_lean` made unavailable).

### 2.7 Workflows (shape)
- `check-pr.yml` on `pull_request` (`opened`, `synchronize`, `reopened`, `labeled`), `pull_request_review` (`submitted`, `dismissed`) and `workflow_dispatch`; `permissions: {}` at the top, read-only per job (`contents: read`, plus `pull-requests: read` / `actions: read` where the gate or verdict reads the API); jobs `gate` → (`numeric-judge` | `lean-judge` | route checks) → `verdict` (`if: always()`). Trusted tools, the path policy, the track switch and the roster come from the base commit; the PR head is read as data. Concurrency: `group: check-pr-<PR>-<sync | judge | other-<run id>>` so that `opened/synchronize/reopened` cancel each other, a `judge` label cancels an earlier judge run, and other labels and reviews cancel nothing; `cancel-in-progress: true`. On a non-`judge` label or a review event, `verdict` for a formal route accepts a `lean-judge` success from an earlier run on the same head SHA (API lookup of its judge report) — RULES 6.
- `record.yml` on `push` to `main` and `workflow_dispatch`: `plan` (read) → `judge` (read, isolated, no secrets, no cache) → `write` (contents: write on `records`, issues: write; runs no submission code; validates judge output as data with the schema and `Enclosure.of`; `first_seen` from the API, failing on API errors) → `publish` (calls `build-deploy.yml` with `main_sha`, `records_sha`). No concurrency group (it could drop a queued run); `write` retries push with rebase, safe because it only adds unique paths. Idempotent target set: every solution path on `main` without a decisive `record`/`reverify` evaluation for that path under its current `spec_id`, with fewer than 3 failed attempts (RULES 4).
- `build-deploy.yml` on `workflow_call` (inputs `main_sha`, `records_sha`), `schedule` hourly, `workflow_dispatch`: `snapshot` (read: fetches `pending.json` from the API) → `build` (read) checks out exactly those commits, runs `build_index.py` with that snapshot and `build_site.py`, publishes `pending.json` with the data files, uploads the site artifact; `deploy` (environment `production`, Netlify token secret) downloads only that artifact and deploys it with the Netlify deploy API (DECISIONS D-001).
- **Judge hand-off (shared by check-pr, record and audit).**
  - The job that selects targets (`gate`, `plan` or audit `plan`) uploads an artifact named `targets`. It holds `targets.json` (`{"head_sha": <40 hex or null>, "kind": <judge kind>, "targets": [{"problem_id", "path", "sha256", "track"}]}`, validated by the uploader) and the solution bytes at `files/<path>`, copied from git as data and never executed.
  - A judge job downloads `targets`, checks every file's sha256 against `targets.json`, judges each target with the main-branch runner, and uploads `reports/<n>.json` (judge-output, one per target) as an artifact named `<numeric|lean>-reports`.
  - A target may carry its own `kind` (it overrides the file-level one). The selecting job also uploads a `plan` artifact holding `targets.json` only, so writer jobs read the target list without ever downloading `targets` (D-030; W6 SAFE_DOWNLOADS).
  - The Lean judge is the reusable workflow `./.github/workflows/lean-judge.yml` (`on: workflow_call` with input `kind`, plus `workflow_dispatch` for the W7 fixtures). It is owned by the lean slice, and the workflows slice calls it from check-pr, record and audit without `secrets: inherit`. It copies the spike recipe (`docs/build/evidence/spike-lean/README.md`).
- `audit.yml` on `schedule` weekly and `workflow_dispatch`: `rejudge` (read, isolated, matrix partitions) → `report` (contents: write, issues: write; runs no submission code).
- All `uses:` pinned to full commit SHAs. `runs-on: ubuntu-24.04`. Every job sets `timeout-minutes`. No job in any workflow saves or restores a cache, and every step uses only checkout, upload-artifact, download-artifact (own run, inputs `name` and `path` only) or setup-uv with `enable-cache: false` (RULES 12; D-023; W6 rule R11). `build-deploy` checks out `main` with `fetch-depth: 0` (the index refuses a shallow main).

## 3. Order and spikes

1. Phase 1: requirements (six analysts), coverage check.
2. Phase 2: contracts frozen, fixtures, `accept.py --list`, plan/contract review.
3. Phase 3 (parallel): numeric-judge implementer; plumbing spike (push-triggered workflows on `spike/*` branches writing to a scratch branch `spike-records`, never `records`); lean spike on a hosted runner.
4. Phase 4 (parallel, ≤ 6 implementers): cli, workflows, index, catalog, thomson, then site → landing, lean.
5. Phase 5: conformance, security, red team.
6. Phase 6: verifier runs everything; self-test PRs for W1–W5, W8, I3.
7. Phase 7: lock-down by script, handover, final acceptance.

## 4. Self-test families
- `problems/selftest/` (numeric): copy of the Thomson verifier, instances `n-0002`, `n-0003`, `n-0004`, `n-0006`, `selftest: true`, `state: draft`. Its own copy so I3's version bump never touches real Thomson.
- `problems/selftest-lean/` (formal, after the lean spike): a trivial warm-up theorem, `selftest: true`, `state: draft`, `review: provisional`, for W2's label flow and W7.
- Real Thomson instances get no results from the build.

## 5. Requirement trace and evidence
- A test that covers a requirement row carries `@pytest.mark.req("R-X-NN", ...)`. `uv run tools/dev/trace.py` reports, per owning slice, the rows whose acceptance column names a `unit:` test and whether a marked test exists (`--strict` fails on any gap; Phase 5 conformance runs it). Slice `record-pipeline` rows belong to the workflows slice.
- Each implementer brief lists its slice's rows (`grep "| <slice> |" docs/build/requirements/*.md`); rows outside the slice's paths are reported back, not built.
- Evidence: `accept.py` writes, per check, a committed `docs/build/evidence/<id>/result.md` with the commands, exit codes, normalised output (no durations, temp paths or clocks) and any GitHub run URLs, so a fresh clone carries the evidence and a rerun on the same commit reproduces it byte for byte. `latest.log` (raw, gitignored) stays for debugging.
- Negative security assertions match the specific refusal (for example HTTP 403 / "Permission to … denied"), never "any error".
- Self-test baselines have `recomputed: null`: the first result seeds the frontier without a record; Phase 6 submits a deliberately sub-optimal configuration, then a better one, to show a record being set.
- A test that is evidence for a brief check also carries that check's marker (`@pytest.mark.N1`, … `@pytest.mark.S5`, registered in pyproject.toml). An accept.py check that runs pytest selects by marker (`-m N1`), requires a minimum set of named tests to be collected (listed in the check, so deleting a test fails the check instead of shrinking it), and stores the per-test outcomes as its evidence lines.
