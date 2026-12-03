/**
 * Scenario Lab: a hypothetical re-weighting of the four decision criteria over the 403 scored
 * 50 m cells. It reuses the engine's 0–100 criterion scores, recomputes priority = Σ wᵢ·scoreᵢ in
 * the browser, ranks the cells, averages them per zone (area-weighted, as the engine does) and
 * compares the result with the official AHP ranking. It never changes the official results.
 */
import { CRITERIA, DEFAULT_TOP_K } from "./constants";
import { toNumber } from "./numbers";

export const MAX_WEIGHT = 100;

/** Fractions (0.3509…) → percentages with one decimal (35.1). */
export function weightsToPercent(weights) {
  return Object.fromEntries(CRITERIA.map((criterion) => [criterion.key, Math.round((toNumber(weights?.[criterion.key]) ?? 0) * 1000) / 10]));
}

/** Coerce user input into a finite weight in [0, MAX_WEIGHT]; returns null for unusable input. */
export function sanitizeWeight(value) {
  const parsed = toNumber(value);
  if (parsed === null) return null;
  return Math.min(Math.max(parsed, 0), MAX_WEIGHT);
}

export function normalizeWeights(rawWeights) {
  const cleaned = Object.fromEntries(CRITERIA.map((criterion) => [criterion.key, sanitizeWeight(rawWeights?.[criterion.key]) ?? 0]));
  const total = Object.values(cleaned).reduce((sum, value) => sum + value, 0);
  if (!(total > 0)) return { valid: false, total: 0, raw: cleaned, effective: null };
  const effective = Object.fromEntries(CRITERIA.map((criterion) => [criterion.key, cleaned[criterion.key] / total]));
  return { valid: true, total, raw: cleaned, effective };
}

export function scenarioMatchesOfficial(rawWeights, officialWeights) {
  if (!officialWeights) return false;
  const normalized = normalizeWeights(rawWeights);
  if (!normalized.valid) return false;
  // Percent weights carry one decimal, so allow that rounding.
  return CRITERIA.every((criterion) => Math.abs(normalized.effective[criterion.key] - officialWeights[criterion.key]) < 1e-3);
}

const weighted = (cell, weights) => CRITERIA.reduce((total, criterion) => total + weights[criterion.key] * cell.scores[criterion.key], 0);

/** Order by score (desc) with a stable tie-break on ID; returns Map id → 1-based position. */
function positions(rows, key) {
  const ordered = [...rows].sort((a, b) => b[key] - a[key] || String(a.id).localeCompare(String(b.id)));
  return new Map(ordered.map((row, index) => [row.id, index + 1]));
}

/** Average ranks (ties share the mean position), as used by Spearman's rho. */
function averageRanks(values) {
  const order = values.map((value, index) => ({ value, index })).sort((a, b) => a.value - b.value);
  const ranks = new Array(values.length);
  let start = 0;
  while (start < order.length) {
    let end = start;
    while (end + 1 < order.length && Math.abs(order[end + 1].value - order[start].value) < 1e-9) end += 1;
    const rank = (start + end) / 2 + 1;
    for (let i = start; i <= end; i += 1) ranks[order[i].index] = rank;
    start = end + 1;
  }
  return ranks;
}

/** Spearman rank correlation of two equal-length numeric arrays (null when undefined). */
export function spearman(a, b) {
  if (a.length !== b.length || a.length < 2) return null;
  const ra = averageRanks(a);
  const rb = averageRanks(b);
  const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
  const ma = mean(ra);
  const mb = mean(rb);
  let num = 0;
  let da = 0;
  let db = 0;
  for (let i = 0; i < ra.length; i += 1) {
    num += (ra[i] - ma) * (rb[i] - mb);
    da += (ra[i] - ma) ** 2;
    db += (rb[i] - mb) ** 2;
  }
  return da && db ? num / Math.sqrt(da * db) : null;
}

/** Scored cells with all four criterion scores, ready for re-weighting. */
export function scenarioCells(cellFeatures) {
  const rows = [];
  for (const feature of cellFeatures || []) {
    const cell = feature?.properties || feature;
    if (!cell?.scored) continue;
    const scores = Object.fromEntries(CRITERIA.map((criterion) => [criterion.key, toNumber(cell[criterion.scoreField])]));
    if (Object.values(scores).some((value) => value === null)) continue;
    rows.push({
      id: String(cell.cell_id),
      zone_id: String(cell.zone_id),
      zone_name: cell.zone_name || String(cell.zone_id),
      area: toNumber(cell.cell_area_m2) ?? 1,
      scores,
    });
  }
  return rows;
}

