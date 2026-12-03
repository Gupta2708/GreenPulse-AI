# Claude Code handoff — Part A: remove the old rule-based score, ML engine everywhere

Paste everything below the line into Claude Code, started in `C:\Users\gupta\Desktop\greenpulse_ai`.

---

You are working in the GreenPulse AI repo (FastAPI backend in `backend/`, React + Vite frontend in
`frontend/`, Windows, PowerShell). Read `docs/2026-12-03-rebuild-plan.md` (Part A only) and
`docs/2026-11-27-ml-phase2-results.md` first.

## Goal
Completely remove the old rule-based 5-zone priority score and make the validated ML decision
engine the ONLY engine in the app. The old score was a temporary prototype: weights
0.35 low green cover / 0.25 NDVI decline / 0.20 built-up / 0.10 tree gap / 0.10 PM stress,
PM stress added equally to every zone, classes Low/Moderate/High/Urgent. Nothing of it should
remain in code, data, UI, Copilot/MCP tools, tests or docs (git history keeps it).

## What exists and must be kept
- `backend/ml/` — offline pipeline (`python -m ml run`), modules M0–M8. Do NOT change its
  results or methods. Its outputs are in `backend/data/ml/` (final Colab run, 3 Dec 2026).
- Key outputs: `cell_priority.csv` (403 cells: heat/vegetation_deficit/confirmed_decline/built_up
  raw + 0–100 scores, priority_score, priority_rank, topsis, top_k_probability, capacity_trees,
  planned_trees, expected_cooling_c), `decision_summary.json` (AHP weights, consistency ratio,
  robustness, zones with mean_cell_priority/new_rank/top_k_cells, planting), `planting_budget_curve.csv`,
  `planting_plans_by_budget.csv`, `landcover_summary.json`, `heat_summary.json`, trend/cluster/
  anomaly/forecast summaries, `figures/01–19`.
- AHP judgements + planting settings: `backend/ml/decision_config.json` (team draft, editable).
- `backend/app/ml_results.py` + `backend/app/ml_routes.py` — read-only `/api/ml/*` endpoints
  (summary, cells, plan, figures). Reuse them; refactor into the new engine module where sensible.
- Frontend `ML Intelligence` page (`frontend/src/components/ml/`, `lib/ml.js`, `styles/ml.css`),
  layer configs `buildMlLayerConfigs` in `components/map/layerConfig.js`.
- Earth Engine data in `backend/data/raw/`, Open-Meteo air-quality integration (keep it as
  modelled regional context only on the Air Quality page; it no longer feeds any score).
- Copilot (Gemini) infrastructure, MCP server, design system, map, charts, tour, themes.

## Remove (find every reference with a repo-wide search before deleting)
- Backend: `app/scoring.py`, `app/analysis.py`, `SCORING_WEIGHTS`, `NDVI_DECLINE_FULL_SCALE`,
  PM-stress constants, `PRIORITY_CLASS_*` in `app/config.py`; old priority parts of `/priority`,
  `/dashboard`, `/api/analysis/current`; `data/processed/zone_environmental_priority.csv` and the
  old priority fields of `dashboard_summary.json` (both generated, git-ignored).
- Frontend: old priority table/score breakdown/contribution bars (`map/PriorityTable.jsx`,
  `explain/ScoreBreakdown.jsx`, `charts/ContributionBar.jsx`), old Scenario Lab logic
  (`lib/scenario.js`), `officialWeights` in `lib/constants.js`, old insights/comparison/report text
  built on the 5 factors, priority-class badges.
- Copilot/MCP: old tool behaviour of `get_zone_rankings`, `compare_zones`,
  `get_scenario_comparison`, `get_scoring_methodology`; old formula in `ai/prompts.py`,
  `ai/methodology.py`, `ai/tools.py` LIMITATIONS, `mcp_server.py` instructions.
- Tests: `tests/test_scoring.py`; old-score assertions in `test_api.py`, `test_ai.py`,
  `test_mcp.py`, frontend `*.test.js(x)` and `test/fixtures/analysis.json`.
- Docs: old formula in `README.md`, `docs/GREENPULSE_PROJECT_CONTEXT.md`, `docs/PROJECT_CONTEXT.md`,
  methodology docs. Keep one sentence: "An early rule-based prototype score was replaced by the
  AHP-weighted ML engine (Dec 2026)."

## Build
1. `backend/app/engine.py` (single source of truth, read-only, cached by file mtimes):
   cells, zones (area-weighted mean cell priority, rank, top-40 cells, mean of each criterion),
   AHP weights + consistency, robustness, plans by tree budget, model cards (reuse ml_results).
2. API: `/api/priority/cells`, `/api/priority/zones`, `/api/plan?trees=N`, `/api/method`;
   `/dashboard` returns the new engine; keep `/api/ml/*`; remove old endpoints. Update `/health`.
3. Overview: top zone and top cells from the new engine; drivers = the 4 criteria; headline
   findings from `/api/ml/summary`.
4. Spatial Explorer: default layer = cell ML priority (0–100); zone view = mean cell priority;
   selection panel = the cell's ML profile (move `CellProfile` from MLView). Keep the indicator
   layers (NDVI, NDBI, NDWI, green cover, NDVI change).
5. Zone Comparison: compare zones on the 4 criteria (mean scores), mean priority, top-40 cells.
6. Scenario Lab (rebuild): 4 sliders for the AHP weights (normalised to 100 %). Recompute in the
   browser: priority = Σ wᵢ·scoreᵢ over the 403 cells (scores come from `/api/priority/cells`),
   ranks, zone means, top-40 overlap with the official AHP ranking, Spearman vs official.
   Show the official AHP weights as the reference; label results "hypothetical scenario".
   Planting panel: tree budget selector using the precomputed `/api/plan` (no MILP in the browser).
7. Insights + Report + exports: new method (AHP, consistency ratio, robustness, TOPSIS),
   model cards, planting plan CSV; remove PM-stress/class language.
8. Merge the ML Intelligence page: its map/plan/ranking become the pages above; keep a
   "Models & validation" page with model cards + figure gallery.
9. Copilot + MCP: same tool names where they still make sense, now answering from the new
   engine (zone ranking = mean cell priority; compare zones on the 4 criteria; scenario = AHP
   weights; methodology = AHP + robustness + model validation). Update prompts/limitations:
   cooling is an association, plans are decision support for ground review, PM2.5 is modelled
   regional context and does not affect priority.

## Rules
- Work on branch `feat/ml-phase2` (or a new `feat/ml-engine-only` from it). Commit after each
  numbered step with a clear message. Push at the end.
- Before deleting or overwriting any file, show the list and wait for my confirmation
  (my global instructions). Outline each step briefly before doing it.
- Do not change `backend/ml/*` methods or `backend/data/ml/*` results.
- Keep the app working after every step: backend `.\.venv\Scripts\python.exe -m pytest`,
  frontend `npm run lint`, `npm run test`, `npm run build` must pass; fix or replace tests,
  never skip them. Run the e2e suite (`npm run test:e2e`) at the end.
- Keep accessibility and dark mode as they are (tokens in `styles/tokens.css`).
- At the end: screenshots of Overview, Spatial Explorer, Scenario Lab (desktop + 390 px +
  dark), an updated README "Method" section, and a short summary of what was removed and added.
