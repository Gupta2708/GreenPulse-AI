"""CLI: python -m ml run [--raw-dir DIR] [--output-dir DIR] [--no-figures] [--no-forecast] [--no-gee]"""

import argparse
import json
import sys
from pathlib import Path

from .pipeline import run


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ml", description="GreenPulse ML phase 2 pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="run all ML modules whose input data is available")
    run_cmd.add_argument("--raw-dir", type=Path, default=None)
    run_cmd.add_argument("--output-dir", type=Path, default=None)
    run_cmd.add_argument("--no-figures", action="store_true")
    run_cmd.add_argument("--no-forecast", action="store_true", help="skip M4 (takes ~1 minute)")
    run_cmd.add_argument("--no-gee", action="store_true", help="skip M5/M6/M1b (Earth Engine exports)")
    run_cmd.add_argument("--no-decision", action="store_true", help="skip M8 decision engine + planting optimiser")
    args = parser.parse_args(argv)

    result = run(args.raw_dir, args.output_dir, figures=not args.no_figures,
                 forecast=not args.no_forecast, gee=not args.no_gee, decision=not args.no_decision)
    t, c, a, f = result["trends"], result["clusters"], result["anomalies"], result["forecast"]
    report = {
        "M0 cells_included": result["audit"]["cells"]["included"],
        "M0 campus_shifts": [s["year"] for s in result["audit"]["sentinel2"]["campus_shifts"]],
        "M1 trend_counts": t["sentinel2"],
        "M1 endpoint_decline_cells": t["endpoint_decline_cells"],
        "M1 sensor_agreement_r": (t.get("sensor_agreement_2018_2025") or {}).get("pearson_r"),
        "M2 selected_k": c["selected_k"],
        "M2 silhouette": c["selected_metrics"]["silhouette"],
        "M3 anomalies_flagged": a["flagged"],
    }
    if f:
        for target in ("absolute", "relative"):
            best = f[target]["best_model_by_validation"]
            report[f"M4 {target}"] = {
                "best_model": best,
                "mae_2025": round(f[target]["models"][best]["test_2025"]["mae"], 4),
                "persistence_mae_2025": round(f[target]["baselines"]["persistence"]["test_2025"]["mae"], 4),
                "beats_persistence_95pct": f[target]["gate_passed"],
            }
    for name, info in (result["gee_models"] or {}).items():
        report[name] = info.get("status")
    d = result.get("decision")
    if d and d.get("status") == "done":
        plan = d["planting"]["optimised_plan"]
        report["M8 decision"] = {
            "ahp_weights": {k: round(v, 3) for k, v in d["ahp"]["weights"].items()},
            "ahp_consistency_ratio": round(d["ahp"]["consistency_ratio"], 4),
            "zone_order_new": (d.get("official_vs_new_zone_ranking") or {}).get("new_order"),
            "zone_order_official": (d.get("official_vs_new_zone_ranking") or {}).get("official_order"),
            "plan": f"{plan['trees']} trees in {plan['sites']} sites",
            "mean_cooling_in_planted_cells_c": round(plan["mean_cooling_in_planted_cells_c"], 3),
            "gain_over_greedy_pct": round(d["planting"]["milp_gain_over_greedy_priority_pct"] or 0, 1),
        }
    elif d:
        report["M8 decision"] = d.get("status")
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
