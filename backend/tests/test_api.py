import pandas as pd

from app import config, spatial


def test_root_and_health(client):
    assert client.get("/").json()["status"] == "running"
    health = client.get("/health").json()
    assert health["ok"] is True
    assert health["required_datasets_available"] is True
    assert health["datasets"]["optional"]["cell_current"] is True


ZONE_ORDER = ["Z03", "Z05", "Z02", "Z04", "Z01"]  # area-weighted mean cell priority, final ML run (3 Dec 2026)


def test_dashboard_serves_the_decision_engine(client):
    payload = client.get("/dashboard").json()
    assert {"summary", "engine", "historical_ndvi", "recent_aqi", "spatial_analysis", "datasets", "notes"} <= payload.keys()
    assert not {"priority", "scoring", "data_issues"} & payload.keys()
    engine_block = payload["engine"]
    assert engine_block["available"] is True
    assert [zone["zone_id"] for zone in engine_block["zones"]] == ZONE_ORDER
    assert [zone["rank"] for zone in engine_block["zones"]] == [1, 2, 3, 4, 5]
    assert engine_block["zones"][0]["mean_priority"] == 50.44
    weights = engine_block["method"]["ahp"]["weights"]
    assert set(weights) == {"heat", "vegetation_deficit", "confirmed_decline", "built_up"}
    assert abs(sum(weights.values()) - 1) < 1e-3
    assert engine_block["method"]["ahp"]["consistency_ratio"] < 0.1
    assert engine_block["top_cells"][0]["priority_rank"] == 1
    assert engine_block["plan"]["default_budget"] == 200
    assert not {"stress_score", "pm_stress_source"} & payload["recent_aqi"].keys()
    assert payload["recent_aqi"]["freshness"] == "live"
    assert payload["datasets"]["sentinel2_zone_history"]["latest_year"] == 2025
    assert payload["datasets"]["sentinel2_zone_history"]["baseline_year"] == 2018
    assert payload["spatial_analysis"]["cell_count"] == 447


def test_priority_endpoints(client):
    cells = client.get("/api/priority/cells").json()
    assert cells["count"] == 403 and cells["top_k"] == 40
    first = cells["cells"][0]
    assert first["priority_rank"] == 1
    # Cell priority is the AHP-weighted sum of the four 0-100 criterion scores.
    weighted = sum(cells["weights"][key] * first[f"{key}_score"] for key in cells["criteria"])
    assert abs(weighted - first["priority_score"]) < 0.05
    one = client.get(f"/api/priority/cells/{first['cell_id']}").json()
    assert one["priority_score"] == first["priority_score"]
    assert abs(sum(item["points"] for item in one["contributions"]) - first["priority_score"]) < 0.05
    assert client.get("/api/priority/cells/C_0,0").status_code == 404

    zones = client.get("/api/priority/zones").json()
    assert [zone["zone_id"] for zone in zones["zones"]] == ZONE_ORDER
    assert sum(zone["cells"] for zone in zones["zones"]) == 403
    top = zones["zones"][0]
    assert abs(sum(item["points"] for item in top["contributions"]) - top["mean_priority"]) < 0.05
    assert sum(zone["top_k_cells"] for zone in zones["zones"]) == 40

    method = client.get("/api/method").json()
    assert [criterion["key"] for criterion in method["criteria"]] == ["heat", "vegetation_deficit", "confirmed_decline", "built_up"]
    assert method["ahp"]["judgements"]["heat vs vegetation_deficit"] == 1
    assert method["robustness"]["monte_carlo_runs"] == 2000


def test_planting_plan_endpoint(client):
    default = client.get("/api/plan").json()
    assert default["tree_budget"] == 200 and default["available_budgets"] == [50, 100, 200, 500, 1000]
    assert sum(site["planned_trees"] for site in default["sites"]) == 200
    assert sum(default["trees_by_zone"].values()) == 200
    assert client.get("/api/plan?trees=1000").json()["tree_budget"] == 1000
    missing = client.get("/api/plan?trees=7")
    assert missing.status_code == 404 and "[50, 100, 200, 500, 1000]" in missing.json()["detail"]
    assert client.get("/api/plan?trees=0").status_code == 422


