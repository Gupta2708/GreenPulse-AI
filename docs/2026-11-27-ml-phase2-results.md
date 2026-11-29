# GreenPulse AI — ML Phase 2: first results (M0–M3)

Branch `feat/ml-phase2` · generated from the committed 50 m datasets · seed 42
Re-run: `cd backend` → `pip install -r requirements-ml.txt` → `python -m ml run`
Outputs: `backend/data/ml/` (CSV + JSON + `figures/`). Tests: `pytest tests/test_ml.py`.

The official rule-based zone score (`backend/app`) is unchanged. Everything
here is an offline, reproducible analysis layer.

## M0 — Data audit

| Check | Result | Action |
|---|---|---|
| Cells | 447 total; **44 are edge fragments < 1,000 m²** | Excluded → **403 analysed cells** |
| Sentinel-2 history | 403 × 8 years (2018–2025, Oct–Dec), no missing cell-years | — |
| Landsat history | 12 years (2014–2025); 36 null rows + **96 rows < 50 % valid pixels** | Masked before trends |
| **2024 campus-wide shift** | Campus mean NDVI fell **−0.097** (≈4× the typical yearly change); **93 % of cells** fell; Landsat shows the same drop | Treat as a campus-wide (weather/season) effect, not local loss. Use statistical trends, not 2-year differences |
| Dynamic World columns | `bare_land` constant 0; `grass`, `plantable` 97 % at 0/100; `built_up` 72 % and `tree` 79 % at exactly 0 or 100 | Excluded from ML features; replaced later by our own classifier (M5) |
| Redundant features | NDVI vs NDWI r = −0.96; NDVI vs NDBI r = −0.87 | Only one vegetation-level feature used in clustering |

Figure: `figures/01_campus_ndvi_by_year.png`

## M1 — Statistical trend analysis (Mann-Kendall + Sen's slope)

| Method | Cells flagged as declining |
|---|---|
| Current method: NDVI 2018 → 2025 drop > 0.10 | **101** |
| Mann-Kendall significant decline (p < 0.05) | **30** |
| …of which Landsat also shows a negative slope | **29** |

- Sentinel-2 vs Landsat per-cell slope agreement (2018–2025): **Pearson r = 0.84**, Spearman ρ = 0.85, same sign in **83 %** of cells — an independent cross-sensor check.
- **Field significance:** with no real trends, about 10 declines and 10 increases would appear by chance at p < 0.05. Observed: **30 declines (binomial p ≈ 1.8 × 10⁻⁷)** and 25 increases (p ≈ 4 × 10⁻⁵). The campus *does* contain real trends.
- **Honest caveat:** after Benjamini–Hochberg correction for 403 tests, no *individual* cell remains significant. With 8 annual points per cell this is expected; the monthly series (GEE script 03) will give ~10× more points per cell.
- By zone: North-West has the most negative median slope (−0.010 NDVI/yr) and 9 significant declines; South-East 11; South-West 8; North-East and Central ~1 each.
- Only 24 of the 101 endpoint-flagged cells are confirmed by Mann-Kendall, so the current "NDVI decline" factor in the official score probably overstates loss.

Figures: `02_trend_map.png`, `03_decline_by_method.png`, `04_sensor_agreement.png`

## M2 — Clustering (data-driven zones)

Features (standardised, redundancy-filtered at |r| > 0.75): 8-year mean NDVI,
Sentinel-2 Sen's slope, residual year-to-year variability, Landsat 2014–2025 slope.

| k | silhouette | bootstrap ARI | min cluster share |
|---|---|---|---|
| **2 (selected)** | **0.300** | **0.962** | 0.33 |
| 3 | 0.270 | 0.866 | 0.27 |
| 4 | 0.259 | 0.726 | 0.13 |
| 5 | 0.277 | 0.793 | 0.06 |

Selection rule (fixed before looking): highest silhouette among k with every
cluster ≥ 5 % of cells and bootstrap ARI ≥ 0.75.

| Cluster | Cells | Mean NDVI | S2 slope /yr | Description | Significant declines |
|---|---|---|---|---|---|
| 0 | 272 | 0.40 | +0.002 | Moderate vegetation, stable | 7 |
| 1 | 131 | 0.42 | −0.024 | Moderate vegetation, **declining, volatile** | **23** |

