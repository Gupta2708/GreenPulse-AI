"""Configuration for the GreenPulse ML phase-2 pipeline.

Every threshold used by the pipeline lives here so that results are
reproducible and every number in the report can be traced to a setting.
"""

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BACKEND_DIR / "data" / "raw"
ML_OUTPUT_DIR = BACKEND_DIR / "data" / "ml"

FILES = {
    "master": "thapar_50m_master_current_2025.csv",
    "sentinel2": "thapar_50m_historical_ndvi_2018_2025.csv",
    "landsat": "thapar_50m_landsat_ndvi_2014_2025.csv",
}

SEED = 42

# --- M0 data audit -------------------------------------------------------
# Cells smaller than this are boundary slivers created by clipping the 50 m
# grid to the campus outline. Their statistics come from a handful of pixels.
MIN_CELL_AREA_M2 = 1000.0
# Landsat cell-years with less than this share of valid (cloud-free) pixels
# are masked before trend analysis.
LANDSAT_MIN_VALID_FRACTION = 0.5
# A campus-wide year-on-year change larger than this multiple of the median
# absolute year-on-year change is flagged as a campus-wide shift.
CAMPUS_SHIFT_FACTOR = 2.0
# Feature pairs with |Pearson r| above this are reported as redundant.
REDUNDANT_CORRELATION = 0.85
# A land-cover percentage column is treated as degenerate (categorical) when
# at least this share of cells sit exactly at 0 % or 100 %.
DEGENERATE_SHARE = 0.80

# --- M1 trend analysis ---------------------------------------------------
TREND_ALPHA = 0.05
ENDPOINT_DECLINE_THRESHOLD = -0.10  # NDVI units, 2018 -> 2025
MIN_YEARS_FOR_TREND = 6

# --- M2 clustering -------------------------------------------------------
CLUSTER_K_RANGE = range(2, 7)
CLUSTER_N_INIT = 20
CLUSTER_STABILITY_RUNS = 30
CLUSTER_STABILITY_SAMPLE = 0.8
CLUSTER_MIN_SIZE_SHARE = 0.05
CLUSTER_MIN_STABILITY_ARI = 0.75
# Stricter than the audit threshold: NDBI/NDWI correlate ~0.8 with mean NDVI,
# and keeping all three would triple-weight the vegetation-level axis.
CLUSTER_REDUNDANT_CORRELATION = 0.75
# Candidate clustering features, in priority order. When two are redundant
# (|r| > REDUNDANT_CORRELATION) the later one is dropped.
CLUSTER_FEATURE_CANDIDATES = [
    "ndvi_mean_2018_2025",
    "s2_sen_slope",
    "ndvi_residual_std",
    "landsat_sen_slope",
    "mean_ndbi",
    "mean_ndwi",
]

# --- M3 anomaly detection ------------------------------------------------
ANOMALY_CONTAMINATION = 0.05
ANOMALY_N_ESTIMATORS = 300
ANOMALY_SHORTLIST = 20
ANOMALY_STABILITY_RUNS = 10
ANOMALY_DRIVER_Z = 2.0
