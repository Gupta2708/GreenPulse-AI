import { ArrowRight, Braces, Download, FileJson, Grid3X3, Printer, Radio, Satellite, Thermometer } from "lucide-react";
import { criteriaWithMethod, DEFAULT_TOP_K } from "../../lib/constants";
import { formatNumber } from "../../lib/numbers";
import { PageHeader, Panel, SectionTitle } from "../common/Primitives";
import GuidedInsights from "./GuidedInsights";
import InsightCards from "./InsightCards";

const LIMITATIONS = [
  "The AHP weights are a documented expert judgement. Scenario Lab and the robustness test show how much the ranking depends on them.",
  "Summer heat is land surface temperature from 100 m Landsat thermal data, smoothed to 50 m — not air temperature.",
  "Cooling from planting is an association measured from satellite data, not a controlled experiment.",
  "Planting plans are decision support; soil, utilities, ownership and access need ground review before any work.",
  "NDVI thresholds (green-cover share) are project-calibrated, not universal ecological classes.",
  "Dynamic World land cover is a supporting ~10 m indicator, not building-level ground truth.",
  "Sentinel-2 seasonal and Landsat series come from different sensors and are never merged.",
  "Grid fragments under 1,000 m² are mapped but not scored.",
  "Modelled PM2.5/PM10 is regional context near one coordinate and does not affect priority.",
  "No causal link between vegetation change and air quality is claimed.",
];

const FUTURE_SCOPE = [
  "Mentor-reviewed AHP judgements (the current pairwise judgements are a documented draft)",
  "Local PM validation with an ESP32 PM2.5 / PM10 sensor node",
  "Field, drone and phone-image validation of planting sites",
  "Plant-species recommendation",
  "PostGIS storage and GeoTIFF tile rendering",
];

