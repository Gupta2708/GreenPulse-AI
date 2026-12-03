# Google Earth Engine scripts (ML phase 2)

Each script is self-contained: the 5 campus zones are embedded, and the 50 m
grid is rebuilt exactly as the original (UTM 43N / EPSG:32643 at 50 m), so cell
IDs such as `C_12613,67168` match the existing CSVs. No asset upload is needed.

## One-time setup

1. Open <https://code.earthengine.google.com> with the account that has your
   Earth Engine Cloud project (noncommercial/academic registration).
2. New script → paste a file from this folder → **Run**.
3. Open the **Tasks** tab (top right) → click **RUN** on every export → confirm.
4. Exports land in Google Drive folder `GreenPulse_GEE`. Download them into
   `backend/data/raw/gee/` (keep the file names).

Start all long exports on day 1; tasks queue on Google's side and can take
from minutes to a few hours.

## Scripts

| Script | Module | Needs you to | Output files | Typical runtime |
|---|---|---|---|---|
| `01_landcover_classifier.js` | M5 land-cover ML | **Label points first** (≈80–100 per class, 7 classes) | `gp_landcover_samples_2025.csv`, `gp_landcover_metrics_2025.csv`, `gp_landcover_rf_map_2025.tif`, `gp_cells_landcover_rf_2025.csv` | 10–40 min |
| `01a_save_my_labels.js` | M5 helper | Only if labelling in parallel on separate accounts: saves your points as a shareable asset | asset `gp_labels_<name>` | 1 min |
| `02_lst_heat_cells.js` | M6 heat island | Nothing, just run | `gp_cells_lst_summer_2014_2025.csv`, `gp_city_lst_sample_2023_2025.csv`, `gp_city_lst_summer_mean_2023_2025.tif` | 10–30 min |
| `03_monthly_ndvi_cells.js` | M1/M4 monthly series | Nothing, just run | `gp_cells_monthly_ndvi_2019_2025.csv` | 20–60 min |

## Output fields

**`gp_cells_lst_summer_2014_2025.csv`** — one row per cell × year (Apr–Jun)
`cell_id, cell_area_m2, year, scenes, clear_obs, lst_c, ndvi, ndbi, mndwi`
LST in °C from Landsat 8/9 band ST_B10 (100 m native, 30 m delivered).

**`gp_city_lst_sample_2023_2025.csv`** — ~6,000 random points over Patiala
`lon, lat, lst_c, ndvi, ndbi, mndwi, clear_obs, dw_trees … dw_water, elevation_m`
(Dynamic World columns are mean class probabilities 0–1.)

**`gp_cells_monthly_ndvi_2019_2025.csv`** — one row per cell × month
`cell_id, cell_area_m2, year, month, scenes, clear_obs, valid_fraction, ndvi`

**`gp_landcover_samples_2025.csv`** — one row per labelled point
`lon, lat, class, split (train/test), block_id,` then all feature bands:
`B2 B3 B4 B5 B6 B7 B8 B8A B11 B12 NDVI NDBI MNDWI EVI SAVI NDVI_p10 NDVI_p50 NDVI_p90 NDVI_amp B8_contrast B8_var B8_ent VV VH`
Classes: `0 tree, 1 grass, 2 crop, 3 built, 4 road, 5 bare, 6 water`.
This file is what the local Python pipeline retrains with scikit-learn /
XGBoost and explains with SHAP.

**`gp_landcover_metrics_2025.csv`** — overall accuracy, kappa, per-class F1,
producer's/user's accuracy and confusion matrix for: Random Forest, Gradient
Tree Boosting, and Dynamic World + ESA WorldCover on the same test points
(roads merged into built for the comparison with global products).

**`gp_cells_landcover_rf_2025.csv`** — per-cell class percentages from our
classifier: `cell_id, cell_area_m2, tree_pct, grass_pct, crop_pct, built_pct, road_pct, bare_pct, water_pct`.
Replaces the all-or-nothing Dynamic World columns and feeds the plantable mask.

## Labelling rules (script 01)

- Use the **Satellite** basemap; only label pixels you are sure of.
- Points, not polygons. Spread them across the whole city and campus; do not
  cluster 50 points in one field (the spatial split needs spread).
- Split the city into 4 quadrants, one per team member, ~1 hour each.
- The test set is chosen by ~1 km spatial blocks, so accuracy reflects new
  locations, not neighbouring pixels of training points.
