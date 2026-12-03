import { NO_DATA_COLOR, PRIORITY_COLORS } from "../../lib/palette";
import { formatNumber, toNumber } from "../../lib/numbers";

// Single-hue sequential ramps (ColorBrewer Greens / Oranges / Blues) and a diverging
// brown-teal ramp (BrBG) with a neutral midpoint for signed NDVI change.
const GREENS = ["#edf8e9", "#bae4b3", "#74c476", "#31a354", "#006d2c"];
const ORANGES = ["#feedde", "#fdbe85", "#fd8d3c", "#e6550d", "#a63603"];
const BLUES = ["#eff3ff", "#bdd7e7", "#6baed6", "#3182bd", "#08519c"];
const DIVERGING = ["#a6611a", "#dfc27d", "#d9d9d4", "#80cdc1", "#018571"];

const bins = (ramp, edges, labels) => ramp.map((color, index) => ({ max: edges[index], label: labels[index], color }));

const percentBins = (ramp) => bins(ramp, [20, 40, 60, 80, Infinity], ["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"]);
const sparsePercentBins = (ramp) => bins(ramp, [0, 25, 50, 75, Infinity], ["0%", "0–25%", "25–50%", "50–75%", "75–100%"]);

export const LAYER_GROUPS = [
  { id: "score", label: "Zone score" },
  { id: "vegetation", label: "Vegetation" },
  { id: "pressure", label: "Land pressure" },
  { id: "water", label: "Moisture" },
];

export const LAYER_CONFIGS = {
  priority: {
    id: "priority",
    label: "Priority",
    group: "score",
    source: "zone",
    field: "priority_class",
    description: "Official zone-level priority class (rule-based score).",
    sourceLabel: "Official rule-based score",
    legend: Object.entries(PRIORITY_COLORS).map(([label, color]) => ({ label, color })),
  },
  ndvi: {
    id: "ndvi",
    label: "NDVI",
    group: "vegetation",
    source: "cell",
    field: "mean_ndvi",
    decimals: 3,
    description: "Mean NDVI per 50 m cell. Higher values indicate denser green vegetation.",
    sourceLabel: "Sentinel-2 · current composite",
    legend: bins(GREENS, [0.2, 0.3, 0.4, 0.5, Infinity], ["≤ 0.20", "0.20–0.30", "0.30–0.40", "0.40–0.50", "> 0.50"]),
  },
  green_cover: {
    id: "green_cover",
    label: "Green cover",
    group: "vegetation",
    source: "cell",
    field: "green_cover_percent",
    unit: "%",
    decimals: 1,
    description: "Share of the cell above the project-calibrated NDVI green threshold.",
    sourceLabel: "Sentinel-2 · current composite",
    legend: percentBins(GREENS),
  },
  tree_cover: {
    id: "tree_cover",
    label: "Tree cover",
    group: "vegetation",
    source: "cell",
    field: "tree_percent",
    unit: "%",
    decimals: 1,
    description: "Dynamic World tree class share (supporting ~10 m indicator).",
    sourceLabel: "Dynamic World",
    legend: sparsePercentBins(GREENS),
  },
  decline: {
    id: "decline",
    label: "NDVI change",
    group: "vegetation",
    source: "cell",
    field: "ndvi_change",
    decimals: 3,
    signed: true,
    description: "Latest minus baseline Sentinel-2 seasonal NDVI. Brown = decline, teal = gain.",
    sourceLabel: "Sentinel-2 · seasonal composites",
    legend: bins(DIVERGING, [-0.1, -0.02, 0.02, 0.1, Infinity], ["≤ −0.10", "−0.10 to −0.02", "−0.02 to +0.02", "+0.02 to +0.10", "> +0.10"]),
  },
  built_up: {
    id: "built_up",
    label: "Built-up",
    group: "pressure",
    source: "cell",
    field: "built_up_percent",
    unit: "%",
    decimals: 1,
    description: "Dynamic World built-up class share (supporting indicator, not building footprints).",
    sourceLabel: "Dynamic World",
    legend: percentBins(ORANGES),
  },
  ndbi: {
    id: "ndbi",
    label: "NDBI",
    group: "pressure",
    source: "cell",
    field: "mean_ndbi",
    decimals: 3,
    signed: true,
    description: "Normalized difference built-up index. Higher values suggest more built surfaces.",
    sourceLabel: "Sentinel-2 · current composite",
    legend: bins(ORANGES, [-0.15, -0.05, 0.05, 0.1, Infinity], ["≤ −0.15", "−0.15 to −0.05", "−0.05 to 0.05", "0.05–0.10", "> 0.10"]),
  },
  plantable: {
    id: "plantable",
    label: "Plantable potential",
    group: "pressure",
    source: "cell",
    field: "potential_plantable_percent",
    unit: "%",
    decimals: 1,
    description: "Mapped potential-plantable land-cover share. Not a validated planting site; needs ground review.",
    sourceLabel: "Dynamic World-derived",
    legend: sparsePercentBins(GREENS),
  },
  ndwi: {
    id: "ndwi",
    label: "NDWI",
    group: "water",
    source: "cell",
    field: "mean_ndwi",
    decimals: 3,
    signed: true,
    description: "Normalized difference water index. Higher values indicate more surface moisture.",
    sourceLabel: "Sentinel-2 · current composite",
    legend: bins(BLUES, [-0.5, -0.4, -0.3, -0.2, Infinity], ["≤ −0.50", "−0.50 to −0.40", "−0.40 to −0.30", "−0.30 to −0.20", "> −0.20"]),
  },
};

