# GreenPulse AI — remaining work (as of 3 Dec 2026)

## Done
- M0–M4, M1b, M6, M8 trained, validated against baselines and reproduced on Colab (XGBoost + SHAP).
- ML Intelligence page, read-only `/api/ml/*` API, 3 Copilot/MCP tools.
- Final results: `backend/data/ml/` (Colab run 2026-12-03, 19 figures). Write-up: `docs/2026-11-27-ml-phase2-results.md`.

## Needs the team (in this order)
- [ ] Commit and push `feat/ml-phase2` (`git add .gitignore backend docs frontend/src notebooks`).
- [ ] Team-repo access for Gupta2708 (accept invite / Write role), then open a pull request into `main`.
- [x] Land-cover labels (758 points) and M5 classifier: 85 % (6 classes) vs Dynamic World 65 %. Optional: re-run Colab to add XGBoost + SHAP for M5.
- [ ] Mentor fills `docs/2026-11-29-ahp-judgement-form.md`; enter the 6 values in `backend/ml/decision_config.json` and re-run.
- [ ] Imagery or field check of the 20 anomaly cells (`backend/data/ml/cell_anomalies.csv`) and the North-East summer-heat finding.

## Claude can do next (when you ask)
- [ ] Capstone report + IEEE-style paper draft (report doc already started: "GreenPulse AI — ML Phase 2 Capstone Report").
- [ ] Viva + demo pack: 5-minute click path, likely questions with answers from the numbers.
- [ ] 2024 drop explanation: rainfall / temperature from Earth Engine (drought or campus works?).
- [ ] Automatic monthly refresh: Python Earth Engine job + scheduled re-run of the pipeline.
