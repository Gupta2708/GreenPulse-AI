import { describe, expect, it } from "vitest";
import { buildLayerConfigs, formatLayerValue, LAYER_CONFIGS, layerColor } from "../components/map/layerConfig";
import { applyPlan, formatMetric, gainPercent, verdictTone, zoneShares } from "./ml";

const geojson = {
  type: "FeatureCollection",
  features: [
    { type: "Feature", id: "C_1,1", properties: { cell_id: "C_1,1", zone_id: "Z01", scored: true, planned_trees: 10, expected_cooling_c: -0.2 }, geometry: null },
    { type: "Feature", id: "C_2,1", properties: { cell_id: "C_2,1", zone_id: "Z02", scored: true, planned_trees: 0, expected_cooling_c: 0 }, geometry: null },
    { type: "Feature", id: "C_3,1", properties: { cell_id: "C_3,1", zone_id: "Z02", scored: false, planned_trees: null }, geometry: null },
  ],
};

describe("applyPlan", () => {
  it("shows the selected plan on the cells without touching the original features", () => {
    const merged = applyPlan(geojson, [{ cell_id: "C_2,1", planned_trees: 20, expected_cooling_c: -0.3 }]);
    expect(merged.features[0].properties).toMatchObject({ planned_trees: 0, expected_cooling_c: 0 });
    expect(merged.features[1].properties).toMatchObject({ planned_trees: 20, expected_cooling_c: -0.3 });
    expect(merged.features[2].properties.planned_trees).toBeNull(); // unscored fragment: no plan
    expect(geojson.features[0].properties.planned_trees).toBe(10);
  });

  it("returns the input when there is no plan or no geometry", () => {
    expect(applyPlan(geojson, null)).toBe(geojson);
    expect(applyPlan(null, [])).toBeNull();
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

describe("map layers", () => {
  const configs = buildLayerConfigs({ 0: "Moderate vegetation, stable", 1: "Moderate vegetation, declining" });

  it("defaults to the cell priority and keeps one zone layer", () => {
    expect(LAYER_CONFIGS.priority).toMatchObject({ source: "cell", field: "priority_score", group: "engine" });
    expect(Object.values(LAYER_CONFIGS).filter((layer) => layer.source === "zone").map((layer) => layer.id)).toEqual(["zone_priority"]);
  });

  it("colours and labels categorical layers", () => {
    expect(layerColor(configs.trend, -1)).toBe("#a6611a");
    expect(layerColor(configs.trend, 1)).toBe("#018571");
    expect(formatLayerValue(configs.trend, -1)).toBe("Significant decline");
    expect(formatLayerValue(configs.cluster, 1)).toBe("Moderate vegetation, declining");
    expect(formatLayerValue(configs.cluster, null)).toBe("No data");
    expect(configs.cluster.legend.map((item) => item.label)).toEqual(["0: Moderate vegetation, stable", "1: Moderate vegetation, declining"]);
    expect(buildLayerConfigs({})).toBe(LAYER_CONFIGS);
  });

  it("bins continuous layers and marks unscored cells", () => {
    expect(layerColor(configs.priority, 85)).toBe(configs.priority.legend[4].color);
    expect(layerColor(configs.zone_priority, 50.44)).toBe(configs.zone_priority.legend[4].color);
    expect(layerColor(configs.zone_priority, 39.43)).toBe(configs.zone_priority.legend[0].color);
    expect(layerColor(configs.plan, 0)).toBe(configs.plan.legend[0].color);
    expect(formatLayerValue(configs.heat, 42.345)).toBe("42.3 °C");
    expect(formatLayerValue(configs.priority, null)).toBe("Not scored");
    expect(formatLayerValue(configs.ndvi, null)).toBe("N/A");
  });
});
