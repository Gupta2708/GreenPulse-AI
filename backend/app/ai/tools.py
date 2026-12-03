"""Read-only, allowlisted GreenPulse data tools that Gemini may ask the server to run.

Every tool reads through the existing services (the decision engine in app/engine.py, cached
modelled air quality, spatial cells, history CSVs). None writes files, runs shell commands, queries
arbitrary URLs or reads arbitrary paths. Each returns a bounded payload for the model plus
evidence, KPI facts and an optional visual for the UI, built here from server data rather than
from model text.
"""

import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .. import air, config, engine, ml_results
from ..data_loader import first_row_from_df, load_optional_dataset, load_required_dataset, records_from_df, zone_key
from ..external_apis import get_environment_data
from ..spatial import cell_feature_collection, cell_history_records, spatial_summary
from .methodology import search_methodology

MAX_PAYLOAD_CHARS = 14_000
# Same thresholds as frontend/src/lib/analysis.js STABLE_THRESHOLDS.
STABLE_THRESHOLDS = {"mean_ndvi": 0.01, "green_cover_percent": 1.0}
SENTINEL_LABEL = "Sentinel-2 seasonal composite"
LANDSAT_LABEL = "Landsat annual composite (secondary context)"
ENGINE_SOURCE = "GreenPulse decision engine (AHP-weighted, backend/data/ml)"
LIMITATIONS = [
    "Priority ranks 403 scored 50 m cells (fragments under 1,000 m² are excluded); a zone's priority is the area-weighted mean of its cells.",
    "AHP weights come from a team draft of pairwise judgements until the mentor's judgements are entered; the robustness test shows how much the ranking depends on them.",
    "Expected cooling is an association measured from satellite data (land surface temperature vs NDVI), not a controlled experiment.",
    "Planting plans are decision support for ground review, not verified planting sites; no species module or drone validation exists.",
    "Land surface temperature has 100 m native resolution, so heat is smoothed at 50 m.",
    "NDVI green-cover thresholds are project-calibrated, not universal ecological classes.",
    "Dynamic World land cover is a supporting ~10 m indicator, not building-level ground truth.",
    "PM2.5/PM10 'now' values are Open-Meteo/CAMS modelled regional estimates near one coordinate, not campus sensor readings; they do not affect priority.",
    "The air-quality models (B1-B4) use daily PM2.5 at reference monitors in Punjab; fire shares are model attributions, not causal proof, and the next-day warning is tested on past data, not a live forecast.",
    "PM2.5 removed by trees is a dry-deposition estimate with a wide low-high range, not a measurement.",
    "Sentinel-2 (seasonal) and Landsat (annual) are different sensors and are never merged.",
    "No causal link between vegetation change and campus air quality is claimed or tested.",
]
CRITERION_LABELS = {criterion["key"]: criterion["label"] for criterion in engine.CRITERIA}


class ToolInputError(ValueError):
    """Unknown or invalid arguments. The message is safe to return to the model."""


def _num(value: Any, digits: int) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, digits) if math.isfinite(number) else None


def _fmt(value: Any, digits: int, suffix: str = "", signed: bool = False) -> str:
    number = _num(value, digits)
    if number is None:
        return "N/A"
    text = f"{number:+.{digits}f}" if signed else f"{number:.{digits}f}"
    return f"{text}{suffix}"


@dataclass
class ToolResult:
    payload: dict[str, Any]
    evidence: list[dict[str, Any]] = field(default_factory=list)
    facts: list[dict[str, Any]] = field(default_factory=list)
    visual: dict[str, Any] | None = None


def _engine_unavailable() -> "ToolInputError":
    return ToolInputError("Decision-engine results are not available. They are produced offline by `python -m ml run` in the backend folder.")


class AnalysisSnapshot:
    """Loads data at most once per chat request so every tool sees the same values."""

    def __init__(self, environment_loader: Callable[[], dict[str, Any]] | None = None):
        self._environment_loader = environment_loader or (lambda: get_environment_data(history_hours=168))
        self._environment: dict[str, Any] | None = None
        self._zone_names: dict[str, str] | None = None
        self._cells: dict[str, dict[str, Any]] | None = None
        self.scenario_weights: dict[str, float] | None = None

    def environment(self) -> dict[str, Any]:
        if self._environment is None:
            self._environment = self._environment_loader()
        return self._environment

    def zones(self) -> list[dict[str, Any]]:
        if not engine.available():
            raise _engine_unavailable()
        return engine.zones()

    def zone_names(self) -> dict[str, str]:
        """Zone IDs and names (engine zones, else the zone dataset), without fetching air quality."""
        if self._zone_names is None:
            names: dict[str, str] = {}
            if engine.available():
                names = {row["zone_id"]: row.get("zone_name") or row["zone_id"] for row in engine.zones()}
            else:
                for record in load_required_dataset("zone_ndvi").to_dict(orient="records"):
                    key = zone_key(record.get("zone_id"))
                    if key:
                        name = record.get("zone_name")
                        names[key] = name if isinstance(name, str) and name.strip() else key
            self._zone_names = names
        return self._zone_names

    def resolve_zone(self, value: Any) -> str:
        key = zone_key(value)
        if key and key in self.zone_names():
            return key
        if isinstance(value, str):
            lowered = value.strip().lower()
            for zone_id, name in self.zone_names().items():
                if name.lower() == lowered:
                    return zone_id
        raise ToolInputError(f"Unknown zone '{str(value)[:32]}'. Valid zone IDs: {', '.join(sorted(self.zone_names()))}.")

    def zone(self, zone_id: str) -> dict[str, Any]:
        resolved = self.resolve_zone(zone_id)
        for row in self.zones():
            if row["zone_id"] == resolved:
                return row
        raise ToolInputError(f"Zone {resolved} has no scored cells.")

    def cells(self) -> dict[str, dict[str, Any]]:
        if self._cells is None:
            payload = cell_feature_collection()
            features = payload.get("geojson", {}).get("features", []) if payload.get("available") else []
            self._cells = {str(feature["properties"].get("cell_id")): feature["properties"] for feature in features}
        return self._cells


# ---------------------------------------------------------------- argument models


class NoArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ZoneArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zone_id: str = Field(min_length=1, max_length=40)


class CompareArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zone_ids: list[str] = Field(min_length=2, max_length=3)

    @field_validator("zone_ids")
    @classmethod
    def _bounded(cls, values: list[str]) -> list[str]:
        if any(not isinstance(value, str) or not value.strip() or len(value) > 40 for value in values):
            raise ValueError("zone IDs must be short non-empty strings")
        return values


class HistoryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: str = Field(default="sentinel2", pattern=r"^(sentinel2|landsat)$")
    unit: str = Field(default="zone", pattern=r"^(zone|cell)$")
    zone_id: str | None = Field(default=None, max_length=40)
    cell_id: str | None = Field(default=None, max_length=64)


class CellArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cell_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_,.\-]+$")


class ScenarioArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heat: float | None = Field(default=None, ge=0, le=100)
    vegetation_deficit: float | None = Field(default=None, ge=0, le=100)
    confirmed_decline: float | None = Field(default=None, ge=0, le=100)
    built_up: float | None = Field(default=None, ge=0, le=100)


class PlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trees: int | None = Field(default=None, ge=1, le=100_000)


class StationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    station: str | None = Field(default=None, max_length=40, pattern=r"^[A-Za-z .\-]+$")


class MethodologyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=200)


# ---------------------------------------------------------------- tool implementations


def _engine_evidence(detail: str = "AHP weights, zone = area-weighted mean of cell priority") -> dict[str, Any]:
    run_at = (ml_results._json("run_metadata.json") or {}).get("run_at_utc")  # noqa: SLF001
    return {"id": "priority-ranking", "label": "Priority ranking (decision engine)", "source": ENGINE_SOURCE,
            "detail": detail, "as_of": run_at}


