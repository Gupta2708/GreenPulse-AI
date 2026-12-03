/**
 * Helpers over the decision-engine outputs: per-cell and per-zone criterion contributions.
 * Points = AHP weight × criterion score (0–100); the points of a cell add up to its priority.
 */
import { CRITERIA } from "./constants";
import { toNumber } from "./numbers";

/** Weighted points per criterion for one cell (largest first). Empty for unscored cells or without weights. */
export function cellContributions(cell, weights) {
  if (!cell || !weights || toNumber(cell.priority_score) === null) return [];
  return CRITERIA.map((criterion) => {
    const score = toNumber(cell[criterion.scoreField]);
    const weight = toNumber(weights[criterion.key]) ?? 0;
    return { ...criterion, weight, score, raw: toNumber(cell[criterion.rawField]), points: score === null ? null : weight * score };
  }).sort((a, b) => (b.points ?? -1) - (a.points ?? -1));
}

/** Zone contributions as served by the API, enriched with the frontend criterion metadata (largest first). */
export function zoneContributions(zone) {
  const byKey = new Map((zone?.contributions || []).map((item) => [item.key, item]));
  return CRITERIA.map((criterion) => {
    const item = byKey.get(criterion.key) || {};
    return {
      ...criterion,
      weight: toNumber(item.weight),
      score: toNumber(item.score ?? zone?.criteria?.[criterion.key]),
      points: toNumber(item.points),
    };
  }).sort((a, b) => (b.points ?? -1) - (a.points ?? -1));
}

/** The two largest contributors, as items with label and points. */
export function topCriteria(parts, count = 2) {
  return parts.filter((item) => item.points !== null).slice(0, count);
}

/** Criterion points in fixed CRITERIA order (for stacked bars, whose colours follow that order). */
export function pointsInOrder(parts) {
  const byKey = new Map(parts.map((item) => [item.key, item]));
  return CRITERIA.map((criterion, index) => ({ ...(byKey.get(criterion.key) || criterion), index }));
}

/** A zone indicator (green cover, tree cover…) from the engine zone payload. */
export function indicator(zone, key) {
  return toNumber(zone?.indicators?.[key]);
}

/** Scored cells (feature properties) from the 50 m GeoJSON. */
export function scoredCells(features) {
  return (features || []).map((feature) => feature?.properties || feature).filter((cell) => cell?.scored && toNumber(cell.priority_score) !== null);
}

/**
 * A zone row for the views: the engine zone plus its descriptive indicators at the top level
 * (green_cover_percent, tree_percent, ndvi_change, …) and the NDVI-change years.
 */
export function flattenZone(zone) {
  const indicators = zone?.indicators || {};
  const years = indicators.ndvi_change_years || [];
  return { ...indicators, ...zone, first_year: years[0] ?? null, latest_year: years[1] ?? null };
}
