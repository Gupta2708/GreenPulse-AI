import { describe, expect, it } from "vitest";
import fixture from "../test/fixtures/analysis.json";
import { buildSeries, inlineLabel, summarizeSeries } from "./analysis";
import { answerQuestion, QUESTIONS } from "./assistant";
import { interpretComparison, toggleZone } from "./comparison";
import { CRITERIA, engineWeights } from "./constants";
import { buildInsights } from "./insights";
import { cellContributions, flattenZone, scoredCells, zoneContributions } from "./priority";
import { normalizeWeights, sanitizeWeight, scenarioCells, scenarioMatchesOfficial, simulateScenario, spearman, weightsToPercent } from "./scenario";

const { engine, historical } = fixture;
const features = fixture.cells.geojson.features;
const ranking = engine.zones.map(flattenZone);
const official = engineWeights(engine);
const rows = scenarioCells(features);
const only = (key) => Object.fromEntries(CRITERIA.map((criterion) => [criterion.key, criterion.key === key ? 100 : 0]));

describe("decision-engine helpers", () => {
  it("reads the official AHP weights and needs all four", () => {
    expect(Object.keys(official)).toEqual(["heat", "vegetation_deficit", "confirmed_decline", "built_up"]);
    expect(Object.values(official).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 3);
    expect(engineWeights({ method: { ahp: { weights: { heat: 1 } } } })).toBeNull();
    expect(engineWeights(null)).toBeNull();
  });

  it("splits a cell priority into weighted criterion points that add up to it", () => {
    for (const cell of scoredCells(features)) {
      const parts = cellContributions(cell, official);
      expect(parts.reduce((sum, part) => sum + part.points, 0)).toBeCloseTo(cell.priority_score, 1);
      expect(parts.map((part) => part.points)).toEqual([...parts.map((part) => part.points)].sort((a, b) => b - a));
    }
    const unscored = features.find((feature) => !feature.properties.scored).properties;
    expect(cellContributions(unscored, official)).toEqual([]);
  });

  it("uses the API's zone contributions and flattens indicators", () => {
    for (const zone of ranking) {
      const parts = zoneContributions(zone);
      expect(parts.reduce((sum, part) => sum + part.points, 0)).toBeCloseTo(zone.mean_priority, 1);
      expect(zone.green_cover_percent).toBe(zone.indicators.green_cover_percent);
      expect([zone.first_year, zone.latest_year]).toEqual(zone.indicators.ndvi_change_years);
    }
  });
});