def _weights_text() -> str:
    return ", ".join(f"{CRITERION_LABELS[key]} {round(value * 100, 1)}%" for key, value in engine.weights().items())


def _drivers_text(keys: list[str]) -> str:
    return " + ".join(CRITERION_LABELS.get(key, key) for key in keys)


def campus_overview(snapshot: AnalysisSnapshot, _: NoArgs) -> ToolResult:
    summary = first_row_from_df(load_required_dataset("summary"))
    spatial = spatial_summary()
    zones = snapshot.zone_names()
    campus = {
        "study_area": summary.get("study_area"),
        "total_area_hectares": _num(summary.get("total_area_hectares"), 2),
        "green_cover_percent": _num(summary.get("green_cover_percent"), 2),
        "average_ndvi": _num(summary.get("average_ndvi"), 4),
        "dense_vegetation_percent": _num(summary.get("dense_vegetation_percent"), 2),
        "moderate_vegetation_percent": _num(summary.get("moderate_vegetation_percent"), 2),
        "low_vegetation_percent": _num(summary.get("low_vegetation_percent"), 2),
    }
    scored = len(engine.cells()) if engine.available() else None
    payload = {
        "source": "thapar_campus_summary.csv (Google Earth Engine, Sentinel-2 current composite) and the 50 m grid summary",
        "campus": campus,
        "analysis_zones": {"count": len(zones), "zones": [{"zone_id": key, "zone_name": name} for key, name in sorted(zones.items())]},
        "spatial_grid": {
            "usable_cells": spatial.get("cell_count"),
            "scored_cells": scored,
            "grid_resolution_m": spatial.get("grid_resolution_m"),
            "history_years": spatial.get("years"),
            "history_season": spatial.get("season"),
        },
        "notes": ["Green cover uses a project-calibrated NDVI threshold.", "Location: TIET campus, Patiala, Punjab, India.",
                  "Grid fragments under 1,000 m² are mapped but not scored by the decision engine."],
    }
    facts = [
        {"label": "Campus area", "value": _fmt(campus["total_area_hectares"], 1), "unit": "ha", "source": "Campus summary"},
        {"label": "Green cover", "value": _fmt(campus["green_cover_percent"], 1, "%"), "unit": "", "source": "Sentinel-2 current composite"},
        {"label": "Average NDVI", "value": _fmt(campus["average_ndvi"], 3), "unit": "", "source": "Sentinel-2 current composite"},
        {"label": "Analysis zones", "value": str(len(zones)), "unit": "", "source": "Zone dataset"},
        {"label": "Scored 50 m cells", "value": str(scored or "N/A"), "unit": "", "source": "Decision engine"},
    ]
    evidence = [{
        "id": "campus-summary", "label": "Campus summary",
        "source": "thapar_campus_summary.csv · Google Earth Engine", "detail": "Area, green cover, NDVI, vegetation classes",
        "as_of": None,
    }]
    return ToolResult(payload, evidence, facts)


def zone_rankings(snapshot: AnalysisSnapshot, _: NoArgs) -> ToolResult:
    rows = snapshot.zones()
    k = engine.top_k()
    zones = [{
        "rank": row["rank"], "zone_id": row["zone_id"], "zone_name": row["zone_name"],
        "mean_priority": row["mean_priority"], "criteria_mean_scores": row["criteria"],
        f"cells_in_campus_top_{k}": row["top_k_cells"], "scored_cells": row["cells"],
        "main_drivers": [CRITERION_LABELS[key] for key in row["drivers"]],
        "trees_in_default_plan": row["planned_trees_default_plan"],
    } for row in rows]
    payload = {
        "source": ENGINE_SOURCE,
        "method": f"{engine.ZONE_RULE}. Cell priority = AHP-weighted sum of four 0-100 criteria ({_weights_text()}).",
        "zones": zones,
        "top_cells": engine.top_cells(5),
        "notes": [f"Top {k} = the {k} highest-priority cells campus-wide.", "Criteria scores are area-weighted means over the zone's cells.",
                  "Modelled PM2.5/PM10 does not affect priority."],
    }
    top = rows[0] if rows else None
    facts = []
    if top:
        facts.append({"label": f"Top priority · {top['zone_id']}", "value": _fmt(top["mean_priority"], 2), "unit": "/100",
                      "detail": f"{top['zone_name']} · {top['top_k_cells']} cells in the top {k}", "source": "Decision engine"})
        facts.append({"label": "Main drivers", "value": _drivers_text(top["drivers"]), "unit": "", "source": "AHP contributions"})
    visual = {
        "type": "table",
        "title": "Zone priority ranking",
        "columns": ["Rank", "Zone", "Mean priority", f"Top-{k} cells", "Main drivers"],
        "rows": [[str(row["rank"]), f"{row['zone_id']} · {row['zone_name']}", _fmt(row["mean_priority"], 2), str(row["top_k_cells"]),
                  _drivers_text(row["drivers"])] for row in rows],
        "source": "Decision engine",
    }
    return ToolResult(payload, [_engine_evidence()], facts, visual)


def zone_details(snapshot: AnalysisSnapshot, args: ZoneArgs) -> ToolResult:
    row = snapshot.zone(args.zone_id)
    k = engine.top_k()
    indicators = row.get("indicators") or {}
    payload = {
        "zone_id": row["zone_id"],
        "zone_name": row["zone_name"],
        "priority": {
            "rank": row["rank"], "of_zones": len(snapshot.zones()), "mean_priority": row["mean_priority"],
            f"cells_in_campus_top_{k}": row["top_k_cells"], "scored_cells": row["cells"],
            "best_cell_rank": row.get("best_cell_rank"), "confirmed_decline_cells": row.get("confirmed_decline_cells"),
            "mean_probability_in_top_k": row.get("mean_top_k_probability"),
            "top_cells": row.get("top_cells"),
        },
        "criteria": row["contributions"],
        "planting_default_plan_trees": row["planned_trees_default_plan"],
        "indicators": indicators,
        "sources": {
            "priority, criteria": ENGINE_SOURCE,
            "mean_ndvi, green_cover_percent": "Sentinel-2 current composite",
            "tree/grass/built_up/bare/plantable percent": "Dynamic World land cover (supporting ~10 m indicator)",
            "ndvi_change": f"{SENTINEL_LABEL}, same Oct-Dec season each year",
        },
        "notes": ["'score' = area-weighted mean criterion score (0-100); 'points' = AHP weight x score; the points add up to the zone's mean priority."],
    }
    zone_label = f"{row['zone_id']} · {row['zone_name']}"
    facts = [
        {"label": f"{row['zone_id']} mean priority", "value": _fmt(row["mean_priority"], 2), "unit": "/100",
         "detail": f"Rank {row['rank']} of {len(snapshot.zones())}", "source": "Decision engine"},
        {"label": f"Cells in top {k}", "value": str(row["top_k_cells"]), "unit": "", "detail": f"of {row['cells']} scored cells", "source": "Decision engine"},
        {"label": "Main drivers", "value": _drivers_text(row["drivers"]), "unit": "", "source": "AHP contributions"},
        {"label": "Green cover", "value": _fmt(indicators.get("green_cover_percent"), 1, "%"), "unit": "", "source": "Sentinel-2"},
    ]
    visual = {
        "type": "table",
        "title": f"{zone_label}: priority criteria",
        "columns": ["Criterion", "Weight", "Mean score", "Points"],
        "rows": [[item["label"], f"{round(item['weight'] * 100, 1)}%", _fmt(item["score"], 1), _fmt(item["points"], 2)] for item in row["contributions"]],
        "source": "Decision engine",
    }
    evidence = [
        {**_engine_evidence(), "id": f"zone-{row['zone_id']}", "label": f"Zone details · {zone_label}"},
        {"id": "sentinel2-history", "label": "Sentinel-2 NDVI history", "source": "thapar_historical_zone_ndvi_2018_2025.csv",
         "detail": f"{SENTINEL_LABEL}, Oct-Dec composites", "as_of": None},
    ]
    return ToolResult(payload, evidence, facts, visual)


