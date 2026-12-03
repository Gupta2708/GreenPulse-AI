"""Read-only access to the offline ML phase-2 results in backend/data/ml.

The results are produced by `python -m ml run` (backend/ml). This module only reads the
saved CSV/JSON/PNG files and never trains or re-runs a model. It supplies the model cards,
headline findings and figures; app/engine.py builds the priority, zones and plans on top of it.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd

from . import config

ML_DIR = Path(os.getenv("GREENPULSE_ML_DIR", str(config.BASE_DIR / "data" / "ml")))
FIGURE_NAME = re.compile(r"^\d{2}_[a-z0-9_]+\.png$")
FIGURE_CAPTIONS = {
    "01": "Campus mean NDVI by year (Sentinel-2 vs Landsat), flagged campus-wide shifts",
    "02": "NDVI trend per 50 m cell (Sen's slope) with significant declines",
    "03": "Cells flagged as declining: endpoint method vs Mann-Kendall vs Landsat-confirmed",
    "04": "Sentinel-2 vs Landsat trend agreement per cell",
    "05": "K-Means model selection (silhouette and bootstrap stability)",
    "06": "Data-driven environmental clusters",
    "07": "Isolation Forest anomaly scores and review shortlist",
    "08": "NDVI forecast error on the 2025 test year vs baselines",
    "09": "Forecast feature importance (permutation)",
    "10": "Patiala: NDVI vs summer land surface temperature",
    "11": "Land surface temperature model vs baselines (spatial cross-validation)",
    "12": "Campus NDVI in 2024 month by month",
    "13": "SHAP explanation of the forecast model",
    "14": "SHAP explanation of the heat model",
    "15": "Cell-level priority score (AHP weighted)",
    "16": "Robustness: probability of being in the top 40",
    "17": "Optimised planting plan",
    "18": "Optimiser vs greedy and random plans by number of trees",
    "19": "SHAP explanation of the land-cover classifier (features per class)",
    "20": "Patiala, Oct–Nov 2026 (unseen season): observed PM2.5, model, model without fires, CAMS",
    "21": "Daily PM2.5 model vs baselines, burning season (each year predicted without its own data)",
    "22": "Fire contribution to burning-season PM2.5 by year, 2018–2026",
    "23": "Next-day unhealthy-air warning: hit rate and false alarms, Oct–Nov 2026",
    "24": "Fewer crop fires, less smoke? Fires vs fire contribution vs other PM2.5, 2018–2026",
}
MODEL_NAMES = {"ridge": "Ridge regression", "random_forest": "Random forest",
               "hist_gradient_boosting": "Gradient boosting", "xgboost": "XGBoost"}


def _model_name(key: Any) -> str:
    return MODEL_NAMES.get(str(key), str(key or "").replace("_", " "))


DISCLAIMER = ("Models trained offline on satellite data and validated against baselines. "
              "Planting plans are decision support for ground review, not verified planting suitability.")

_cache: dict[str, Any] = {"key": None, "summary": None, "cells": None}


def _clean(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    item = getattr(value, "item", None)  # numpy scalars
    if callable(item):
        return _clean(item())
    return value


def _key() -> tuple:
    if not ML_DIR.exists():
        return ()
    return tuple(sorted((p.name, p.stat().st_mtime_ns) for p in ML_DIR.iterdir() if p.is_file()))


def _json(name: str) -> dict[str, Any] | None:
    path = ML_DIR / name
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _csv(name: str) -> pd.DataFrame | None:
    path = ML_DIR / name
    if not path.exists():
        return None
    try:
        frame = pd.read_csv(path)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        return None
    if "cell_id" in frame.columns:
        frame["cell_id"] = frame["cell_id"].astype(str).str.strip()
    return frame


def available() -> bool:
    return (ML_DIR / "run_metadata.json").exists()


def _refresh() -> None:
    key = _key()
    if _cache["key"] != key:
        _cache.update(key=key, summary=None, cells=None)


def _r(value: Any, digits: int = 3) -> Any:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, digits) if math.isfinite(number) else None


# ---------------------------------------------------------------- model cards
def _model_cards(d: dict[str, Any]) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    trend, monthly, clusters, anomalies = d["trend"], d["monthly"], d["clusters"], d["anomalies"]
    forecast, heat, decision, landcover = d["forecast"], d["heat"], d["decision"], d["landcover"]

    if trend:
        agree = trend.get("sensor_agreement_2018_2025") or {}
        fs = (trend.get("field_significance") or {}).get("decline", {})
        cards.append({
            "id": "M1", "name": "Trend detection (annual)", "kind": "statistics",
            "method": "Mann-Kendall test + Sen's slope per 50 m cell",
            "data": f"{trend.get('cells')} cells x {len(trend.get('years', []))} Oct-Dec Sentinel-2 composites",
            "validation": "Independent Landsat trend; field significance (binomial)",
            "metrics": {
                "significant_decline_cells": (trend.get("sentinel2") or {}).get("significant decline"),
                "endpoint_method_decline_cells": trend.get("endpoint_decline_cells"),
                "confirmed_by_landsat": trend.get("confirmed_decline_cells"),
                "landsat_agreement_r": _r(agree.get("pearson_r")),
                "declines_expected_by_chance": fs.get("expected_by_chance"),
                "binomial_p": fs.get("binomial_p"),
            },
            "baseline": "2018-vs-2025 endpoint difference (simple before/after rule)",
            "verdict": "Endpoint method overstates decline; trends are real at campus level",
            "limitations": "8 annual points per cell; no single cell survives a 403-test FDR correction.",
        })
    if monthly and monthly.get("status") == "done":
        rob = monthly.get("robustness") or {}
        cards.append({
            "id": "M1b", "name": "Trend detection (monthly)", "kind": "statistics",
            "method": "Seasonal Kendall test + seasonal Sen's slope",
            "data": f"{monthly.get('cells')} cells x ~{int(monthly.get('months_per_cell_median') or 0)} months (2019-2025)",
            "validation": "Relative-to-campus and pre-2024 variants",
            "metrics": {
                "significant_decline_cells": (monthly.get("trend_counts") or {}).get("significant decline"),
                "significant_increase_cells": (monthly.get("trend_counts") or {}).get("significant increase"),
                "fdr_decline_cells": monthly.get("fdr_significant_decline"),
                "pre_2024_decline_increase": rob.get("pre_2024_only_2019_2023"),
            },
            "baseline": "Annual Mann-Kendall (M1)",
            "verdict": "Confirms annual trends; 2024 was below normal in every month",
            "limitations": "Months treated as independent; serial correlation can overstate significance.",
        })
    if clusters:
        sel = clusters.get("selected_metrics") or {}
        cards.append({
            "id": "M2", "name": "Data-driven zones", "kind": "unsupervised",
            "method": "K-Means (k chosen by silhouette + bootstrap stability), GMM cross-check",
            "data": f"{clusters.get('cells_clustered')} cells; features: {', '.join(clusters.get('features_used', []))}",
            "validation": "Silhouette, 30 bootstrap refits (ARI), GMM agreement",
            "metrics": {"k": clusters.get("selected_k"), "silhouette": _r(sel.get("silhouette")),
                        "bootstrap_ari": _r(sel.get("stability_ari")), "kmeans_vs_gmm_ari": _r(clusters.get("kmeans_vs_gmm_ari")),
                        "agreement_with_admin_zones_ari": _r(clusters.get("clusters_vs_admin_zones_ari"))},
            "baseline": "Five hand-drawn administrative zones",
            "verdict": "Stable split by trajectory (stable vs declining); does not follow the zone boundaries",
            "limitations": "Moderate structure (silhouette about 0.3).",
        })
    if anomalies:
        cards.append({
            "id": "M3", "name": "Anomaly detection", "kind": "unsupervised",
            "method": "Isolation Forest",
            "data": f"{anomalies.get('cells_scored')} cells",
            "validation": "Shortlist stability across 10 random seeds",
            "metrics": {"flagged": anomalies.get("flagged"), "shortlist": anomalies.get("shortlist_size"),
                        "seed_stability_jaccard": _r(anomalies.get("shortlist_seed_stability_jaccard_mean"))},
            "baseline": "None (review shortlist)",
            "verdict": "Stable shortlist for field or imagery review",
            "limitations": "Flags unusual cells, not confirmed problems.",
        })
    if forecast:
        for target in ("absolute", "relative"):
            res = forecast.get(target) or {}
            best = res.get("best_model_by_validation")
            if not best:
                continue
            model = (res.get("models") or {}).get(best, {})
            pers = ((res.get("baselines") or {}).get("persistence") or {}).get("test_2025", {})
            cards.append({
                "id": f"M4-{target}", "name": f"Next-season NDVI forecast ({target})", "kind": "supervised",
                "method": f"{_model_name(best)} (chosen on 2024 from ridge, random forest, gradient boosting"
                          f"{', XGBoost' if 'xgboost' in (res.get('models') or {}) else ''})",
                "data": f"{(res.get('rows') or {}).get('train_for_test')} training rows; features use years before the target only",
                "validation": "Untouched 2025 test year; paired bootstrap CI; 150 m spatial-block holdout",
                "metrics": {"mae_2025": _r(model.get("test_2025", {}).get("mae"), 4), "r2_2025": _r(model.get("test_2025", {}).get("r2")),
                            "persistence_mae_2025": _r(pers.get("mae"), 4),
                            "skill_vs_persistence": _r(res.get("best_model_skill_vs_persistence")),
                            "mae_difference_ci95": [_r(x, 4) for x in (model.get("vs_persistence") or {}).get("ci95", [])]},
                "baseline": "Persistence (same as last year)",
                "verdict": "Beats persistence (95% CI)" if res.get("gate_passed") else "Does not beat persistence (reported as a negative result)",
                "limitations": "Only 8 annual points per cell; relies mostly on last year's NDVI.",
            })
    if heat and heat.get("status") == "done":
        city, panel = heat.get("city") or {}, (heat.get("campus_cells") or {}).get("panel_fixed_effects") or {}
        if city:
            cv = city.get("cv_spatial_block_5fold") or {}
            best = city.get("best_model")
            cards.append({
                "id": "M6", "name": "Heat-island model", "kind": "supervised",
                "method": f"{_model_name(best)} predicting summer land surface temperature",
                "data": f"{city.get('points')} Patiala points, Landsat Apr-Jun 2023-2025",
                "validation": f"5-fold spatial-block CV ({city.get('spatial_blocks')} blocks of ~1 km)",
                "metrics": {"mae_c": _r((cv.get(best) or {}).get("mae")), "r2": _r((cv.get(best) or {}).get("r2")),
                            "mean_baseline_mae_c": _r((cv.get("mean_baseline") or {}).get("mae")),
                            "ndvi_only_r2": _r((cv.get("ndvi_only_linear") or {}).get("r2")),
                            "campus_cooling_c_per_0_1_ndvi": _r(panel.get("lst_change_c_per_0_1_ndvi")),
                            "campus_cooling_ci95": [_r(x) for x in panel.get("ci95_cell_bootstrap", [])]},
                "baseline": "Mean temperature; NDVI-only linear model",
                "verdict": "Beats both baselines; greener cells are measurably cooler",
                "limitations": "Association, not a controlled experiment; thermal band is 100 m native.",
            })
    if landcover:
        if landcover.get("status") == "done":
            best = landcover.get("best_model")
            m = (landcover.get("models") or {}).get(best, {})
            ee = {row.get("model"): row for row in landcover.get("earth_engine_metrics", [])}
            dw = (ee.get("DynamicWorld_merged6") or {}).get("overall_accuracy")
            wc = (ee.get("ESA_WorldCover_merged6") or {}).get("overall_accuracy")
            gbt = (ee.get("GradientTreeBoost_merged6") or {}).get("overall_accuracy")
            ours = m.get("test_overall_accuracy_merged6")
            verdict = (f"Beats Dynamic World by {round((ours - dw) * 100)} and ESA WorldCover by {round((ours - wc) * 100)} "
                       "accuracy points on the same test points") if ours is not None and dw is not None and wc is not None else "See metrics"
            cards.append({"id": "M5", "name": "Land-cover classifier", "kind": "supervised",
                          "method": f"{_model_name(best)} on 38 Sentinel-1/2 features (seasonal, radar, texture, neighbourhood)",
                          "data": f"{landcover.get('samples')} hand-labelled points, 7 classes",
                          "validation": "Spatial-block test split (~1 km blocks) + 5-fold spatial-block CV",
                          "metrics": {"overall_accuracy": _r(m.get("test_overall_accuracy")), "kappa": _r(m.get("test_kappa")),
                                      "macro_f1": _r(m.get("test_macro_f1")),
                                      "accuracy_6_class": _r(ours), "earth_engine_gbt_6_class": _r(gbt),
                                      "dynamic_world_6_class": _r(dw), "esa_worldcover_6_class": _r(wc),
                                      "spatial_cv_accuracy": _r(m.get("spatial_block_cv_accuracy_mean"))},
                          "baseline": "Dynamic World / ESA WorldCover (road merged into built)", "verdict": verdict,
                          "limitations": "Labels from imagery interpretation by one person; roads and roofs are the hardest pair at 10 m."})
        else:
            cards.append({"id": "M5", "name": "Land-cover classifier", "kind": "supervised", "status": "waiting for labelled points",
                          "method": "Random forest / gradient boosting on Sentinel-1/2 features", "data": "Earth Engine script gee/01",
                          "validation": "Spatial-block test split vs Dynamic World and ESA WorldCover", "metrics": {},
                          "baseline": "Dynamic World / ESA WorldCover", "verdict": "Not run yet", "limitations": ""})
    if decision and decision.get("status") == "done":
        ahp, rob, plan = decision.get("ahp") or {}, decision.get("robustness") or {}, decision.get("planting") or {}
        cards.append({
            "id": "M8", "name": "Decision engine + planting optimiser", "kind": "decision science",
            "method": "AHP weights, TOPSIS cross-check, Monte Carlo robustness, mixed-integer linear programme (HiGHS)",
            "data": f"{decision.get('cells_scored')} cells; criteria: {', '.join((decision.get('criteria_used') or {}).keys())}",
            "validation": f"{rob.get('monte_carlo_runs')} weight draws; greedy and random plans",
            "metrics": {"ahp_consistency_ratio": _r(ahp.get("consistency_ratio"), 4),
                        "rank_stability_spearman": _r(rob.get("median_spearman_vs_base")),
                        "robust_top_cells": rob.get("cells_in_top_k_in_at_least_80pct_of_runs"),
                        "gain_over_greedy_pct": _r(plan.get("milp_gain_over_greedy_priority_pct"), 1),
                        "gain_over_random_pct": _r(plan.get("milp_gain_over_random_pct"), 1)},
            "baseline": "Greedy (highest priority first), random sites, equal weights, TOPSIS",
            "verdict": "Optimiser beats greedy and random plans; ranking robust to weight changes",
            "limitations": "AHP weights are a team draft until the mentor's judgements; space per cell comes from the land-cover classifier and needs ground checks.",
        })
    cards.extend(_air_cards(d.get("air")))
    return cards


def _mae(block: dict[str, Any], key: str, part: str = "all") -> Any:
    return _r(((block.get(key) or {}).get(part) or {}).get("mae"), 1)


def _air_cards(air: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Part B (air quality) cards, read from air_summary.json (ml/air_models.py)."""
    if not air or air.get("status") != "done":
        return []
    b1, b2, b3, b4 = (air.get(k) or {} for k in ("b1_drivers", "b2_warning", "b3_trees", "b4_fire_trend"))
    cards: list[dict[str, Any]] = []
    if b1:
        data, loyo, hold = b1.get("data") or {}, b1.get("leave_one_year_out") or {}, b1.get("holdout_2026") or {}
        fire, shap = b1.get("fire_contribution_oct_nov") or {}, b1.get("shap_groups_burn_season") or {}
        years, sources = data.get("years") or [], data.get("rows_by_source") or {}
        span = f"{years[0]}-{years[-1]}" if len(years) == 2 else ""
        cards.append({
            "id": "B1", "name": "What drives daily PM2.5", "kind": "supervised",
            "method": "Gradient boosting on fires, weather and calendar; fire share = same days predicted with fire features set to zero; SHAP by group",
            "data": f"{data.get('station_days')} station-days at {data.get('stations')} monitors, {span} "
                    f"(CPCB {sources.get('cpcb')}, OpenAQ {sources.get('openaq')})",
            "validation": "Leave one whole year out; unseen Oct-Nov 2026 season (trained on 2018-2025); leave stations out",
            "metrics": {"mae_ugm3": _mae(loyo, "gradient_boosting"),
                        "r2": _r(((loyo.get("gradient_boosting") or {}).get("all") or {}).get("r2"), 2),
                        "station_month_average_mae": _mae(loyo, "station_month_climatology"),
                        "ridge_mae": _mae(loyo, "linear_ridge"), "cams_mae": _mae(loyo, "cams_global_model"),
                        "oct_nov_mae": _mae(loyo, "gradient_boosting", "burn_season"),
                        "oct_nov_average_mae": _mae(loyo, "station_month_climatology", "burn_season"),
                        "unseen_2026_mae": _mae(hold, "gradient_boosting"),
                        "unseen_2026_average_mae": _mae(hold, "station_month_climatology"),
                        "fire_share_oct_nov": _r(fire.get("share_of_predicted_pm25"), 3),
                        "fire_ugm3_oct_nov": _r(fire.get("mean_ugm3_all_stations"), 1),
                        "shap_weather": _r(shap.get("weather")), "shap_fires": _r(shap.get("fires"))},
            "baseline": "Station-month average, linear model (ridge), CAMS global model",
            "verdict": f"Beats every baseline; beats the average in {b1.get('years_where_model_beats_climatology')} burning seasons",
            "limitations": "Fire features do not improve day-to-day accuracy over weather and season; the fire share is the model's attribution, not causal proof.",
        })
    if b2:
        loyo, hold = b2.get("leave_one_year_out") or {}, b2.get("holdout_2026") or {}
        gb, pers, cams = (loyo.get(k) or {} for k in ("gradient_boosting", "persistence_today_over_60", "cams_next_day_over_60"))
        h_gb, h_pers = hold.get("gradient_boosting") or {}, hold.get("persistence_today_over_60") or {}
        cards.append({
            "id": "B2", "name": f"Next-day unhealthy-air warning (PM2.5 > {float(b2.get('threshold_ugm3') or 60):.0f} µg/m³)", "kind": "supervised",
            "method": "Gradient-boosting classifier on today's PM2.5, fires and next-day weather",
            "data": f"{b2.get('pairs_total')} station-day pairs",
            "validation": "Leave one whole year out; unseen Oct-Nov 2026 season",
            "metrics": {"auc": _r(gb.get("auc"), 2), "f1": _r(gb.get("f1"), 2), "hit_rate": _r(gb.get("hit_rate"), 2),
                        "false_alarm_ratio": _r(gb.get("false_alarm_ratio"), 2), "persistence_f1": _r(pers.get("f1"), 2),
                        "cams_f1": _r(cams.get("f1"), 2), "cams_false_alarm_ratio": _r(cams.get("false_alarm_ratio"), 2),
                        "oct_nov_2026_hit_rate": _r(h_gb.get("hit_rate"), 2), "oct_nov_2026_f1": _r(h_gb.get("f1"), 2),
                        "oct_nov_2026_persistence_f1": _r(h_pers.get("f1"), 2)},
            "baseline": "Same as today (persistence), monthly average, CAMS next-day value",
            "verdict": "Matches 'same as today' on yes/no calls, adds a reliable probability, and beats CAMS by a wide margin",
            "limitations": b2.get("note") or "Tested with observed next-day weather; live use relies on forecasts.",
        })
    if b3:
        campus, plan = b3.get("removal_kg_per_year_campus_trees") or {}, b3.get("removal_kg_per_year_planting_plan") or {}
        cards.append({
            "id": "B3", "name": "PM2.5 removed by trees", "kind": "estimate",
            "method": (b3.get("assumptions") or {}).get("method") or "Dry deposition (velocity x concentration x leaf area)",
            "data": f"{_r(b3.get('campus_tree_canopy_ha'), 1)} ha campus canopy (land-cover classifier); "
                    f"Patiala mean PM2.5 {_r(b3.get('patiala_annual_mean_pm25_ugm3'), 1)} µg/m³",
            "validation": "Low / central / high range from published deposition velocities and leaf-area index",
            "metrics": {"campus_kg_per_year": _r(campus.get("central"), 0), "campus_low": _r(campus.get("low"), 0),
                        "campus_high": _r(campus.get("high"), 0), "plan_kg_per_year": _r(plan.get("central"), 1),
                        "plan_low": _r(plan.get("low"), 1), "plan_high": _r(plan.get("high"), 1)},
            "baseline": "None (physical estimate)",
            "verdict": b3.get("interpretation") or "Small, real co-benefit",
            "limitations": "Wide range; deposition depends on leaf area and wind, which are not measured on campus.",
        })
    if b4:
        trends, change = b4.get("trends_2018_2026") or {}, b4.get("change_2018_19_to_2025_26_pct") or {}
        cards.append({
            "id": "B4", "name": "Fewer crop fires, cleaner air? (Oct-Nov trend)", "kind": "statistics",
            "method": "Mann-Kendall test + Sen's slope on yearly Oct-Nov means; fire contribution from the B1 leave-one-year-out models",
            "data": f"{len(b4.get('yearly') or [])} burning seasons at {len(b4.get('stations') or [])} CPCB monitors",
            "validation": "Each year's fire contribution estimated without that year's data",
            "metrics": {"fires_change_pct": _r(change.get("fires_200km"), 0),
                        "fires_trend_p": _r((trends.get("fires_200km") or {}).get("mann_kendall_p"), 3),
                        "fire_contribution_change_pct": _r(change.get("fire_part"), 0),
                        "observed_pm25_change_pct": _r(change.get("observed_pm25"), 1),
                        "observed_pm25_trend_p": _r((trends.get("observed_pm25") or {}).get("mann_kendall_p"), 2),
                        "other_pm25_change_pct": _r(change.get("non_fire_pm25"), 0)},
            "baseline": "No trend",
            "verdict": "Fires fell significantly; observed Oct-Nov PM2.5 did not: fewer crop fires have not meant cleaner air",
            "limitations": b4.get("note") or "Nine seasons only, so low statistical power.",
        })
    return cards