export const LAYER_IDS = Object.keys(LAYER_CONFIGS);
export const NO_DATA_LEGEND = { label: "No data", color: NO_DATA_COLOR };

export function layerColor(config, value) {
  if (!config) return NO_DATA_COLOR;
  if (config.id === "priority") return PRIORITY_COLORS[value] || NO_DATA_COLOR;
  const numeric = toNumber(value);
  if (numeric === null) return NO_DATA_COLOR;
  return config.legend.find((item) => numeric <= item.max)?.color || NO_DATA_COLOR;
}

export function formatLayerValue(config, value) {
  if (config?.id === "priority") return value || "Not ranked";
  if (config?.valueLabels) {
    const numeric = toNumber(value);
    return numeric === null ? "No data" : config.valueLabels[String(numeric)] ?? formatNumber(numeric, config.decimals ?? 0);
  }
  return formatNumber(value, config?.decimals ?? 1, { suffix: config?.unit || "", signed: Boolean(config?.signed) });
}

// ---- Experimental ML layers (ML Intelligence view only; never shown as the official score) ----

const REDS = ["#fff5eb", "#fdd0a2", "#fd8d3c", "#d94801", "#7f2704"];
const PURPLES = ["#f2f0f7", "#cbc9e2", "#9e9ac8", "#756bb1", "#54278f"];
const HEAT = ["#4575b4", "#91bfdb", "#fee090", "#fc8d59", "#d73027"];
const CLUSTER_COLORS = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02"];

export const ML_LAYER_ORDER = ["ml_priority", "ml_robust", "ml_trend", "ml_cluster", "ml_anomaly", "ml_heat", "ml_plan"];

