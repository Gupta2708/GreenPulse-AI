import { Grid3X3, LineChart, MapPin, Sprout } from "lucide-react";
import { ndviChangeText, zoneLabel } from "../../lib/analysis";
import { DEFAULT_TOP_K } from "../../lib/constants";
import { formatNumber, formatPercent, toNumber } from "../../lib/numbers";
import { cellContributions, zoneContributions } from "../../lib/priority";
import Badge from "../common/Badge";
import { EmptyState } from "../common/Primitives";
import CriteriaBreakdown from "../explain/CriteriaBreakdown";

function Metric({ label, value, hint }) {
  return (
    <div className="kv">
      <dt>{label}</dt>
      <dd>{value}{hint && <small>{hint}</small>}</dd>
    </div>
  );
}

function Meter({ label, value }) {
  const numeric = toNumber(value);
  return (
    <div className="meter">
      <div className="meter__row"><span>{label}</span><strong>{formatPercent(value)}</strong></div>
      <span className="meter__track" aria-hidden="true">
        {numeric !== null && <span className="meter__fill" style={{ width: `${Math.min(Math.max(numeric, 0), 100)}%` }} />}
      </span>
    </div>
  );
}

const TREND_TEXT = { "significant decline": "Significant decline", "significant increase": "Significant increase", "no significant trend": "No significant trend" };

/** The cell's model profile: priority and its criteria, robustness, trend, cluster, anomaly, heat and plan. */
function CellProfile({ cell, weights, clusterLabels, scoredCount }) {
  const parts = cellContributions(cell, weights);
  const robust = toNumber(cell.top_k_probability);
  return (
    <>
      <div className="selection__score selection__score--cell">
        <strong>{formatNumber(cell.priority_score, 1)}</strong>
        <small>cell priority / 100 · rank {cell.priority_rank ?? "—"} of {scoredCount || 403}</small>
      </div>
      <CriteriaBreakdown parts={parts} total={cell.priority_score} totalLabel="Cell priority" showRaw />
      <dl className="kv-grid">
        <Metric
          label="Robustness"
          value={formatNumber(robust, 2)}
          hint={`in the top ${DEFAULT_TOP_K} in ${formatPercent((robust ?? 0) * 100, 0)} of weight draws${cell.rank_p05 ? ` · rank ${formatNumber(cell.rank_p05, 0)}–${formatNumber(cell.rank_p95, 0)}` : ""}`}
        />
        <Metric label="Annual trend" value={TREND_TEXT[cell.s2_trend] || cell.s2_trend || "—"} hint={`Sen's slope ${formatNumber(cell.s2_sen_slope, 4, { signed: true })} NDVI/yr`} />
        <Metric label="Monthly trend" value={TREND_TEXT[cell.monthly_trend] || cell.monthly_trend || "—"} hint={cell.confirmed_decline_flag ? "decline confirmed" : "decline not confirmed"} />
        <Metric label="Summer heat" value={formatNumber(cell.lst_mean, 1, { suffix: " °C" })} hint="mean Apr–Jun surface temperature" />
        <Metric label="Cluster" value={clusterLabels?.[String(cell.cluster)] || (cell.cluster ?? "—")} />
        <Metric label="Anomaly score" value={formatNumber(cell.anomaly_score, 3)} hint={cell.is_anomaly ? `flagged · ${cell.anomaly_drivers || ""}` : "not flagged"} />
        <Metric
          label="Planned trees"
          value={formatNumber(cell.planned_trees, 0)}
          hint={`space for ${formatNumber(cell.capacity_trees, 0)} · cooling ${formatNumber(cell.expected_cooling_c, 2, { suffix: " °C", signed: true })}`}
        />
        <Metric label="TOPSIS rank" value={cell.topsis_rank ? `#${cell.topsis_rank}` : "—"} hint="cross-check with a second method" />
      </dl>
      {cell.is_anomaly && <Badge tone="moderate">Anomaly shortlist: review imagery</Badge>}
    </>
  );
}

