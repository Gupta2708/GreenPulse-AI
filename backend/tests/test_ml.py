"""Tests for the ML phase-2 pipeline (backend/ml)."""

import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from ml import config  # noqa: E402
from ml.audit import flag_campus_shifts, run_audit  # noqa: E402
from ml.data import DatasetError, load_cell_data  # noqa: E402
from ml.trends import benjamini_hochberg, classify, mann_kendall, sen_slope  # noqa: E402


# ---------------------------------------------------------------- statistics
def test_mann_kendall_detects_monotonic_decline():
    result = mann_kendall([0.50, 0.48, 0.47, 0.45, 0.44, 0.41, 0.40, 0.38])
    assert result["s"] == -28
    assert result["p"] < 0.01
    assert result["tau"] == pytest.approx(-1.0)


def test_mann_kendall_no_trend_and_short_series():
    flat = mann_kendall([0.4, 0.42, 0.39, 0.41, 0.40, 0.42, 0.39, 0.41])
    assert flat["p"] > 0.05
    assert np.isnan(mann_kendall([0.1, 0.2, 0.3])["p"])


def test_mann_kendall_handles_ties_and_nan():
    result = mann_kendall([0.3, 0.3, 0.3, np.nan, 0.3, 0.3])
    assert result["n"] == 5
    assert result["z"] == 0.0


def test_sen_slope_recovers_linear_trend_with_outlier():
    years = np.arange(2018, 2026)
    values = 0.5 - 0.01 * (years - 2018)
    values[3] = 0.9  # one outlier does not move Sen's slope
    slope, _ = sen_slope(years, values)
    assert slope == pytest.approx(-0.01, abs=1e-9)


def test_benjamini_hochberg_known_values():
    q = benjamini_hochberg([0.01, 0.04, 0.03, np.nan])
    assert np.isnan(q[3])
    assert q[0] == pytest.approx(0.03)
    assert q[1] == pytest.approx(0.04)
    assert q[2] == pytest.approx(0.04)


def test_classify_labels():
    assert classify(-0.01, 0.01) == "significant decline"
    assert classify(0.01, 0.01) == "significant increase"
    assert classify(-0.01, 0.2) == "no significant trend"
    assert classify(np.nan, 0.01) == "insufficient data"


def test_flag_campus_shifts_flags_only_outlier_year():
    means = pd.Series([0.40, 0.42, 0.41, 0.43, 0.42, 0.32, 0.33], index=range(2019, 2026))
    flags = flag_campus_shifts(means)
    assert [f["year"] for f in flags] == [2024]