INDICATOR_METRICS = [
    ("green_cover_percent", "Green cover", 2, "%"),
    ("tree_percent", "Tree cover", 2, "%"),
    ("built_up_percent", "Built-up (Dynamic World)", 2, "%"),
    ("mean_ndvi", "Mean NDVI", 4, ""),
    ("ndvi_change", "NDVI change (baseline→latest)", 4, ""),
]


def compare_zones(snapshot: AnalysisSnapshot, args: CompareArgs) -> ToolResult:
    ids = list(dict.fromkeys(snapshot.resolve_zone(value) for value in args.zone_ids))
    if len(ids) < 2:
        raise ToolInputError("Provide two or three different zone IDs.")
    rows = [snapshot.zone(zone_id) for zone_id in ids]
    reference = rows[0]
    k = engine.top_k()
    metric_defs = [("mean_priority", "Mean priority", 2, "", lambda r: r["mean_priority"]),
                   ("top_k_cells", f"Cells in top {k}", 0, "", lambda r: r["top_k_cells"])]
    metric_defs += [(f"{c['key']}_score", f"{c['label']} (mean score)", 2, "", lambda r, key=c["key"]: r["criteria"].get(key)) for c in engine.CRITERIA]
    metric_defs += [(name, label, digits, unit, lambda r, name=name: (r.get("indicators") or {}).get(name)) for name, label, digits, unit in INDICATOR_METRICS]
    metrics = []
    for name, label, digits, unit, getter in metric_defs:
        values = {row["zone_id"]: _num(getter(row), digits) for row in rows}
        differences = {}
        for other in rows[1:]:
            a, b = values[reference["zone_id"]], values[other["zone_id"]]
            differences[f"{reference['zone_id']} minus {other['zone_id']}"] = None if a is None or b is None else round(a - b, digits)
        available = {key: value for key, value in values.items() if value is not None}
        metrics.append({"metric": name, "label": label, "unit": unit, "values": values, "differences": differences,
                        "highest": max(available, key=available.get) if available else None})
    gaps = {}
    for other in rows[1:]:
        points_ref = {item["key"]: item["points"] for item in reference["contributions"]}
        points_other = {item["key"]: item["points"] for item in other["contributions"]}
        by_criterion = {key: None if points_ref.get(key) is None or points_other.get(key) is None else round(points_ref[key] - points_other[key], 2)
                        for key in engine.CRITERION_KEYS}
        available = {key: value for key, value in by_criterion.items() if value is not None}
        gaps[f"{reference['zone_id']} minus {other['zone_id']}"] = {
            "priority_gap": round(reference["mean_priority"] - other["mean_priority"], 2),
            "points_by_criterion": by_criterion,
            "largest_driver": max(available, key=lambda key: abs(available[key])) if available else None,
        }
    payload = {
        "source": f"{ENGINE_SOURCE}; indicators from Sentinel-2 and Dynamic World",
        "zones": [{"zone_id": row["zone_id"], "zone_name": row["zone_name"], "rank": row["rank"]} for row in rows],
        "metrics": metrics,
        "priority_gap_by_criterion": gaps,
        "notes": ["Differences are the first zone minus each other zone.",
                  "Points = AHP weight x mean criterion score; the point gaps add up to the priority gap.",
                  "Indicators (green cover, tree cover, Dynamic World built-up, NDVI) are context and are not part of the priority."],
    }
    visual = {
        "type": "table",
        "title": "Zone comparison",
        "columns": ["Measure", *[row["zone_id"] for row in rows]],
        "rows": [[f"{metric['label']}{' (%)' if metric['unit'] == '%' else ''}",
                  *[_fmt(metric["values"][row["zone_id"]], 3 if metric["metric"] in ("mean_ndvi", "ndvi_change") else (0 if metric["metric"] == "top_k_cells" else 2),
                         signed=metric["metric"] == "ndvi_change") for row in rows]] for metric in metrics],
        "source": "Decision engine and indicators",
    }
    facts = [{"label": f"{row['zone_id']} mean priority", "value": _fmt(row["mean_priority"], 2), "unit": "/100",
              "detail": f"{row['zone_name']} · rank {row['rank']}", "source": "Decision engine"} for row in rows]
    return ToolResult(payload, [_engine_evidence()], facts, visual)


def _series(records: list[dict[str, Any]], field_name: str, digits: int) -> list[dict[str, Any]]:
    points: dict[int, float] = {}
    for record in records:
        year, value = _num(record.get("year"), 0), _num(record.get(field_name), digits)
        if year is not None and value is not None:
            points[int(year)] = value
    return [{"year": year, "value": points[year]} for year in sorted(points)]


def _summary(points: list[dict[str, Any]], field_name: str, digits: int) -> dict[str, Any]:
    if len(points) < 2:
        return {"status": "Unavailable", "points": len(points)}
    first, last = points[0], points[-1]
    change = round(last["value"] - first["value"], digits)
    threshold = STABLE_THRESHOLDS[field_name]
    status = "Declining" if change <= -threshold else "Improving" if change >= threshold else "Stable"
    relative = None if first["value"] == 0 else round((last["value"] - first["value"]) / abs(first["value"]) * 100, 1)
    return {
        "baseline_year": first["year"], "baseline": first["value"], "latest_year": last["year"], "latest": last["value"],
        "change": change, "relative_change_percent": relative, "status": status, "stable_threshold": threshold,
    }