describe("Scenario Lab maths", () => {
  it("normalises raw weights to 100% and rejects unusable input", () => {
    const result = normalizeWeights({ heat: 50, vegetation_deficit: 50, confirmed_decline: 0, built_up: 0 });
    expect(result.valid).toBe(true);
    expect(result.effective.heat).toBe(0.5);
    expect(Object.values(result.effective).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 10);
    expect(sanitizeWeight(-5)).toBe(0);
    expect(sanitizeWeight(250)).toBe(100);
    expect(sanitizeWeight("abc")).toBeNull();
    expect(sanitizeWeight(Infinity)).toBeNull();
  });

  it("refuses an all-zero scenario instead of dividing by zero", () => {
    const result = simulateScenario(rows, { heat: 0, vegetation_deficit: 0, confirmed_decline: 0, built_up: 0 }, official);
    expect(result.valid).toBe(false);
    expect(result.cells).toEqual([]);
  });

  it("reproduces the official ranking with the official weights", () => {
    const weights = weightsToPercent(official);
    expect(weights).toEqual({ heat: 35.1, vegetation_deficit: 35.1, confirmed_decline: 18.9, built_up: 10.9 });
    expect(scenarioMatchesOfficial(weights, official)).toBe(true);
    const result = simulateScenario(rows, weights, official);
    expect(result.topK).toBe(40);
    expect(result.overlap).toBe(40);
    expect(result.spearman).toBeCloseTo(1, 10);
    expect(result.cells.every((cell) => cell.rankChange === 0)).toBe(true);
    expect(result.zones.every((zone) => zone.rankChange === 0 && Math.abs(zone.meanDelta) < 1e-9)).toBe(true);
    // The recomputed official priority equals the engine's saved cell priority.
    const saved = new Map(scoredCells(features).map((cell) => [cell.cell_id, cell.priority_score]));
    for (const cell of result.cells) expect(cell.officialScore).toBeCloseTo(saved.get(cell.cell_id), 1);
  });

  it("re-ranks cells and zones under hypothetical weights without mutating the input", () => {
    const snapshot = JSON.stringify(rows);
    const result = simulateScenario(rows, only("heat"), official);
    expect(JSON.stringify(rows)).toBe(snapshot);
    expect(result.effective.heat).toBe(1);
    const hottest = Math.max(...rows.map((row) => row.scores.heat));
    expect(rows.find((row) => row.id === result.cells[0].cell_id).scores.heat).toBe(hottest);
    expect(result.spearman).toBeLessThan(1);
    expect(result.overlap).toBeLessThanOrEqual(40);
    expect(result.entered.length).toBe(result.left.length);
    expect(result.zones.map((zone) => zone.scenarioRank).sort()).toEqual([1, 2, 3, 4, 5]);
  });

  it("averages zones by cell area, as the engine does", () => {
    const cell = (id, zone, area, score) => ({
      properties: { cell_id: id, zone_id: zone, zone_name: zone, scored: true, cell_area_m2: area, ...Object.fromEntries(CRITERIA.map((c) => [c.scoreField, score])) },
    });
    const input = scenarioCells([cell("A", "Z1", 100, 80), cell("B", "Z1", 300, 40), cell("C", "Z2", 400, 60), cell("D", "Z2", 400, null)]);
    expect(input).toHaveLength(3); // a cell without all four scores is skipped
    const result = simulateScenario(input, { heat: 25, vegetation_deficit: 25, confirmed_decline: 25, built_up: 25 }, official, { topK: 1 });
    const z1 = result.zones.find((zone) => zone.zone_id === "Z1");
    expect(z1.scenarioMean).toBeCloseTo((80 * 100 + 40 * 300) / 400, 10);
    expect(z1.scenarioRank).toBe(2);
    expect(result.topK).toBe(1);
    expect(result.cells[0].cell_id).toBe("A");
  });

  it("handles extreme and non-finite raw weights safely", () => {
    const result = simulateScenario(rows, { heat: 1e9, vegetation_deficit: "NaN", confirmed_decline: -50, built_up: Infinity }, official);
    expect(result.valid).toBe(true);
    expect(result.raw).toEqual({ heat: 100, vegetation_deficit: 0, confirmed_decline: 0, built_up: 0 });
    for (const cell of result.cells) expect(Number.isFinite(cell.scenarioScore)).toBe(true);
    expect(simulateScenario(rows, only("heat"), null).valid).toBe(true);
    expect(simulateScenario(rows, only("heat"), null).cells).toEqual([]); // no official weights, no comparison
  });

  it("computes Spearman with average ranks for ties", () => {
    expect(spearman([1, 2, 3, 4], [10, 20, 30, 40])).toBeCloseTo(1, 10);
    expect(spearman([1, 2, 3, 4], [4, 3, 2, 1])).toBeCloseTo(-1, 10);
    expect(spearman([1, 1, 2], [1, 2, 3])).toBeCloseTo(0.866, 3);
    expect(spearman([1], [1])).toBeNull();
    expect(spearman([1, 1, 1], [1, 2, 3])).toBeNull();
  });
});

