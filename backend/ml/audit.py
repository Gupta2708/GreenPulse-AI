"""M0 - data audit.

Checks the cell datasets before any model sees them and decides which cells
and cell-years are fit for analysis. Nothing here changes the raw files.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .data import CellData


def _campus_year_means(frame: pd.DataFrame, value: str, cells: set[str]) -> pd.Series:
    subset = frame[frame["cell_id"].isin(cells)]
    return subset.groupby("year")[value].mean().sort_index()


def flag_campus_shifts(year_means: pd.Series, factor: float = config.CAMPUS_SHIFT_FACTOR) -> list[dict]:
    """Flag year-on-year campus-mean changes much larger than the typical change."""
    diffs = year_means.diff().dropna()
    if diffs.empty:
        return []
    typical = float(diffs.abs().median())
    flags = []
    for year, delta in diffs.items():
        if typical > 0 and abs(delta) > factor * typical:
            flags.append({
                "year": int(year),
                "campus_mean_change": round(float(delta), 4),
                "typical_abs_change": round(typical, 4),
                "ratio": round(abs(float(delta)) / typical, 2),
            })
    return flags


def degenerate_columns(master: pd.DataFrame, columns: list[str]) -> dict[str, dict]:
    result = {}
    for column in columns:
        values = master[column].astype(float)
        at_zero = int((values == 0).sum())
        at_hundred = int((values == 100).sum())
        share = (at_zero + at_hundred) / len(values)
        result[column] = {
            "cells_at_0": at_zero,
            "cells_at_100": at_hundred,
            "share_at_extremes": round(share, 3),
            "constant": bool(values.nunique() <= 1),
            "degenerate": bool(share >= config.DEGENERATE_SHARE or values.nunique() <= 1),
        }
    return result


def redundant_pairs(frame: pd.DataFrame, columns: list[str]) -> list[dict]:
    corr = frame[columns].corr()
    pairs = []
    for i, a in enumerate(columns):
        for b in columns[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r) and abs(r) > config.REDUNDANT_CORRELATION:
                pairs.append({"a": a, "b": b, "pearson_r": round(float(r), 3)})
    return pairs


def run_audit(data: CellData) -> tuple[dict, pd.DataFrame, pd.DataFrame | None]:
    """Return (audit report, master table with inclusion flags, masked Landsat table)."""
    master = data.master.copy()
    master["is_fragment"] = master["cell_area_m2"] < config.MIN_CELL_AREA_M2
    master["included"] = ~master["is_fragment"]
    included = set(master.loc[master["included"], "cell_id"])

    s2 = data.sentinel2
    years = sorted(s2["year"].unique())
    expected = len(master) * len(years)
    report: dict = {
        "cells": {
            "total": int(len(master)),
            "fragments_below_min_area": int(master["is_fragment"].sum()),
            "included": int(master["included"].sum()),
            "min_area_m2": config.MIN_CELL_AREA_M2,
            "area_m2_quantiles": {
                q: round(float(master["cell_area_m2"].quantile(q)), 1) for q in (0.0, 0.1, 0.5, 0.9, 1.0)
            },
            "cells_per_zone_included": master[master["included"]].groupby("zone_id").size().to_dict(),
        },
        "sentinel2": {
            "years": [int(y) for y in years],
            "rows": int(len(s2)),
            "expected_rows": int(expected),
            "missing_cell_years": int(expected - len(s2)),
            "null_ndvi": int(s2["mean_ndvi"].isna().sum()),
            "season": sorted(s2["season"].dropna().unique().tolist()) if "season" in s2 else None,
            "images_per_year": s2.groupby("year")["image_count"].max().astype(int).to_dict(),
        },
    }

    s2_means = _campus_year_means(s2, "mean_ndvi", included)
    report["sentinel2"]["campus_mean_ndvi_by_year"] = {int(k): round(float(v), 4) for k, v in s2_means.items()}
    report["sentinel2"]["campus_shifts"] = flag_campus_shifts(s2_means)

    landsat_masked = None
    if data.landsat is not None:
        landsat_masked = data.landsat.copy()
        low_valid = landsat_masked["valid_fraction_landsat"].fillna(0) < config.LANDSAT_MIN_VALID_FRACTION
        null_rows = landsat_masked["mean_ndvi_landsat"].isna()
        landsat_masked.loc[low_valid, "mean_ndvi_landsat"] = np.nan
        l_means = _campus_year_means(landsat_masked, "mean_ndvi_landsat", included)
        report["landsat"] = {
            "years": [int(y) for y in sorted(landsat_masked["year"].unique())],
            "rows": int(len(landsat_masked)),
            "null_ndvi_rows": int(null_rows.sum()),
            "masked_low_valid_fraction_rows": int((low_valid & ~null_rows).sum()),
            "min_valid_fraction": config.LANDSAT_MIN_VALID_FRACTION,
            "images_per_year": landsat_masked.groupby("year")["image_count"].max().astype(int).to_dict(),
            "campus_mean_ndvi_by_year": {int(k): round(float(v), 4) for k, v in l_means.items()},
            "campus_shifts": flag_campus_shifts(l_means),
        }

    # How widespread is each flagged Sentinel-2 shift? Share of cells that moved
    # in the same direction tells us whether it is campus-wide or local.
    pivot = s2[s2["cell_id"].isin(included)].pivot(index="cell_id", columns="year", values="mean_ndvi")
    for shift in report["sentinel2"]["campus_shifts"]:
        year = shift["year"]
        if year - 1 in pivot.columns:
            delta = pivot[year] - pivot[year - 1]
            same_direction = (np.sign(delta) == np.sign(shift["campus_mean_change"])).mean()
            shift["share_of_cells_same_direction"] = round(float(same_direction), 3)
            shift["landsat_confirms"] = any(
                s["year"] == year and np.sign(s["campus_mean_change"]) == np.sign(shift["campus_mean_change"])
                for s in report.get("landsat", {}).get("campus_shifts", [])
            )

    land_cover_cols = [
        "built_up_percent", "tree_percent", "grass_percent", "bare_land_percent", "potential_plantable_percent",
    ]
    report["dynamic_world_columns"] = degenerate_columns(master[master["included"]], land_cover_cols)
    index_cols = ["mean_ndvi", "mean_ndbi", "mean_ndwi", "green_cover_percent", "built_up_percent", "tree_percent"]
    report["redundant_feature_pairs"] = redundant_pairs(master[master["included"]], index_cols)
    report["excluded_from_ml_features"] = [
        c for c, info in report["dynamic_world_columns"].items() if info["degenerate"]
    ]
    return report, master, landsat_masked
