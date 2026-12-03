"""Part B (air quality) - models.

Data: daily PM2.5 at 24 reference monitors around Punjab, 2018-2026 (CPCB CAAQMS files for
Patiala, Ludhiana, Khanna, Mandi Gobindgarh; OpenAQ for the other monitors), NASA FIRMS fire
detections, ERA5 weather, CAMS global-model PM2.5 (from Aug 2022).

  B1  What drives daily PM2.5: gradient boosting on fires + weather + calendar, against a
      station-month climatology, a linear model and CAMS. Main test: leave one whole year out
      (train on the other 8 years, predict every day of the held-out year). Strict forward test:
      train on 2018-2025, predict the Oct-Dec 2026 season. Also leave-stations-out. Fire
      contribution = counterfactual (same days, fire features set to zero) + SHAP by group.
  B2  Next-day "unhealthy air" warning (PM2.5 > 60 ug/m3, India's 24-hour standard) against
      persistence, climatology and CAMS; same two tests.
  B3  PM2.5 removed by campus trees and by the planting plan (dry deposition, low-high range).
  B4  Burning-season trend 2018-2026 at the four CPCB monitors: did fewer crop fires mean less
      smoke PM2.5? Yearly fire counts vs the model's fire contribution, Mann-Kendall + Sen.

Run (from backend/):  python -m ml.air_models      (needs data/raw/air/air_dataset.csv)
Outputs: data/ml/air_summary.json, air_pm25_holdout_2026.csv, air_warning_holdout_2026.csv,
air_burn_season_by_year.csv, figures 20-24.
"""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.metrics import brier_score_loss, f1_score, mean_absolute_error, r2_score, roc_auc_score
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import config
from .air_data import AIR_DIR
from .trends import mann_kendall, sen_slope

OUT = config.ML_OUTPUT_DIR
FIG = OUT / "figures"
HOLDOUT_START, HOLDOUT_END = "2026-10-01", "2026-12-31"
HOLDOUT_YEAR = 2026
BURN_MONTHS = (10, 11)
UNHEALTHY = 60.0   # India NAAQS 24-hour PM2.5 standard, ug/m3
PATIALA = "Patiala"

WEATHER = ["temp_c", "temp_range_c", "rh_pct", "wind_kmh", "wind_vector_kmh", "precip_mm",
           "blh_mean_m", "blh_night_m", "blh_missing"]
FIRE = ["fires_50km", "fires_100km", "fires_200km", "fires_upwind_200km", "fires_upwind_weighted",
        "fires_50km_prev", "fires_100km_prev", "fires_200km_prev", "fires_upwind_prev"]
CALENDAR = ["doy_sin", "doy_cos", "weekend", "diwali_window", "covid_lockdown"]
SITE = ["lat", "lon"]
DRIVERS = WEATHER + FIRE + CALENDAR + SITE
GROUPS = {"fires": FIRE, "weather": WEATHER, "season and calendar": CALENDAR, "location": SITE}

# B3 assumptions (low, central, high). Dry deposition of PM2.5 to tree canopy, with a share of
# deposited particles resuspended to the air (approach used by i-Tree / Nowak et al. 2013).
DEPOSITION_CM_S = (0.03, 0.10, 0.50)
LEAF_AREA_INDEX = (3.0, 4.0, 5.0)
RESUSPENSION = 0.5

EXCLUDE_STATIONS = ("Lahore",)   # different country/city context


def _hgb():
    return HistGradientBoostingRegressor(max_iter=500, learning_rate=0.05, max_leaf_nodes=31,
                                         min_samples_leaf=20, l2_regularization=1.0, random_state=config.SEED)


def _xgb():
    try:
        from xgboost import XGBRegressor
    except Exception:
        return None
    return XGBRegressor(n_estimators=600, max_depth=5, learning_rate=0.04, subsample=0.8, colsample_bytree=0.8,
                        random_state=config.SEED, n_jobs=-1)


def _ridge():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 11)))