# ---------------------------------------------------------------- synthetic dataset
def _write_synthetic(tmp_path, n_cells=60, seed=0, duplicate=False):
    rng = np.random.default_rng(seed)
    cells = [f"C_{i},1" for i in range(n_cells)]
    zones = [f"Z0{(i % 3) + 1}" for i in range(n_cells)]
    base = rng.uniform(0.2, 0.6, n_cells)
    trend = np.where(np.arange(n_cells) < n_cells // 3, -0.02, 0.0)
    area = np.where(np.arange(n_cells) < 5, 300.0, 2500.0)  # 5 fragments
    master = pd.DataFrame({
        "cell_id": cells, "zone_id": zones, "zone_name": zones, "cell_area_m2": area,
        "centroid_latitude": 30.35 + rng.normal(0, 0.001, n_cells),
        "centroid_longitude": 76.36 + rng.normal(0, 0.001, n_cells),
        "mean_ndvi": base, "mean_ndbi": -base / 2 + rng.normal(0, 0.02, n_cells),
        "mean_ndwi": -base + rng.normal(0, 0.02, n_cells), "green_cover_percent": base * 150,
        "built_up_percent": np.where(base < 0.4, 100.0, 0.0), "tree_percent": np.where(base > 0.5, 100.0, 0.0),
        "grass_percent": 0.0, "bare_land_percent": 0.0, "potential_plantable_percent": 0.0,
    })
    s2_rows, l_rows = [], []
    for year in range(2018, 2026):
        values = base + trend * (year - 2018) + rng.normal(0, 0.005, n_cells)
        for c, z, v in zip(cells, zones, values):
            s2_rows.append({"cell_id": c, "zone_id": z, "year": float(year), "season": "Oct-Dec",
                            "image_count": 20, "mean_ndvi": v, "green_cover_percent": v * 150})
    for year in range(2014, 2026):
        values = base + trend * (year - 2018) + rng.normal(0, 0.01, n_cells)
        for c, z, v in zip(cells, zones, values):
            l_rows.append({"cell_id": c, "zone_id": z, "year": float(year), "image_count": 6,
                           "mean_ndvi_landsat": v, "valid_fraction_landsat": 0.9})
    s2 = pd.DataFrame(s2_rows)
    if duplicate:
        s2 = pd.concat([s2, s2.iloc[[0]]])
    master.to_csv(tmp_path / config.FILES["master"], index=False)
    s2.to_csv(tmp_path / config.FILES["sentinel2"], index=False)
    pd.DataFrame(l_rows).to_csv(tmp_path / config.FILES["landsat"], index=False)
    return tmp_path


def test_loader_rejects_duplicate_cell_years(tmp_path):
    _write_synthetic(tmp_path, duplicate=True)
    with pytest.raises(DatasetError):
        load_cell_data(tmp_path)


def test_audit_excludes_fragments_and_degenerate_columns(tmp_path):
    data = load_cell_data(_write_synthetic(tmp_path))
    report, master, _ = run_audit(data)
    assert report["cells"]["fragments_below_min_area"] == 5
    assert report["cells"]["included"] == 55
    assert not master.loc[master["cell_area_m2"] < config.MIN_CELL_AREA_M2, "included"].any()
    assert "bare_land_percent" in report["excluded_from_ml_features"]


def test_pipeline_end_to_end_is_reproducible(tmp_path):
    from ml.pipeline import run

    (tmp_path / "raw").mkdir()
    raw = _write_synthetic(tmp_path / "raw")
    out1, out2 = tmp_path / "out1", tmp_path / "out2"
    first = run(raw, out1, figures=False)
    run(raw, out2, figures=False)

    trends = pd.read_csv(out1 / "cell_trends.csv")
    declining = trends[trends["cell_id"].isin([f"C_{i},1" for i in range(5, 20)])]
    assert (declining["s2_trend"] == "significant decline").mean() > 0.9
    assert first["trends"]["sensor_agreement_2018_2025"]["pearson_r"] > 0.8

    for name in ("cell_clusters.csv", "cell_anomalies.csv", "cluster_selection.csv"):
        pd.testing.assert_frame_equal(pd.read_csv(out1 / name), pd.read_csv(out2 / name))

    meta = json.loads((out1 / "run_metadata.json").read_text())
    assert meta["seed"] == config.SEED
    assert {"master", "sentinel2", "landsat"} <= set(meta["dataset_sha256"])
    assert "decision_config" in meta["dataset_sha256"]
    decision_out = json.loads((out1 / "decision_summary.json").read_text())
    assert decision_out["status"] == "done"
    pd.testing.assert_frame_equal(pd.read_csv(out1 / "planting_plan.csv"), pd.read_csv(out2 / "planting_plan.csv"))
    summary = json.loads((out1 / "cluster_summary.json").read_text())
    assert summary["selected_k"] in config.CLUSTER_K_RANGE


@pytest.mark.skipif(not (config.RAW_DIR / config.FILES["master"]).exists(), reason="real dataset not present")
def test_real_dataset_audit_matches_known_facts():
    data = load_cell_data()
    report, _, _ = run_audit(data)
    assert report["cells"]["total"] == 447
    assert report["sentinel2"]["missing_cell_years"] == 0
    assert 2024 in [s["year"] for s in report["sentinel2"]["campus_shifts"]]
