import { describe, expect, it } from "vitest";
import { buildMlLayerConfigs, formatLayerValue, layerColor } from "../components/map/layerConfig";
import { formatMetric, gainPercent, mergeMlCells, verdictTone, zoneShares } from "./ml";

const geojson = {
  type: "FeatureCollection",
  features: [
    { type: "Feature", id: "C_1,1", properties: { cell_id: "C_1,1", zone_id: "Z01", mean_ndvi: 0.3 }, geometry: null },
    { type: "Feature", id: "C_2,1", properties: { cell_id: "C_2,1", zone_id: "Z02", mean_ndvi: 0.5 }, geometry: null },
    { type: "Feature", id: "C_3,1", properties: { cell_id: "C_3,1", zone_id: "Z02", mean_ndvi: 0.6 }, geometry: null },
  ],
};
const mlCells = [
  { cell_id: "C_1,1", zone_id: "Z01", ml_priority_score: 80, ml_planned_trees: 10, ml_expected_cooling_c: -0.2, other: "x" },
  { cell_id: "C_2,1", zone_id: "Z02", ml_priority_score: 20, ml_planned_trees: 0, ml_expected_cooling_c: 0 },
];

describe("mergeMlCells", () => {
  it("adds ml_* fields without touching the original features", () => {
    const merged = mergeMlCells(geojson, mlCells);
    expect(merged.features[0].properties).toMatchObject({ mean_ndvi: 0.3, ml_priority_score: 80, ml_planned_trees: 10 });
    expect(merged.features[0].properties.other).toBeUndefined();
    expect(merged.features[2].properties.ml_priority_score).toBeUndefined(); // excluded fragment: no ML data
    expect(geojson.features[0].properties.ml_priority_score).toBeUndefined();
  });

  it("replaces the default plan with the selected plan", () => {
    const merged = mergeMlCells(geojson, mlCells, [{ cell_id: "C_2,1", planned_trees: 20, expected_cooling_c: -0.3 }]);
    expect(merged.features[0].properties.ml_planned_trees).toBe(0);
    expect(merged.features[1].properties).toMatchObject({ ml_planned_trees: 20, ml_expected_cooling_c: -0.3 });
    expect(merged.features[2].properties.ml_planned_trees).toBeNull();
  });

  it("returns null without cell geometry", () => {
    expect(mergeMlCells(null, mlCells)).toBeNull();
    expect(mergeMlCells({ features: [] }, mlCells)).toBeNull();
  });
});

describe("plan helpers", () => {
  it("computes the gain over a baseline", () => {
    expect(gainPercent(110, 100)).toBeCloseTo(10);
    expect(gainPercent(5, 0)).toBeNull();
    expect(gainPercent(null, 4)).toBeNull();
  });

  it("orders zones by trees with shares", () => {
    expect(zoneShares({ Z01: 30, Z03: 80, Z02: 30 })).toEqual([
      { zone: "Z03", trees: 80, share: 80 / 140 },
      { zone: "Z01", trees: 30, share: 30 / 140 },
      { zone: "Z02", trees: 30, share: 30 / 140 },
    ]);
  });
});

describe("model card formatting", () => {
  it("formats metrics", () => {
    expect(formatMetric("binomial_p", 1.77e-7)).toBe("1.8e-7");
    expect(formatMetric("skill_vs_persistence", 0.09)).toBe("+9.0%");
    expect(formatMetric("mae_difference_ci95", [-0.0071, -0.0022])).toBe("-0.0071 to -0.0022");
    expect(formatMetric("k", 2)).toBe("2");
    expect(formatMetric("x", null)).toBe("—");
  });

  it("chooses verdict tones", () => {
    expect(verdictTone({ verdict: "Beats persistence (95% CI)" })).toBe("low");
    expect(verdictTone({ verdict: "Does not beat persistence" })).toBe("moderate");
    expect(verdictTone({ status: "waiting", verdict: "Not run yet" })).toBe("neutral");
  });
});

describe("ML map layers", () => {
  const configs = buildMlLayerConfigs({ 0: "Stable", 1: "Declining" });

  it("colours and labels categorical layers", () => {
    expect(layerColor(configs.ml_trend, -1)).toBe("#a6611a");
    expect(layerColor(configs.ml_trend, 1)).toBe("#018571");
    expect(formatLayerValue(configs.ml_trend, -1)).toBe("Significant decline");
    expect(formatLayerValue(configs.ml_cluster, 1)).toBe("Declining");
    expect(formatLayerValue(configs.ml_cluster, null)).toBe("No data");
  });

  it("bins continuous layers", () => {
    expect(layerColor(configs.ml_priority, 85)).toBe(configs.ml_priority.legend[4].color);
    expect(layerColor(configs.ml_plan, 0)).toBe(configs.ml_plan.legend[0].color);
    expect(formatLayerValue(configs.ml_heat, 42.345)).toBe("42.3 °C");
  });
});
