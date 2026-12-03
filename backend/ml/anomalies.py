"""M3 - Isolation Forest anomaly detection over cell profiles.

The output is a review shortlist (cells worth checking on imagery or in the
field), not a diagnosis. Each flagged cell lists which features are unusual.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from . import config


def run_anomalies(cells: pd.DataFrame, features: list[str]) -> tuple[pd.DataFrame, dict]:
    data = cells.dropna(subset=features).copy()
    scaler = StandardScaler().fit(data[features])
    X = scaler.transform(data[features])

    def fit(seed: int) -> np.ndarray:
        model = IsolationForest(
            n_estimators=config.ANOMALY_N_ESTIMATORS,
            contamination=config.ANOMALY_CONTAMINATION,
            random_state=seed,
        ).fit(X)
        return -model.score_samples(X)  # higher = more anomalous

    scores = fit(config.SEED)
    data["anomaly_score"] = scores
    data["anomaly_rank"] = data["anomaly_score"].rank(ascending=False, method="first").astype(int)
    threshold = np.quantile(scores, 1 - config.ANOMALY_CONTAMINATION)
    data["is_anomaly"] = data["anomaly_score"] >= threshold

    z = pd.DataFrame(X, columns=features, index=data.index)

    def drivers(row_z: pd.Series) -> str:
        parts = [
            f"{name} {'high' if value > 0 else 'low'} (z={value:+.1f})"
            for name, value in row_z.items()
            if abs(value) >= config.ANOMALY_DRIVER_Z
        ]
        if not parts:
            name = row_z.abs().idxmax()
            parts = [f"unusual combination; largest: {name} (z={row_z[name]:+.1f})"]
        return "; ".join(parts)

    data["drivers"] = [drivers(z.loc[i]) for i in data.index]

    # Stability: how often does the same top-N appear under different seeds?
    top_n = config.ANOMALY_SHORTLIST
    reference_top = set(data.nsmallest(top_n, "anomaly_rank")["cell_id"])
    overlaps = []
    for seed in range(1, config.ANOMALY_STABILITY_RUNS + 1):
        other = pd.Series(fit(config.SEED + seed), index=data.index)
        other_top = set(data.loc[other.nlargest(top_n).index, "cell_id"])
        overlaps.append(len(reference_top & other_top) / len(reference_top | other_top))

    shortlist = data.nsmallest(top_n, "anomaly_rank")
    summary = {
        "features_used": features,
        "cells_scored": int(len(data)),
        "contamination": config.ANOMALY_CONTAMINATION,
        "flagged": int(data["is_anomaly"].sum()),
        "shortlist_size": top_n,
        "shortlist_seed_stability_jaccard_mean": round(float(np.mean(overlaps)), 3),
        "shortlist_by_zone": shortlist["zone_id"].value_counts().to_dict(),
        "note": "Anomalies are a field-review shortlist, not confirmed environmental problems.",
    }
    cols = ["cell_id", "zone_id", "anomaly_score", "anomaly_rank", "is_anomaly", "drivers"] + features
    return data[cols].sort_values("anomaly_rank").round(5), summary