describe("insights, comparison and guided answers", () => {
  it("derives deterministic insights from the decision engine", () => {
    const insights = buildInsights(ranking, features);
    const byId = Object.fromEntries(insights.map((item) => [item.id, item]));
    expect(byId["highest-priority"].location).toBe("Central Zone");
    expect(byId["highest-priority"].value).toBe("50.44");
    expect(byId["top-cell"].cellId).toBe(engine.top_cells[0].cell_id);
    expect(byId["confirmed-decline"].unit).toBe("of 62 cells");
    expect(byId["plantable-potential"].unit).toBe("of 64 cells");
    for (const insight of insights) expect(insight.evidence.length).toBeGreaterThan(0);
    expect(JSON.stringify(insights)).not.toMatch(/PM stress|official score/);
  });

  it("returns no insights rather than invented ones when data is missing", () => {
    expect(buildInsights([], [])).toEqual([]);
  });

  it("keeps comparison selections stable and capped", () => {
    expect(toggleZone(["Z01", "Z02"], "Z03")).toEqual(["Z01", "Z02", "Z03"]);
    expect(toggleZone(["Z01", "Z02", "Z03"], "Z04")).toEqual(["Z01", "Z02", "Z03"]);
    expect(toggleZone(["Z01", "Z02", "Z03"], "Z02")).toEqual(["Z01", "Z03"]);
  });

  it("explains a comparison from the weighted criterion points", () => {
    const [z03, z05] = ranking;
    const sentences = interpretComparison([z05, z03]);
    expect(sentences[0]).toMatch(/^Central Zone is 5\.39 points above South-West Zone, mainly from /);
    expect(sentences.at(-1)).toMatch(/top 40/);
    expect(interpretComparison([z03])).toEqual([]);
  });

  it("answers every guided question or reports it as unavailable", () => {
    const context = { ranking, engine, environment: null, cells: features };
    for (const question of QUESTIONS) {
      const answer = answerQuestion(question.id, context);
      expect(answer.title).toBe(question.text);
      expect(["answered", "unavailable"]).toContain(answer.status);
    }
    expect(answerQuestion("top-zone", context).summary).toContain("Central Zone");
    expect(answerQuestion("method", context).points).toHaveLength(4);
    expect(answerQuestion("air", context).summary).toMatch(/^No\./);
    expect(answerQuestion("robustness", context).summary).toContain("0.991");
    expect(answerQuestion("top-zone", { ranking: [] }).status).toBe("unavailable");
    expect(answerQuestion("method", { ranking: [] }).status).toBe("unavailable");
    expect(answerQuestion("sensors", context).summary).toMatch(/^No\./);
  });

  it("refuses out-of-scope questions instead of inventing an answer", () => {
    const context = { ranking, engine, environment: { has_modelled_values: true, averages_24h: { pm2_5: 100 } }, cells: [] };
    for (const id of ["species", "forecast", "not-a-question"]) {
      const answer = answerQuestion(id, context);
      expect(answer.status).toBe("unavailable");
      expect(answer.zoneId ?? null).toBeNull();
      // No figures that could be mistaken for results.
      expect(JSON.stringify(answer)).not.toMatch(/\d+\.\d{2}/);
      expect(JSON.stringify(answer)).not.toContain("100");
    }
    expect(answerQuestion("species", context).summary).toMatch(/^Not answered/);
    expect(answerQuestion("forecast", context).summary).toMatch(/does not forecast/);
  });

  it("summarises vegetation series with explicit thresholds", () => {
    const series = buildSeries(historical, { idField: "zone_id", id: "Z01", field: "mean_ndvi" });
    expect(series).toHaveLength(8);
    const summary = summarizeSeries(series, "ndvi");
    expect([summary.baselineYear, summary.latestYear]).toEqual([2018, 2025]);
    expect(summary.change).toBeCloseTo(-0.0883, 4);
    expect(summary.status).toBe("Declining");
    expect(summarizeSeries(buildSeries(historical, { idField: "zone_id", id: "Z03", field: "mean_ndvi" }), "ndvi").status).toBe("Stable");
    expect(summarizeSeries([{ year: 2020, value: null }], "ndvi").status).toBe("Unavailable");
  });

  it("keeps acronyms when inlining labels", () => {
    expect(inlineLabel("NDVI change")).toBe("NDVI change");
    expect(inlineLabel("Summer heat")).toBe("summer heat");
  });
});
