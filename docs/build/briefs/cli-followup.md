# Slice: cli-followup (lead, delegated). Branch `slice/cli-followup`

This slice closes the open items the cli, lean, docs and catalog slices reported at their merges. Follow `_common.md`.

## Read
- PRD "Downloads, scripts and agent instructions" (L740–L775) and "Lean track".
- DECISIONS D-028 and D-030.
- The lean slice's patch notes, reproduced below.
- `tools/judge_lean.py`: `tarball`, `prefetch`, `check_env`, `sandbox_starts` (if present) and `solution_template`.
- `tools/build_site.py` for the bundle layout. Read only.

## You own
- `tools/opp.py`, `tests/cli/**`;
- the catalog-route lines of `tools/ci.py` (`catalog_route_check` and the path classification of `catalog/README.md`), with their tests in `tests/ci/test_routes.py`;
- `site/templates/lean.html` (item 6 only).

## Must hold
1. **R-D-117 and R-D-86.** `opp get <family> --site <https URL>` downloads `<site>/bundles/<family>.zip` without git and unpacks it into `./<family>/`.
   - Use https only, with a size cap. Refuse zip-slip, absolute paths, symlinks, duplicate names and entries outside `<family>/`.
   - The download must match the bundle the site built: rebuild it locally from the clone when one exists and compare bytes, or record its sha256.
   - Without `--site`, keep today's copy-from-clone behaviour.
   - Add a unit test with a local HTTP server that serves a real `build_site.py` output. Mark it `@pytest.mark.req("R-D-117", "R-D-86")` and give it the check id `unit:opp-get-bundle`.
2. **R-D-118 and R-D-119, `opp setup --lean`.**
   - Install the toolchain from `judge_lean.tarball(repo, platform.machine())`, verifying the URL and sha256.
   - Then run the trusted prefetch (`judge_lean.py prefetch`), then report `judge_lean.check_env(repo)`.
   - Honour `OPP_LAKE` the way the judge does, and compare versions exactly, not by substring.
   - Never install without saying where and what. Prefer a `--yes` or an explicit confirmation flag; keep the default dry.
3. **Sandbox probe.** Honour `OPP_BWRAP` as the judge does (or call the judge's own probe), and run it with `env -i`, so `setup` and `verify` probe the binary the judge will use.
4. **`opp new` for formal problems** calls `judge_lean.solution_template` instead of duplicating it. Keep its output byte-identical, as `test_opp_new_lean.py` checks.
5. **Wording** (docs slice risks 1 and 2).
   - The sandbox refusal at `opp.py` about line 697 must not recommend WSL2 as a confirmed route. Use the "not confirmed" wording of AGENTS.md.
   - `check-pr` must never print the "not open" FAIL line twice.
6. **R-D-158.** `site/templates/lean.html` states the toolchain (elan) and the approximate disk need (about 10 GB, as the PRD states, labelled approximate). Keep the S4 tests green.
7. **Catalog route** (catalog slice risks 1 and 2).
   - A PR that changes only `catalog/README.md` routes as `platform`.
   - The catalog route calls `tools/dev/catalog_check.py`'s checks, so the route is never weaker than the checker. Import the function; do not re-implement it.
8. **Tests and checks.** Run the full suite, C1 (`uv run tools/dev/accept.py --only C1`) and W6 (`uv run tools/dev/checks/w6.py`).

## Report
The rule 10 report.