def vegetation_history(snapshot: AnalysisSnapshot, args: HistoryArgs) -> ToolResult:
    if args.unit == "cell":
        if args.dataset != "sentinel2":
            raise ToolInputError("Cell-level history exists only for Sentinel-2.")
        if not args.cell_id:
            raise ToolInputError("Provide cell_id for cell-level history.")
        if args.cell_id not in snapshot.cells():
            raise ToolInputError(f"Unknown cell '{args.cell_id[:64]}'.")
        records = cell_history_records(cell_id=args.cell_id)
        label, source_file, subject = SENTINEL_LABEL, "thapar_50m_historical_ndvi_2018_2025.csv", f"cell {args.cell_id}"
    elif args.dataset == "landsat":
        frame = load_optional_dataset("landsat_history")
        records = records_from_df(frame) if not frame.empty else []
        label, source_file, subject = LANDSAT_LABEL, "thapar_landsat_historical_zone_ndvi_2014_2025.csv", "zones"
        if not records:
            raise ToolInputError("The optional Landsat history file is not available.")
    else:
        records = records_from_df(load_required_dataset("historical_ndvi"))
        label, source_file, subject = SENTINEL_LABEL, "thapar_historical_zone_ndvi_2018_2025.csv", "zones"

    seasons = sorted({str(record.get("season")) for record in records if record.get("season")})
    base = {
        "dataset": label, "source_file": source_file,
        "season": ", ".join(seasons) if seasons else ("annual" if args.dataset == "landsat" else None),
        "notes": ["Sentinel-2 and Landsat are different sensors; their values are never merged or compared as one series.",
                  "Change is latest minus baseline year; status uses ±0.01 NDVI or ±1 percentage point green cover."],
    }

    if args.unit == "zone" and not args.zone_id:
        by_zone: dict[str, list[dict[str, Any]]] = {}
        for record in records:
            key = zone_key(record.get("zone_id"))
            if key:
                by_zone.setdefault(key, []).append(record)
        zones = []
        for zone_id in sorted(by_zone):
            ndvi = _series(by_zone[zone_id], "mean_ndvi", 4)
            zones.append({"zone_id": zone_id, "zone_name": snapshot.zone_names().get(zone_id, zone_id),
                          "ndvi": _summary(ndvi, "mean_ndvi", 4),
                          "green_cover_percent": _summary(_series(by_zone[zone_id], "green_cover_percent", 2), "green_cover_percent", 2)})
        payload = {**base, "unit": "zone", "zones": zones}
        visual = {
            "type": "table", "title": f"NDVI change by zone · {label}",
            "columns": ["Zone", "Baseline", "Latest", "Change", "Status"],
            "rows": [[f"{zone['zone_id']} · {zone['zone_name']}",
                      f"{_fmt(zone['ndvi'].get('baseline'), 3)} ({zone['ndvi'].get('baseline_year', '—')})",
                      f"{_fmt(zone['ndvi'].get('latest'), 3)} ({zone['ndvi'].get('latest_year', '—')})",
                      _fmt(zone["ndvi"].get("change"), 3, signed=True), zone["ndvi"]["status"]] for zone in zones],
            "source": label,
        }
        years = sorted({point for zone in zones for point in (zone["ndvi"].get("baseline_year"), zone["ndvi"].get("latest_year")) if point})
        detail = f"{years[0]}–{years[-1]}" if years else "years unavailable"
        evidence = [{"id": f"history-{args.dataset}", "label": label, "source": source_file, "detail": detail, "as_of": None}]
        return ToolResult(payload, evidence, [], visual)

    if args.unit == "zone":
        zone_id = snapshot.resolve_zone(args.zone_id)
        records = [record for record in records if zone_key(record.get("zone_id")) == zone_id]
        subject = f"{zone_id} · {snapshot.zone_names().get(zone_id, zone_id)}"
    ndvi = _series(records, "mean_ndvi", 4)[-15:]
    green = _series(records, "green_cover_percent", 2)[-15:]
    if not ndvi:
        raise ToolInputError(f"No {label} records are available for {subject}.")
    summary = _summary(ndvi, "mean_ndvi", 4)
    payload = {**base, "unit": args.unit, "subject": subject, "ndvi_series": ndvi, "green_cover_series": green,
               "ndvi_summary": summary, "green_cover_summary": _summary(green, "green_cover_percent", 2)}
    visual = {"type": "series", "title": f"Mean NDVI · {subject}", "unit": "NDVI", "source": label, "points": ndvi}
    facts = []
    if summary.get("status") != "Unavailable":
        facts.append({"label": f"NDVI change {summary['baseline_year']}→{summary['latest_year']}",
                      "value": _fmt(summary["change"], 3, signed=True), "unit": "", "detail": f"{subject} · {summary['status']}",
                      "source": label})
    evidence = [{"id": f"history-{args.dataset}-{args.unit}", "label": label, "source": source_file,
                 "detail": f"{subject}, {ndvi[0]['year']}–{ndvi[-1]['year']}", "as_of": None}]
    return ToolResult(payload, evidence, facts, visual)



def air_quality_context(snapshot: AnalysisSnapshot, _: NoArgs) -> ToolResult:
    environment = snapshot.environment()
    averages = environment.get("averages_24h") or {}
    current = environment.get("current") or {}
    records = environment.get("records") or []
    pm25 = [value for value in (_num(record.get("pm2_5"), 2) for record in records) if value is not None]
    pm10 = [value for value in (_num(record.get("pm10"), 2) for record in records) if value is not None]
    payload = {
        "label": config.AIR_QUALITY_LABEL,
        "source": environment.get("source"),
        "data_mode": "modelled regional estimate (not a campus sensor, not an official AQI, not a forecast)",
        "freshness": environment.get("freshness"),
        "fetched_at_utc": environment.get("fetched_at"),
        "latest_model_time_local": environment.get("last_updated"),
        "timezone": environment.get("timezone"),
        "current": {"pm2_5_ugm3": _num(current.get("pm2_5"), 2), "pm10_ugm3": _num(current.get("pm10"), 2), "time_local": current.get("time")},
        "averages_24h": {
            "pm2_5_ugm3": _num(averages.get("pm2_5"), 2), "pm10_ugm3": _num(averages.get("pm10"), 2),
            "record_count": averages.get("record_count"), "window_start_local": averages.get("window_start"),
            "window_end_local": averages.get("window_end"), "span_hours": averages.get("span_hours"),
            "complete": averages.get("complete"),
        },
        "available_history": {
            "hours": len(records),
            "first_time_local": records[0].get("time") if records else None,
            "last_time_local": records[-1].get("time") if records else None,
            "pm2_5_min": min(pm25) if pm25 else None, "pm2_5_max": max(pm25) if pm25 else None,
            "pm10_min": min(pm10) if pm10 else None, "pm10_max": max(pm10) if pm10 else None,
        },
        "provider_status": environment.get("provider_status"),
        "notes": ["Regional context only: a ~10-40 km model cannot tell campus cells apart, so PM does not affect priority.",
                  "These are model estimates for one coordinate near campus, not measurements."],
    }
    facts = [
        {"label": "PM2.5 · 24 h mean", "value": _fmt(averages.get("pm2_5"), 1), "unit": "µg/m³", "detail": "Modelled estimate", "source": "Open-Meteo / CAMS"},
        {"label": "PM10 · 24 h mean", "value": _fmt(averages.get("pm10"), 1), "unit": "µg/m³", "detail": "Modelled estimate", "source": "Open-Meteo / CAMS"},
        {"label": "Data freshness", "value": str(environment.get("freshness") or "unknown").capitalize(), "unit": "",
         "detail": f"Model time {environment.get('last_updated') or 'N/A'} (IST)", "source": "Open-Meteo"},
    ]
    evidence = [{
        "id": "air-quality", "label": "Modelled air quality",
        "source": f"{environment.get('source') or 'Open-Meteo / CAMS modelled estimate'}",
        "detail": f"{environment.get('freshness')}; 24 h window {averages.get('window_start') or '—'} to {averages.get('window_end') or '—'} IST",
        "as_of": environment.get("fetched_at"),
    }]
    return ToolResult(payload, evidence, facts)


# ---------------------------------------------------------------- air-quality models (Part B, read-only results)

AIR_SOURCE = "backend/data/ml/air_summary.json (python -m ml.air_models)"


def _air_summary() -> dict[str, Any]:
    summary = air.summary()
    if summary.get("status") != "done":
        raise ToolInputError("Air-quality model results are not available. They are produced offline by `python -m ml.air_models` in the backend folder.")
    return summary


def _air_evidence(key: str, label: str, detail: str, summary: dict[str, Any], source: str = AIR_SOURCE) -> list[dict[str, Any]]:
    return [{"id": f"air-{key}", "label": label, "source": source, "detail": detail, "as_of": summary.get("generated_at")}]


def _season_brief(station: str) -> dict[str, Any]:
    data = air.season(station)
    if data is None:
        raise ToolInputError(f"Unknown or ambiguous monitor '{station}'. Use one of: {', '.join(air.stations())}.")
    series = data.get("series") or []
    threshold = data.get("threshold_ugm3") or air.UNHEALTHY_DEFAULT

    def mean(key: str) -> float | None:
        values = [row[key] for row in series if row.get(key) is not None]
        return round(sum(values) / len(values), 1) if values else None

    observed = [row["observed"] for row in series if row.get("observed") is not None]
    return {"station": data.get("station"), "period": data.get("period"), "days": len(series),
            "unhealthy_days_observed": sum(1 for value in observed if value > threshold), "threshold_ugm3": threshold,
            "mean_observed_ugm3": mean("observed"), "mean_model_ugm3": mean("model"),
            "mean_model_without_fires_ugm3": mean("model_without_fires"), "mean_fire_contribution_ugm3": mean("fire_contribution"),
            "mean_cams_ugm3": mean("cams"), "note": data.get("note")}


