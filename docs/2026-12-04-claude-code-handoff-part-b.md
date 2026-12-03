# Claude Code handoff — Part B: air-quality intelligence in the app, data in git, push to main

Paste everything below the line into Claude Code, started in `C:\Users\gupta\Desktop\greenpulse_ai`.

---

You are working in the GreenPulse AI repo (FastAPI backend in `backend/`, React + Vite frontend in
`frontend/`, Windows, PowerShell). Part A (ML decision engine only) is finished and merged into
`origin/main` (PR #1). Read first: `docs/2026-12-03-rebuild-plan.md` (Part B),
`docs/2026-11-27-ml-phase2-results.md` (section **M9**), `backend/ml/air_models.py`,
`backend/data/ml/air_summary.json`.

Follow the user's standing rules: show what will change and wait for confirmation before deleting,
overwriting or renaming an existing file; outline the plan first; summarise after each major step;
list every file created or modified at the end.

## Goal
1. Commit the Part B code, data and results (the data must be in git so teammates and Colab can
   rerun everything).
2. Rebuild the Air Quality page and add Part B to the API, model cards, Copilot and MCP.
3. Update docs, run all tests, then merge to `main` and push.

## What already exists (do NOT change methods or results)
- `backend/ml/air_data.py` — data layer. `python -m ml.air_data features` rebuilds
  `backend/data/raw/air/air_dataset.csv` from: CPCB CAAQMS files (`raw/air/cpcb/`), OpenAQ
  (`pm25_daily.csv`, `stations.csv`), ERA5 weather (`weather_daily.csv`), CAMS (`cams_daily.csv`),
  FIRMS fires (`gp_firms_fires_2018_2026.csv`). Reads `.csv` or `.csv.gz` fire files.
- `backend/ml/air_models.py` — `python -m ml.air_models` (about 1 min) writes to `backend/data/ml/`:
  `air_summary.json` (keys `b1_drivers`, `b2_warning`, `b3_trees`, `b4_fire_trend`),
  `air_pm25_holdout_2026.csv` (Oct–Nov 2026 daily: observed, model, model with fires zero, CAMS,
  upwind fires, per station), `air_warning_holdout_2026.csv` (next-day probability per station-day),
  `air_burn_season_by_year.csv` (Oct–Nov 2018–2026 at the 4 CPCB monitors), figures `20`–`24`.
- `backend/data/raw/air/cpcb/` — combined CPCB files + `2026-12-04-cpcb-summary-2017-2026.json`
  (QC rules, duplicate checks, days per station-year).
- Existing Air Quality page `frontend/src/components/air-quality/AirQualityView.jsx` (live
  Open-Meteo/CAMS regional PM, 24H/48H/7D chart) and Copilot tool `get_air_quality_context`.
- `backend/app/ml_results.py` (model cards, `FIGURE_CAPTIONS`, `/api/ml/figures`), `app/engine.py`.

## Key numbers (use these; read live values from `air_summary.json`, never hard-code in code)
- Data: 17,666 station-days, 24 monitors, 2018 → 28 Nov 2026; 12,045 from CPCB (Patiala, Ludhiana,
  Khanna, Mandi Gobindgarh), 5,621 from OpenAQ; 9 burning seasons; 1.16 M fire detections.
- B1 drivers (leave one whole year out): model MAE 16.6 µg/m³ (R² 0.38) vs station-month average
  19.6, ridge 19.2, CAMS 28.3. Oct–Nov: 21.7 vs 26.6 (average) vs 27.2 (CAMS). Beats the average in
  8 of 9 seasons. **Oct–Nov 2026 unseen season** (trained on 2018–2025): **18.8 (R² 0.48)** vs 22.9
  average, 29.6 CAMS. Fires ≈ **26 % of Oct–Nov PM2.5, 17 µg/m³ (Patiala 21), 28 µg/m³ on smoky
  days**. SHAP Oct–Nov: weather 36 %, season 29 %, fires 21 %, location 14 %.
  Limit: fire features do not improve day-to-day accuracy over weather + season; the fire share
  is the model's attribution.
- B4 trend (Oct–Nov, 4 CPCB monitors): fires within 200 km −58 % (2018–19 → 2025–26, Mann-Kendall
  p = 0.048); model fire contribution 21.1 → 15.6 µg/m³; **observed PM2.5 68 → 69 µg/m³, no trend
  (p = 0.92)**; other sources + weather 47 → 54. Message: *fewer crop fires have not meant cleaner
  October–November air.* Nine seasons only → low statistical power.
- B2 next-day warning (> 60 µg/m³): leave-one-year-out AUC 0.93, F1 0.78 vs persistence 0.77 vs
  CAMS 0.57 (48 % false alarms). Oct–Nov 2026: hit rate 0.90, F1 0.88, persistence 0.89, CAMS 0.73.
  Trained with observed next-day weather; live use would rely on forecasts.
- B3 trees: campus canopy 34 ha removes ≈ 0.9 t PM2.5/yr (0.2–5.9 t); the 200-tree plan adds
  ≈ 14 kg/yr (3–87 kg). Greening is a cooling measure with a small air-quality co-benefit.

## Step 1 — Branch and data
1. `git fetch origin`; create `feat/air-quality` from the current working tree
   (`git checkout -b feat/air-quality`), then `git merge origin/main` (should fast-forward / be
   trivial: main is the Part A merge). Uncommitted changes to carry: `README.md` (your Models table,
   B rows are outdated — fix in step 5), `docs/2026-11-27-ml-phase2-results.md` (M9 updated),
   all untracked Part B files listed by `git status`.
2. Size check: `gp_firms_fires_2018_2026.csv` is 63 MB (GitHub warns above 50 MB). Propose to the
   user: gzip it to `gp_firms_fires_2018_2026.csv.gz` (≈ 15 MB) and remove the `.csv`
   (confirm first). `air_data.py` already reads `.csv.gz`. Everything else in `raw/air/` is < 15 MB.
3. Add to `.gitignore`: `backend/data/raw/air/pm25_daily.partial.csv` (resume cache, duplicate of
   `pm25_daily.csv`). Never commit `backend/.env` (holds `OPENAQ_API_KEY`).
4. Optional reproducibility check (venv): `python -m ml.air_data features` then
   `python -m ml.air_models`; the numbers above must come back (SHAP needs `shap`; without it the
   SHAP block is a note). Do not commit if numbers change — report instead.
5. Commit 1: "Part B data and models: CPCB 2018-2026, FIRMS, ERA5, CAMS; B1-B4" (code, tests,
   data, `backend/data/ml/air_*`, figures 20–24, `gee/04_firms_fires_punjab.js`, docs).

## Step 2 — Backend
- New `backend/app/air.py` (read-only, cached by file mtimes like `engine.py`), new router
  `/api/air`:
  - `GET /api/air/summary` → headline tiles, B1–B4 summaries, limits, data sources, generated date.
  - `GET /api/air/season?station=Patiala` → daily Oct–Nov 2026 series from
    `air_pm25_holdout_2026.csv` (date, observed, model, model_without_fires, cams, upwind_fires).
    Station filter by substring; 404 for unknown station.
  - `GET /api/air/burn-seasons` → rows of `air_burn_season_by_year.csv` + B4 trend stats.
  - `GET /api/air/warning` → for each CPCB station, the **latest date in the data**: probability of
    unhealthy air next day, observed next-day value if known, plus B2 skill (model vs persistence
    vs CAMS). Label clearly: "latest day in the dataset (DD Mon YYYY)", not a live forecast.
  - Missing files → 200 with `{"status": "not_run"}` (same pattern as `/api/ml/*`).
- `ml_results.py`: add model cards **B1, B2, B3, B4** (same card structure as M1–M8: what, data,
  method, validation, metrics, verdict, limitations) and `FIGURE_CAPTIONS` 20–24:
  20 "Patiala, Oct–Nov 2026 (unseen season): observed PM2.5, model, model without fires, CAMS",
  21 "Daily PM2.5 model vs baselines, burning season (each year predicted without its own data)",
  22 "Fire contribution to burning-season PM2.5 by year, 2018–2026",
  23 "Next-day unhealthy-air warning: hit rate and false alarms, Oct–Nov 2026",
  24 "Fewer crop fires, less smoke? Fires vs fire contribution vs other PM2.5, 2018–2026".
- `/health` and `/api/method`: mention Part B availability. PM2.5 stays **context only — it is
  not a priority criterion** (unchanged from Part A).

## Step 3 — Frontend: rebuild the Air Quality page
Keep the design system, components and themes; no new dependencies. Sections, in order:
1. **Now** — the existing live Open-Meteo/CAMS block (keep as is, labelled "modelled regional
   estimate", with freshness).
2. **Why is the air bad?** — tiles: fire share of Oct–Nov PM2.5, µg/m³ from fires (all / Patiala /
   smoky days), weather share (SHAP). Stacked bar by year (Recharts) from `/api/air/burn-seasons`:
   "without fires" + "fire contribution" with observed mean dots.
3. **Fewer fires, cleaner air?** (B4) — dual chart (bars = fires/day, lines = fire contribution and
   other PM2.5) + the one-sentence finding + p-values in a small note + "nine seasons only".
4. **Patiala this season** — line chart from `/api/air/season?station=Patiala` (observed, model,
   without fires, CAMS dotted) with upwind-fire bars and a 60 µg/m³ reference line.
5. **Tomorrow** — warning card per CPCB station from `/api/air/warning` (probability, badge
   Unhealthy likely / Unlikely, date label), plus skill row: model vs "same as today" vs CAMS.
6. **Trees and air** (B3) — campus removal and 200-tree plan with low–high range; sentence that
   greening is mainly a cooling measure.
7. **How we tested it** — compact table of B1 baselines (MAE all / Oct–Nov / 2026 unseen) and the
   limits list. Link to the Models & validation page (cards B1–B4, figures 20–24).
- Put formatting/derivation helpers in `frontend/src/lib/air.js` (pure functions) with tests.
- Copilot view context: `useCopilotViewContext("air", {...})` should include the section data.
- Mobile: single column, charts readable at 375 px. Light and dark themes.

## Step 4 — Copilot and MCP
- New tools (read-only, from `app/air.py`): `get_air_quality_drivers` (B1 + SHAP + fire share),
  `get_fire_trend` (B4 yearly table + trend stats), `get_smoke_warning` (latest warning + skill),
  `get_tree_air_benefit` (B3). Keep `get_air_quality_context` (live) and say in its description that
  it is a regional model estimate.
- Update `ai/prompts.py`, `ai/methodology.py`, LIMITATIONS in `ai/tools.py`, `mcp_server.py`
  instructions: what Part B claims (drivers, attribution as model estimate, warning skill, trend)
  and what it does not (no causal proof of fire → PM at a single monitor; no campus-level PM
  differences; warning tested with observed weather). Register the tools in MCP too.

## Step 5 — Tests and docs
- Backend: `tests/test_air_api.py` (each endpoint, not_run path, unknown station 404), Copilot/MCP
  tool tests in `test_ai.py` / `test_mcp.py`. Keep `test_air_data.py`, `test_air_models.py` green.
- Frontend: `lib/air.test.js`, update view tests. Run `npm test` and `npm run build`.
- README: update the Models table rows B1–B3 with the numbers above, add **B4**, replace
  `air_pm25_test_2025.csv` / `air_warning_test_2025.csv` (deleted) with the new file names, change
  "In the app" to the Air Quality page, remove the "not yet in this repository" sentence. Datasets
  section: add CPCB CAAQMS (2018–2026, 4 stations), OpenAQ, FIRMS 2018–2026, ERA5, CAMS.
- `docs/2026-12-03-rebuild-plan.md`: mark Part B done. Context docs: add Part B.
- Screenshots (light, dark, mobile) of the new Air Quality page into the existing screenshots folder.

## Step 6 — Merge and push
1. Full test run: backend `python -m pytest -q`, frontend `npm test` and `npm run build`.
2. Commits: (1) data + models, (2) backend API + cards, (3) frontend page, (4) Copilot/MCP,
   (5) docs + screenshots. Clear messages, no secrets.
3. `git push -u origin feat/air-quality`.
4. Merge to main: `git checkout main`, `git pull --ff-only origin main`,
   `git merge --no-ff feat/air-quality -m "Part B: air-quality intelligence (B1-B4) in the app"`,
   run the backend tests once more, `git push origin main`.
5. Do NOT push to the `team` remote (no access yet). Report the final commit hash and the list of
   files.

## Writing rules
Plain language in UI and docs; no tree species suggestions; no cost or ₹ figures; label model
estimates as estimates; every number shown must come from the saved results; air quality never
changes the priority ranking.
