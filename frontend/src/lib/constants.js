/**
 * The four decision criteria of the AHP-weighted decision engine, in the backend's order
 * (also the stacking and colour order). Weights always come from the API (`engine.method.ahp`).
 */
export const CRITERIA = [
  {
    key: "heat",
    label: "Summer heat",
    short: "Heat",
    scoreField: "heat_score",
    rawField: "heat_raw",
    rawUnit: " °C",
    rawDecimals: 1,
    description: "Mean April–June land surface temperature 2014–2025 (Landsat). Higher = hotter.",
  },
  {
    key: "vegetation_deficit",
    label: "Vegetation deficit",
    short: "Low vegetation",
    scoreField: "vegetation_deficit_score",
    rawField: "vegetation_deficit_raw",
    rawUnit: "",
    rawDecimals: 3,
    description: "1 − mean Sentinel-2 NDVI 2018–2025. Higher = less green.",
  },
  {
    key: "confirmed_decline",
    label: "Confirmed decline",
    short: "Decline",
    scoreField: "confirmed_decline_score",
    rawField: "confirmed_decline_raw",
    rawUnit: " NDVI/yr",
    rawDecimals: 4,
    description: "NDVI loss rate, counted only where the monthly seasonal-Kendall test is significant and the annual Sen slope is also negative.",
  },
  {
    key: "built_up",
    label: "Built-up",
    short: "Built-up",
    scoreField: "built_up_score",
    rawField: "built_up_raw",
    rawUnit: " NDBI",
    rawDecimals: 3,
    description: "Normalised Difference Built-up Index 2025. Higher = more paved or roofed.",
  },
];

export const CRITERION_KEYS = CRITERIA.map((criterion) => criterion.key);
export const DEFAULT_TOP_K = 40;

export const AIR_QUALITY_LABEL = "Modelled air-quality estimates near TIET campus, not readings from campus sensors.";

export const CAMPUS = {
  name: "Thapar Institute of Engineering and Technology",
  shortName: "TIET campus",
  city: "Patiala, Punjab, India",
  latitude: 30.356,
  longitude: 76.367,
};

/** Official AHP weights (fractions summing to 1) from the engine block, or null when unavailable. */
export function engineWeights(engine) {
  const weights = engine?.method?.ahp?.weights;
  if (!weights || CRITERIA.some((criterion) => typeof weights[criterion.key] !== "number")) return null;
  return weights;
}

/** Criterion metadata plus the API's weight and data-source note for each criterion. */
export function criteriaWithMethod(engine) {
  const byKey = new Map((engine?.method?.criteria || []).map((item) => [item.key, item]));
  return CRITERIA.map((criterion) => ({ ...criterion, weight: byKey.get(criterion.key)?.weight ?? null, data: byKey.get(criterion.key)?.data ?? null }));
}