def air_quality_drivers(_: AnalysisSnapshot, args: StationArgs) -> ToolResult:
    summary = _air_summary()
    drivers = summary["drivers"]
    fire = drivers.get("fire_contribution") or {}
    payload = {
        "level": "Model of daily PM2.5 at reference monitors in Punjab (regional context; not a priority criterion)",
        "data": drivers.get("data"),
        "fire_contribution_oct_nov": fire,
        "fire_contribution_2026_unseen_season": drivers.get("fire_contribution_2026"),
        "shap_share_by_group_oct_nov": drivers.get("shap_groups_oct_nov"),
        "error_vs_baselines_mae_ugm3": drivers.get("baselines"),
        "burning_seasons_where_model_beats_average": drivers.get("years_model_beats_average"),
        "validation": drivers.get("validation"),
        "limits": summary.get("limits"),
        "priority_effect": summary.get("priority_effect"),
    }
    if args.station:
        payload["season_2026"] = _season_brief(args.station)
    share = fire.get("share_of_oct_nov_pm25")
    facts = [
        {"label": "Fire share of Oct-Nov PM2.5", "value": _fmt(share * 100 if share is not None else None, 0, "%"), "unit": "",
         "detail": f"About {_fmt(fire.get('ugm3_all_stations'), 1)} µg/m³ (model estimate)", "source": "B1"},
        {"label": "PM2.5 from fires, Patiala", "value": _fmt(fire.get("ugm3_patiala"), 1), "unit": "µg/m³", "detail": "Oct-Nov average (model estimate)", "source": "B1"},
        {"label": "Weather share (SHAP)", "value": _fmt((drivers.get("shap_groups_oct_nov") or {}).get("weather", 0) * 100, 0, "%"), "unit": "", "source": "B1"},
    ]
    visual = {"type": "table", "title": "Daily PM2.5 model vs baselines (MAE, µg/m³)", "columns": ["Method", "All days", "Oct-Nov", "Unseen 2026"],
              "rows": [[row["label"], _fmt(row.get("mae_all"), 1), _fmt(row.get("mae_oct_nov"), 1), _fmt(row.get("mae_2026_unseen"), 1)]
                       for row in drivers.get("baselines") or []], "source": "B1"}
    evidence = _air_evidence("drivers", "B1 · What drives daily PM2.5", "Gradient boosting, leave one year out; fire share = with vs without fire features", summary)
    return ToolResult(payload, evidence, facts, visual)


def fire_trend(_: AnalysisSnapshot, __: NoArgs) -> ToolResult:
    summary = _air_summary()
    trend = summary["fire_trend"]
    change = trend.get("change_pct") or {}
    payload = {
        "finding": trend.get("finding"),
        "stations": trend.get("stations"),
        "change_2018_19_to_2025_26_pct": change,
        "mann_kendall_and_sen_slope": trend.get("trends"),
        "spearman_fires_vs_fire_contribution": trend.get("spearman_fires_vs_fire_contribution"),
        "spearman_fires_vs_observed_pm25": trend.get("spearman_fires_vs_observed_pm25"),
        "yearly_oct_nov_means": trend.get("yearly"),
        "note": trend.get("note"),
        "units": "PM2.5 in µg/m³; fires = MODIS detections per day within 200 km (or upwind); fire_part = model estimate of PM2.5 from fires",
    }
    facts = [
        {"label": "Fires within 200 km", "value": _fmt(change.get("fires_200km"), 0, "%", signed=True), "unit": "", "detail": "2018-19 to 2025-26", "source": "B4"},
        {"label": "PM2.5 from fires", "value": _fmt(change.get("fire_part"), 0, "%", signed=True), "unit": "", "detail": "Model estimate", "source": "B4"},
        {"label": "Observed Oct-Nov PM2.5", "value": _fmt(change.get("observed_pm25"), 0, "%", signed=True), "unit": "", "detail": "Measured", "source": "B4"},
    ]
    visual = {"type": "table", "title": "October-November by year", "columns": ["Year", "Fires/day (200 km)", "PM2.5 from fires", "Other PM2.5", "Observed PM2.5"],
              "rows": [[str(row.get("year")), _fmt(row.get("fires_200km"), 0), _fmt(row.get("fire_part"), 1), _fmt(row.get("non_fire_pm25"), 1), _fmt(row.get("observed_pm25"), 1)]
                       for row in trend.get("yearly") or []], "source": "B4"}
    evidence = _air_evidence("fire-trend", "B4 · Fewer crop fires, cleaner air?", "Mann-Kendall + Sen's slope on yearly Oct-Nov means, 4 CPCB monitors", summary)
    return ToolResult(payload, evidence, facts, visual)


def smoke_warning(_: AnalysisSnapshot, __: NoArgs) -> ToolResult:
    summary = _air_summary()
    warning = air.warning()
    payload = {
        "data_mode": "NOT a live forecast: model probabilities for the day after the latest day in the dataset",
        "threshold_ugm3": warning.get("threshold_ugm3"),
        "stations": warning.get("stations"),
        "skill": warning.get("skill"),
        "note": warning.get("note"),
    }
    facts = [{"label": f"{row['station_short']}: unhealthy next day", "value": _fmt((row.get("probability_unhealthy_next_day") or 0) * 100, 0, "%"), "unit": "",
              "detail": row.get("date_label"), "source": "B2"} for row in (warning.get("stations") or [])[:4]]
    skill = (warning.get("skill") or {}).get("all_years") or []
    visual = {"type": "table", "title": "Next-day warning skill, all years", "columns": ["Method", "Hit rate", "False alarms", "F1"],
              "rows": [[row["label"], _fmt(row.get("hit_rate"), 2), _fmt(row.get("false_alarm_ratio"), 2), _fmt(row.get("f1"), 2)] for row in skill], "source": "B2"}
    evidence = _air_evidence("warning", "B2 · Next-day unhealthy-air warning", "Gradient-boosting classifier; tested with observed next-day weather", summary,
                             source="backend/data/ml/air_warning_holdout_2026.csv and air_summary.json")
    return ToolResult(payload, evidence, facts, visual)


def tree_air_benefit(_: AnalysisSnapshot, __: NoArgs) -> ToolResult:
    summary = _air_summary()
    trees = summary["trees"]
    campus, plan = trees.get("campus_kg_per_year") or {}, trees.get("plan_kg_per_year") or {}
    payload = {
        "level": "Physical ESTIMATE (dry deposition), not a measurement; wide low-high range",
        "campus_tree_canopy_ha": trees.get("campus_canopy_ha"),
        "patiala_mean_pm25_ugm3": trees.get("patiala_mean_pm25"),
        "pm25_removed_by_campus_trees_kg_per_year": campus,
        "planting_plan_new_canopy_m2": trees.get("plan_new_canopy_m2"),
        "pm25_removed_by_planting_plan_kg_per_year": plan,
        "assumptions": trees.get("assumptions"),
        "interpretation": trees.get("interpretation"),
        "priority_effect": summary.get("priority_effect"),
    }
    facts = [
        {"label": "Removed by campus trees", "value": _fmt(campus.get("central"), 0), "unit": "kg/yr",
         "detail": f"Estimate, range {_fmt(campus.get('low'), 0)}-{_fmt(campus.get('high'), 0)} kg", "source": "B3"},
        {"label": "Added by the planting plan", "value": _fmt(plan.get("central"), 1), "unit": "kg/yr",
         "detail": f"Estimate, range {_fmt(plan.get('low'), 1)}-{_fmt(plan.get('high'), 1)} kg", "source": "B3"},
    ]
    evidence = _air_evidence("trees", "B3 · PM2.5 removed by trees", "Deposition velocity x concentration x leaf area, minus resuspension", summary)
    return ToolResult(payload, evidence, facts)


CELL_FIELDS = [
    ("mean_ndvi", 4), ("green_cover_percent", 2), ("tree_percent", 2), ("grass_percent", 2), ("built_up_percent", 2),
    ("bare_land_percent", 2), ("potential_plantable_percent", 2), ("mean_ndbi", 4), ("mean_ndwi", 4),
    ("cell_area_m2", 1), ("zone_overlap_percent", 3), ("baseline_ndvi", 4), ("latest_ndvi", 4), ("ndvi_change", 4),
]


