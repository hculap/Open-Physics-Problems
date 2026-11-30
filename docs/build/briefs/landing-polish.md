# Slice: landing-polish. Branch `slice/landing-polish`

The design critic's defects DC-01 to DC-07 (docs/build/REVIEW.md, `docs/build/evidence/landing/critic.yaml`). Follow `_common.md`. Gate 7 (the variant choice) belongs to Szymon, so all three variants must be launch-ready: fix every "must-fix if X ships" item for every X.

## Read
- BUILD_BRIEF section 7, `docs/build/briefs/landing.md`, `critic.yaml`, D-034.
- `site/assets/field.js`, `site/templates/landing.html`, the landing section of `site/assets/site.css`, `tools/dev/shoot.py`, `tests/landing/`.

## You own
`site/assets/field.js`, `site/templates/landing.html` (except the pending-PR block site-followup adds, D-034 d), the landing section of `site/assets/site.css`, `tools/dev/shoot.py`, `tests/landing/**` and `docs/build/evidence/landing/**` (keep `critic.yaml`).

## Must hold
1. **DC-01.** At 390 px the three counters stay on one row, or stack as a deliberate 3×1 column. Never 2 + 1. Add a browser test at 390, 768, 1440 and 1920.
2. **DC-02.** The agent-line URL never wraps and never breaks at a hyphen. The chip scrolls sideways, or puts the URL on its own unbroken line. The copied text is byte-identical to the agent line, so never insert a non-breaking hyphen. Add a test.
3. **DC-03.** The calm zone fades smoothly. No segment entering the fade is dropped (the critic suspects `field.js:373` and `:399`), and no stepped notch appears. Add a test: pixel alpha along a line crossing the calm-zone edge is monotone, with no jump above a bound.
4. **DC-04.** Limit the lensing displacement so grid lines never kink: a bounded per-segment turn angle, with a test on the computed grid.
5. **DC-05.** Pair tracks fade in, peak below the current 0.9, curl less tightly, and come about every 5 s in `tracks`.
6. **DC-06.**
   - Spawn pairs away from the edges.
   - No field strip above the mobile headline; the calm zone covers it.
   - All three counters get the same treatment, all links or none.
   - Larger numerals.
   - Self-scheduled ripples stay as they are and are noted for gate 7.
7. **DC-07.** `shoot.py evidence` captures each variant:
   - at DPR 2 (and DPR 1), with `?seed=<fixed>&freeze=` stills;
   - with a real recording of 10 s or more at 1440×900 (Playwright `record_video`, webm);
   - keeping the evidence folder under 15 MB.
8. **Default variant.** The critic ranked `tracks` first. Switch `DEFAULT_VARIANT` and `test_s2.py`'s default test to `tracks` (R-F-53: the default equals the critic's first choice, read from `critic.yaml` in the test, not hard-coded).
9. **Keep green:** `uv run pytest tests/landing tests/site`, every S2 and S3 budget (p95 < 16.7 ms), and page weight within the limit.
   - Measure frame time on a quiet machine. Record the 1-minute load with each run, and rerun if it is above 4.
   - Regenerate `summary.json` from your final commit.

## Report
The rule 10 report, plus a before and after table per defect with file paths.