def test_old_rule_based_endpoints_are_gone(client):
    assert client.get("/priority").status_code == 404
    assert client.get("/api/analysis/current").status_code == 404


def test_missing_engine_results_degrade_gracefully(client, tmp_path, monkeypatch):
    from app import ml_results

    monkeypatch.setattr(ml_results, "ML_DIR", tmp_path / "no-ml")
    assert client.get("/api/priority/zones").status_code == 503
    assert "python -m ml run" in client.get("/api/method").json()["detail"]
    dashboard = client.get("/dashboard").json()
    assert dashboard["engine"]["available"] is False
    cells = client.get("/api/spatial/cells").json()
    assert cells["count"] == 447 and cells["scored_count"] == 0
    assert client.get("/health").json()["engine_available"] is False


def test_environment_endpoints(client):
    current = client.get("/api/environment/current").json()
    assert current["data_mode"] == "modelled"
    assert current["label"].startswith("Modelled air-quality estimates near TIET campus")
    history = client.get("/api/environment/air-quality/history?hours=24").json()
    assert len(history["records"]) == 24
    assert history["freshness"] == "cached"
    assert client.get("/api/environment/air-quality/history?hours=5").status_code == 422


def test_legacy_range_endpoint_validates_dates(client):
    assert client.get("/aqi/open-meteo/recent?start_date=2026-05-30&end_date=2026-05-01").status_code == 422
    assert client.get("/aqi/open-meteo/recent?start_date=yesterday").status_code == 422


def test_spatial_cells_geojson(client):
    payload = client.get("/api/spatial/cells").json()
    assert payload["available"] is True
    assert payload["count"] == 447
    assert payload["scored_count"] == 403
    features = payload["geojson"]["features"]
    assert len(features) == 447
    first = features[0]
    assert first["geometry"]["type"] in {"Polygon", "MultiPolygon"}
    assert ".geo" not in first["properties"]
    assert "ndvi_change" in first["properties"]
    assert payload["level"] == "cell"
    scored = [f["properties"] for f in features if f["properties"]["scored"]]
    unscored = [f["properties"] for f in features if not f["properties"]["scored"]]
    assert len(unscored) == 44 and all(p["priority_score"] is None for p in unscored)
    assert min(p["priority_rank"] for p in scored) == 1


def test_invalid_cell_geometry_is_skipped(client, data_dirs):
    path = data_dirs["raw"] / config.OPTIONAL_FILES["cell_current"]
    frame = pd.read_csv(path)
    frame.loc[0, ".geo"] = '{"type":"Polygon","coordinates":[[[1,2]]]}'
    frame.loc[1, ".geo"] = "not json"
    frame.loc[2, ".geo"] = '{"type":"Polygon","coordinates":[[[76.3,95.0],[76.4,95.0],[76.4,95.1],[76.3,95.0]]]}'
    frame.loc[3, ".geo"] = '{"type":"Polygon","coordinates":[[[true,30.3],[76.4,30.3],[76.4,30.4],[true,30.3]]]}'
    frame.to_csv(path, index=False)
    spatial._feature_cache.update(key=None, payload=None)
    payload = client.get("/api/spatial/cells").json()
    assert payload["count"] == 443
    assert payload["skipped_invalid_geometry"] == 4


def test_cell_history_validation(client):
    ok = client.get("/api/spatial/cells/history", params={"cell_id": "C_12613,67168"}).json()
    assert ok["count"] == 8
    assert [row["year"] for row in ok["records"]] == sorted(row["year"] for row in ok["records"])
    assert client.get("/api/spatial/cells/history").status_code == 422
    assert client.get("/api/spatial/cells/history", params={"cell_id": "<script>"}).status_code == 422
    assert client.get("/api/spatial/cells/history", params={"zone_id": "Z01"}).json()["count"] == 888


def test_landsat_metadata(client):
    payload = client.get("/zones/landsat-history").json()
    assert payload["metadata"]["baseline_year"] == 2014
    assert payload["metadata"]["latest_year"] == 2025
    assert len(payload["records"]) == 60