def cell_details(snapshot: AnalysisSnapshot, args: CellArgs) -> ToolResult:
    properties = snapshot.cells().get(args.cell_id)
    if properties is None:
        raise ToolInputError(f"Unknown cell '{args.cell_id}'. Cell IDs look like 'C_12612,67168'.")
    zone_id = zone_key(properties.get("zone_id"))
    indicators = {name: _num(properties.get(name), digits) for name, digits in CELL_FIELDS}
    scored = engine.cell(args.cell_id) if engine.available() else None
    payload = {
        "cell_id": args.cell_id,
        "level": "50 m grid cell",
        "parent_zone": {"zone_id": zone_id, "zone_name": properties.get("zone_name")},
        "priority": ({"score_0_100": _num(scored.get("priority_score"), 2), "rank": scored.get("priority_rank"), "of_cells": len(engine.cells())}
                     if scored else "not scored (grid fragment under 1,000 m²)"),
        "indicators": indicators,
        "ndvi_change_years": {"baseline_year": properties.get("baseline_year"), "latest_year": properties.get("latest_year")},
        "sources": {"ndvi/ndbi/ndwi/green_cover": "Sentinel-2 current composite (50 m grid)",
                    "tree/grass/built_up/bare/plantable": "Dynamic World-derived (supporting indicator)",
                    "ndvi_change": "Sentinel-2 seasonal composites (50 m grid history)"},
        "notes": ["Mapped plantable potential is not a validated planting site; it needs ground review.",
                  "Use get_cell_ml_profile for the full priority breakdown, trend, heat and planting details."],
    }
    facts = [
        {"label": "Cell NDVI", "value": _fmt(indicators["mean_ndvi"], 3), "unit": "", "detail": args.cell_id, "source": "Sentinel-2"},
        {"label": "Green cover", "value": _fmt(indicators["green_cover_percent"], 1, "%"), "unit": "", "source": "Sentinel-2"},
        {"label": "Built-up", "value": _fmt(indicators["built_up_percent"], 1, "%"), "unit": "", "source": "Dynamic World"},
    ]
    if scored:
        facts.insert(0, {"label": "Cell priority", "value": _fmt(scored.get("priority_score"), 1), "unit": "/100",
                         "detail": f"rank {scored.get('priority_rank')} of {len(engine.cells())}", "source": "Decision engine"})
    evidence = [{"id": f"cell-{args.cell_id}", "label": f"50 m cell {args.cell_id}", "source": "thapar_50m_master_current_2025.csv",
                 "detail": f"Parent zone {zone_id}", "as_of": None}]
    return ToolResult(payload, evidence, facts)


def methodology_overview(_: AnalysisSnapshot, __: NoArgs) -> ToolResult:
    if not engine.available():
        raise _engine_unavailable()
    method = engine.method()
    payload = {**method, "limitations": LIMITATIONS}
    ahp = method["ahp"]
    facts = [{"label": c["label"], "value": f"{round(c['weight'] * 100, 1)}%", "unit": "weight", "source": "AHP"} for c in method["criteria"]]
    facts.append({"label": "Consistency ratio", "value": _fmt(ahp.get("consistency_ratio"), 3), "unit": "",
                  "detail": "acceptable below 0.10", "source": "AHP"})
    evidence = [{"id": "methodology", "label": "Decision-engine method", "source": "backend/app/engine.py · backend/ml/decision.py · README Method",
                 "detail": "Criteria, AHP weights, consistency, robustness, limitations", "as_of": method.get("run_at_utc")}]
    return ToolResult(payload, evidence, facts)


def scenario_comparison(snapshot: AnalysisSnapshot, args: ScenarioArgs) -> ToolResult:
    if not engine.available():
        raise _engine_unavailable()
    provided = args.model_dump(exclude_none=True)
    if provided:
        weights = {key: provided.get(key, 0.0) for key in engine.CRITERION_KEYS}
        origin = "weights supplied in the question"
    elif snapshot.scenario_weights:
        weights = dict(snapshot.scenario_weights)
        origin = "the user's current Scenario Lab weights"
    else:
        raise ToolInputError("No scenario weights were given and the Scenario Lab weights are not in the current context.")
    result = engine.scenario(weights)
    if result is None:
        raise ToolInputError("All scenario weights are zero, so no hypothetical priority can be calculated.")
    k = result["top_k"]
    payload = {
        "label": "HYPOTHETICAL Scenario Lab result: sensitivity analysis, NOT the official AHP ranking",
        "weights_origin": origin,
        "raw_weights": weights,
        **result,
        "notes": ["Uses the same 0-100 criterion scores for all 403 cells; only the weights differ.",
                  f"top_k_overlap = cells in both the official and the scenario top {k}."],
    }
    visual = {
        "type": "table", "title": "Hypothetical scenario vs official",
        "columns": ["Zone", "Official", "Scenario", "Rank change"],
        "rows": [[f"{row['zone_id']} · {row['zone_name']}", f"{_fmt(row['official_mean_priority'], 2)} (#{row['official_rank']})",
                  f"{_fmt(row['scenario_mean_priority'], 2)} (#{row['scenario_rank']})",
                  f"{row['rank_change']:+d}" if row["rank_change"] else "0"] for row in result["zones"]],
        "source": "Scenario Lab (hypothetical)",
    }
    facts = [
        {"label": f"Top-{k} overlap", "value": f"{result['top_k_overlap']} of {k}", "unit": "", "source": "Scenario vs official"},
        {"label": "Rank correlation", "value": _fmt(result["spearman_vs_official"], 3), "unit": "", "detail": "Spearman, all cells", "source": "Scenario vs official"},
    ]
    evidence = [{"id": "scenario", "label": "Scenario Lab (hypothetical)", "source": "Decision-engine criteria re-weighted on the server",
                 "detail": "The official ranking is unchanged", "as_of": None}]
    return ToolResult(payload, evidence, facts, visual)


def project_methodology(_: AnalysisSnapshot, args: MethodologyArgs) -> ToolResult:
    payload = search_methodology(args.query)
    evidence = [{"id": f"doc-{index}", "label": f"Docs · {item['section']}", "source": item["document"], "detail": "Project documentation", "as_of": None}
                for index, item in enumerate(payload["results"])]
    if payload["map_layer_glossary"] and not evidence:
        evidence.append({"id": "layer-glossary", "label": "Map layer glossary", "source": "Spatial Explorer layer definitions",
                         "detail": ", ".join(item["label"] for item in payload["map_layer_glossary"]), "as_of": None})
    return ToolResult(payload, evidence)



# ---------------------------------------------------------------- models, cell profiles and planting plans


def ml_overview(_: AnalysisSnapshot, __: NoArgs) -> ToolResult:
    summary = ml_results.ml_summary()
    if not summary.get("available"):
        raise _engine_unavailable()
    cards = [{key: card.get(key) for key in ("id", "name", "kind", "method", "validation", "metrics", "baseline", "verdict", "limitations", "status")}
             for card in summary.get("model_cards", [])]
    payload = {
        "level": "Models behind the decision engine, trained offline and each validated against a baseline",
        "run_at_utc": summary.get("run", {}).get("run_at_utc"),
        "headline_findings": summary.get("headline", []),
        "model_cards": cards,
        "ahp_weights": summary.get("decision", {}).get("ahp", {}).get("weights"),
        "disclaimer": summary.get("disclaimer"),
    }
    facts = [{"label": item["label"], "value": item["value"], "unit": "", "detail": item.get("detail"), "source": item.get("source")}
             for item in summary.get("headline", [])[:6]]
    evidence = [{"id": "ml-run", "label": "Model results", "source": "backend/data/ml (python -m ml run)",
                 "detail": ", ".join(summary.get("run", {}).get("modules", [])[:8]), "as_of": summary.get("run", {}).get("run_at_utc")}]
    return ToolResult(payload, evidence, facts)


