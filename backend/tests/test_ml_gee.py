"""Tests for the models that consume Earth Engine exports (M5, M6, M1b), on synthetic data
with known answers, plus the M4 forecasting experiment."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from ml import gee_models  # noqa: E402
from ml.forecast import build_rows  # noqa: E402


def _master(n=40):
    return pd.DataFrame({
        "cell_id": [f"C_{i},1" for i in range(n)],
        "zone_id": [f"Z0{(i % 2) + 1}" for i in range(n)],
        "included": True,
        "built_up_percent": 100.0,
        "tree_percent": 0.0,
    })


def test_status_when_exports_missing(tmp_path):
    status = gee_models.run_gee_models(tmp_path, _master(), gee_dir=tmp_path / "none")
    assert all(v["status"].startswith("waiting") for v in status.values())


def test_heat_city_recovers_known_cooling(tmp_path):
    rng = np.random.default_rng(1)
    n = 1500
    lon = rng.uniform(76.30, 76.48, n)
    lat = rng.uniform(30.26, 30.41, n)
    ndvi = rng.uniform(0.05, 0.7, n)
    ndbi = -0.5 * ndvi + rng.normal(0, 0.05, n)
    df = pd.DataFrame({
        "lon": lon, "lat": lat, "ndvi": ndvi, "ndbi": ndbi, "mndwi": -ndvi + rng.normal(0, 0.05, n),
        "elevation_m": 250 + rng.normal(0, 2, n), "clear_obs": 5,
        "lst_c": 45 - 10 * ndvi + rng.normal(0, 0.5, n),  # true cooling = -1.0 C per +0.1 NDVI
    })
    for c in ("dw_trees", "dw_grass", "dw_crops", "dw_built", "dw_bare", "dw_water"):
        df[c] = rng.uniform(0, 1, n)
    path = tmp_path / "gp_city_lst_sample_2023_2025.csv"
    df.to_csv(path, index=False)
    out = gee_models.run_heat_city(path)
    assert out["regression"]["cooling_c_per_0_1_ndvi"] == pytest.approx(-1.0, abs=0.1)
    lo, hi = out["regression"]["cooling_ci95_c_per_0_1_ndvi"]
    assert lo < -1.0 < hi or abs(out["regression"]["cooling_c_per_0_1_ndvi"] + 1.0) < 0.05
    assert out["cv_spatial_block_5fold"][out["best_model"]]["r2"] > 0.8
    assert out["cv_spatial_block_5fold"]["mean_baseline"]["r2"] < 0.05


def test_heat_cells_panel_fixed_effects(tmp_path):
    rng = np.random.default_rng(2)
    master = _master(30)
    rows = []
    for i, cell in enumerate(master["cell_id"]):
        base = rng.uniform(0.2, 0.6)
        for year in range(2014, 2026):
            ndvi = base + rng.normal(0, 0.05)
            year_shock = (year - 2014) * 0.1  # warming trend shared by all cells
            rows.append({"cell_id": cell, "year": year, "clear_obs": 3, "ndvi": ndvi,
                         "lst_c": 40 + year_shock - 8 * ndvi + i * 0.05 + rng.normal(0, 0.1)})
    path = tmp_path / "cells.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    summary, per_cell = gee_models.run_heat_cells(path, master)
    assert summary["panel_fixed_effects"]["lst_change_c_per_0_1_ndvi"] == pytest.approx(-0.8, abs=0.1)
    assert summary["campus_lst_sen_slope_c_per_year"] > 0
    assert len(per_cell) == 30


def test_landcover_classifier_on_separable_classes(tmp_path):
    rng = np.random.default_rng(3)
    rows = []
    for cls in range(7):
        for k in range(60):
            row = {f: rng.normal(cls, 0.3) for f in gee_models.LANDCOVER_FEATURES}
            row.update({"class": cls, "lon": 76.3 + k * 0.003, "lat": 30.3, "block_id": k % 10,
                        "split": "test" if k % 10 < 3 else "train"})
            rows.append(row)
    samples = tmp_path / "gp_landcover_samples_2025.csv"
    pd.DataFrame(rows).to_csv(samples, index=False)
    summary = gee_models.run_landcover(samples, None, None, _master(), tmp_path)
    assert summary["models"][summary["best_model"]]["test_overall_accuracy"] > 0.95
    assert len(summary["class_order"]) == 7


def test_seasonal_kendall_detects_trend():
    years = range(2019, 2026)
    table = pd.DataFrame({m: [0.5 - 0.01 * (y - 2019) + 0.1 * np.sin(m) for y in years] for m in range(1, 13)},
                         index=list(years))
    res = gee_models.seasonal_kendall(table)
    assert res["p"] < 0.001
    assert res["sen_slope_per_year"] == pytest.approx(-0.01)


def test_forecast_rows_have_no_future_leakage():
    years = list(range(2018, 2026))
    pivot = pd.DataFrame(np.arange(16 * 8, dtype=float).reshape(16, 8) / 100, columns=years,
                         index=[f"c{i}" for i in range(16)])
    rows = build_rows(pivot, None, relative=False)
    r2023 = rows[(rows["target_year"] == 2023) & (rows["cell_id"] == "c0")].iloc[0]
    assert r2023["s2_lag1"] == pivot.loc["c0", 2022]
    assert r2023["s2_hist_mean"] == pytest.approx(pivot.loc["c0", 2018:2022].mean())
    assert r2023["target"] == pivot.loc["c0", 2023]
    assert rows["target_year"].min() == 2020
