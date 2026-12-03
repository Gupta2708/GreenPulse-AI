"""Tests for the read-only ML results API (/api/ml/*) and the model / cell / plan Copilot tools."""

import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import ml_results
from app.ai.tools import AnalysisSnapshot, TOOLS, run_tool
from app.main import app


@pytest.fixture()
def ml_dir(tmp_path, monkeypatch):
    """A minimal, self-consistent set of ML outputs."""
    d = tmp_path / "ml"
    (d / "figures").mkdir(parents=True)
    (d / "run_metadata.json").write_text(json.dumps({"run_at_utc": "2026-11-30T00:00:00+00:00", "modules": ["M1 trends"], "seed": 42}))
    (d / "trend_summary.json").write_text(json.dumps({
        "cells": 2, "years": [2018, 2025], "sentinel2": {"significant decline": 1}, "endpoint_decline_cells": 2,
        "confirmed_decline_cells": 1, "sensor_agreement_2018_2025": {"pearson_r": 0.84},
        "field_significance": {"decline": {"expected_by_chance": 0.05, "binomial_p": 0.01}}}))
    (d / "decision_summary.json").write_text(json.dumps({
        "status": "done", "cells_scored": 2, "criteria_used": {"heat": "x"},
        "ahp": {"weights": {"heat": 0.4, "vegetation_deficit": 0.3, "confirmed_decline": 0.2, "built_up": 0.1}, "consistency_ratio": 0.0},
        "robustness": {"monte_carlo_runs": 10, "median_spearman_vs_base": 1.0, "top_k": 1},
        "zones": [{"zone_id": "Z01", "zone_name": "North", "mean_cell_priority": 80.0, "top_k_cells": 1, "rank": 1}],
        "planting": {"tree_budget": 10, "optimised_plan": {"trees": 10, "sites": 1, "mean_cooling_in_planted_cells_c": -0.2},
                     "milp_gain_over_greedy_priority_pct": 5.0, "milp_gain_over_random_pct": 100.0}}))
    pd.DataFrame({"cell_id": ["C_1,1", "C_2,1"], "zone_id": ["Z01", "Z02"], "zone_name": ["North", "South"], "cell_area_m2": [2500.0, 2500.0],
                  "heat_raw": [43.0, 40.0], "vegetation_deficit_raw": [0.7, 0.5], "confirmed_decline_raw": [0.02, 0.0], "built_up_raw": [0.1, -0.1],
                  "heat_score": [80.0, 20.0], "vegetation_deficit_score": [80.0, 20.0], "confirmed_decline_score": [80.0, 20.0], "built_up_score": [80.0, 20.0],
                  "priority_score": [80.0, 20.0], "priority_rank": [1, 2],
                  "top_k_probability": [1.0, 0.0], "rank_p05": [1, 2], "rank_p95": [1, 2], "confirmed_decline_flag": [True, False],
                  "capacity_trees": [10, 10], "planned_trees": [10, 0], "expected_cooling_c": [-0.2, 0.0]}).to_csv(d / "cell_priority.csv", index=False)
    pd.DataFrame({"cell_id": ["C_1,1", "C_2,1"], "s2_sen_slope": [-0.02, 0.0], "s2_mk_p": [0.01, 0.9],
                  "s2_trend": ["significant decline", "no significant trend"], "ndvi_mean_2018_2025": [0.3, 0.5],
                  "endpoint_change": [-0.1, 0.0]}).to_csv(d / "cell_trends.csv", index=False)
    pd.DataFrame({"tree_budget": [10], "milp_status": ["optimal"], "trees": [10], "sites": [1], "milp_objective": [5.0],
                  "campus_mean_cooling_c": [-0.01], "mean_cooling_in_planted_cells_c": [-0.2],
                  "greedy_priority_objective": [4.0]}).to_csv(d / "planting_budget_curve.csv", index=False)
    pd.DataFrame({"tree_budget": [10], "cell_id": ["C_1,1"], "planned_trees": [10], "expected_cooling_c": [-0.2]}).to_csv(
        d / "planting_plans_by_budget.csv", index=False)
    (d / "figures" / "15_priority_map.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    monkeypatch.setattr(ml_results, "ML_DIR", d)
    ml_results._cache.update(key=None, summary=None, cells=None)
    return d


def test_summary_cells_plan_and_figures(ml_dir):
    client = TestClient(app)
    summary = client.get("/api/ml/summary").json()
    assert summary["available"] is True
    assert any(card["id"] == "M1" for card in summary["model_cards"])
    assert summary["planting"]["tree_budgets"] == [10]
    assert "ground review" in summary["disclaimer"] and "official" not in summary["disclaimer"]
    assert "official_vs_new" not in summary["decision"]
    assert any(item["id"] == "ranking" and item["value"] == "Z01 · North" for item in summary["headline"])

    cells = client.get("/api/ml/cells").json()
    assert cells["count"] == 2
    first = next(c for c in cells["cells"] if c["cell_id"] == "C_1,1")
    assert first["ml_priority_rank"] == 1 and first["ml_trend_code"] == -1

    assert client.get("/api/ml/cells/C_1,1").json()["ml_planned_trees"] == 10
    assert client.get("/api/ml/cells/C_9,9").status_code == 404

    plan = client.get("/api/ml/plan?trees=10").json()
    assert plan["metrics"]["trees"] == 10 and plan["trees_by_zone"] == {"Z01": 10}
    missing = client.get("/api/ml/plan?trees=7")
    assert missing.status_code == 404 and "[10]" in missing.json()["detail"]
    assert client.get("/api/ml/plan?trees=0").status_code == 422

    figure = client.get("/api/ml/figures/15_priority_map.png")
    assert figure.status_code == 200 and figure.headers["content-type"] == "image/png"
    for bad in ("..%2Frun_metadata.json", "run_metadata.json", "99_missing.png"):
        assert client.get(f"/api/ml/figures/{bad}").status_code == 404


def test_missing_results_are_reported_not_raised(tmp_path, monkeypatch):
    monkeypatch.setattr(ml_results, "ML_DIR", tmp_path / "none")
    ml_results._cache.update(key=None, summary=None, cells=None)
    client = TestClient(app)
    assert client.get("/api/ml/summary").json()["available"] is False
    assert client.get("/api/ml/cells").json()["available"] is False
    result, payload = run_tool("get_ml_results", {}, AnalysisSnapshot(environment_loader=lambda: {}))
    assert result is None and "python -m ml run" in payload["error"]


def test_ml_copilot_tools(ml_dir):
    assert {"get_ml_results", "get_cell_ml_profile", "get_planting_plan"} <= set(TOOLS)
    snapshot = AnalysisSnapshot(environment_loader=lambda: {})
    result, payload = run_tool("get_ml_results", {}, snapshot)
    assert result is not None and "validated" in payload["level"]
    result, payload = run_tool("get_cell_ml_profile", {"cell_id": "C_1,1"}, snapshot)
    assert payload["priority"]["rank"] == 1 and payload["priority"]["of_cells"] == 2
    assert abs(sum(item["points"] for item in payload["criteria"]) - 80.0) < 0.01
    assert payload["trend"]["annual_class"] == "significant decline"
    result, payload = run_tool("get_cell_ml_profile", {"cell_id": "C_9,9"}, snapshot)
    assert result is None and "not scored" in payload["error"]
    result, payload = run_tool("get_planting_plan", {}, snapshot)
    assert payload["trees"] == 10 and payload["site_count"] == 1 and payload["top_sites"][0]["cell_id"] == "C_1,1"
    result, payload = run_tool("get_planting_plan", {"trees": 7}, snapshot)
    assert result is None and "Available" in payload["error"]