export default function InsightsView({ insights, assistantContext, engine, datasets, landsatMeta, spatial, notes, loading, onOpenZone, onExportRanking, onExportCells, onExportPlan, onExportSnapshot, onNavigate }) {
  const method = engine?.method || {};
  const criteria = criteriaWithMethod(engine);
  const robustness = method.robustness || {};
  const sentinel = datasets?.sentinel2_zone_history || {};

  return (
    <div className="view view--insights">
      <PageHeader
        id="view-title"
        eyebrow="Insights & methodology"
        title="Evidence, explanations and limits"
        description="Deterministic findings from the decision engine and loaded datasets, a rule-based question guide, and the full method."
      />

      <Panel aria-labelledby="insights-title">
        <SectionTitle id="insights-title" title="Data-grounded insights" description="Each card lists the fields and files it was calculated from." />
        <InsightCards insights={insights} loading={loading} onOpenZone={onOpenZone} showEvidence />
      </Panel>

      <Panel aria-labelledby="assistant-title">
        <SectionTitle id="assistant-title" title="Guided insights" description="A data-grounded, rule-based insight assistant. Pick a question; answers come only from loaded data and documented methodology." />
        <GuidedInsights context={assistantContext} onOpenZone={onOpenZone} />
      </Panel>

      <Panel aria-labelledby="method-title">
        <SectionTitle id="method-title" title="How the priority is calculated" description={method.formula || "Priority = Σ AHP weight × criterion score (0–100) per 50 m cell."} />
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Priority criteria table">
          <table className="data-table">
            <caption className="sr-only">Criteria, what they measure, AHP weights and data sources</caption>
            <thead>
              <tr><th scope="col">Criterion</th><th scope="col">What it measures (scored 0–100)</th><th scope="col" className="num">AHP weight</th><th scope="col">Data</th></tr>
            </thead>
            <tbody>
              {criteria.map((criterion) => (
                <tr key={criterion.key}>
                  <th scope="row">{criterion.label}</th>
                  <td>{criterion.description}</td>
                  <td className="num">{criterion.weight === null ? "—" : `${formatNumber(criterion.weight * 100, 1)}%`}</td>
                  <td>{criterion.data || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="method-grid">
          <div>
            <h3>Rules</h3>
            <ul className="plain-list">
              <li>{method.scaling || "Each criterion is robust-scaled to 0–100 across the scored cells."}</li>
              <li>{method.zone_rule || "Zone priority = area-weighted mean of its cell priorities"}.</li>
              <li>AHP consistency ratio {formatNumber(method.ahp?.consistency_ratio, 4)}; judgements are consistent below 0.10.</li>
              <li>{method.cells_scored ?? 403} cells are scored; {method.cells_excluded_note || "grid fragments under 1,000 m² are not scored."}</li>
              <li>Air quality is shown as regional context only and does not affect priority.</li>
            </ul>
          </div>
          <div>
            <h3>Robustness</h3>
            <ul className="plain-list">
              <li>{robustness.monte_carlo_runs ?? 2000} random weight draws: median Spearman {formatNumber(robustness.median_spearman_vs_base, 3)} with the official ranking.</li>
              <li>{robustness.cells_in_top_k_in_at_least_80pct_of_runs ?? "—"} cells stay in the top {DEFAULT_TOP_K} in at least 80% of draws.</li>
              <li>TOPSIS cross-check: Spearman {formatNumber(robustness.topsis_spearman_vs_ahp, 3)}; equal weights: {formatNumber(robustness.equal_weights_spearman_vs_ahp, 3)}.</li>
              <li>
                <button type="button" className="button button--link" onClick={() => onNavigate("models")}>
                  Model cards and validation <ArrowRight size={14} aria-hidden="true" />
                </button>
              </li>
            </ul>
          </div>
        </div>
      </Panel>

      <div className="two-col">
        <Panel aria-labelledby="sources-title">
          <SectionTitle id="sources-title" as="h3" title="Data sources" />
          <ul className="source-list">
            <li><Satellite size={16} aria-hidden="true" /><div><strong>Sentinel-2</strong><span>Cell NDVI 2018–2025 (vegetation deficit, trend tests), NDBI, NDWI; zone series {sentinel.baseline_year ?? "?"}–{sentinel.latest_year ?? "?"} {sentinel.season || ""}.</span></div></li>
            <li><Thermometer size={16} aria-hidden="true" /><div><strong>Landsat 8/9</strong><span>Summer land surface temperature 2014–2025 (heat criterion); annual NDVI context{landsatMeta?.baseline_year ? ` ${landsatMeta.baseline_year}–${landsatMeta.latest_year}` : ""}.</span></div></li>
            <li><Grid3X3 size={16} aria-hidden="true" /><div><strong>Dynamic World</strong><span>Tree, built-up and potential-plantable shares (descriptive indicators).</span></div></li>
            <li><Grid3X3 size={16} aria-hidden="true" /><div><strong>Spatial grid</strong><span>{spatial?.cell_count ?? "?"} mapped 50 m cells across 5 analysis zones; {method.cells_scored ?? 403} scored.</span></div></li>
            <li><Radio size={16} aria-hidden="true" /><div><strong>Open-Meteo / CAMS</strong><span>Modelled hourly PM2.5 and PM10 near 30.356° N, 76.367° E. Context only.</span></div></li>
            <li><Braces size={16} aria-hidden="true" /><div><strong>Decision engine</strong><span>Offline Python pipeline (<code>python -m ml run</code>); the API serves its saved results.</span></div></li>
          </ul>
        </Panel>
        <Panel aria-labelledby="limits-title">
          <SectionTitle id="limits-title" as="h3" title="Interpretation limits" />
          <ul className="plain-list plain-list--limits">
            {LIMITATIONS.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </Panel>
      </div>

      <div className="two-col">
        <Panel aria-labelledby="future-title">
          <SectionTitle id="future-title" as="h3" title="Future scope (not implemented)" description="Listed for context only. None of these modules exist in this application." />
          <ul className="plain-list plain-list--future">
            {FUTURE_SCOPE.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </Panel>
        <Panel aria-labelledby="exports-title">
          <SectionTitle id="exports-title" as="h3" title="Reports and exports" description="Local downloads with method, sources and dates. Decision support, not validated intervention recommendations." />
          <div className="export-actions">
            <button type="button" className="button button--secondary" onClick={onExportRanking}><Download size={15} aria-hidden="true" /> Zone ranking (CSV)</button>
            <button type="button" className="button button--secondary" onClick={onExportCells}><Download size={15} aria-hidden="true" /> Cell priority (CSV)</button>
            <button type="button" className="button button--secondary" onClick={onExportPlan}><Download size={15} aria-hidden="true" /> Planting plan (CSV)</button>
            <button type="button" className="button button--secondary" onClick={onExportSnapshot}><FileJson size={15} aria-hidden="true" /> Analysis snapshot (JSON)</button>
            <button type="button" className="button button--primary" onClick={() => onNavigate("report")}><Printer size={15} aria-hidden="true" /> Printable report <ArrowRight size={14} aria-hidden="true" /></button>
          </div>
          {notes?.length > 0 && (
            <div className="notes-block">
              <h4>Data notes from the API</h4>
              <ul className="plain-list">
                {notes.map((note) => <li key={note}>{note}</li>)}
              </ul>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
