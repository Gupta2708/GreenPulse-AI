"""Read-only access to the Part B air-quality results (backend/ml/air_models.py).

`python -m ml.air_models` writes air_summary.json, the Oct-Nov 2026 holdout series, the next-day
warning probabilities and the burning-season table to backend/data/ml. This module only reads those
files (cached by file time) and shapes them for the API, the Air Quality page and the Copilot.
It never trains a model. PM2.5 is regional context: it is not a priority criterion.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from . import config, ml_results

SUMMARY = "air_summary.json"
SEASON = "air_pm25_holdout_2026.csv"
WARNING = "air_warning_holdout_2026.csv"
BURN = "air_burn_season_by_year.csv"
DATASET_SUMMARY = config.RAW_DATA_DIR / "air" / "air_dataset_summary.json"
UNHEALTHY_DEFAULT = 60.0

NOT_RUN = {"status": "not_run", "note": "Air-quality results not found. Run `python -m ml.air_models` in the backend folder."}
DISCLAIMER = ("Daily PM2.5 at reference monitors in Punjab, explained with models trained offline. Fire shares are model "
              "attributions, not causal proof. PM2.5 is regional context and does not change the campus priority.")

LIMITS = [
    "Fire features do not improve day-to-day accuracy over weather and season alone; the fire share is the model's "
    "attribution (same days predicted with and without fires), not proof that fires caused a given day's PM2.5.",
    "Monitors measure regional air. The data cannot show PM2.5 differences inside the campus.",
    "The next-day warning was tested with observed next-day weather; a live warning would use weather forecasts and be "
    "somewhat less accurate.",
    "Only nine burning seasons (2018-2026), so trend tests have little statistical power; the year-by-year table is the "
    "main evidence.",
    "MODIS sees fires only at overpass times and misses small or cloud-covered fires, so fire counts are an index of "
    "burning activity and the fire share is likely a lower bound.",
    "CAMS (global model) is available only from August 2022, so CAMS comparisons use fewer days.",
]

_cache: dict[str, Any] = {"key": None, "data": {}}


def _path(name: str) -> Path:
    return ml_results.ML_DIR / name


def _key() -> tuple:
    out = []
    for name in (SUMMARY, SEASON, WARNING, BURN):
        path = _path(name)
        out.append((name, path.stat().st_mtime_ns if path.exists() else None))
    return tuple(out)


def _cached(name: str, build):
    key = _key()
    if _cache["key"] != key:
        _cache.update(key=key, data={})
    if name not in _cache["data"]:
        _cache["data"][name] = build()
    return _cache["data"][name]


def _clean(value: Any) -> Any:
    return ml_results._clean(value)  # noqa: SLF001


def _r(value: Any, digits: int = 1) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, digits) if math.isfinite(number) else None


def _summary_json() -> dict[str, Any] | None:
    path = _path(SUMMARY)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if data.get("status") == "done" else None


def _csv(name: str) -> pd.DataFrame | None:
    path = _path(name)
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError):
        return None


def available() -> bool:
    return _summary_json() is not None


def short_station(name: str) -> str:
    """'Model Town, Patiala - PPCB' -> 'Patiala'."""
    head = str(name).split(" - ")[0]
    return head.split(",")[-1].strip() or str(name)


def _dataset_meta() -> dict[str, Any]:
    try:
        return json.loads(DATASET_SUMMARY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _generated() -> str | None:
    path = _path(SUMMARY)
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()


def _metric(block: dict[str, Any] | None, *keys: str) -> Any:
    value: Any = block or {}
    for key in keys:
        value = (value or {}).get(key) if isinstance(value, dict) else None
    return value


# ------------------------------------------------------------------ section builders
def _drivers(s: dict[str, Any]) -> dict[str, Any]:
    b1 = s.get("b1_drivers") or {}
    loyo, hold = b1.get("leave_one_year_out") or {}, b1.get("holdout_2026") or {}
    fire = b1.get("fire_contribution_oct_nov") or {}
    names = [("gradient_boosting", "Gradient boosting (fires, weather, season)"),
             ("gradient_boosting_without_fires", "Gradient boosting without fire features"),
             ("linear_ridge", "Linear model (ridge)"),
             ("station_month_climatology", "Station-month average"),
             ("cams_global_model", "CAMS global model")]
    baselines = [{
        "key": key, "label": label,
        "mae_all": _r(_metric(loyo, key, "all", "mae")), "r2_all": _r(_metric(loyo, key, "all", "r2"), 2),
        "mae_oct_nov": _r(_metric(loyo, key, "burn_season", "mae")), "r2_oct_nov": _r(_metric(loyo, key, "burn_season", "r2"), 2),
        "mae_2026_unseen": _r(_metric(hold, key, "all", "mae")), "r2_2026_unseen": _r(_metric(hold, key, "all", "r2"), 2),
        "days_all": _metric(loyo, key, "all", "n"),
    } for key, label in names]
    shap = {k: _r(v, 3) for k, v in (b1.get("shap_groups_burn_season") or {}).items() if not str(k).startswith("_")}
    return {
        "data": b1.get("data") or {},
        "baselines": baselines,
        "years_model_beats_average": b1.get("years_where_model_beats_climatology"),
        "by_year": b1.get("leave_one_year_out_burn_season_by_year") or [],
        "leave_stations_out": b1.get("leave_stations_out_5fold") or {},
        "fire_contribution": {
            "share_of_oct_nov_pm25": _r(fire.get("share_of_predicted_pm25"), 3),
            "ugm3_all_stations": _r(fire.get("mean_ugm3_all_stations")),
            "ugm3_patiala": _r(fire.get("mean_ugm3_patiala")),
            "ugm3_smoky_days": _r(fire.get("mean_ugm3_on_smoky_days")),
            "smoky_day_definition": fire.get("smoky_day_definition"),
            "method": fire.get("method"),
        },
        "fire_contribution_2026": b1.get("fire_contribution_oct_nov_2026_holdout") or {},
        "by_month_2026": b1.get("by_month_2026_holdout") or [],
        "shap_groups_oct_nov": shap,
        "validation": "Leave one whole year out (train on the other years, predict every day of the held-out year); "
                      "strict forward test on the unseen Oct-Nov 2026 season; leave stations out.",
    }


def _trend(s: dict[str, Any]) -> dict[str, Any]:
    b4 = s.get("b4_fire_trend") or {}
    trends = b4.get("trends_2018_2026") or {}
    change = b4.get("change_2018_19_to_2025_26_pct") or {}
    return {
        "stations": [short_station(x) for x in b4.get("stations", [])],
        "yearly": b4.get("yearly") or [],
        "trends": trends,
        "change_pct": {k: _r(v) for k, v in change.items()},
        "spearman_fires_vs_fire_contribution": b4.get("spearman_fires_vs_fire_contribution"),
        "spearman_fires_vs_observed_pm25": b4.get("spearman_fires_vs_observed_pm25"),
        "finding": "Fewer crop fires have not meant cleaner October-November air.",
        "note": b4.get("note"),
    }


def _warning_skill(s: dict[str, Any]) -> dict[str, Any]:
    b2 = s.get("b2_warning") or {}
    loyo, hold = b2.get("leave_one_year_out") or {}, b2.get("holdout_2026") or {}

    def row(block: dict[str, Any], key: str, label: str) -> dict[str, Any]:
        m = block.get(key) or {}
        return {"key": key, "label": label, "hit_rate": _r(m.get("hit_rate"), 2), "false_alarm_ratio": _r(m.get("false_alarm_ratio"), 2),
                "f1": _r(m.get("f1"), 2), "auc": _r(m.get("auc"), 2), "days": m.get("n")}

    methods = [("gradient_boosting", "Model"), ("persistence_today_over_60", "Same as today"), ("cams_next_day_over_60", "CAMS next day")]
    return {
        "threshold_ugm3": b2.get("threshold_ugm3", UNHEALTHY_DEFAULT),
        "all_years": [row(loyo, k, label) for k, label in methods],
        "oct_nov_2026": [row(hold, k, label) for k, label in methods],
        "note": b2.get("note"),
    }


def _trees(s: dict[str, Any]) -> dict[str, Any]:
    b3 = s.get("b3_trees") or {}
    campus = b3.get("removal_kg_per_year_campus_trees") or {}
    plan = b3.get("removal_kg_per_year_planting_plan") or {}
    return {
        "campus_canopy_ha": _r(b3.get("campus_tree_canopy_ha")),
        "patiala_mean_pm25": _r(b3.get("patiala_annual_mean_pm25_ugm3")),
        "campus_kg_per_year": {k: _r(v) for k, v in campus.items()},
        "plan_new_canopy_m2": _r(b3.get("plan_new_canopy_m2"), 0),
        "plan_kg_per_year": {k: _r(v) for k, v in plan.items()},
        "assumptions": b3.get("assumptions") or {},
        "interpretation": b3.get("interpretation"),
    }


def _sources(s: dict[str, Any]) -> list[dict[str, Any]]:
    data = (s.get("b1_drivers") or {}).get("data") or {}
    by_source = data.get("rows_by_source") or {}
    years = data.get("years") or []
    meta = _dataset_meta()
    span = f"{years[0]}-{years[-1]}" if len(years) == 2 else None
    return [
        {"name": "CPCB CAAQMS", "detail": "Continuous monitors at Patiala, Ludhiana, Khanna and Mandi Gobindgarh, quality-checked hourly data",
         "station_days": by_source.get("cpcb"), "period": span},
        {"name": "OpenAQ", "detail": "Other reference monitors in Punjab, Haryana, Chandigarh and Himachal", "station_days": by_source.get("openaq"),
         "period": span},
        {"name": "NASA FIRMS (MODIS)", "detail": "Active-fire detections, counted within 50/100/200 km and upwind of each monitor",
         "detections": meta.get("fires_total_in_region"), "period": span},
        {"name": "ERA5 reanalysis", "detail": "Daily weather incl. boundary-layer height (Open-Meteo archive)", "period": span},
        {"name": "CAMS", "detail": "Global atmospheric model PM2.5, used as a baseline", "period": "Aug 2022 onwards"},
    ]


def _headline(s: dict[str, Any], drivers: dict[str, Any], trend: dict[str, Any], skill: dict[str, Any], trees: dict[str, Any]) -> list[dict[str, Any]]:
    fire = drivers["fire_contribution"]
    shap = drivers["shap_groups_oct_nov"]
    unseen = {row["key"]: row for row in drivers["baselines"]}
    model, average = unseen.get("gradient_boosting") or {}, unseen.get("station_month_climatology") or {}
    change = trend["change_pct"]
    auc = next((row["auc"] for row in skill["all_years"] if row["key"] == "gradient_boosting"), None)
    out = []
    if fire.get("share_of_oct_nov_pm25") is not None:
        out.append({"id": "fire-share", "label": "Fire share of Oct-Nov PM2.5", "value": round(fire["share_of_oct_nov_pm25"] * 100),
                    "unit": "%", "detail": f"About {fire.get('ugm3_all_stations')} µg/m³ on average; model estimate", "source": "B1"})
    if shap.get("weather") is not None:
        out.append({"id": "weather-share", "label": "Weather share (SHAP, Oct-Nov)", "value": round(shap["weather"] * 100), "unit": "%",
                    "detail": f"Fires {round((shap.get('fires') or 0) * 100)}%, season {round((shap.get('season and calendar') or 0) * 100)}%",
                    "source": "B1"})
    if model.get("mae_2026_unseen") is not None:
        out.append({"id": "unseen-season", "label": "Error on the unseen 2026 season", "value": model["mae_2026_unseen"], "unit": "µg/m³",
                    "detail": f"vs {average.get('mae_2026_unseen')} for the station-month average", "source": "B1"})
    if change.get("fires_200km") is not None:
        out.append({"id": "fires-vs-pm", "label": "Fires vs PM2.5, 2018-19 to 2025-26", "value": f"{change['fires_200km']:+.0f}% / {change.get('observed_pm25'):+.0f}%",
                    "unit": "", "detail": "Fires within 200 km vs observed Oct-Nov PM2.5", "source": "B4"})
    if auc is not None:
        out.append({"id": "warning-auc", "label": "Next-day warning (AUC)", "value": auc, "unit": "",
                    "detail": f"PM2.5 above {skill['threshold_ugm3']:.0f} µg/m³ tomorrow; each year predicted without its own data", "source": "B2"})
    central = trees["campus_kg_per_year"].get("central")
    if central is not None:
        out.append({"id": "trees", "label": "PM2.5 removed by campus trees", "value": round(central / 1000, 1), "unit": "t/yr",
                    "detail": f"Range {round(trees['campus_kg_per_year'].get('low', 0) / 1000, 1)}-{round(trees['campus_kg_per_year'].get('high', 0) / 1000, 1)} t",
                    "source": "B3"})
    return out


def summary() -> dict[str, Any]:
    def build() -> dict[str, Any]:
        s = _summary_json()
        if s is None:
            return dict(NOT_RUN)
        drivers, trend, skill, trees = _drivers(s), _trend(s), _warning_skill(s), _trees(s)
        return _clean({
            "status": "done",
            "generated_at": _generated(),
            "headline": _headline(s, drivers, trend, skill, trees),
            "drivers": drivers,
            "fire_trend": trend,
            "warning_skill": skill,
            "trees": trees,
            "limits": LIMITS,
            "sources": _sources(s),
            "priority_effect": "None: PM2.5 is regional context, not a priority criterion.",
            "disclaimer": DISCLAIMER,
        })
    return _cached("summary", build)


def stations() -> list[str]:
    frame = _csv(SEASON)
    if frame is None or "station" not in frame:
        return []
    return sorted({short_station(x) for x in frame["station"].dropna().unique()})


def season(station: str) -> dict[str, Any] | None:
    """Daily Oct-Nov 2026 (unseen season) series for one monitor; None if no station matches."""
    if not available():
        return dict(NOT_RUN)
    frame = _cached("season_frame", lambda: _csv(SEASON))
    if frame is None:
        return dict(NOT_RUN)
    needle = (station or "").strip().lower()
    names = sorted(frame["station"].dropna().unique())
    matches = [n for n in names if needle and needle in n.lower()]
    if len(matches) != 1:
        return None
    rows = frame[frame["station"] == matches[0]].sort_values("date")
    series = [{
        "date": str(r["date"]), "observed": _r(r.get("pm25")), "model": _r(r.get("pred_gradient_boosting")),
        "model_without_fires": _r(r.get("pred_fires_zero")), "cams": _r(r.get("pm25_cams")),
        "upwind_fires": _r(r.get("fires_upwind_200km"), 0), "fire_contribution": _r(r.get("fire_contribution")),
    } for r in rows.to_dict(orient="records")]
    return _clean({
        "status": "done", "station": matches[0], "station_short": short_station(matches[0]),
        "period": [series[0]["date"], series[-1]["date"]] if series else None,
        "threshold_ugm3": UNHEALTHY_DEFAULT,
        "series": series,
        "note": "Oct-Nov 2026 was never seen in training (model trained on 2018-2025). Model without fires = the same days "
                "predicted with every fire feature set to zero.",
    })


def burn_seasons() -> dict[str, Any]:
    if not available():
        return dict(NOT_RUN)
    frame = _csv(BURN)
    trend = summary()["fire_trend"]
    rows = frame.to_dict(orient="records") if frame is not None else trend["yearly"]
    return _clean({"status": "done", "stations": trend["stations"], "rows": rows, "trends": trend["trends"],
                   "change_pct": trend["change_pct"], "finding": trend["finding"], "note": trend["note"],
                   "spearman_fires_vs_fire_contribution": trend["spearman_fires_vs_fire_contribution"],
                   "spearman_fires_vs_observed_pm25": trend["spearman_fires_vs_observed_pm25"]})


def _label_date(value: str) -> str:
    try:
        d = date.fromisoformat(str(value)[:10])
    except ValueError:
        return str(value)
    return f"{d.day} {d.strftime('%b %Y')}"


def warning() -> dict[str, Any]:
    """Latest day in the dataset per CPCB monitor: probability of unhealthy air the next day (not a live forecast)."""
    if not available():
        return dict(NOT_RUN)
    frame = _csv(WARNING)
    skill = summary()["warning_skill"]
    out = []
    if frame is not None and not frame.empty:
        latest = frame.sort_values("date").groupby("station").tail(1)
        for r in latest.sort_values("station").to_dict(orient="records"):
            prob = _r(r.get("prob_gradient_boosting"), 3)
            known = r.get("pm25_next") is not None and not pd.isna(r.get("pm25_next"))
            out.append({
                "station": r["station"], "station_short": short_station(r["station"]), "date": str(r["date"]),
                "date_label": f"latest day in the dataset ({_label_date(r['date'])})",
                "pm25_today": _r(r.get("pm25")), "probability_unhealthy_next_day": prob,
                "likely_unhealthy": prob is not None and prob >= 0.5,
                "observed_next_day": _r(r.get("pm25_next")) if known else None,
                "observed_unhealthy_next_day": bool(r.get("unhealthy_next")) if known else None,
            })
    return _clean({"status": "done", "threshold_ugm3": skill["threshold_ugm3"], "stations": out, "skill": skill,
                   "note": "Not a live forecast: these are the model's probabilities for the day after the latest day in the data. "
                           + (skill.get("note") or "")})