def ml_cell_profile(_: AnalysisSnapshot, args: CellArgs) -> ToolResult:
    if not engine.available():
        raise _engine_unavailable()
    row = engine.cell(args.cell_id)
    if row is None:
        raise ToolInputError(f"No priority for cell '{args.cell_id}'. Cells under 1,000 m² are not scored.")
    labels = ml_results.ml_cells().get("cluster_labels", {})
    cluster = row.get("cluster")
    total = len(engine.cells())
    k = engine.top_k()
    payload = {
        "cell_id": args.cell_id,
        "zone_id": row.get("zone_id"),
        "priority": {"score_0_100": _num(row.get("priority_score"), 2), "rank": row.get("priority_rank"), "of_cells": total,
                     f"probability_in_top_{k}": _num(row.get("top_k_probability"), 3),
                     "rank_90pct_range": [row.get("rank_p05"), row.get("rank_p95")], "topsis_rank": row.get("topsis_rank")},
        "criteria": engine.contributions(row),
        "criteria_raw": {"summer_lst_c": _num(row.get("heat_raw"), 2), "vegetation_deficit": _num(row.get("vegetation_deficit_raw"), 3),
                         "confirmed_decline_ndvi_per_year": _num(row.get("confirmed_decline_raw"), 4), "ndbi": _num(row.get("built_up_raw"), 3)},
        "trend": {"annual_sen_slope_ndvi_per_year": _num(row.get("s2_sen_slope"), 4), "annual_class": row.get("s2_trend"),
                  "monthly_class": row.get("monthly_trend"), "confirmed_decline": row.get("confirmed_decline_flag"),
                  "endpoint_change_2018_2025": _num(row.get("endpoint_change"), 3)},
        "cluster": {"id": cluster, "description": labels.get(str(int(cluster))) if cluster is not None else None},
        "anomaly": {"score": _num(row.get("anomaly_score"), 3), "rank": row.get("anomaly_rank"),
                    "flagged": row.get("is_anomaly"), "drivers": row.get("anomaly_drivers")},
        "heat": {"mean_summer_lst_c": _num(row.get("lst_mean"), 2), "lst_trend_c_per_year": _num(row.get("lst_sen_slope_c_per_year"), 3)},
        "planting_plan_default": {"planned_trees": row.get("planned_trees"), "space_limit_trees": row.get("capacity_trees"),
                                  "expected_cooling_c": _num(row.get("expected_cooling_c"), 3)},
        "notes": ["'points' = AHP weight x criterion score; they add up to the cell priority.",
                  "Expected cooling is an association from satellite data, not a measured outcome."],
    }
    facts = [
        {"label": "Cell priority", "value": _fmt(row.get("priority_score"), 1), "unit": "/100", "detail": f"rank {row.get('priority_rank')} of {total}", "source": "Decision engine"},
        {"label": f"Top-{k} probability", "value": _fmt(row.get("top_k_probability"), 2), "unit": "", "source": "Robustness test"},
        {"label": "Summer LST", "value": _fmt(row.get("lst_mean"), 1, " °C"), "unit": "", "source": "Landsat"},
        {"label": "Annual trend", "value": str(row.get("s2_trend")), "unit": "", "source": "Mann-Kendall"},
    ]
    visual = {"type": "table", "title": f"Cell {args.cell_id}: priority criteria", "columns": ["Criterion", "Weight", "Score", "Points"],
              "rows": [[item["label"], f"{round(item['weight'] * 100, 1)}%", _fmt(item["score"], 1), _fmt(item["points"], 2)]
                       for item in payload["criteria"]], "source": "Decision engine"}
    evidence = [{"id": f"ml-cell-{args.cell_id}", "label": f"Cell profile {args.cell_id}", "source": "backend/data/ml/cell_priority.csv and related outputs",
                 "detail": "Priority, criteria and model outputs", "as_of": None}]
    return ToolResult(payload, evidence, facts, visual)


def planting_plan(_: AnalysisSnapshot, args: PlanArgs) -> ToolResult:
    if not engine.available():
        raise _engine_unavailable()
    budgets = engine.plan_budgets()
    trees = args.trees or engine.default_budget()
    plan = engine.plan(int(trees)) if trees else None
    if plan is None:
        raise ToolInputError(f"No precomputed plan for {trees} trees. Available numbers of trees: {budgets}.")
    m = plan["metrics"]
    payload = {
        "level": "Decision support for ground review (not verified planting suitability)",
        "tree_budget": plan["tree_budget"],
        "trees": m.get("trees"), "site_count": m.get("sites"),
        "mean_cooling_in_planted_cells_c": _num(m.get("mean_cooling_in_planted_cells_c"), 3),
        "campus_mean_cooling_c": _num(m.get("campus_mean_cooling_c"), 4),
        "objective_vs_greedy_highest_priority": {"optimiser": _num(m.get("milp_objective"), 1), "greedy": _num(m.get("greedy_priority_objective"), 1)},
        "trees_by_zone": plan.get("trees_by_zone"),
        "top_sites": [{key: site.get(key) for key in ("cell_id", "zone_id", "planned_trees", "expected_cooling_c", "priority_rank")}
                      for site in plan.get("sites", [])[:20]],
        "method": "Mixed-integer linear programme: maximise priority-weighted cooling for the given number of trees; space per cell, >=10 trees per site, <=40% of trees per zone.",
        "assumptions": plan.get("assumptions"),
        "capacity_rule": plan.get("capacity_rule"),
        "caveat": plan.get("caveat"),
        "available_tree_budgets": budgets,
    }
    facts = [
        {"label": "Trees", "value": str(m.get("trees")), "unit": "", "detail": f"{m.get('sites')} sites", "source": "Planting optimiser"},
        {"label": "Cooling in planted cells", "value": _fmt(m.get("mean_cooling_in_planted_cells_c"), 2, " °C"), "unit": "", "source": "Heat model + optimiser"},
    ]
    evidence = [{"id": f"ml-plan-{plan['tree_budget']}", "label": f"Planting plan · {plan['tree_budget']} trees",
                 "source": "backend/data/ml/planting_plans_by_budget.csv", "detail": "Precomputed by the offline optimiser", "as_of": None}]
    return ToolResult(payload, evidence, facts)


# ---------------------------------------------------------------- registry


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    progress: str
    args_model: type[BaseModel]
    handler: Callable[[AnalysisSnapshot, Any], ToolResult]
    parameters: Callable[[list[str]], dict[str, Any]]


