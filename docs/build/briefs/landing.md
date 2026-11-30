# Slice: landing (Workstream B). Branch `slice/landing`

Build the landing page and its animated background, in three variants for human gate 7. Follow `_common.md`. Requirement slice: `landing`, plus any `site` rows about `/` that `trace.py` lists.

## Read
- **BUILD_BRIEF:**
  - section 7, which is the design spec, in full;
  - section 6, checks S2 and S3 (and S4, which must keep passing);
  - section 8, gate 7.
- **PRD:** "Site" (the landing section list, hero text, the agent line, the footer).
- **Placeholder:** `site/templates/landing-placeholder.html`. Its comment documents the context `build_site.py` passes to `landing.html`.
- **Styles:** `site/assets/site.css`, whose section is reserved for the landing.
- **Site builder:** `tools/build_site.py`, read only.
- If a `frontend-design` skill is available, load it before designing.

## You own
`site/templates/landing.html`, `site/assets/field.js`, the landing section at the end of `site/assets/site.css`, `tests/landing/**` and `tools/dev/shoot.py`.

## Must hold
1. **Content.**
   - The PRD's hero text and agent line, in a copyable monospace chip.
   - Counters, recent results and the leaderboard preview show only real index data or a plain empty state. Never placeholder numbers.
   - Sections follow the PRD's order. The page is complete with JavaScript off.
2. **`field.js`.**
   - One dependency-free Canvas 2D script, at most 20 kB gzipped.
   - Three variants behind `?bg=orbits`, `?bg=tracks` and `?bg=lensing`.
   - The default is the one the design critic ranks first. Until it does, use `orbits` and say so.
   - Deterministic mode: `?seed=<n>&freeze=<frame>`.
   - The animation pauses when the hero is off-screen or the tab is hidden.
   - `prefers-reduced-motion` gives one still seeded frame.
   - Device pixel ratio is capped at 2, and the particle count scales with area and drops under load.
   - The canvas is decorative: `aria-hidden`, no layout shift.
3. **Budgets** (brief section 7):
   - the landing loads at most 350 kB in total;
   - no third-party request;
   - p95 frame time under 16.7 ms at 1440 × 900 on this machine;
   - text contrast at AA.
4. **`tools/dev/shoot.py`.**
   - Playwright for Python (PEP 723 pin; install Chromium through `uv run --with playwright==<pin> playwright install chromium`, and record the exact command).
   - It builds the site from a fixture index and serves it on localhost.
   - For each of three viewports (390×844, 1440×900, 1920×1080) and each variant, it captures screenshots, a short recording (a frame sequence or a video), console errors, third-party requests, frame-time samples, page weight and contrast results.
   - It writes them under `docs/build/evidence/landing/<variant>/` (PNG/JSON; keep the committed total under 15 MB).
   - Its JSON output feeds the S2 and S3 checks.
5. **Tests in `tests/landing/`:**
   - marked S2 (screenshots taken, the canvas animates between two frames, a still frame under reduced motion, complete with JS off, no console errors, no third-party requests, AA contrast);
   - marked S3 (page weight, script size gzipped, p95 frame time, paused when hidden).
   - They drive a real browser; a missing browser FAILS, it never skips.
6. Do not edit `tools/build_site.py` or other templates. If the context you need is missing, report it with file:line.

## Report
The rule 10 report, plus for each variant one screenshot path per viewport and its measured numbers. The lead hands these to the design critic.
