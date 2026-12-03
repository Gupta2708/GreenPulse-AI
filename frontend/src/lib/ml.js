/**
 * Helpers for the experimental ML Intelligence view. Pure functions so they are easy to test.
 */
import { toNumber } from "./numbers";

/**
 * Merge per-cell ML results into the 50 m cell GeoJSON. When a plan is given, its allocation
 * replaces the default plan (cells not in the plan get 0 trees).
 */
export function mergeMlCells(cellGeojson, mlCells, planSites = null) {
  const features = cellGeojson?.features;
  if (!Array.isArray(features) || !features.length) return null;
  const byId = new Map((mlCells || []).map((row) => [String(row.cell_id), row]));
  const planned = planSites ? new Map(planSites.map((site) => [String(site.cell_id), site])) : null;
  return {
    type: "FeatureCollection",
    features: features.map((feature) => {
      const id = String(feature?.properties?.cell_id ?? feature?.id ?? "");
      const ml = byId.get(id) || {};
      const properties = { ...feature.properties };
      for (const [key, value] of Object.entries(ml)) {
        if (key.startsWith("ml_")) properties[key] = value;
      }
      if (planned) {
        const site = planned.get(id);
        properties.ml_planned_trees = byId.has(id) ? site?.planned_trees ?? 0 : null;
        properties.ml_expected_cooling_c = site?.expected_cooling_c ?? (byId.has(id) ? 0 : null);
      }
      return { ...feature, properties };
    }),
  };
}

/** Relative gain of the optimiser over a baseline objective, in percent (null when undefined). */
export function gainPercent(optimised, baseline) {
  const a = toNumber(optimised);
  const b = toNumber(baseline);
  if (a === null || b === null || b === 0) return null;
  return (a / b - 1) * 100;
}

/** Trees per zone as sorted rows with a share of the total, for simple bar displays. */
export function zoneShares(treesByZone = {}) {
  const entries = Object.entries(treesByZone || {}).map(([zone, trees]) => [zone, toNumber(trees) ?? 0]);
  const total = entries.reduce((sum, [, trees]) => sum + trees, 0);
  return entries
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([zone, trees]) => ({ zone, trees, share: total ? trees / total : 0 }));
}

const METRIC_LABELS = {
  significant_decline_cells: "Significant declines",
  endpoint_method_decline_cells: "Endpoint-method declines",
  confirmed_by_landsat: "Confirmed by Landsat",
  landsat_agreement_r: "Landsat agreement (r)",
  declines_expected_by_chance: "Expected by chance",
  binomial_p: "Binomial p",
  significant_increase_cells: "Significant increases",
  fdr_decline_cells: "Declines after FDR",
  pre_2024_decline_increase: "2019–2023 decline / increase",
  k: "Clusters (k)",
  silhouette: "Silhouette",
  bootstrap_ari: "Bootstrap stability (ARI)",
  kmeans_vs_gmm_ari: "K-Means vs GMM (ARI)",
  agreement_with_admin_zones_ari: "Agreement with drawn zones (ARI)",
  flagged: "Cells flagged",
  shortlist: "Review shortlist",
  seed_stability_jaccard: "Seed stability (Jaccard)",
  mae_2025: "MAE 2025",
  r2_2025: "R² 2025",
  persistence_mae_2025: "Persistence MAE 2025",
  skill_vs_persistence: "Skill vs persistence",
  mae_difference_ci95: "MAE difference 95% CI",
  mae_c: "MAE (°C)",
  r2: "R²",
  mean_baseline_mae_c: "Mean-baseline MAE (°C)",
  ndvi_only_r2: "NDVI-only R²",
  campus_cooling_c_per_0_1_ndvi: "Cooling per +0.1 NDVI (°C)",
  campus_cooling_ci95: "Cooling 95% CI (°C)",
  overall_accuracy: "Overall accuracy",
  accuracy_6_class: "Accuracy, 6 classes",
  earth_engine_gbt_6_class: "Earth Engine GBT, 6 classes",
  dynamic_world_6_class: "Dynamic World, 6 classes",
  esa_worldcover_6_class: "ESA WorldCover, 6 classes",
  spatial_cv_accuracy: "Spatial CV accuracy",
  kappa: "Kappa",
  macro_f1: "Macro F1",
  ahp_consistency_ratio: "AHP consistency ratio",
  rank_stability_spearman: "Rank stability (Spearman)",
  robust_top_cells: "Robust top cells",
  gain_over_greedy_pct: "Gain over greedy (%)",
  gain_over_random_pct: "Gain over random (%)",
};

export function metricLabel(key) {
  return METRIC_LABELS[key] || key.replace(/_/g, " ");
}

/** Readable value for a model-card metric (numbers, ranges, small objects). */
export function formatMetric(key, value) {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.map((item) => formatMetric(key, item)).join(" to ");
  if (typeof value === "object") return Object.values(value).join(" / ");
  if (typeof value === "boolean") return value ? "Yes" : "No";
  const numeric = toNumber(value);
  if (numeric === null) return String(value);
  if (key === "binomial_p") return numeric < 0.001 ? numeric.toExponential(1) : numeric.toFixed(3);
  if (key === "skill_vs_persistence") return `${numeric >= 0 ? "+" : ""}${(numeric * 100).toFixed(1)}%`;
  if (Number.isInteger(numeric)) return String(numeric);
  return Math.abs(numeric) < 0.1 ? numeric.toFixed(4) : numeric.toFixed(2);
}

/** Badge tone for a model-card verdict (reuses the badge colours: low = good, moderate = caution). */
export function verdictTone(card) {
  if (card?.status) return "neutral";
  const text = String(card?.verdict || "").toLowerCase();
  if (text.startsWith("does not") || text.includes("not run")) return "moderate";
  return "low";
}
