"""M1 - statistical trend analysis per 50 m cell.

Mann-Kendall test (with tie correction) for whether NDVI changes
monotonically, and Sen's slope for how fast. Both are standard, robust,
non-parametric methods in remote-sensing time-series work and replace the
2018-vs-2025 endpoint difference, which depends on two single years.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

from . import config


def mann_kendall(values) -> dict:
    """Two-sided Mann-Kendall test. NaNs are dropped; fewer than 4 points -> NaN."""
    x = np.asarray(values, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 4:
        return {"n": n, "s": np.nan, "z": np.nan, "p": np.nan, "tau": np.nan}
    s = 0.0
    for i, j in combinations(range(n), 2):
        s += np.sign(x[j] - x[i])
    _, tie_counts = np.unique(x, return_counts=True)
    tie_term = sum(t * (t - 1) * (2 * t + 5) for t in tie_counts if t > 1)
    var_s = (n * (n - 1) * (2 * n + 5) - tie_term) / 18.0
    if var_s <= 0:
        z = 0.0
    elif s > 0:
        z = (s - 1) / np.sqrt(var_s)
    elif s < 0:
        z = (s + 1) / np.sqrt(var_s)
    else:
        z = 0.0
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    tau = s / (n * (n - 1) / 2)
    return {"n": n, "s": float(s), "z": float(z), "p": float(p), "tau": float(tau)}


def sen_slope(years, values) -> tuple[float, float]:
    """Sen's slope (median pairwise slope) and Conover intercept."""
    t = np.asarray(years, dtype=float)
    x = np.asarray(values, dtype=float)
    keep = ~np.isnan(x)
    t, x = t[keep], x[keep]
    if len(x) < 2:
        return np.nan, np.nan
    slopes = [(x[j] - x[i]) / (t[j] - t[i]) for i, j in combinations(range(len(x)), 2) if t[j] != t[i]]
    slope = float(np.median(slopes))
    intercept = float(np.median(x - slope * t))
    return slope, intercept


