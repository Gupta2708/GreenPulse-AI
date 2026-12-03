"""Tests for Part B air-quality models (synthetic, no network)."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from ml import air_models as am  # noqa: E402


def test_classification_metrics():
    y = np.array([1, 1, 0, 0])
    out = am._cls_metrics(y, np.array([0.9, 0.2, 0.8, 0.1]))
    assert out["hit_rate"] == pytest.approx(0.5) and out["false_alarm_ratio"] == pytest.approx(0.5)
    assert 0 <= out["auc"] <= 1
    persistence = am._cls_metrics(y, None, np.array([1, 1, 0, 0]))
    assert persistence["accuracy"] == 1.0 and "auc" not in persistence


def test_fire_trend_tracks_falling_fires():
    rows = []
    for i, year in enumerate(range(2018, 2027)):
        fires = 2000 - 200 * i
        for _ in range(10):
            rows.append({"year": year, "month": 10, "pm_source": "cpcb", "station": "P", "pm25": 70.0,
                         "oof_gb": 70.0, "oof_gb_fires_zero": 70.0 - fires / 100, "fires_200km": fires,
                         "fires_upwind_200km": fires / 4})
    summary, yearly = am.run_b4(pd.DataFrame(rows))
    assert len(yearly) == 9
    assert summary["trends_2018_2026"]["fires_200km"]["sen_slope_per_year"] == pytest.approx(-200)
    assert summary["spearman_fires_vs_fire_contribution"]["rho"] == pytest.approx(1.0)
    assert summary["change_2018_19_to_2025_26_pct"]["observed_pm25"] == pytest.approx(0.0)


def test_fire_counterfactual_recovers_a_planted_effect():
    rng = np.random.default_rng(0)
    n = 3000
    d = pd.DataFrame({c: rng.normal(0, 1, n) for c in am.WEATHER + am.CALENDAR + am.SITE})
    for c in am.FIRE:
        d[c] = rng.poisson(5, n).astype(float)
    d["blh_missing"] = 0
    # PM2.5 rises with upwind fires; everything else is noise
    d["pm25"] = np.exp(3.5 + 0.08 * d["fires_upwind_200km"] + rng.normal(0, 0.05, n))
    m = am._hgb().fit(d[am.DRIVERS], np.log1p(d["pm25"]))
    z = d[am.DRIVERS].copy()
    z[am.FIRE] = 0
    contribution = np.expm1(m.predict(d[am.DRIVERS])) - np.expm1(m.predict(z))
    assert contribution.mean() > 0
    true = d["pm25"] - np.exp(3.5)
    assert np.corrcoef(contribution, true)[0, 1] > 0.8
