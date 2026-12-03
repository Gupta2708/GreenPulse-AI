/**
 * Pure helpers for the Air Quality page (Part B results from /api/air/*).
 * Every number comes from the API; these functions only reshape and label it.
 */

export const STATIONS = ["Patiala", "Ludhiana", "Khanna", "Mandi Gobindgarh"];
export const DEFAULT_STATION = "Patiala";

const finite = (value) => (typeof value === "number" && Number.isFinite(value) ? value : null);

/** 0.262 -> "26%" (null-safe). */
export function shareText(share, digits = 0) {
  const value = finite(share);
  return value === null ? "N/A" : `${(value * 100).toFixed(digits)}%`;
}

/** Signed percent change: -58.17 -> "−58%". */
export function changeText(pct) {
  const value = finite(pct);
  if (value === null) return "N/A";
  const rounded = Math.round(value);
  return `${rounded > 0 ? "+" : rounded < 0 ? "−" : ""}${Math.abs(rounded)}%`;
}

/** Mann-Kendall p-value in plain words. */
export function pValueText(p) {
  const value = finite(p);
  if (value === null) return "p unavailable";
  const shown = value < 0.001 ? "< 0.001" : `= ${value.toFixed(value < 0.1 ? 3 : 2)}`;
  return `p ${shown} (${value < 0.05 ? "significant" : "not significant"})`;
}

/** Yearly Oct-Nov rows -> stacked bars: PM2.5 without fires + fire contribution, observed mean as a dot. */
export function burnSeasonRows(rows) {
  return (rows || [])
    .filter((row) => finite(row?.year) !== null)
    .map((row) => ({
      year: String(row.year),
      withoutFires: finite(row.without_fires),
      fireContribution: finite(row.fire_part),
      observed: finite(row.observed_pm25),
      firesPerDay: finite(row.fires_200km),
      otherPm25: finite(row.non_fire_pm25),
      unhealthyShare: finite(row.unhealthy_share),
    }));
}

/** Daily season series -> chart rows with a short date label. */
export function seasonRows(series) {
  return (series || []).map((row) => ({
    date: row.date,
    label: shortDate(row.date),
    observed: finite(row.observed),
    model: finite(row.model),
    withoutFires: finite(row.model_without_fires),
    cams: finite(row.cams),
    upwindFires: finite(row.upwind_fires),
  }));
}

export function shortDate(iso) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  if (!match) return String(iso || "");
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return `${Number(match[3])} ${months[Number(match[2]) - 1]}`;
}

/** Simple season facts for the chart caption: days above the threshold, mean observed and model. */
export function seasonFacts(rows, threshold = 60) {
  const observed = rows.map((row) => row.observed).filter((value) => value !== null);
  const model = rows.map((row) => row.model).filter((value) => value !== null);
  const mean = (values) => (values.length ? values.reduce((a, b) => a + b, 0) / values.length : null);
  return {
    days: rows.length,
    unhealthyDays: observed.filter((value) => value > threshold).length,
    observedMean: mean(observed),
    modelMean: mean(model),
  };
}

/** Warning badge for one probability. */
export function warningBadge(probability) {
  const value = finite(probability);
  if (value === null) return { label: "No estimate", tone: "neutral" };
  return value >= 0.5 ? { label: "Unhealthy likely", tone: "high" } : { label: "Unhealthy unlikely", tone: "low" };
}

/** Whether the next-day outcome matched the warning, when the next day is in the data. */
export function warningOutcome(station) {
  if (station?.observed_unhealthy_next_day === null || station?.observed_unhealthy_next_day === undefined) return null;
  const said = station.likely_unhealthy;
  const was = station.observed_unhealthy_next_day;
  return { correct: said === was, text: `Next day: ${finite(station.observed_next_day)?.toFixed(1) ?? "N/A"} µg/m³ (${was ? "unhealthy" : "not unhealthy"})` };
}

/** Low / central / high range text, e.g. kg -> "0.9 t (0.2–5.9 t)". */
export function rangeText(range, { unit = "kg", toTonnes = false, digits = 1 } = {}) {
  const scale = toTonnes ? 1000 : 1;
  const suffix = toTonnes ? " t" : ` ${unit}`;
  const fmt = (value) => (finite(value) === null ? "N/A" : (value / scale).toFixed(digits));
  return `${fmt(range?.central)}${suffix} (${fmt(range?.low)}–${fmt(range?.high)}${suffix})`;
}

/** Low–high range only, e.g. {low: 212, high: 5889.4} -> "212–5889 kg/yr". */
export function lowHighText(range, digits = 1, unit = "kg/yr") {
  const fmt = (value) => (finite(value) === null ? "N/A" : value.toFixed(digits));
  return `${fmt(range?.low)}–${fmt(range?.high)} ${unit}`;
}

/** SHAP groups sorted by share, labelled for display. */
export function shapGroups(groups) {
  const labels = { weather: "Weather", "season and calendar": "Season and calendar", fires: "Fires", location: "Location" };
  return Object.entries(groups || {})
    .filter(([, value]) => finite(value) !== null)
    .map(([key, value]) => ({ key, label: labels[key] || key, share: value }))
    .sort((a, b) => b.share - a.share);
}

/** Headline tile by id from the summary. */
export function headline(summary, id) {
  return (summary?.headline || []).find((item) => item.id === id) || null;
}

/** Context the page shares with the Copilot: IDs and settings only; the server fetches the numbers. */
export function airViewContext({ range, station }) {
  return { range, station: STATIONS.includes(station) ? station : DEFAULT_STATION };
}