/** Layer definitions for the ML Intelligence map. Cluster names come from the pipeline output. */
export function buildMlLayerConfigs(clusterLabels = {}) {
  const clusterIds = Object.keys(clusterLabels).map(Number).filter(Number.isFinite).sort((a, b) => a - b);
  const ids = clusterIds.length ? clusterIds : [0, 1];
  const clusterLegend = ids.map((id, index) => ({
    max: index === ids.length - 1 ? Infinity : id,
    label: `${id}: ${clusterLabels[String(id)] || `Cluster ${id}`}`,
    color: CLUSTER_COLORS[index % CLUSTER_COLORS.length],
  }));
  const common = { source: "cell", group: "ml", experimental: true };
  return {
    ml_priority: {
      ...common, id: "ml_priority", label: "ML priority", field: "ml_priority_score", decimals: 1, unit: " / 100", legendUnit: " (0–100)",
      description: "AHP-weighted cell priority from summer heat, low vegetation, confirmed decline and built-up index. Experimental; not the official zone score.",
      sourceLabel: "M8 decision engine", tooltipNote: "Experimental cell priority (not the official score)",
      legend: bins(REDS, [20, 40, 60, 80, Infinity], ["0–20", "20–40", "40–60", "60–80", "80–100"]),
    },
    ml_robust: {
      ...common, id: "ml_robust", label: "Robustness", field: "ml_top_k_probability", decimals: 2,
      description: "Share of 2,000 random weight draws in which the cell stays in the top 40. High = a safe choice whatever the exact weights.",
      sourceLabel: "M8 Monte Carlo robustness", tooltipNote: "Probability of staying in the top 40",
      legend: bins(PURPLES, [0.2, 0.4, 0.6, 0.8, Infinity], ["0–0.2", "0.2–0.4", "0.4–0.6", "0.6–0.8", "0.8–1"]),
    },
    ml_trend: {
      ...common, id: "ml_trend", label: "Real trend", field: "ml_trend_code",
      description: "Mann-Kendall test on 8 Oct–Dec Sentinel-2 composites (2018–2025): only statistically significant trends are coloured.",
      sourceLabel: "M1 trend test", tooltipNote: "Statistical trend test (p < 0.05)",
      valueLabels: { "-1": "Significant decline", 0: "No significant trend", 1: "Significant increase" },
      legend: [
        { max: -1, label: "Significant decline", color: "#a6611a" },
        { max: 0, label: "No significant trend", color: "#d9d9d4" },
        { max: Infinity, label: "Significant increase", color: "#018571" },
      ],
    },
    ml_cluster: {
      ...common, id: "ml_cluster", label: "Clusters", field: "ml_cluster",
      description: "K-Means clusters of NDVI level, trend and year-to-year volatility. Data-driven zones, independent of the five drawn zones.",
      sourceLabel: "M2 clustering", tooltipNote: "Data-driven cluster",
      valueLabels: Object.fromEntries(ids.map((id) => [String(id), clusterLabels[String(id)] || `Cluster ${id}`])),
      legend: clusterLegend,
    },
    ml_anomaly: {
      ...common, id: "ml_anomaly", label: "Anomalies", field: "ml_anomaly_score", decimals: 3,
      description: "Isolation Forest anomaly score. Higher = more unusual vegetation history; a shortlist for imagery or field review.",
      sourceLabel: "M3 Isolation Forest", tooltipNote: "Anomaly score (review shortlist, not a diagnosis)",
      legend: bins(PURPLES, [0.42, 0.45, 0.5, 0.55, Infinity], ["≤ 0.42", "0.42–0.45", "0.45–0.50", "0.50–0.55", "> 0.55"]),
    },
    ml_heat: {
      ...common, id: "ml_heat", label: "Summer heat", field: "ml_lst_mean", decimals: 1, unit: " °C",
      description: "Mean April–June land surface temperature 2014–2025 (Landsat 8/9 thermal; 100 m native, so smoothed at 50 m).",
      sourceLabel: "M6 Landsat LST", tooltipNote: "Mean summer surface temperature",
      legend: bins(HEAT, [40.5, 41.3, 42, 42.8, Infinity], ["≤ 40.5 °C", "40.5–41.3 °C", "41.3–42.0 °C", "42.0–42.8 °C", "> 42.8 °C"]),
    },
    ml_plan: {
      ...common, id: "ml_plan", label: "Planting plan", field: "ml_planned_trees", decimals: 0, unit: " trees", legendUnit: "",
      description: "Trees allocated by the optimiser for the selected number of trees. Decision support for ground review.",
      sourceLabel: "M8 planting optimiser", tooltipNote: "Optimised allocation (decision support)",
      legend: [
        { max: 0, label: "Not planted", color: "#e7e7e0" },
        { max: 10, label: "10 trees", color: "#74c476" },
        { max: 20, label: "11–20 trees", color: "#31a354" },
        { max: Infinity, label: "> 20 trees", color: "#006d2c" },
      ],
    },
  };
}