def _m(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    ok = ~np.isnan(p) & ~np.isnan(y)
    if ok.sum() < 2:
        return {"mae": None, "r2": None, "n": int(ok.sum())}
    return {"mae": float(mean_absolute_error(y[ok], p[ok])), "r2": float(r2_score(y[ok], p[ok])), "n": int(ok.sum())}


def _fit_predict(model, train, test, cols):
    m = clone(model).fit(train[cols], np.log1p(train["pm25"]))
    return m, np.expm1(m.predict(test[cols]))


def load() -> pd.DataFrame:
    d = pd.read_csv(AIR_DIR / "air_dataset.csv")
    d = d[~d["station"].str.contains("|".join(EXCLUDE_STATIONS))]
    d = d[d["temp_c"].notna()].reset_index(drop=True)   # last days before ERA5 catches up
    d["date_dt"] = pd.to_datetime(d["date"])
    if "covid_lockdown" not in d:
        d["covid_lockdown"] = 0
    return d


def _station_month_clim(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    sm = train.groupby(["location_id", "month"])["pm25"].mean()
    mm = train.groupby("month")["pm25"].mean()
    return np.array([sm.get((a, b), mm.get(b, np.nan)) for a, b in zip(test["location_id"], test["month"])])


def _year_oof(d: pd.DataFrame, model, cols, fires_zero: bool = False):
    """Leave-one-year-out predictions: each calendar year is predicted by a model trained on the others."""
    pred = np.full(len(d), np.nan)
    pred0 = np.full(len(d), np.nan) if fires_zero else None
    for tr, te in LeaveOneGroupOut().split(d, groups=d["year"]):
        m = clone(model).fit(d.iloc[tr][cols], np.log1p(d.iloc[tr]["pm25"]))
        pred[te] = np.expm1(m.predict(d.iloc[te][cols]))
        if fires_zero:
            z = d.iloc[te][cols].copy()
            z[[c for c in FIRE if c in cols]] = 0
            pred0[te] = np.expm1(m.predict(z))
    return pred, pred0


# ======================================================================= B1
def run_b1(d: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    d = d.copy()
    burn_all = d["month"].isin(BURN_MONTHS)

    # ---- main test: leave one year out (every row predicted by a model that never saw its year)
    d["oof_gb"], d["oof_gb_fires_zero"] = _year_oof(d, _hgb(), DRIVERS, fires_zero=True)
    d["oof_ridge"], _ = _year_oof(d, _ridge(), DRIVERS)
    d["oof_gb_no_fire_features"], _ = _year_oof(d, _hgb(), WEATHER + CALENDAR + SITE)
    clim = np.full(len(d), np.nan)
    for tr, te in LeaveOneGroupOut().split(d, groups=d["year"]):
        clim[te] = _station_month_clim(d.iloc[tr], d.iloc[te])
    d["oof_climatology"] = clim
    cols = [("station_month_climatology", "oof_climatology"), ("cams_global_model", "pm25_cams"),
            ("linear_ridge", "oof_ridge"), ("gradient_boosting_without_fires", "oof_gb_no_fire_features"),
            ("gradient_boosting", "oof_gb")]
    year_cv = {}
    for name, col in cols:
        ok = d[col].notna()
        year_cv[name] = {"all": _m(d.pm25[ok], d[col][ok]), "burn_season": _m(d.pm25[ok & burn_all], d[col][ok & burn_all])}
    # same comparison restricted to days where CAMS exists (fair head-to-head with CAMS)
    cams_rows = d["pm25_cams"].notna() & burn_all
    head_to_head = {name: _m(d.pm25[cams_rows], d[col][cams_rows]) for name, col in cols}
    per_year = []
    for y, g in d[burn_all].groupby("year"):
        gb, cl = _m(g.pm25, g.oof_gb), _m(g.pm25, g.oof_climatology)
        per_year.append({"year": int(y), "days": int(len(g)), "mae_gradient_boosting": gb["mae"],
                         "mae_climatology": cl["mae"], "r2_gradient_boosting": gb["r2"]})
    wins = sum(1 for r in per_year if r["mae_gradient_boosting"] < r["mae_climatology"])

    bd = d[burn_all]
    contrib = bd["oof_gb"] - bd["oof_gb_fires_zero"]
    pat_b = bd[bd["station"].str.contains(PATIALA)]
    q75 = bd["fires_upwind_200km"].quantile(0.75)
    attribution = {
        "burn_days": int(len(bd)), "years": sorted(int(y) for y in bd["year"].unique()),
        "share_of_predicted_pm25": float(contrib.sum() / bd["oof_gb"].sum()),
        "mean_ugm3_all_stations": float(contrib.mean()),
        "mean_ugm3_patiala": float((pat_b["oof_gb"] - pat_b["oof_gb_fires_zero"]).mean()) if len(pat_b) else None,
        "mean_ugm3_on_smoky_days": float(contrib[bd["fires_upwind_200km"] >= q75].mean()),
        "smoky_day_definition": f"upwind fires within 200 km >= {q75:.0f} detections (top quarter of Oct-Nov days)",
        "method": "leave-one-year-out gradient-boosting predictions with observed fires minus the same with all fire features set to zero",
    }

    # ---- leave-stations-out (5 folds by monitor)
    loso = {}
    for name, model in [("gradient_boosting", _hgb()), ("linear_ridge", _ridge())]:
        preds = np.full(len(d), np.nan)
        for tr, te in GroupKFold(n_splits=5).split(d, groups=d["location_id"]):
            _, preds[te] = _fit_predict(model, d.iloc[tr], d.iloc[te], DRIVERS)
        loso[name] = _m(d["pm25"], preds)
    loso["monthly_climatology"] = _m(d["pm25"], d.groupby("month")["pm25"].transform("mean"))

    # ---- strict forward test: train 2018-2025, predict Oct-Dec 2026
    train = d[d["date"] < HOLDOUT_START]
    test = d[(d["date"] >= HOLDOUT_START) & (d["date"] <= HOLDOUT_END)].copy()
    burn = test["month"].isin(BURN_MONTHS)
    models = {"gradient_boosting": _hgb(), "linear_ridge": _ridge()}
    if _xgb() is not None:
        models["xgboost"] = _xgb()
    res, fitted = {}, {}
    test["pred_climatology"] = _station_month_clim(train, test)
    res["station_month_climatology"] = {"all": _m(test.pm25, test.pred_climatology),
                                        "burn_season": _m(test.pm25[burn], test.pred_climatology[burn])}
    cams_ok = test["pm25_cams"].notna()
    res["cams_global_model"] = {"all": _m(test.pm25[cams_ok], test.pm25_cams[cams_ok]),
                                "burn_season": _m(test.pm25[cams_ok & burn], test.pm25_cams[cams_ok & burn])}
    for name, model in models.items():
        fitted[name], test[f"pred_{name}"] = _fit_predict(model, train, test, DRIVERS)
        res[name] = {"all": _m(test.pm25, test[f"pred_{name}"]), "burn_season": _m(test.pm25[burn], test[f"pred_{name}"][burn])}
    _, test["pred_no_fire_features"] = _fit_predict(_hgb(), train, test, WEATHER + CALENDAR + SITE)
    res["gradient_boosting_without_fires"] = {"all": _m(test.pm25, test.pred_no_fire_features),
                                              "burn_season": _m(test.pm25[burn], test.pred_no_fire_features[burn])}
    zero = test[DRIVERS].copy()
    zero[FIRE] = 0
    test["pred_fires_zero"] = np.expm1(fitted["gradient_boosting"].predict(zero))
    test["fire_contribution"] = test["pred_gradient_boosting"] - test["pred_fires_zero"]
    burn_t = test[burn]
    pat = burn_t[burn_t["station"].str.contains(PATIALA)]
    smoky = burn_t[burn_t["fires_upwind_200km"] >= burn_t["fires_upwind_200km"].quantile(0.75)]
    by_month = test.groupby("month").agg(observed=("pm25", "mean"), predicted=("pred_gradient_boosting", "mean"),
                                         without_fires=("pred_fires_zero", "mean"),
                                         fire_part=("fire_contribution", "mean")).round(1)

    shap_groups = None
    try:
        import shap

        full = _hgb().fit(d[DRIVERS], np.log1p(d["pm25"]))
        sample = d.loc[burn_all, DRIVERS].sample(min(3000, int(burn_all.sum())), random_state=config.SEED)
        sv = shap.TreeExplainer(full).shap_values(sample)
        mean_abs = np.abs(sv).mean(axis=0)
        total = mean_abs.sum()
        shap_groups = {g: float(mean_abs[[DRIVERS.index(c) for c in cols_]].sum() / total) for g, cols_ in GROUPS.items()}
        fire_idx = [DRIVERS.index(c) for c in FIRE]
        shap_groups["_fire_push_log_units_mean"] = float(sv[:, fire_idx].sum(axis=1).mean())
    except Exception as exc:  # optional dependency
        shap_groups = {"note": f"SHAP not available here ({type(exc).__name__}); counterfactual used instead."}

    summary = {
        "data": {"station_days": int(len(d)), "stations": int(d["location_id"].nunique()),
                 "years": [int(d["year"].min()), int(d["year"].max())],
                 "rows_by_source": {k: int(v) for k, v in d["pm_source"].value_counts().items()} if "pm_source" in d else None,
                 "holdout_period": [HOLDOUT_START, HOLDOUT_END], "holdout_days": int(len(test)),
                 "holdout_burn_days": int(burn.sum()), "train_days_for_holdout": int(len(train)),
                 "cams_note": "CAMS archive starts Aug 2022, so CAMS is compared only on days it covers."},
        "leave_one_year_out": year_cv,
        "leave_one_year_out_vs_cams_same_days": head_to_head,
        "leave_one_year_out_burn_season_by_year": per_year,
        "years_where_model_beats_climatology": f"{wins} of {len(per_year)}",
        "fire_contribution_oct_nov": attribution,
        "leave_stations_out_5fold": loso,
        "holdout_2026": res,
        "fire_contribution_oct_nov_2026_holdout": {
            "share_of_predicted_pm25": float(burn_t["fire_contribution"].sum() / burn_t["pred_gradient_boosting"].sum()) if len(burn_t) else None,
            "mean_ugm3_all_stations": float(burn_t["fire_contribution"].mean()) if len(burn_t) else None,
            "mean_ugm3_patiala": float(pat["fire_contribution"].mean()) if len(pat) else None,
            "mean_ugm3_on_smoky_days": float(smoky["fire_contribution"].mean()) if len(smoky) else None,
        },
        "by_month_2026_holdout": by_month.reset_index().to_dict(orient="records"),
        "shap_groups_burn_season": shap_groups,
    }
    return summary, test, d


# ======================================================================= B4
def run_b4(oof: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """Burning-season (Oct-Nov) trend at the CPCB monitors, which have every year 2018-2026."""
    panel = oof[(oof.get("pm_source", "cpcb") == "cpcb") & oof["month"].isin(BURN_MONTHS)].copy()
    panel["fire_part"] = panel["oof_gb"] - panel["oof_gb_fires_zero"]
    yearly = (panel.groupby("year").agg(days=("pm25", "size"), observed_pm25=("pm25", "mean"),
                                        predicted_pm25=("oof_gb", "mean"), without_fires=("oof_gb_fires_zero", "mean"),
                                        fire_part=("fire_part", "mean"), fires_200km=("fires_200km", "mean"),
                                        fires_upwind=("fires_upwind_200km", "mean"),
                                        unhealthy_share=("pm25", lambda s: float((s > UNHEALTHY).mean())))
              .reset_index())
    yearly["non_fire_pm25"] = yearly["observed_pm25"] - yearly["fire_part"]
    trends = {}
    for col in ("fires_200km", "observed_pm25", "fire_part", "non_fire_pm25", "unhealthy_share"):
        mk = mann_kendall(yearly[col])
        slope, _ = sen_slope(yearly["year"], yearly[col])
        trends[col] = {"sen_slope_per_year": slope, "mann_kendall_p": mk["p"], "tau": mk["tau"]}
    rho_fp, p_fp = stats.spearmanr(yearly["fires_200km"], yearly["fire_part"])
    rho_fo, p_fo = stats.spearmanr(yearly["fires_200km"], yearly["observed_pm25"])
    early, late = yearly[yearly.year <= 2019], yearly[yearly.year >= 2025]

    def pct(col):
        a, b = early[col].mean(), late[col].mean()
        return float((b - a) / a * 100) if a else None

    summary = {
        "stations": sorted(panel["station"].unique().tolist()),
        "yearly": yearly.round(3).to_dict(orient="records"),
        "trends_2018_2026": trends,
        "spearman_fires_vs_fire_contribution": {"rho": float(rho_fp), "p": float(p_fp)},
        "spearman_fires_vs_observed_pm25": {"rho": float(rho_fo), "p": float(p_fo)},
        "change_2018_19_to_2025_26_pct": {c: pct(c) for c in ("fires_200km", "fire_part", "observed_pm25", "non_fire_pm25")},
        "note": "Nine seasons only, so trend p-values have low power; the year-by-year table is the main evidence. "
                "Fire contribution comes from leave-one-year-out models, so each year is estimated without its own data.",
    }
    return summary, yearly


# ======================================================================= B2
def build_pairs(d: pd.DataFrame) -> pd.DataFrame:
    weather = pd.read_csv(AIR_DIR / "weather_daily.csv")
    nxt = d[["location_id", "date", "pm25", "pm25_cams", "doy_sin", "doy_cos", "weekend", "diwali_window", "month"]].copy()
    nxt["date"] = (pd.to_datetime(nxt["date"]) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    nxt = nxt.rename(columns={c: f"{c}_next" for c in nxt.columns if c not in ("location_id", "date")})
    w = weather.copy()
    w["date"] = (pd.to_datetime(w["date"]) - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    w = w.rename(columns={c: f"{c}_next" for c in WEATHER if c in w.columns})[["location_id", "date"] + [f"{c}_next" for c in WEATHER if c in weather.columns]]
    p = d.merge(nxt, on=["location_id", "date"], how="inner").merge(w, on=["location_id", "date"], how="left")
    p["unhealthy_next"] = (p["pm25_next"] > UNHEALTHY).astype(int)
    return p


B2_FEATURES = (["pm25"] + FIRE + [f"{c}_next" for c in WEATHER] +
               ["doy_sin_next", "doy_cos_next", "weekend_next", "diwali_window_next"] + SITE)


def _cls_metrics(y, prob, label=None) -> dict:
    y = np.asarray(y)
    pred = (np.asarray(prob) >= 0.5).astype(int) if label is None else np.asarray(label)
    hits = int(((pred == 1) & (y == 1)).sum())
    out = {"accuracy": float((pred == y).mean()), "f1": float(f1_score(y, pred, zero_division=0)),
           "hit_rate": float(hits / max(1, (y == 1).sum())),
           "false_alarm_ratio": float(((pred == 1) & (y == 0)).sum() / max(1, (pred == 1).sum())), "n": int(len(y))}
    if prob is not None and len(np.unique(y)) > 1:
        out["auc"] = float(roc_auc_score(y, prob))
        out["brier"] = float(brier_score_loss(y, np.clip(prob, 0, 1)))
    return out


def _gb_cls():
    return HistGradientBoostingClassifier(max_iter=400, learning_rate=0.05, min_samples_leaf=20, random_state=config.SEED)


def run_b2(d: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    p = build_pairs(d)
    yy = p["unhealthy_next"]
    persist = (p["pm25"] > UNHEALTHY).astype(int)
    burn_p = p["month_next"].isin(BURN_MONTHS)

    # main: leave one year out
    oof = np.full(len(p), np.nan)
    oof_lr = np.full(len(p), np.nan)
    clim = np.full(len(p), np.nan)
    lr = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=2000))
    for tr, te in LeaveOneGroupOut().split(p, groups=p["year"]):
        oof[te] = clone(_gb_cls()).fit(p.iloc[tr][B2_FEATURES], yy.iloc[tr]).predict_proba(p.iloc[te][B2_FEATURES])[:, 1]
        oof_lr[te] = clone(lr).fit(p.iloc[tr][B2_FEATURES], yy.iloc[tr]).predict_proba(p.iloc[te][B2_FEATURES])[:, 1]
        cm = p.iloc[tr].groupby("month_next")["unhealthy_next"].mean()
        clim[te] = p.iloc[te]["month_next"].map(cm).fillna(yy.iloc[tr].mean()).to_numpy()
    cams_all = p["pm25_cams_next"].notna()
    year_cv = {
        "gradient_boosting": _cls_metrics(yy, oof),
        "logistic_regression": _cls_metrics(yy, oof_lr),
        "monthly_climatology": _cls_metrics(yy, clim),
        "persistence_today_over_60": _cls_metrics(yy, None, persist),
        "cams_next_day_over_60": _cls_metrics(yy[cams_all], None, (p.loc[cams_all, "pm25_cams_next"] > UNHEALTHY).astype(int)),
        "gradient_boosting_same_days_as_cams": _cls_metrics(yy[cams_all], oof[cams_all]),
        "gradient_boosting_burn_season": _cls_metrics(yy[burn_p], oof[burn_p]),
        "persistence_burn_season": _cls_metrics(yy[burn_p], None, persist[burn_p]),
    }

    # strict forward test: Oct-Dec 2026
    train = p[p["date"] < HOLDOUT_START]
    test = p[(p["date"] >= HOLDOUT_START) & (p["date"] < HOLDOUT_END)].copy()
    y = test["unhealthy_next"]
    res = {"persistence_today_over_60": _cls_metrics(y, None, (test["pm25"] > UNHEALTHY).astype(int))}
    cm = train.groupby("month_next")["unhealthy_next"].mean()
    res["monthly_climatology"] = _cls_metrics(y, test["month_next"].map(cm).fillna(train["unhealthy_next"].mean()).to_numpy())
    cams = test["pm25_cams_next"].notna()
    res["cams_next_day_over_60"] = _cls_metrics(y[cams], None, (test.loc[cams, "pm25_cams_next"] > UNHEALTHY).astype(int))
    gb = _gb_cls().fit(train[B2_FEATURES], train["unhealthy_next"])
    test["prob_gradient_boosting"] = gb.predict_proba(test[B2_FEATURES])[:, 1]
    res["gradient_boosting"] = _cls_metrics(y, test["prob_gradient_boosting"].to_numpy())
    lr_fit = clone(lr).fit(train[B2_FEATURES], train["unhealthy_next"])
    test["prob_logistic"] = lr_fit.predict_proba(test[B2_FEATURES])[:, 1]
    res["logistic_regression"] = _cls_metrics(y, test["prob_logistic"].to_numpy())

    summary = {"pairs_total": int(len(p)), "pairs_holdout": int(len(test)), "threshold_ugm3": UNHEALTHY,
               "unhealthy_share_all": float(yy.mean()), "unhealthy_share_holdout": float(y.mean()) if len(y) else None,
               "leave_one_year_out": year_cv, "holdout_2026": res,
               "note": "Trained and tested with observed next-day weather (reanalysis); live use relies on weather forecasts, so live skill is somewhat lower."}
    return summary, test


# ======================================================================= B3
def run_b3(d: pd.DataFrame) -> dict:
    cells = pd.read_csv(OUT / "cells_landcover_classifier.csv")
    canopy_m2 = float((cells["tree_pct"] / 100 * cells["cell_area_m2"]).sum())
    decision = json.loads((OUT / "decision_summary.json").read_text())
    plan = decision.get("planting", {}).get("optimised_plan", {})
    new_canopy = float(plan.get("new_canopy_m2", 0.0))
    pat = d[d["station"].str.contains(PATIALA)]
    monthly = pat.groupby("month")["pm25"].mean()
    annual_mean = float(monthly.reindex(range(1, 13)).interpolate(limit_direction="both").mean())
    seconds = 365 * 86400

    def removal(area_m2):
        out = []
        for vd, lai in zip(DEPOSITION_CM_S, LEAF_AREA_INDEX):
            flux = vd / 100 * annual_mean * 1e-9 * (1 - RESUSPENSION)   # kg per m2 of leaf per s
            out.append(flux * lai * area_m2 * seconds)
        return out

    now, added = removal(canopy_m2), removal(new_canopy)
    return {
        "campus_tree_canopy_m2": canopy_m2, "campus_tree_canopy_ha": canopy_m2 / 1e4,
        "patiala_annual_mean_pm25_ugm3": annual_mean,
        "patiala_years": [int(pat["year"].min()), int(pat["year"].max())] if len(pat) else None,
        "removal_kg_per_year_campus_trees": {"low": now[0], "central": now[1], "high": now[2]},
        "plan_new_canopy_m2": new_canopy,
        "removal_kg_per_year_planting_plan": {"low": added[0], "central": added[1], "high": added[2]},
        "assumptions": {"deposition_velocity_cm_s": DEPOSITION_CM_S, "leaf_area_index": LEAF_AREA_INDEX,
                        "resuspension_share": RESUSPENSION,
                        "method": "dry deposition: velocity x concentration x leaf area, minus resuspension (i-Tree style)"},
        "interpretation": "Trees remove a small, real amount of PM2.5; regional smoke and winter weather dominate concentrations, so greening is mainly a cooling measure with an air-quality co-benefit.",
    }


# ======================================================================= figures
def figures(b1: dict, test: pd.DataFrame, b2: dict, yearly: pd.DataFrame) -> None:
    from matplotlib.figure import Figure

    FIG.mkdir(parents=True, exist_ok=True)
    pat = test[test["station"].str.contains(PATIALA)].sort_values("date")
    if len(pat):
        fig = Figure(figsize=(9, 4.6))
        ax = fig.subplots()
        x = pd.to_datetime(pat["date"])
        ax2 = ax.twinx()
        ax2.bar(x, pat["fires_upwind_200km"], color="#f4a261", alpha=0.45, width=0.9, label="Upwind fires within 200 km")
        ax2.set_ylabel("Upwind fire detections / day")
        ax.plot(x, pat["pm25"], "k-", lw=1.8, label="Observed PM2.5 (Patiala)")
        ax.plot(x, pat["pred_gradient_boosting"], "-", color="#1f6b4a", lw=1.4, label="Our model (trained 2018-2025)")
        ax.plot(x, pat["pred_fires_zero"], "--", color="#1f6b4a", lw=1.1, label="Our model, fires set to zero")
        if pat["pm25_cams"].notna().any():
            ax.plot(x, pat["pm25_cams"], ":", color="#6a51a3", lw=1.4, label="CAMS global model")
        ax.axhline(UNHEALTHY, color="#c0504d", lw=0.8)
        ax.set_zorder(ax2.get_zorder() + 1)
        ax.patch.set_visible(False)
        ax.set(ylabel="PM2.5 (ug/m3)", title=f"Patiala, Oct-Nov 2026 (unseen season, data to {pat['date'].max()}): PM2.5 and upwind fires")
        ax.legend(fontsize=7.5, loc="upper right")
        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(FIG / "20_patiala_pm25_fires_2026.png", dpi=150)

    res = b1["leave_one_year_out_vs_cams_same_days"]
    names = [k for k in ("station_month_climatology", "cams_global_model", "linear_ridge",
                         "gradient_boosting_without_fires", "gradient_boosting") if res.get(k, {}).get("mae") is not None]
    fig = Figure(figsize=(8, 4))
    ax = fig.subplots()
    ax.barh([n.replace("_", " ") for n in names], [res[n]["mae"] for n in names],
            color=["#9e9e9e"] * 2 + ["#4f81bd"] * (len(names) - 2))
    ax.invert_yaxis()
    ax.set(xlabel="MAE (ug/m3), Oct-Nov days, each year predicted without its own data",
           title="Daily PM2.5: our model vs baselines (burning season, 2022-2026 days with CAMS)")
    fig.tight_layout()
    fig.savefig(FIG / "21_pm25_model_vs_baselines.png", dpi=150)

    if len(yearly):
        lab = yearly["year"].astype(str)
        fig = Figure(figsize=(8, 4.2))
        ax = fig.subplots()
        ax.bar(lab, yearly["without_fires"], color="#9e9e9e", label="Without fires (model)")
        ax.bar(lab, yearly["fire_part"], bottom=yearly["without_fires"], color="#f4a261", label="Fire contribution (model)")
        ax.plot(lab, yearly["observed_pm25"], "ko-", label="Observed mean")
        ax.set(ylabel="Oct-Nov mean PM2.5, 4 CPCB monitors (ug/m3)", title="How much burning-season PM2.5 came from crop fires, 2018-2026")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG / "22_fire_contribution_by_season.png", dpi=150)

        fig = Figure(figsize=(8, 4.8))
        ax = fig.subplots()
        ax2 = ax.twinx()
        ax2.bar(lab, yearly["fires_200km"], color="#f4a261", alpha=0.5, label="Fires within 200 km (mean per day)")
        ax2.set_ylabel("Fire detections within 200 km / day")
        ax.plot(lab, yearly["fire_part"], "o-", color="#c0504d", lw=1.8, label="Fire contribution to PM2.5")
        ax.plot(lab, yearly["non_fire_pm25"], "s--", color="#4f81bd", lw=1.4, label="PM2.5 from everything else")
        ax.set_zorder(ax2.get_zorder() + 1)
        ax.patch.set_visible(False)
        ax.set(ylabel="ug/m3 (Oct-Nov mean)", title="Fewer crop fires, less smoke? Oct-Nov, 4 CPCB monitors")
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=3, frameon=False)
        fig.tight_layout()
        fig.savefig(FIG / "24_fires_vs_smoke_trend.png", dpi=150)

    m = b2["holdout_2026"]
    keys = [k for k in ("persistence_today_over_60", "monthly_climatology", "cams_next_day_over_60",
                        "logistic_regression", "gradient_boosting") if k in m]
    fig = Figure(figsize=(8, 4))
    ax = fig.subplots()
    w = 0.38
    xs = np.arange(len(keys))
    ax.bar(xs - w / 2, [m[k]["hit_rate"] for k in keys], w, label="Hit rate (bad days caught)", color="#2e7d32")
    ax.bar(xs + w / 2, [m[k]["false_alarm_ratio"] for k in keys], w, label="False alarm ratio", color="#c0504d")
    ax.set_xticks(xs)
    ax.set_xticklabels([k.replace("_", " ") for k in keys], fontsize=7.5, rotation=12)
    ax.set(ylim=(0, 1), title="Next-day unhealthy-air warning (PM2.5 > 60), Oct-Nov 2026 (unseen)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "23_smoke_warning_skill.png", dpi=150)


def run() -> dict:
    d = load()
    b1, test, oof = run_b1(d)
    b4, yearly = run_b4(oof)
    b2, test2 = run_b2(d)
    b3 = run_b3(d)
    summary = {"status": "done", "b1_drivers": b1, "b2_warning": b2, "b3_trees": b3, "b4_fire_trend": b4}
    from .pipeline import _write_json

    _write_json(OUT / "air_summary.json", summary)
    keep = ["location_id", "station", "date", "month", "pm25", "pm25_cams", "fires_upwind_200km", "fires_200km",
            "pred_climatology", "pred_gradient_boosting", "pred_fires_zero", "fire_contribution"]
    test[[c for c in keep if c in test]].round(3).to_csv(OUT / "air_pm25_holdout_2026.csv", index=False)
    test2[["location_id", "station", "date", "pm25", "pm25_next", "unhealthy_next", "prob_gradient_boosting"]].round(4).to_csv(
        OUT / "air_warning_holdout_2026.csv", index=False)
    yearly.round(3).to_csv(OUT / "air_burn_season_by_year.csv", index=False)
    figures(b1, test, b2, yearly)
    return summary


def _r(x, n=1):
    return None if x is None else round(x, n)


if __name__ == "__main__":
    s = run()
    b1 = s["b1_drivers"]
    fmt = lambda r: {k: {"all_mae": _r(v["all"]["mae"]), "burn_mae": _r(v["burn_season"]["mae"]),
                         "burn_r2": _r(v["burn_season"]["r2"], 2)} for k, v in r.items()}
    print(json.dumps({"year_cv": fmt(b1["leave_one_year_out"]),
                      "vs_cams_same_days": {k: _r(v["mae"]) for k, v in b1["leave_one_year_out_vs_cams_same_days"].items()},
                      "wins": b1["years_where_model_beats_climatology"], "per_year": b1["leave_one_year_out_burn_season_by_year"],
                      "attribution": b1["fire_contribution_oct_nov"], "holdout": fmt(b1["holdout_2026"]),
                      "loso": {k: _r(v["mae"]) for k, v in b1["leave_stations_out_5fold"].items()},
                      "fires_holdout": b1["fire_contribution_oct_nov_2026_holdout"], "shap": b1["shap_groups_burn_season"],
                      "b2_year_cv": {k: {m: round(x, 3) for m, x in v.items() if isinstance(x, float)} for k, v in s["b2_warning"]["leave_one_year_out"].items()},
                      "b2_holdout": {k: {m: round(x, 3) for m, x in v.items() if isinstance(x, float)} for k, v in s["b2_warning"]["holdout_2026"].items()},
                      "b3": {k: s["b3_trees"][k] for k in ("campus_tree_canopy_ha", "patiala_annual_mean_pm25_ugm3",
                                                            "removal_kg_per_year_campus_trees", "removal_kg_per_year_planting_plan")},
                      "b4": {k: s["b4_fire_trend"][k] for k in ("yearly", "trends_2018_2026", "spearman_fires_vs_fire_contribution",
                                                                 "spearman_fires_vs_observed_pm25", "change_2018_19_to_2025_26_pct")}},
                     indent=1, default=str))
    sys.exit(0)
