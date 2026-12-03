"""Tests for M8: AHP, TOPSIS, the planting MILP and the end-to-end decision run."""

import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("scipy")

from ml import decision  # noqa: E402

CRIT = decision.CRITERIA


def _consistent_judgements(weights):
    out = {}
    for i in range(len(CRIT)):
        for j in range(i + 1, len(CRIT)):
            out[f"{CRIT[i]} vs {CRIT[j]}"] = weights[i] / weights[j]
    return out


def test_ahp_recovers_weights_of_a_consistent_matrix():
    w = np.array([0.4, 0.3, 0.2, 0.1])
    M = decision.pairwise_matrix(_consistent_judgements(w), CRIT)
    res = decision.ahp_weights(M)
    np.testing.assert_allclose(res["weights"], w, atol=1e-9)
    assert res["consistency_ratio"] == pytest.approx(0, abs=1e-9)
    assert res["consistent"]


def test_ahp_flags_inconsistent_judgements():
    j = {f"{CRIT[i]} vs {CRIT[k]}": 1 for i in range(4) for k in range(i + 1, 4)}
    j["heat vs vegetation_deficit"] = 9
    j["vegetation_deficit vs confirmed_decline"] = 9
    j["heat vs confirmed_decline"] = 1 / 9  # contradicts the two above
    res = decision.ahp_weights(decision.pairwise_matrix(j, CRIT))
    assert not res["consistent"]


def test_pairwise_matrix_requires_all_judgements():
    with pytest.raises(ValueError):
        decision.pairwise_matrix({"heat vs built_up": 3}, CRIT)


def test_topsis_dominance():
    S = np.array([[100, 100, 100, 100], [0, 0, 0, 0], [50, 50, 50, 50]], dtype=float)
    c = decision.topsis(S, np.full(4, 0.25))
    assert c[0] == pytest.approx(1.0)
    assert c[1] == pytest.approx(0.0)
    assert 0 < c[2] < 1


def _params(**over):
    p = {"min_trees_per_site": 5, "max_zone_share_of_trees": 0.5, "milp_time_limit_s": 30}
    p.update(over)
    return p


def test_milp_respects_all_constraints_and_beats_greedy():
    rng = np.random.default_rng(0)
    n = 60
    benefit = rng.uniform(0.1, 1.0, n)
    cap = rng.integers(0, 25, n)
    zones = np.array(["A", "B", "C"])[rng.integers(0, 3, n)]
    p = _params()
    budget = 150  # trees
    sol = decision.solve_plan(benefit, cap, zones, p, budget)
    t = sol["trees"]
    sites = t > 0
    assert sol["status"] == "optimal"
    assert t.sum() <= budget
    assert np.all(t <= cap)
    assert np.all(t[sites] >= p["min_trees_per_site"])
    shares = pd.Series(t, index=zones).groupby(level=0).sum() / t.sum()
    assert shares.max() <= p["max_zone_share_of_trees"] + 1e-9
    # without the zone cap the MILP is at least as good as any greedy plan
    free = decision.solve_plan(benefit, cap, zones, p, budget, zone_cap=False)
    for order in (np.argsort(-benefit), rng.permutation(n)):
        g = decision.greedy_plan(order, cap, p, budget)
        assert free["objective"] >= benefit @ g - 1e-6


def test_run_decision_end_to_end(tmp_path):
    rng = np.random.default_rng(1)
    n = 120
    ids = [f"C_{i},1" for i in range(n)]
    ndvi = rng.uniform(0.15, 0.6, n)
    pd.DataFrame({
        "cell_id": ids, "zone_id": [f"Z0{i % 3 + 1}" for i in range(n)], "zone_name": "z", "included": True,
        "cell_area_m2": 2500.0, "centroid_latitude": 30.35 + rng.normal(0, 1e-3, n),
        "centroid_longitude": 76.36 + rng.normal(0, 1e-3, n), "mean_ndbi": -ndvi / 2,
    }).to_csv(tmp_path / "cells_clean.csv", index=False)
    pd.DataFrame({"cell_id": ids, "ndvi_mean_2018_2025": ndvi, "s2_sen_slope": rng.normal(-0.002, 0.01, n),
                  "s2_trend": np.where(rng.uniform(size=n) < 0.1, "significant decline", "no significant trend")}
                 ).to_csv(tmp_path / "cell_trends.csv", index=False)
    pd.DataFrame({"cell_id": ids, "lst_mean": 45 - 10 * ndvi}).to_csv(tmp_path / "cells_heat.csv", index=False)
    cfg = decision.load_config()
    cfg["sensitivity"]["monte_carlo_runs"] = 200
    cfg["planting"]["random_baseline_runs"] = 20
    cfg["planting"]["tree_budget_curve"] = [50, 150]
    s = decision.run_decision(tmp_path, figures=False, cfg=cfg)
    assert s["status"] == "done"
    assert sum(s["ahp"]["weights"].values()) == pytest.approx(1.0)
    assert s["planting"]["optimised_plan"]["trees"] <= cfg["planting"]["tree_budget"]
    assert s["planting"]["optimised_plan"]["respects_zone_cap"]
    assert (tmp_path / "planting_plan.csv").exists()
    priority = pd.read_csv(tmp_path / "cell_priority.csv")
    # hotter, less green cells should rank higher on average
    assert priority["priority_score"].corr(priority["heat_raw"]) > 0.5
    json.loads((tmp_path / "decision_summary.json").read_text())