def benjamini_hochberg(p_values) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values (q-values); NaN stays NaN."""
    p = np.asarray(p_values, dtype=float)
    q = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    m = int(ok.sum())
    if m == 0:
        return q
    order = np.argsort(p[ok])
    ranked = p[ok][order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    adjusted = np.empty(m)
    adjusted[order] = np.minimum(ranked, 1.0)
    q[ok] = adjusted
    return q


def classify(slope: float, p: float, alpha: float = config.TREND_ALPHA) -> str:
    if np.isnan(p) or np.isnan(slope):
        return "insufficient data"
    if p < alpha and slope < 0:
        return "significant decline"
    if p < alpha and slope > 0:
        return "significant increase"
    return "no significant trend"


def _series_trends(pivot: pd.DataFrame, prefix: str) -> pd.DataFrame:
    years = np.array(pivot.columns, dtype=float)
    rows = []
    for cell_id, series in pivot.iterrows():
        values = series.to_numpy(dtype=float)
        valid = int((~np.isnan(values)).sum())
        if valid < config.MIN_YEARS_FOR_TREND:
            mk = {"n": valid, "s": np.nan, "z": np.nan, "p": np.nan, "tau": np.nan}
            slope, intercept = np.nan, np.nan
        else:
            mk = mann_kendall(values)
            slope, intercept = sen_slope(years, values)
        rows.append({
            "cell_id": cell_id,
            f"{prefix}_n_years": valid,
            f"{prefix}_sen_slope": slope,
            f"{prefix}_mk_z": mk["z"],
            f"{prefix}_mk_tau": mk["tau"],
            f"{prefix}_mk_p": mk["p"],
            "_intercept": intercept,
        })
    frame = pd.DataFrame(rows).set_index("cell_id")
    frame[f"{prefix}_mk_q"] = benjamini_hochberg(frame[f"{prefix}_mk_p"].to_numpy())
    frame[f"{prefix}_trend"] = [
        classify(s, p) for s, p in zip(frame[f"{prefix}_sen_slope"], frame[f"{prefix}_mk_p"])
    ]
    return frame


def run_trends(master: pd.DataFrame, sentinel2: pd.DataFrame, landsat: pd.DataFrame | None) -> tuple[pd.DataFrame, dict]:
    cells = master.loc[master["included"], ["cell_id", "zone_id", "zone_name"]].set_index("cell_id")
    s2 = sentinel2[sentinel2["cell_id"].isin(cells.index)]
    s2_pivot = s2.pivot(index="cell_id", columns="year", values="mean_ndvi").sort_index(axis=1)
    years = list(s2_pivot.columns)

    s2_trend = _series_trends(s2_pivot, "s2")
    # Residual variability around the Sen line = inter-annual instability.
    fitted = np.outer(s2_trend["_intercept"], np.ones(len(years))) + np.outer(
        s2_trend["s2_sen_slope"], np.array(years, dtype=float)
    )
    residual = s2_pivot.loc[s2_trend.index].to_numpy() - fitted
    s2_trend = s2_trend.drop(columns="_intercept")
    s2_trend["ndvi_residual_std"] = np.nanstd(residual, axis=1, ddof=1)
    s2_trend["ndvi_mean_2018_2025"] = s2_pivot.mean(axis=1)

    # Relative series: cell NDVI minus the campus mean of that year. Removes
    # campus-wide shifts (weather, acquisition timing) shared by all cells.
    relative = s2_pivot - s2_pivot.mean(axis=0)
    rel_trend = _series_trends(relative, "s2_rel").drop(columns="_intercept")

    endpoint = s2_pivot[years[-1]] - s2_pivot[years[0]]
    result = cells.join(s2_trend).join(rel_trend[["s2_rel_sen_slope", "s2_rel_mk_p", "s2_rel_mk_q", "s2_rel_trend"]])
    result["endpoint_change"] = endpoint
    result["endpoint_decline_flag"] = endpoint < config.ENDPOINT_DECLINE_THRESHOLD

    summary: dict = {
        "years": [int(y) for y in years],
        "cells": int(len(result)),
        "alpha": config.TREND_ALPHA,
        "sentinel2": result["s2_trend"].value_counts().to_dict(),
        "sentinel2_fdr_significant_decline": int(((result["s2_mk_q"] < config.TREND_ALPHA) & (result["s2_sen_slope"] < 0)).sum()),
        "sentinel2_fdr_significant_increase": int(((result["s2_mk_q"] < config.TREND_ALPHA) & (result["s2_sen_slope"] > 0)).sum()),
        "expected_false_positives_at_alpha": round(len(result) * config.TREND_ALPHA, 1),
        # Field significance: with no real trends, a two-sided test flags about
        # n*alpha/2 declines by chance. A binomial test asks whether the observed
        # count is more than chance would produce.
        "field_significance": {
            direction: {
                "observed": int(observed),
                "expected_by_chance": round(len(result) * config.TREND_ALPHA / 2, 1),
                "binomial_p": float(stats.binomtest(int(observed), len(result), config.TREND_ALPHA / 2, alternative="greater").pvalue),
            }
            for direction, observed in (
                ("decline", (result["s2_trend"] == "significant decline").sum()),
                ("increase", (result["s2_trend"] == "significant increase").sum()),
            )
        },
        "relative_to_campus": result["s2_rel_trend"].value_counts().to_dict(),
        "endpoint_decline_cells": int(result["endpoint_decline_flag"].sum()),
        "endpoint_threshold": config.ENDPOINT_DECLINE_THRESHOLD,
        "endpoint_flags_confirmed_by_mk": int((result["endpoint_decline_flag"] & (result["s2_trend"] == "significant decline")).sum()),
        "median_sen_slope_per_year": round(float(result["s2_sen_slope"].median()), 5),
    }

    if landsat is not None:
        l = landsat[landsat["cell_id"].isin(cells.index)]
        l_pivot = l.pivot(index="cell_id", columns="year", values="mean_ndvi_landsat").sort_index(axis=1)
        l_trend = _series_trends(l_pivot, "landsat").drop(columns="_intercept")
        overlap = l_pivot[[y for y in l_pivot.columns if y >= years[0]]]
        l_overlap = _series_trends(overlap, "landsat_overlap").drop(columns="_intercept")
        result = result.join(l_trend[["landsat_n_years", "landsat_sen_slope", "landsat_mk_p", "landsat_mk_q", "landsat_trend"]])
        result = result.join(l_overlap[["landsat_overlap_sen_slope"]])
        both = result[["s2_sen_slope", "landsat_overlap_sen_slope"]].dropna()
        result["confirmed_decline"] = (result["s2_trend"] == "significant decline") & (result["landsat_overlap_sen_slope"] < 0)
        summary["landsat"] = {
            "years": [int(y) for y in l_pivot.columns],
            "trend_counts": result["landsat_trend"].value_counts().to_dict(),
        }
        summary["sensor_agreement_2018_2025"] = {
            "cells": int(len(both)),
            "pearson_r": round(float(both.corr(method="pearson").iloc[0, 1]), 3),
            "spearman_rho": round(float(both.corr(method="spearman").iloc[0, 1]), 3),
            "slope_sign_agreement": round(float((np.sign(both.iloc[:, 0]) == np.sign(both.iloc[:, 1])).mean()), 3),
        }
        summary["confirmed_decline_cells"] = int(result["confirmed_decline"].sum())

    summary["by_zone"] = (
        result.groupby("zone_id")
        .agg(
            cells=("s2_trend", "size"),
            significant_decline=("s2_trend", lambda s: int((s == "significant decline").sum())),
            significant_increase=("s2_trend", lambda s: int((s == "significant increase").sum())),
            endpoint_decline=("endpoint_decline_flag", "sum"),
            median_sen_slope=("s2_sen_slope", "median"),
        )
        .round(5)
        .reset_index()
        .to_dict(orient="records")
    )
    for row in summary["by_zone"]:
        row["endpoint_decline"] = int(row["endpoint_decline"])
    return result.reset_index(), summary