def _headline(d: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    trend, heat, forecast, decision = d["trend"], d["heat"], d["forecast"], d["decision"]
    if trend:
        out.append({"id": "decline", "label": "Real declines vs endpoint method",
                    "value": f"{(trend.get('sentinel2') or {}).get('significant decline')} vs {trend.get('endpoint_decline_cells')}",
                    "detail": "Cells with a statistically significant NDVI decline (Mann-Kendall) vs cells flagged by the 2018-2025 difference",
                    "source": "M1 trend test"})
        agree = (trend.get("sensor_agreement_2018_2025") or {}).get("pearson_r")
        if agree is not None:
            out.append({"id": "sensors", "label": "Sentinel-2 vs Landsat trend agreement", "value": f"r = {agree:.2f}",
                        "detail": "Two independent satellites agree on per-cell trends", "source": "M1 trend test"})
    if heat and heat.get("status") == "done":
        panel = (heat.get("campus_cells") or {}).get("panel_fixed_effects") or {}
        if panel:
            lo, hi = sorted(abs(x) for x in panel.get("ci95_cell_bootstrap", [0, 0]))
            out.append({"id": "cooling", "label": "Cooling per +0.1 NDVI (campus)",
                        "value": f"{abs(panel['lst_change_c_per_0_1_ndvi']):.2f} °C",
                        "detail": f"95% CI {lo:.2f}-{hi:.2f} °C; same cell over 12 summers, weather removed by year",
                        "source": "M6 heat model"})
        city = heat.get("city") or {}
        if city:
            best = city.get("best_model")
            r2 = ((city.get("cv_spatial_block_5fold") or {}).get(best) or {}).get("r2")
            out.append({"id": "heat-model", "label": "Heat model accuracy (unseen areas)", "value": f"R² = {r2:.2f}" if r2 is not None else "n/a",
                        "detail": f"{_model_name(best)}, spatial-block cross-validation", "source": "M6 heat model"})
    if forecast:
        res = forecast.get("absolute") or {}
        skill = res.get("best_model_skill_vs_persistence")
        if skill is not None:
            out.append({"id": "forecast", "label": "Forecast skill vs 'same as last year'", "value": f"{skill * 100:+.0f}%",
                        "detail": f"{_model_name(res.get('best_model_by_validation'))} on the untouched 2025 test year",
                        "source": "M4 forecast"})
    landcover = d.get("landcover") or {}
    if landcover.get("status") == "done":
        ee = {row.get("model"): row for row in landcover.get("earth_engine_metrics", [])}
        best = (landcover.get("models") or {}).get(landcover.get("best_model"), {})
        ours, dw = best.get("test_overall_accuracy_merged6"), (ee.get("DynamicWorld_merged6") or {}).get("overall_accuracy")
        if ours is not None and dw is not None:
            out.append({"id": "landcover", "label": "Land-cover accuracy vs Dynamic World", "value": f"{ours * 100:.0f}% vs {dw * 100:.0f}%",
                        "detail": f"Own classifier vs Google Dynamic World on {landcover.get('test')} held-out labelled points (6 classes)",
                        "source": "M5 land-cover classifier"})
    if decision and decision.get("status") == "done":
        zones = decision.get("zones") or []
        if zones:
            top = zones[0]
            out.append({"id": "ranking", "label": "Top priority zone", "value": f"{top.get('zone_id')} · {top.get('zone_name')}",
                        "detail": f"Area-weighted mean cell priority {top.get('mean_cell_priority')}; {top.get('top_k_cells')} of its cells in the campus top 40",
                        "source": "M8 decision engine"})
        plan = (decision.get("planting") or {}).get("optimised_plan") or {}
        if plan:
            out.append({"id": "plan", "label": "Optimised planting plan",
                        "value": f"{plan.get('trees')} trees · {plan.get('sites')} sites",
                        "detail": f"About {abs(plan.get('mean_cooling_in_planted_cells_c', 0)):.2f} °C cooler in planted cells",
                        "source": "M8 planting optimiser"})
    return out


def _load_all() -> dict[str, Any]:
    landcover = _json("landcover_summary.json")
    return {
        "meta": _json("run_metadata.json"), "audit": _json("audit.json"), "trend": _json("trend_summary.json"),
        "clusters": _json("cluster_summary.json"), "anomalies": _json("anomaly_summary.json"),
        "forecast": _json("forecast_summary.json"), "heat": _json("heat_summary.json"),
        "monthly": _json("monthly_trend_summary.json"), "decision": _json("decision_summary.json"),
        "landcover": landcover or {"status": "waiting"},
        "air": _json("air_summary.json"),
    }


def ml_summary() -> dict[str, Any]:
    _refresh()
    if _cache["summary"] is not None:
        return _cache["summary"]
    if not available():
        payload = {"available": False, "note": "ML results not found. Run `python -m ml run` in the backend folder.",
                   "disclaimer": DISCLAIMER}
        _cache["summary"] = payload
        return payload
    d = _load_all()
    meta, decision = d["meta"] or {}, d["decision"] or {}
    planting = decision.get("planting") or {}
    curve = _csv("planting_budget_curve.csv")
    figures = list_figures()
    payload = {
        "available": True,
        "disclaimer": DISCLAIMER,
        "run": {"run_at_utc": meta.get("run_at_utc"), "modules": meta.get("modules", []), "seed": meta.get("seed"),
                "versions": meta.get("versions", {})},
        "audit": {"cells_total": ((d["audit"] or {}).get("cells") or {}).get("total"),
                  "cells_included": ((d["audit"] or {}).get("cells") or {}).get("included"),
                  "campus_shifts": ((d["audit"] or {}).get("sentinel2") or {}).get("campus_shifts", [])},
        "headline": _headline(d),
        "model_cards": _model_cards(d),
        "decision": {
            "available": decision.get("status") == "done",
            "criteria": decision.get("criteria_used", {}),
            "ahp": decision.get("ahp", {}),
            "robustness": decision.get("robustness", {}),
            "zones": decision.get("zones", []),
        },
        "planting": {
            "default_tree_budget": planting.get("tree_budget"),
            "tree_budgets": sorted(int(b) for b in curve["tree_budget"]) if curve is not None and "tree_budget" in curve else [],
            "assumptions": planting.get("assumptions", {}),
            "capacity_rule": planting.get("capacity_rule"),
            "cooling_coefficient_c_per_ndvi_unit": planting.get("cooling_coefficient_c_per_ndvi_unit"),
            "cooling_coefficient_ci95": planting.get("cooling_coefficient_ci95"),
            "cooling_coefficient_source": planting.get("cooling_coefficient_source"),
            "price_of_zone_fairness_pct": planting.get("price_of_zone_fairness_pct"),
            "caveat": planting.get("caveat"),
            "curve": curve.to_dict(orient="records") if curve is not None else [],
        },
        "figures": figures,
    }
    payload = _clean(payload)
    _cache["summary"] = payload
    return payload


def ml_cells() -> dict[str, Any]:
    _refresh()
    if _cache["cells"] is not None:
        return _cache["cells"]
    priority = _csv("cell_priority.csv")
    if priority is None:
        payload = {"available": False, "count": 0, "cells": []}
        _cache["cells"] = payload
        return payload
    out = priority[["cell_id", "zone_id", "priority_score", "priority_rank", "top_k_probability", "rank_p05", "rank_p95",
                    "confirmed_decline_flag", "capacity_trees", "planned_trees", "expected_cooling_c"]].copy()
    trends = _csv("cell_trends.csv")
    if trends is not None:
        t = trends[["cell_id", "s2_sen_slope", "s2_mk_p", "s2_trend", "ndvi_mean_2018_2025", "endpoint_change"]].copy()
        t["trend_code"] = t["s2_trend"].map({"significant decline": -1, "significant increase": 1}).fillna(0).astype(int)
        out = out.merge(t, on="cell_id", how="left")
    clusters = _csv("cell_clusters.csv")
    if clusters is not None:
        out = out.merge(clusters[["cell_id", "cluster"]], on="cell_id", how="left")
    anomalies = _csv("cell_anomalies.csv")
    if anomalies is not None:
        out = out.merge(anomalies[["cell_id", "anomaly_score", "anomaly_rank", "is_anomaly", "drivers"]], on="cell_id", how="left")
    heat = _csv("cells_heat.csv")
    if heat is not None:
        out = out.merge(heat[["cell_id", "lst_mean", "lst_sen_slope_c_per_year"]], on="cell_id", how="left")
    monthly = _csv("cell_monthly_trends.csv")
    if monthly is not None:
        out = out.merge(monthly[["cell_id", "seasonal_sen_slope", "trend"]].rename(columns={"trend": "monthly_trend"}),
                        on="cell_id", how="left")
    out = out.rename(columns={c: f"ml_{c}" for c in out.columns if c not in ("cell_id", "zone_id")})
    records = [_clean({k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in row.items()})
               for row in out.to_dict(orient="records")]
    profiles = _csv("cluster_profiles.csv")
    payload = {
        "available": True,
        "count": len(records),
        "cluster_labels": ({str(int(r["cluster"])): r.get("description") for r in profiles.to_dict(orient="records")}
                           if profiles is not None and "cluster" in profiles else {}),
        "cells": records,
        "disclaimer": DISCLAIMER,
    }
    _cache["cells"] = payload
    return payload


def ml_cell(cell_id: str) -> dict[str, Any] | None:
    for row in ml_cells().get("cells", []):
        if row.get("cell_id") == cell_id:
            return row
    return None


def ml_plan(tree_budget: int) -> dict[str, Any] | None:
    plans, curve = _csv("planting_plans_by_budget.csv"), _csv("planting_budget_curve.csv")
    if plans is None or curve is None or "tree_budget" not in curve:
        return None
    row = curve[curve["tree_budget"] == tree_budget]
    if row.empty:
        return None
    cells = plans[plans["tree_budget"] == tree_budget]
    priority = _csv("cell_priority.csv")
    if priority is not None:
        cells = cells.merge(priority[["cell_id", "zone_id", "priority_score", "priority_rank", "top_k_probability"]],
                            on="cell_id", how="left")
    by_zone = cells.groupby("zone_id")["planned_trees"].sum().astype(int).to_dict() if "zone_id" in cells else {}
    return _clean({
        "tree_budget": tree_budget,
        "metrics": row.iloc[0].to_dict(),
        "trees_by_zone": by_zone,
        "sites": cells.sort_values("priority_rank" if "priority_rank" in cells else "cell_id").to_dict(orient="records"),
        "disclaimer": DISCLAIMER,
    })


def list_figures() -> list[dict[str, str]]:
    folder = ML_DIR / "figures"
    if not folder.exists():
        return []
    named = {"13_forecast_shap_absolute.png": "SHAP explanation of the forecast model (absolute NDVI)",
             "13_forecast_shap_relative.png": "SHAP explanation of the forecast model (NDVI relative to campus)"}
    return [{"name": p.name, "caption": named.get(p.name) or FIGURE_CAPTIONS.get(p.name[:2], p.stem.replace("_", " "))}
            for p in sorted(folder.glob("*.png")) if FIGURE_NAME.match(p.name)]


def figure_path(name: str) -> Path | None:
    if not FIGURE_NAME.match(name or ""):
        return None
    path = (ML_DIR / "figures" / name).resolve()
    try:
        path.relative_to((ML_DIR / "figures").resolve())
    except ValueError:
        return None
    return path if path.is_file() else None