function CellDetails({ cell, zone, weights, clusterLabels, scoredCount, onViewHistory, onSelectZone }) {
  const plantable = toNumber(cell.potential_plantable_percent);
  return (
    <>
      <header className="selection__header">
        <div>
          <p className="eyebrow"><Grid3X3 size={13} aria-hidden="true" /> 50 m analysis cell</p>
          <h2 className="selection__title">{cell.cell_id}</h2>
          <p className="selection__subtitle">{cell.zone_name || cell.zone_id}</p>
        </div>
      </header>
      {cell.scored ? (
        <CellProfile cell={cell} weights={weights} clusterLabels={clusterLabels} scoredCount={scoredCount} />
      ) : (
        <p className="note-box">Not scored: grid fragments under 1,000 m² are mapped but left out of the priority. Indicators are shown below.</p>
      )}
      <h3 className="selection__subhead">Indicators</h3>
      <dl className="kv-grid">
        <Metric label="Mean NDVI" value={formatNumber(cell.mean_ndvi, 3)} />
        <Metric label={`NDVI change ${cell.baseline_year ?? ""}→${cell.latest_year ?? ""}`} value={formatNumber(cell.ndvi_change, 3, { signed: true })} />
        <Metric label="Mean NDBI" value={formatNumber(cell.mean_ndbi, 3, { signed: true })} />
        <Metric label="Mean NDWI" value={formatNumber(cell.mean_ndwi, 3, { signed: true })} />
      </dl>
      <div className="meter-list">
        <Meter label="Green cover" value={cell.green_cover_percent} />
        <Meter label="Tree cover" value={cell.tree_percent} />
        <Meter label="Built-up" value={cell.built_up_percent} />
        <Meter label="Plantable potential" value={cell.potential_plantable_percent} />
      </div>
      {((plantable !== null && plantable > 0) || toNumber(cell.planned_trees) > 0) && (
        <p className="note-box note-box--accent">
          <Sprout size={15} aria-hidden="true" /> Planting plans and mapped plantable potential are decision support, not validated planting sites. Local ground review is required.
        </p>
      )}
      <dl className="kv-grid">
        <Metric label="Cell area in campus" value={formatNumber(cell.cell_area_m2, 0, { suffix: " m²" })} />
        <Metric label="Overlap with zone" value={formatPercent(cell.zone_overlap_percent)} />
      </dl>
      <div className="selection__actions">
        <button className="button button--secondary" type="button" onClick={onViewHistory}>
          <LineChart size={15} aria-hidden="true" /> Cell NDVI history
        </button>
        {zone && (
          <button className="button button--ghost" type="button" onClick={() => onSelectZone(zone.zone_id)}>
            <MapPin size={15} aria-hidden="true" /> Parent zone
          </button>
        )}
      </div>
      {zone && (
        <p className="fine-print">
          Parent zone ({zoneLabel(zone)}): priority {formatNumber(zone.mean_priority, 2)}, rank {zone.rank ?? "—"}. The zone value is the area-weighted mean of its cells.
        </p>
      )}
    </>
  );
}

export default function SelectionPanel({ zone, cell, weights, clusterLabels, rankedCount, scoredCount, onViewHistory, onSelectZone }) {
  if (!zone && !cell) {
    return <EmptyState title="Nothing selected">Select a zone or a 50 m cell on the map, or a row in the ranking.</EmptyState>;
  }

  return (
    // Keyed so the short CSS entrance animation replays per selection (disabled under reduced motion).
    <div className="selection" key={cell ? cell.cell_id : zone.zone_id} aria-live="polite">
      {cell ? (
        <CellDetails cell={cell} zone={zone} weights={weights} clusterLabels={clusterLabels} scoredCount={scoredCount} onViewHistory={onViewHistory} onSelectZone={onSelectZone} />
      ) : (
        <>
          <header className="selection__header">
            <div>
              <p className="eyebrow"><MapPin size={13} aria-hidden="true" /> Zone · rank {zone.rank ?? "—"}{rankedCount ? ` of ${rankedCount}` : ""}</p>
              <h2 className="selection__title">{zoneLabel(zone)}</h2>
              <p className="selection__subtitle">{zone.zone_id} · {formatNumber(zone.area_hectares, 1, { suffix: " ha scored" })}</p>
            </div>
            <div className="selection__score">
              <strong>{formatNumber(zone.mean_priority, 2)}</strong>
              <small>zone priority / 100</small>
            </div>
          </header>
          <CriteriaBreakdown
            parts={zoneContributions(zone)}
            total={zone.mean_priority}
            totalLabel="Zone priority"
            note={`Area-weighted mean over ${zone.cells ?? "—"} scored 50 m cells. Points may differ from the total by ±0.05 due to rounding.`}
          />
          <dl className="kv-grid">
            <Metric label={`Cells in the top ${DEFAULT_TOP_K}`} value={formatNumber(zone.top_k_cells, 0)} hint={zone.best_cell_rank ? `best cell #${zone.best_cell_rank}` : undefined} />
            <Metric label="Confirmed decline" value={formatNumber(zone.confirmed_decline_cells, 0)} hint="cells" />
            <Metric label="Trees in default plan" value={formatNumber(zone.planned_trees_default_plan, 0)} />
            <Metric label="NDVI change" value={ndviChangeText(zone)} />
          </dl>
          <div className="meter-list">
            <Meter label="Green cover" value={zone.green_cover_percent} />
            <Meter label="Tree cover" value={zone.tree_percent} />
            <Meter label="Built-up" value={zone.built_up_percent} />
            <Meter label="Plantable potential" value={zone.potential_plantable_percent} />
          </div>
        </>
      )}
    </div>
  );
}
