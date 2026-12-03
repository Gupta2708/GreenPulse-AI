"""End-to-end runner for ML phase 2 (M0 audit, M1 trends, M2 clusters, M3 anomalies).

Usage (from the backend folder):
    python -m ml run            # writes outputs to data/ml/
    python -m ml run --no-figures
"""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .anomalies import run_anomalies
from .audit import run_audit
from .clustering import run_clustering
from .data import load_cell_data
from .trends import run_trends


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        # 6 significant digits keeps small p-values (e.g. 3.2e-07) instead of rounding them to 0.
        return None if not np.isfinite(value) else float(f"{float(value):.6g}")
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def _write_json(path: Path, payload) -> None:
    path.write_text(json.dumps(_jsonable(payload), indent=2, ensure_ascii=False), encoding="utf-8")


def run(raw_dir: Path | None = None, output_dir: Path | None = None, figures: bool = True,
        forecast: bool = True, gee: bool = True, decision: bool = True) -> dict:
    output_dir = Path(output_dir or config.ML_OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    config.FIGURE_DIR = output_dir / "figures" if figures else None  # used for SHAP plots

    data = load_cell_data(raw_dir)

    audit, master, landsat = run_audit(data)
    _write_json(output_dir / "audit.json", audit)
    master.to_csv(output_dir / "cells_clean.csv", index=False)

    trends, trend_summary = run_trends(master, data.sentinel2, landsat)
    trends.round(6).to_csv(output_dir / "cell_trends.csv", index=False)
    _write_json(output_dir / "trend_summary.json", trend_summary)

    snapshot = master.loc[master["included"], ["cell_id", "mean_ndbi", "mean_ndwi", "centroid_latitude", "centroid_longitude"]]
    features_table = trends.merge(snapshot, on="cell_id", how="left")

    clusters, selection, profiles, cluster_summary = run_clustering(features_table)
    clusters.to_csv(output_dir / "cell_clusters.csv", index=False)
    selection.to_csv(output_dir / "cluster_selection.csv", index=False)
    profiles.to_csv(output_dir / "cluster_profiles.csv", index=False)
    _write_json(output_dir / "cluster_summary.json", cluster_summary)

    anomalies, anomaly_summary = run_anomalies(features_table, cluster_summary["features_used"])
    anomalies.to_csv(output_dir / "cell_anomalies.csv", index=False)
    _write_json(output_dir / "anomaly_summary.json", anomaly_summary)

    forecast_summary = None
    if forecast:
        from .forecast import run_forecast

        forecast_summary, forecast_preds = run_forecast(master, data.sentinel2, landsat)
        forecast_preds.round(6).to_csv(output_dir / "forecast_predictions_2025.csv", index=False)
        _write_json(output_dir / "forecast_summary.json", forecast_summary)

    extra_modules = {}
    if gee:
        from .gee_models import run_gee_models

        extra_modules = run_gee_models(output_dir, master, gee_dir=Path(raw_dir or config.RAW_DIR) / "gee")

    decision_summary = None
    if decision:
        from .decision import run_decision

        try:
            decision_summary = run_decision(output_dir, figures=figures)
        except Exception as exc:  # report, never hide
            decision_summary = {"status": f"failed: {exc}"}
        # the AHP config is part of the result; keep its hash with the run
        from .data import file_sha256
        from .decision import CONFIG_PATH

        data.hashes["decision_config"] = file_sha256(CONFIG_PATH)

    import sklearn
    import scipy

    metadata = {
        "pipeline": "greenpulse-ml-phase2",
        "modules": ["M0 audit", "M1 trends", "M2 clustering", "M3 anomalies"]
        + (["M4 forecast"] if forecast_summary else [])
        + [f"{k} ({v.get('status')})" for k, v in extra_modules.items()]
        + ([f"M8 decision + planting optimiser ({decision_summary.get('status')})"] if decision_summary else []),
        "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": config.SEED,
        "dataset_sha256": data.hashes,
        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit-learn": sklearn.__version__,
            "scipy": scipy.__version__,
        },
        "settings": {
            k: (list(v) if isinstance(v, range) else v)
            for k, v in vars(config).items()
            if k.isupper() and not isinstance(v, Path) and k != "FILES"
        },
    }
    _write_json(output_dir / "run_metadata.json", metadata)

    if figures:
        from .figures import make_figures

        make_figures(output_dir, audit, trends, clusters, selection, anomalies, master, forecast_summary)

    return {
        "audit": audit,
        "trends": trend_summary,
        "clusters": cluster_summary,
        "anomalies": anomaly_summary,
        "forecast": forecast_summary,
        "gee_models": extra_modules,
        "decision": decision_summary,
        "metadata": metadata,
    }
