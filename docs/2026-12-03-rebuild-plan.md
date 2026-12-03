# GreenPulse AI — rebuild plan: one decision engine + air-quality intelligence

Status: **Part A DONE** (merged, PR #1). **Part B DONE** (4 Dec 2026): data and models B1–B4 (results doc M9),
read-only `/api/air/*` endpoints, model cards B1–B4 and figures 20–24, the rebuilt Air Quality page (seven
sections), four Copilot/MCP tools and docs; prompt in `docs/2026-12-04-claude-code-handoff-part-b.md`. Date: 3 Dec 2026.

## Goal
1. Remove the old rule-based 5-zone score (weights 0.35/0.25/0.20/0.10/0.10, PM stress
   added equally to every zone) everywhere: code, data, UI, Copilot, tests, docs.
2. Make the validated ML/statistics engine (`backend/ml`, M0–M8) the only engine the app uses.
3. Replace the weak PM part with an air-quality module that is real ML and Punjab-specific.

## Part A — Remove the old engine

| Area | Remove | Replace with |
|---|---|---|
| Backend scoring | `app/scoring.py`, `app/analysis.py`, `SCORING_WEIGHTS` / PM-stress / class bounds in `app/config.py`, `data/processed/zone_environmental_priority.csv`, `dashboard_summary.json` priority block | `app/engine.py`: reads `backend/data/ml` (cell priority, zone means, AHP weights, robustness, plans) |
| API | `/priority`, priority parts of `/dashboard` and `/api/analysis/current` | `/api/priority/cells`, `/api/priority/zones`, `/api/plan?trees=N`; `/dashboard` serves the new engine |
| Overview | Old rank, class badges, "why" from 5 factors | Top zone + top cells from the new engine, drivers = heat / vegetation deficit / confirmed decline / built-up |
| Spatial Explorer | Zone priority layer + old SelectionPanel score | Cell priority as the default layer; zone view = mean cell priority; panel = the cell's ML profile |
| Zone Comparison | 5-factor contribution bars | 4 AHP criteria, mean per zone, top-40 cells per zone |
| Scenario Lab | 5-factor weight sliders | 4 AHP weight sliders: live re-ranking of 403 cells + zones in the browser; consistency shown; plan for N trees |
| Insights / Report / exports | Old formula, classes, PM-stress text | New method, AHP + robustness, model cards, plan export |
| ML Intelligence page | Separate page | Merged: its map, plan and model cards become the main pages; a "Models & validation" page keeps the cards and figures |
| Copilot + MCP | `get_zone_rankings`, `compare_zones`, `get_scenario_comparison`, `get_scoring_methodology` (old) | Same names, new engine; prompts and limitations rewritten |
| Tests | `test_scoring.py` and old-score assertions in `test_api.py`, `test_ai.py`, frontend tests | New tests for `engine.py`, endpoints, scenario re-ranking, Copilot tools |
| Docs | Old formula in README, PROJECT_CONTEXT, methodology docs | New method section; the results doc keeps one line: "an earlier rule-based prototype was replaced" |

Kept: Earth Engine data, all `backend/ml` modules and results, Open-Meteo integration (moved to the air-quality module), map, charts, design system, Copilot infrastructure.

About 50 files change (≈15 backend, ≈35 frontend). Git history keeps the old version.

## Part B — Air-quality intelligence (M9), replacing "PM stress"

Why: satellites cannot resolve PM2.5 differences inside a 1 km campus, so PM cannot
rank campus cells. What PM data can show is what drives Patiala's air and when it is bad.

| Piece | What | Data | Method | Output |
|---|---|---|---|---|
| B1 Drivers | What explains daily PM2.5 in Patiala | CPCB CAAQMS stations in Punjab (Patiala + neighbours), 2022–2025 daily; NASA FIRMS fire counts (distance and upwind weighted); ERA5 wind, boundary-layer height, temperature, humidity | XGBoost / RF vs linear baseline; time-blocked + leave-one-station-out CV; SHAP | "Fires explain X % of Oct–Nov PM2.5 variation; calm, low-mixing days add Y" |
| B2 Early warning | Next 1–3 day PM2.5 / smoke-risk forecast | B1 features + forecast weather (Open-Meteo, already integrated) + last 3 days of fires | Gradient boosting vs persistence and vs CAMS (Open-Meteo) | Dashboard card: "High-smoke risk tomorrow" with probability and skill vs baselines |
| B3 Tree co-benefit | PM2.5 removed by campus trees and by the planting plan | Canopy area from the land-cover classifier (M5), measured PM2.5, published deposition velocities (range) | Dry-deposition estimate with a low–high range | "Campus trees remove ~X kg PM2.5/yr; the 200-tree plan adds ~Y kg" — small next to regional load, stated honestly |

Inputs needed from the user (about 30 min): a free OpenAQ API key (or CPCB portal download),
and one Earth Engine run of a new script (FIRMS + ERA5 per station per day).

### Part B as built (4 Dec 2026)

- Data: CPCB CAAQMS (4 Punjab monitors, 2018–2026) + OpenAQ (other reference monitors), 17,666 station-days at
  24 monitors; NASA FIRMS 2018–2026 (1,158,225 detections); ERA5 weather; CAMS from Aug 2022 as a baseline.
- B1–B3 as planned, validated by leaving one whole year out plus the unseen Oct–Nov 2026 season; B2 became a
  next-day unhealthy-air warning (PM2.5 > 60 µg/m³) tested with observed next-day weather, not a live forecast.
- B4 added: "Fewer crop fires, cleaner air?" (Mann-Kendall on yearly Oct–Nov means). Finding: fewer crop fires
  have not meant cleaner October–November air.
- App: `backend/app/air.py` + `/api/air/*`; Air Quality page (Now, Why is the air bad?, Fewer fires cleaner
  air?, this season, Tomorrow, Trees and air, How we tested it); Copilot/MCP tools `get_air_quality_drivers`,
  `get_fire_trend`, `get_smoke_warning`, `get_tree_air_benefit` (17 tools). Air quality never changes the priority.

## Order of work
1. Part A backend (engine, endpoints, Copilot) + tests.
2. Part A frontend (Overview, Explorer, Comparison, Scenario Lab, Insights, Report) + tests.
3. Screenshots (light/dark/mobile), docs.
4. Part B: Earth Engine script + station download → B1 → B2 → B3 → B4 → dashboard "Air quality" page rebuilt. (Done.)

## Where to run it
Either here (Cowork) or Claude Code on the laptop. Same plan, same repo.
- Cowork: can edit, test and screenshot in a Linux sandbox; cannot push to GitHub (the user pushes).
- Claude Code: runs in the real Windows environment (venv, node_modules, dev servers), can commit
  and push directly, faster test loops for a ~50-file refactor.