- The clusters separate cells by **trajectory**, not by greenness: both have similar mean NDVI.
- Agreement with the 5 hand-drawn zones is near zero (**ARI = 0.03**): the declining cells form spatial strips (west edge and south) that cut across zone boundaries. This argues for cell-level, data-driven prioritisation.
- Structure is moderate (silhouette 0.30) but very stable (ARI 0.96). GMM agrees partially (ARI 0.30 with K-Means).

Figures: `05_k_selection.png`, `06_cluster_map.png`

## M3 — Anomaly detection (Isolation Forest)

- 403 cells scored; 21 flagged at 5 % contamination; **top-20 shortlist** saved with the features that make each cell unusual (`cell_anomalies.csv`, column `drivers`).
- Shortlist is stable: mean Jaccard overlap **0.93** across 10 random seeds.
- 11 of the 20 shortlisted cells are in North-West. Typical drivers: very steep decline plus high year-to-year volatility (12 of 20 have a steep S2 or Landsat decline; possible construction or clearing), unusually fast greening (3 cells, possible new planting or lawns), or very low or very high long-term NDVI.
- **Next action:** check each shortlisted cell on Google Earth historical imagery and record what changed. These notes become ground-truth evidence for the report.

Figure: `07_anomaly_map.png`

## M4 — Next-season NDVI forecasting

Protocol fixed in advance: one row per cell × target year (2020–2025); features
use only years ≤ t−1 (lags, history mean/std/Sen slope, Landsat history);
model selection on 2024, single final test on 2025; paired bootstrap CI vs
persistence ("same as last year"); 5-fold spatial-block (150 m) holdout.

| Target | Persistence MAE | Best model (chosen on 2024) | 2025 MAE | R² | 95 % CI of MAE difference vs persistence |
|---|---|---|---|---|---|
| Absolute NDVI | 0.0527 | Random Forest | **0.0480** | 0.79 | [−0.0071, −0.0022] → **better** |
| Relative to campus mean | 0.0449 | Ridge | 0.0511 | 0.78 | [+0.0039, +0.0085] → worse |

- Absolute target: Random Forest gives **9 % skill over persistence**, also on unseen spatial blocks (0.0489 vs 0.0527). Gradient boosting is close behind (0.0486).
- Relative target: no model beats persistence. Reported as a negative result: cell rankings relative to the campus are very persistent year to year.
- Most important features (permutation, 2025 test): last-year NDVI, long-run NDVI mean, last-year Landsat NDVI.
- SHAP plots: run the Colab notebook (SHAP is preinstalled there).

Figures: `08_forecast_mae.png`, `09_forecast_importance.png`

## Earth Engine exports (29 Nov 2026)

Scripts `gee/02` and `gee/03` were run from copies of the original
`greenpulse_ndvi_baseline` script, so they used the original `thaparBoundary`.
All 446 analysable cells match the original grid exactly (same IDs, identical
areas); the only difference is two boundary slivers under 2 m², which are
excluded anyway.

## M6 — Heat-island model (Landsat 8/9 summer land surface temperature)

**City model** (6,000 random points in Patiala, Apr–Jun 2023–2025, 277 spatial
blocks of ~1 km, 5-fold spatial-block cross-validation):

| Model | MAE (°C) | RMSE (°C) | R² |
|---|---|---|---|
| Mean baseline | 1.42 | 1.91 | 0.00 |
| NDVI-only linear | 1.04 | 1.32 | 0.51 |
| Ridge (all features) | 0.87 | 1.13 | 0.64 |
| **Random Forest** | **0.83** | **1.07** | **0.68** |
| Hist. gradient boosting | 0.84 | 1.08 | 0.67 |

- NDVI vs LST: **r = −0.73**. Simple association: **−1.34 °C per +0.1 NDVI** (95 % CI −1.44 to −1.22).
- NDVI and NDBI are almost mirror images in Patiala (r = −0.91), so they cannot be fully separated. Holding NDBI, MNDWI and elevation fixed, the NDVI coefficient is −0.35 °C per +0.1 NDVI (CI −0.67 to −0.002). Most important feature in the Random Forest: NDBI (built-up), then bare ground, NDVI, cropland.
- Interpretation for the report: **greener places are much cooler, mainly because they are less built-up.** Converting paved or bare ground to vegetation is what drives cooling.