def _no_params(_: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": {}}


def _zone_param(zone_ids: list[str]) -> dict[str, Any]:
    return {"type": "string", "enum": zone_ids, "description": "Analysis zone ID."}


TOOLS: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in [
        ToolSpec("get_campus_overview", "Campus-wide facts: total area, green cover, average NDVI, vegetation classes, zone list, 50 m cell count and history years.",
                 "Reading the campus overview", NoArgs, campus_overview, _no_params),
        ToolSpec("get_zone_rankings", "The zone priority ranking from the decision engine: rank, mean cell priority (0-100), mean score of each of the four criteria, cells in the campus top 40 and main drivers for every zone, plus the top cells.",
                 "Fetching the zone ranking", NoArgs, zone_rankings, _no_params),
        ToolSpec("get_zone_details", "One analysis zone: rank, mean priority, the four criteria with AHP weights and points, top cells, trees in the default plan, and descriptive indicators (green cover, land cover, NDVI change).",
                 "Fetching zone details", ZoneArgs, zone_details,
                 lambda ids: {"type": "object", "properties": {"zone_id": _zone_param(ids)}, "required": ["zone_id"]}),
        ToolSpec("compare_zones", "Deterministic comparison of 2 or 3 zones: mean priority, cells in the top 40, mean score of each criterion, descriptive indicators, and which criteria explain the priority gap.",
                 "Comparing zones", CompareArgs, compare_zones,
                 lambda ids: {"type": "object", "properties": {"zone_ids": {"type": "array", "items": _zone_param(ids), "minItems": 2, "maxItems": 3,
                                                                              "description": "Two or three different zone IDs; the first is the reference."}},
                              "required": ["zone_ids"]}),
        ToolSpec("get_vegetation_history", "Historical NDVI and green cover from ONE satellite dataset. dataset=sentinel2 (seasonal Oct-Dec, 2018-2025, primary) or landsat (annual, secondary context). unit=zone with zone_id for one zone, or omit zone_id for a per-zone summary of all zones; unit=cell with cell_id (Sentinel-2 only).",
                 "Fetching vegetation history", HistoryArgs, vegetation_history,
                 lambda ids: {"type": "object", "properties": {
                     "dataset": {"type": "string", "enum": ["sentinel2", "landsat"]},
                     "unit": {"type": "string", "enum": ["zone", "cell"]},
                     "zone_id": _zone_param(ids),
                     "cell_id": {"type": "string", "description": "50 m cell ID such as C_12612,67168 (unit=cell only)."}}}),
        ToolSpec("get_air_quality_context", "Right now: latest modelled PM2.5/PM10 near campus (Open-Meteo/CAMS modelled regional estimate, not a sensor): current values, 24-hour means and window, freshness and fetch time. Context only; it does not affect priority.",
                 "Fetching modelled air quality", NoArgs, air_quality_context, _no_params),
        ToolSpec("get_air_quality_drivers", "Why October-November air is bad (model B1, daily PM2.5 at 24 Punjab monitors, 2018-2026): fire share of PM2.5 (model estimate, all monitors / Patiala / smoky days), SHAP share of weather, season, fires and location, and error against baselines. Optional station (Patiala, Ludhiana, Khanna, Mandi Gobindgarh) adds that monitor's unseen Oct-Nov 2026 season.",
                 "Reading the air-quality drivers", StationArgs, air_quality_drivers,
                 lambda _: {"type": "object", "properties": {"station": {"type": "string", "enum": ["Patiala", "Ludhiana", "Khanna", "Mandi Gobindgarh"],
                                                                          "description": "CPCB monitor for the 2026 season summary."}}}),
        ToolSpec("get_fire_trend", "Fewer crop fires, cleaner air? (model B4): Oct-Nov fires, PM2.5 from fires and other PM2.5 at 4 CPCB monitors for each year 2018-2026, percent changes, Mann-Kendall p-values and Sen's slopes.",
                 "Reading the fire trend", NoArgs, fire_trend, _no_params),
        ToolSpec("get_smoke_warning", "Next-day unhealthy-air warning (model B2, PM2.5 above 60 µg/m³): probability for each CPCB monitor on the latest day in the dataset (NOT a live forecast) and the warning's skill against 'same as today' and CAMS.",
                 "Reading the smoke warning", NoArgs, smoke_warning, _no_params),
        ToolSpec("get_tree_air_benefit", "PM2.5 removed by campus trees and by the planting plan (model B3): dry-deposition estimate with a low-central-high range. An estimate, not a measurement.",
                 "Estimating the trees' air benefit", NoArgs, tree_air_benefit, _no_params),
        ToolSpec("get_spatial_cell_details", "Indicators of one 50 m grid cell (NDVI, NDBI, NDWI, land cover, plantable potential, NDVI change), its parent zone and its priority score and rank if it is scored.",
                 "Fetching 50 m cell details", CellArgs, cell_details,
                 lambda _: {"type": "object", "properties": {"cell_id": {"type": "string", "description": "Cell ID such as C_12612,67168."}}, "required": ["cell_id"]}),
        ToolSpec("get_scoring_methodology", "The decision-engine method: the four criteria and how they are measured, AHP weights and consistency ratio, robustness tests (Monte Carlo, TOPSIS, equal weights), the zone rule and scientific limitations.",
                 "Reading the method", NoArgs, methodology_overview, _no_params),
        ToolSpec("get_scenario_comparison", "HYPOTHETICAL Scenario Lab comparison: re-weights the four criteria (heat, vegetation_deficit, confirmed_decline, built_up) with the given 0-100 weights (normalised to 100%), or with the user's current Scenario Lab weights when none are given; re-ranks all cells and zones and reports overlap with the official top 40. Never the official ranking.",
                 "Calculating the hypothetical scenario", ScenarioArgs, scenario_comparison,
                 lambda _: {"type": "object", "properties": {key: {"type": "number", "minimum": 0, "maximum": 100}
                                                             for key in ("heat", "vegetation_deficit", "confirmed_decline", "built_up")}}),
        ToolSpec("get_ml_results", "Models & validation: headline findings and model cards for the trend tests, clustering, anomaly detection, NDVI forecast, land-cover classifier, heat-island model and the AHP decision engine / planting optimiser, each with its validation and baseline.",
                 "Reading the model results", NoArgs, ml_overview, _no_params),
        ToolSpec("get_cell_ml_profile", "Full profile of one scored 50 m cell: priority score and rank, the four criteria with points, robustness, statistical trend, cluster, anomaly flag, summer land surface temperature and its place in the default planting plan.",
                 "Fetching the cell's ML profile", CellArgs, ml_cell_profile,
                 lambda _: {"type": "object", "properties": {"cell_id": {"type": "string", "description": "Cell ID such as C_12612,67168."}}, "required": ["cell_id"]}),
        ToolSpec("get_planting_plan", "Optimised planting plan for a given number of trees (precomputed: see available_tree_budgets): sites, trees per zone and expected local cooling. Decision support for ground review only.",
                 "Fetching the planting plan", PlanArgs, planting_plan,
                 lambda _: {"type": "object", "properties": {"trees": {"type": "integer", "description": "Number of trees, e.g. 50, 100, 200, 500 or 1000."}}}),
        ToolSpec("get_project_methodology", "Search allowlisted GreenPulse documentation (overview, method, datasets, limitations, roadmap) and map layer definitions.",
                 "Searching project documentation", MethodologyArgs, project_methodology,
                 lambda _: {"type": "object", "properties": {"query": {"type": "string", "description": "Short topic, e.g. 'NDBI', 'Landsat', 'limitations'."}}, "required": ["query"]}),
    ]
}


def function_declarations(zone_ids: list[str]) -> list[dict[str, Any]]:
    return [{"name": spec.name, "description": spec.description, "parameters_json_schema": spec.parameters(zone_ids)} for spec in TOOLS.values()]


def _json_default(value: Any) -> Any:
    item = getattr(value, "item", None)  # numpy / pandas scalars
    return item() if callable(item) else str(value)


def _finite_only(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _finite_only(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite_only(item) for item in value]
    return value


def _bounded(payload: dict[str, Any]) -> dict[str, Any]:
    """Plain JSON types only (what the SDK serialises), capped in size."""
    text = json.dumps(_finite_only(payload), default=_json_default, ensure_ascii=False, allow_nan=False)
    if len(text) <= MAX_PAYLOAD_CHARS:
        return json.loads(text)
    return {"truncated": True, "note": "Result shortened to fit the size limit.", "partial_json": text[:MAX_PAYLOAD_CHARS]}


def run_tool(name: str, raw_args: Any, snapshot: AnalysisSnapshot) -> tuple[ToolResult | None, dict[str, Any]]:
    """Validate and execute one tool. Returns (result or None, payload for the model)."""
    spec = TOOLS.get(name)
    if spec is None:
        return None, {"error": f"Unknown tool '{str(name)[:40]}'. Only the declared GreenPulse tools can be used."}
    try:
        args = spec.args_model.model_validate(raw_args if isinstance(raw_args, dict) else {})
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(str(part) for part in error['loc']) or 'arguments'}: {error['msg']}" for error in exc.errors()[:4])
        return None, {"error": f"Invalid arguments for {name}: {problems}"}
    try:
        result = spec.handler(snapshot, args)
    except ToolInputError as exc:
        return None, {"error": str(exc)}
    result.payload = _bounded(result.payload)
    return result, result.payload