def test_missing_optional_datasets_degrade_gracefully(client, data_dirs):
    for key in ["cell_current", "cell_history", "landsat_history"]:
        (data_dirs["raw"] / config.OPTIONAL_FILES[key]).unlink()
    spatial._feature_cache.update(key=None, payload=None)
    assert client.get("/api/spatial/cells").json()["available"] is False
    assert client.get("/zones/landsat-history").json()["records"] == []
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert len(dashboard.json()["engine"]["zones"]) == 5


def test_missing_required_dataset(client, data_dirs):
    (data_dirs["raw"] / config.REQUIRED_FILES["land_cover"]).unlink()
    response = client.get("/zones/land-cover")
    assert response.status_code == 404
    assert "thapar_zone_land_cover.csv" in response.json()["detail"]
    # Land cover is descriptive context only; the ranking still comes from the engine.
    zones = client.get("/api/priority/zones").json()["zones"]
    assert [zone["zone_id"] for zone in zones] == ZONE_ORDER
    assert "tree_percent" not in zones[0]["indicators"]


def test_corrupt_required_csv_returns_sanitised_error(client, data_dirs):
    (data_dirs["raw"] / config.REQUIRED_FILES["summary"]).write_bytes(b'a,b\n"unterminated,1\n')
    response = client.get("/summary")
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "could not be parsed" in detail
    assert "Traceback" not in detail and "Error tokenizing" not in detail
    dashboard = client.get("/dashboard").json()
    assert any("Campus summary" in note for note in dashboard["notes"])
    assert dashboard["engine"]["available"] is True


def test_cors_allows_only_local_frontend_origins(client):
    allowed = client.get("/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    assert "access-control-allow-credentials" not in allowed.headers
    denied = client.get("/health", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in denied.headers


def test_processed_outputs_are_written(client, data_dirs):
    client.get("/dashboard")
    processed = data_dirs["processed"]
    assert not (processed / "zone_environmental_priority.csv").exists()
    assert (processed / "dashboard_summary.json").exists()
    assert (processed / "open_meteo_last_good.json").exists()


def test_csv_with_byte_order_mark_and_padded_headers(client, data_dirs):
    path = data_dirs["raw"] / config.REQUIRED_FILES["land_cover"]
    frame = pd.read_csv(path)
    frame.columns = [f" {column} " for column in frame.columns]
    path.write_text("\ufeff" + frame.to_csv(index=False), encoding="utf-8")
    rows = client.get("/zones/land-cover").json()
    assert {row["zone_id"] for row in rows} == set(ZONE_ORDER)
    zones = client.get("/api/priority/zones").json()["zones"]
    assert all(zone["indicators"]["tree_percent"] is not None for zone in zones)


def test_empty_required_csv_returns_clear_error(client, data_dirs):
    (data_dirs["raw"] / config.REQUIRED_FILES["zone_ndvi"]).write_text("", encoding="utf-8")
    response = client.get("/zones/ndvi")
    assert response.status_code == 422
    assert "is empty" in response.json()["detail"]
    assert client.get("/dashboard").status_code == 200


def test_header_only_zone_csv_returns_empty_records(client, data_dirs):
    path = data_dirs["raw"] / config.REQUIRED_FILES["zone_ndvi"]
    path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    assert client.get("/zones/ndvi").json() == []
    assert len(client.get("/api/priority/zones").json()["zones"]) == 5


def test_infinite_year_in_history_files_does_not_break_endpoints(client, data_dirs):
    for key in ("historical_ndvi",):
        path = data_dirs["raw"] / config.REQUIRED_FILES[key]
        frame = pd.read_csv(path)
        frame.loc[0, "year"] = float("inf")
        frame.to_csv(path, index=False)
    path = data_dirs["raw"] / config.OPTIONAL_FILES["cell_history"]
    frame = pd.read_csv(path)
    frame.loc[0, "year"] = float("inf")
    frame.to_csv(path, index=False)
    spatial._feature_cache.update(key=None, payload=None)
    assert client.get("/api/priority/zones").status_code == 200
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["datasets"]["sentinel2_zone_history"]["latest_year"] == 2025
    assert client.get("/api/spatial/cells").status_code == 200