**Campus panel** (403 cells × 12 summers, cell and year fixed effects):

- When a cell becomes 0.1 NDVI greener, its summer surface temperature falls by **0.37 °C (95 % CI 0.27–0.47)**. This uses within-cell changes over time with campus-wide weather removed by year, which makes it the strongest evidence in the project.
- Cross-sectional NDVI–LST correlation across campus cells: r = −0.45 (p ≈ 6 × 10⁻²²).
- Caveat: Landsat thermal is 100 m native, so 50 m cell values are smoothed.

Figures: `10_city_ndvi_vs_lst.png`, `11_heat_model_cv.png`

## M1b — Monthly NDVI trends (Sentinel-2, Jan 2019 – Dec 2025, 84 months per cell)

| Trend test | Significant decline | Significant increase |
|---|---|---|
| Annual Mann-Kendall (8 points, M1) | 30 | 25 |
| Seasonal Kendall, monthly (84 points) | 154 (146 after FDR) | 87 (81 after FDR) |
| Seasonal Kendall, relative to campus monthly mean | 105 | 191 |
| Seasonal Kendall, 2019–2023 only (before 2024) | 45 | 197 |

- Annual and monthly slopes agree (r = 0.91). 29 of the 30 annual declines and 24 of the 25 annual increases are confirmed by the monthly test.
- **Clusters validated:** 106 of the 131 cells in M2 cluster 1 ("declining, volatile") show a significant monthly decline, against 48 of 272 in cluster 0.
- **2024 was below normal in every month**, not only Oct–Dec (largest gaps in January −0.13, November −0.10, October −0.08, June −0.07). Landsat shows the same drop. This points to a real campus-wide greenness loss in 2024 (weather or campus works), not an Oct–Dec artefact.
- **Before 2024 most of the campus was greening** (197 increases vs 45 declines in 2019–2023). The 2024–2025 dip turns many of those into declines, so quote the monthly counts together with the relative and pre-2024 variants.
- Caveat: seasonal Kendall treats months as independent; serial correlation can overstate significance.

Figure: `12_monthly_2024_anomaly.png`

## What this changes in the project story

1. The current endpoint-based decline factor overstates loss (101 vs 30 cells) and is hit by the 2024 campus-wide drop. Proposal: replace it with Sen's slope where Mann-Kendall p < 0.05.
2. Vegetation change on campus follows spatial strips, not the 5 administrative zones, so cell-level scoring should follow.
3. Dynamic World is not usable at 50 m on campus; our own classifier (M5) is needed.

## Module status

M6 and M1b are done (results above). Only M5 is waiting, for the labelled points.

The Python side is implemented in `backend/ml/gee_models.py` and tested on
synthetic data with known answers. It runs automatically once the CSVs are in
`backend/data/raw/gee/`.

| Module | Earth Engine script | Python analysis |
|---|---|---|
| M5 land-cover classifier | `gee/01_landcover_classifier.js` (needs ~600 labelled points) | RF / gradient boosting / XGBoost vs logistic baseline; accuracy, kappa, per-class F1, spatial-block CV; comparison with Dynamic World and ESA WorldCover; per-cell plantable % |
| M6 heat island | `gee/02_lst_heat_cells.js` | City: LST model with 1 km spatial-block CV, SHAP / permutation importance, cooling per +0.1 NDVI with block-bootstrap CI. Campus: panel model with cell and year fixed effects |
| M1b monthly trends | `gee/03_monthly_ndvi_cells.js` | Seasonal Kendall test + seasonal Sen's slope per cell; 2024 anomaly by month |

## Where to run

- `.py` package (`backend/ml`) is the single source of truth: tested, reproducible, used by the API later.
- Colab notebook `notebooks/2026-11-27-greenpulse-ml-colab.ipynb` clones the repo, installs dependencies (incl. XGBoost + SHAP), pulls Earth Engine exports from Google Drive, runs the same pipeline and shows every table and figure. Use it for demos and for teammates without a local setup.
