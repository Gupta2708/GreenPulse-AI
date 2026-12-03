# GreenPulse AI MVP Project Context

GreenPulse AI is a campus-scale environmental intelligence MVP for Thapar Institute of Engineering and Technology campus in Patiala, Punjab, India.

The MVP is intentionally CSV-first. It uses exported Google Earth Engine and air-quality datasets to answer:

- Which campus zones have weaker vegetation?
- Which zones show vegetation decline over time?
- Which zones have high built-up pressure?
- Where is the campus hottest in summer, and where is vegetation really declining?
- Which 50 m cells, and which zones, should be greened first, and why?
- Where should a given number of trees go?

An early rule-based prototype score was replaced by the AHP-weighted ML engine (Dec 2026). Priority is computed per 50 m cell from four criteria (summer heat, vegetation deficit, confirmed NDVI decline, built-up index) with AHP weights; a zone's priority is the area-weighted mean of its cells. Modelled PM2.5 / PM10 near campus is shown as regional context and does not affect the priority. Part B (Dec 2026) added air-quality models trained on daily PM2.5 at Punjab reference monitors: what drives October–November PM2.5 and how much crop fires add (B1), a next-day unhealthy-air warning tested on past data (B2), PM2.5 removed by trees (B3, an estimate) and whether fewer crop fires meant cleaner air (B4). They are regional context on the Air Quality page and never change the priority.

## Study Area

Approximate coordinates used for Open-Meteo:

```text
Latitude: 30.356
Longitude: 76.367
Timezone: Asia/Kolkata
```

The campus was manually outlined in Google Earth Engine and divided into five analysis zones based on visible internal roads, campus blocks, built-up clusters, and open/green areas.

## Datasets

Required backend CSVs:

```text
thapar_campus_summary.csv
thapar_zone_ndvi_green_cover.csv
thapar_zone_land_cover.csv
thapar_historical_zone_ndvi_2018_2025.csv
```

Optional backend CSVs:

```text
thapar_landsat_historical_zone_ndvi_2014_2025.csv
openaq_location_5544_measurements.csv
```

Decision-engine outputs (written offline by `python -m ml run`, read by the API):

```text
backend/data/ml/cell_priority.csv
backend/data/ml/planting_plan.csv
backend/data/ml/planting_budget_curve.csv
backend/data/ml/decision_summary.json
```

Air-quality model data and outputs (Part B; written offline by `python -m ml.air_models`, read by the API):

```text
backend/data/raw/air/            CPCB CAAQMS, OpenAQ, NASA FIRMS, ERA5 and CAMS inputs, joined as air_dataset.csv
backend/data/ml/air_summary.json
backend/data/ml/air_pm25_holdout_2026.csv
backend/data/ml/air_warning_holdout_2026.csv
backend/data/ml/air_burn_season_by_year.csv
```

Optional frontend GeoJSON:

```text
frontend/public/thapar_zones.geojson
```

## Main Technical Decision

Use a CSV-first architecture because the current datasets are already exported from Google Earth Engine and API sources as CSV. The models are trained and validated offline (`backend/ml`); the API only reads their saved outputs, so the running dashboard never re-trains. A database is still unnecessary at campus scale.

## MVP Boundaries

In scope:

- FastAPI backend
- React dashboard
- Validated models: trend tests, clustering, anomaly detection, NDVI forecast, land-cover classifier, heat-island model
- AHP-weighted 50 m cell priority with robustness checks, and zone priority as the mean of its cells
- Planting optimiser for a given number of trees
- Historical Sentinel-2 NDVI trend and Landsat context
- Open-Meteo PM2.5 / PM10 as regional context (not a priority criterion)
- Air-quality models B1–B4 on Punjab reference monitors (regional context, not a priority criterion)
- Zone map using GeoJSON if available

Out of scope:

- Deep learning
- ESP32 sensor integration
- Drone imagery workflow
- Plant species recommendation
- PostgreSQL/PostGIS
- Authentication
- Direct GeoTIFF rendering
- Official AQI or a live air-quality forecast (the next-day warning is tested on past data only)

## Demo Story

The campus was mapped as 447 cells of 50 m (403 scored) in five analysis zones. GreenPulse AI measures summer heat, vegetation deficit, statistically confirmed NDVI decline and built-up surface for every cell, weights them with AHP, and checks that the ranking holds under 2,000 random weight draws and an independent method (TOPSIS). It shows which cells and zones to green first and why, and where a given number of trees would cool the campus most. Modelled air quality is shown as regional context only; the air-quality models show that crop fires add an estimated quarter of October–November PM2.5, yet fewer fires since 2018 have not meant cleaner air.