/**
 * Re-rank cells and zones under hypothetical weights.
 * The official side is recomputed from the same criterion scores with the official weights, so the
 * official weights reproduce the official order exactly (overlap = top-k, Spearman = 1).
 */
export function simulateScenario(cellRows, rawWeights, officialWeights, { topK = DEFAULT_TOP_K, topCellLimit = 10 } = {}) {
  const normalized = normalizeWeights(rawWeights);
  const empty = { ...normalized, cells: [], zones: [], topCells: [], topK, overlap: null, jaccard: null, spearman: null, entered: [], left: [] };
  if (!normalized.valid || !officialWeights || !cellRows?.length) return empty;

  // Weights that match the official ones up to the one-decimal percent rounding use the exact
  // official weights, so "Reset to official" reproduces the official order without rounding ties.
  const applied = scenarioMatchesOfficial(rawWeights, officialWeights) ? officialWeights : normalized.effective;
  const rows = cellRows.map((cell) => ({ ...cell, official: weighted(cell, officialWeights), scenario: weighted(cell, applied) }));
  const officialPos = positions(rows, "official");
  const scenarioPos = positions(rows, "scenario");
  const k = Math.min(topK, rows.length);
  const officialTop = new Set(rows.filter((row) => officialPos.get(row.id) <= k).map((row) => row.id));
  const scenarioTop = new Set(rows.filter((row) => scenarioPos.get(row.id) <= k).map((row) => row.id));
  const overlap = [...scenarioTop].filter((id) => officialTop.has(id)).length;
  const union = new Set([...officialTop, ...scenarioTop]).size;

  const cells = rows
    .map((row) => ({
      cell_id: row.id,
      zone_id: row.zone_id,
      zone_name: row.zone_name,
      officialScore: row.official,
      scenarioScore: row.scenario,
      officialRank: officialPos.get(row.id),
      scenarioRank: scenarioPos.get(row.id),
      rankChange: officialPos.get(row.id) - scenarioPos.get(row.id),
      inOfficialTop: officialTop.has(row.id),
      inScenarioTop: scenarioTop.has(row.id),
    }))
    .sort((a, b) => a.scenarioRank - b.scenarioRank);

  const byZone = new Map();
  for (const row of rows) {
    const zone = byZone.get(row.zone_id) || { zone_id: row.zone_id, zone_name: row.zone_name, area: 0, official: 0, scenario: 0, cells: 0, officialTop: 0, scenarioTop: 0 };
    zone.area += row.area;
    zone.official += row.official * row.area;
    zone.scenario += row.scenario * row.area;
    zone.cells += 1;
    if (officialTop.has(row.id)) zone.officialTop += 1;
    if (scenarioTop.has(row.id)) zone.scenarioTop += 1;
    byZone.set(row.zone_id, zone);
  }
  const zoneRows = [...byZone.values()].map((zone) => ({
    id: zone.zone_id,
    zone_id: zone.zone_id,
    zone_name: zone.zone_name,
    cells: zone.cells,
    officialMean: zone.official / zone.area,
    scenarioMean: zone.scenario / zone.area,
    officialTopK: zone.officialTop,
    scenarioTopK: zone.scenarioTop,
  }));
  const zoneOfficial = positions(zoneRows, "officialMean");
  const zoneScenario = positions(zoneRows, "scenarioMean");
  const zones = zoneRows
    .map(({ id, ...zone }) => {
      const officialRank = zoneOfficial.get(id);
      const scenarioRank = zoneScenario.get(id);
      return { ...zone, officialRank, scenarioRank, rankChange: officialRank - scenarioRank, meanDelta: zone.scenarioMean - zone.officialMean };
    })
    .sort((a, b) => a.scenarioRank - b.scenarioRank);

  return {
    ...normalized,
    cells,
    zones,
    topCells: cells.slice(0, topCellLimit),
    topK: k,
    overlap,
    jaccard: union ? overlap / union : null,
    spearman: spearman(rows.map((row) => row.scenario), rows.map((row) => row.official)),
    entered: cells.filter((cell) => cell.inScenarioTop && !cell.inOfficialTop),
    left: cells.filter((cell) => cell.inOfficialTop && !cell.inScenarioTop).sort((a, b) => a.officialRank - b.officialRank),
  };
}
