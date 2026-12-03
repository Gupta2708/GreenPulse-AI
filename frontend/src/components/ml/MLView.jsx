import { useEffect, useMemo, useState } from "react";
import { ArrowDown, ArrowUp, BrainCircuit, Download, FlaskConical, MapPin, Minus, Sprout, Thermometer, TreeDeciduous } from "lucide-react";
import { getMlCells, getMlPlan, getMlSummary, isAbortError, mlFigureUrl } from "../../api";
import { dateStamp, downloadText, EXPORT_DISCLAIMER, safeFilename, toCsv } from "../../lib/csv";
import { formatMetric, gainPercent, mergeMlCells, metricLabel, verdictTone, zoneShares } from "../../lib/ml";
import { formatNumber } from "../../lib/numbers";
import Badge from "../common/Badge";
import { Alert, EmptyState, ErrorBoundary, PageHeader, Panel, SectionTitle, SegmentedControl, Skeleton, StatTile } from "../common/Primitives";
import CampusMap from "../map/CampusMap";
import { buildMlLayerConfigs, formatLayerValue, ML_LAYER_ORDER } from "../map/layerConfig";
import "../../styles/ml.css";

const EMPTY_PRIORITY = new Map();

function useMlResults() {
  const [state, setState] = useState({ status: "loading", summary: null, cells: null, error: null });
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getMlSummary({ signal: controller.signal }), getMlCells({ signal: controller.signal })])
      .then(([summary, cells]) => setState({ status: "ready", summary, cells, error: null }))
      .catch((error) => {
        if (!isAbortError(error)) setState({ status: "error", summary: null, cells: null, error: error.message });
      });
    return () => controller.abort();
  }, []);
  return state;
}

/** Loads the precomputed plan for `trees`; the previous plan stays visible while the next one loads. */
function usePlan(trees) {
  const [state, setState] = useState({ trees: null, plan: null, error: null });
  useEffect(() => {
    if (!trees) return undefined;
    const controller = new AbortController();
    getMlPlan(trees, { signal: controller.signal })
      .then((plan) => setState({ trees, plan, error: null }))
      .catch((error) => {
        if (!isAbortError(error)) setState({ trees, plan: null, error: error.message });
      });
    return () => controller.abort();
  }, [trees]);
  const status = !trees ? "idle" : state.trees !== trees ? "loading" : state.error ? "error" : "ready";
  return { status, plan: state.plan, error: state.error };
}

function ModelCard({ card }) {
  const metrics = Object.entries(card.metrics || {}).filter(([, value]) => value !== null && value !== undefined);
  return (
    <article className="ml-card">
      <header className="ml-card__head">
        <span className="ml-card__id">{card.id}</span>
        <div>
          <h3>{card.name}</h3>
          <p className="ml-card__kind">{card.kind}</p>
        </div>
      </header>
      <dl className="ml-card__facts">
        <div><dt>Method</dt><dd>{card.method}</dd></div>
        <div><dt>Data</dt><dd>{card.data}</dd></div>
        <div><dt>Validation</dt><dd>{card.validation}</dd></div>
        <div><dt>Compared with</dt><dd>{card.baseline}</dd></div>
      </dl>
      {metrics.length > 0 && (
        <dl className="ml-card__metrics">
          {metrics.map(([key, value]) => (
            <div key={key}>
              <dt>{metricLabel(key)}</dt>
              <dd>{formatMetric(key, value)}</dd>
            </div>
          ))}
        </dl>
      )}
      <Badge tone={verdictTone(card)}>{card.status || card.verdict}</Badge>
      {card.limitations && <p className="fine-print">Limits: {card.limitations}</p>}
    </article>
  );
}

function CellProfile({ cell, layerConfigs, clusterLabels }) {
  if (!cell) {
    return <EmptyState title="Select a cell">Click any 50 m cell on the map to see its ML profile.</EmptyState>;
  }
  const rows = [
    ["ML priority", formatLayerValue(layerConfigs.ml_priority, cell.ml_priority_score), `rank ${cell.ml_priority_rank ?? "—"} of 403`],
    ["Robustness", formatNumber(cell.ml_top_k_probability, 2), "share of weight draws in the top 40"],
    ["Annual trend", cell.ml_s2_trend || "—", `Sen's slope ${formatNumber(cell.ml_s2_sen_slope, 4, { signed: true })} NDVI/yr`],
    ["Monthly trend", cell.ml_monthly_trend || "—", cell.ml_confirmed_decline_flag ? "decline confirmed" : ""],
    ["Cluster", clusterLabels[String(cell.ml_cluster)] || (cell.ml_cluster ?? "—"), ""],
    ["Anomaly", formatNumber(cell.ml_anomaly_score, 3), cell.ml_is_anomaly ? `flagged · ${cell.ml_drivers || ""}` : "not flagged"],
    ["Summer heat", formatNumber(cell.ml_lst_mean, 1, { suffix: " °C" }), "mean Apr–Jun land surface temperature"],
    ["Planned trees", formatNumber(cell.ml_planned_trees, 0), `space limit ${formatNumber(cell.ml_capacity_trees, 0)} · cooling ${formatNumber(cell.ml_expected_cooling_c, 2, { suffix: " °C", signed: true })}`],
  ];
  return (
    <div className="ml-profile">
      <p className="ml-profile__title"><MapPin size={15} aria-hidden="true" /> {cell.cell_id} · {cell.zone_name || cell.zone_id}</p>
      <dl>
        {rows.map(([label, value, detail]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}{detail && <span>{detail}</span>}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function RankChange({ official, next }) {
  if (!official || !next) return <span className="rank-change rank-change--same">—</span>;
  if (official === next) return <span className="rank-change rank-change--same"><Minus size={13} aria-hidden="true" /> same</span>;
  const up = next < official;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`rank-change rank-change--${up ? "up" : "down"}`}>
      <Icon size={13} aria-hidden="true" /> {up ? "up" : "down"} {Math.abs(official - next)}
    </span>
  );
}

export default function MLView({ zones, cells, selectedCellId, onSelectCell }) {
  const results = useMlResults();
  const summary = results.summary;
  const planting = summary?.planting || {};
  const [trees, setTrees] = useState(null);
  const activeTrees = trees ?? planting.default_tree_budget ?? null;
  const planState = usePlan(results.status === "ready" ? activeTrees : null);
  const [activeLayer, setActiveLayer] = useState("ml_priority");
  const [localCellId, setLocalCellId] = useState(null);
  const cellId = selectedCellId ?? localCellId;

  const clusterLabels = useMemo(() => results.cells?.cluster_labels || {}, [results.cells]);
  const layerConfigs = useMemo(() => buildMlLayerConfigs(clusterLabels), [clusterLabels]);
  const merged = useMemo(
    () => mergeMlCells(cells?.data?.geojson, results.cells?.cells, planState.plan?.sites || null),
    [cells?.data, results.cells, planState.plan]
  );
  const selectedCell = useMemo(
    () => merged?.features.find((feature) => String(feature.properties?.cell_id) === String(cellId))?.properties || null,
    [merged, cellId]
  );

  const selectCell = (id, zoneId) => {
    setLocalCellId(id);
    onSelectCell?.(id, zoneId, "map");
  };
  const changeTrees = (value) => {
    setTrees(value);
    setActiveLayer("ml_plan");
  };

  if (results.status === "loading") {
    return (
      <div className="view">
        <Skeleton className="skeleton--title" label="Loading ML results" />
        <Skeleton className="skeleton--chart" />
      </div>
    );
  }
  if (results.status === "error") {
    return (
      <div className="view">
        <PageHeader id="view-title" eyebrow="Experimental" title="ML Intelligence" />
        <Alert tone="error" title="ML results could not be loaded">{results.error}</Alert>
      </div>
    );
  }
  if (!summary?.available) {
    return (
      <div className="view">
        <PageHeader id="view-title" eyebrow="Experimental" title="ML Intelligence" />
        <EmptyState title="No ML results yet" icon={BrainCircuit}>{summary?.note || "Run `python -m ml run` in the backend folder."}</EmptyState>
      </div>
    );
  }

  const decision = summary.decision || {};
  const plan = planState.plan;
  const metrics = plan?.metrics || {};
  const gain = gainPercent(metrics.milp_objective, metrics.greedy_priority_objective);
  const shares = zoneShares(plan?.trees_by_zone);
  const layerConfig = layerConfigs[activeLayer];
  const officialByZone = new Map((decision.zones || []).map((zone) => [zone.zone_id, zone]));

  const exportPlan = () => {
    if (!plan) return;
    const csv = toCsv({
      metadata: [
        ["GreenPulse AI", "Experimental optimised planting plan"],
        ["Trees", plan.tree_budget],
        ["Method", "Mixed-integer linear programme; priority-weighted cooling; >=10 trees per site; <=40% of trees per zone"],
        ["Note", "Decision support for ground review, not verified planting suitability"],
        ["Exported", new Date().toISOString()],
        ["Disclaimer", EXPORT_DISCLAIMER],
      ],
      columns: [
        { key: "priority_rank", label: "priority_rank" },
        { key: "cell_id", label: "cell_id" },
        { key: "zone_id", label: "zone_id" },
        { key: "planned_trees", label: "planned_trees" },
        { key: "expected_cooling_c", label: "expected_cooling_c" },
        { key: "top_k_probability", label: "top40_probability" },
      ],
      rows: plan.sites || [],
    });
    downloadText(safeFilename(`greenpulse-planting-plan-${plan.tree_budget}-trees-${dateStamp()}`), csv);
  };

  return (
    <div className="view view--ml">
      <PageHeader
        id="view-title"
        eyebrow="Experimental · offline ML and statistics"
        title="ML Intelligence"
        description="What the trained models and statistical tests found, how each was validated against a baseline, and an optimised planting plan built on them."
      />

      <div className="experimental-banner" role="note">
        <FlaskConical size={18} aria-hidden="true" />
        <div>
          <strong>Separate from the official score.</strong> {summary.disclaimer}
          {summary.run?.run_at_utc && <span className="ml-run"> Last run: {new Date(summary.run.run_at_utc).toLocaleString()}.</span>}
        </div>
      </div>

      <section aria-labelledby="ml-findings">
        <SectionTitle id="ml-findings" title="Key findings" description="Each number comes from a saved, reproducible pipeline run." />
        <div className="stat-grid ml-findings">
          {(summary.headline || []).map((item) => (
            <StatTile key={item.id} label={item.label} value={item.value} context={item.detail} footer={<p className="ml-source">{item.source}</p>} />
          ))}
        </div>
      </section>

      <section className="ml-map-section" aria-labelledby="ml-map-title">
        <SectionTitle id="ml-map-title" title="Cell-level results" description="403 analysed 50 m cells. Pick a layer, then click a cell." />
        <div className="layer-switcher__items ml-layer-chips" role="group" aria-label="ML map layer">
          {ML_LAYER_ORDER.map((id) => (
            <button type="button" key={id} className={`chip${activeLayer === id ? " is-active" : ""}`} aria-pressed={activeLayer === id}
              onClick={() => setActiveLayer(id)} title={layerConfigs[id].description}>
              {layerConfigs[id].label}
            </button>
          ))}
        </div>
        <p className="map-toolbar__description"><strong>{layerConfig.label}.</strong> {layerConfig.description}</p>
        <div className="map-workspace">
          <ErrorBoundary label="The map" resetKey={activeLayer}>
            <CampusMap
              zoneGeojson={zones?.geojson}
              zonesStatus={zones?.status}
              cellGeojson={merged}
              cellsStatus={cells?.status}
              priorityByZone={EMPTY_PRIORITY}
              activeLayer={activeLayer}
              layerConfigs={layerConfigs}
              selectedCellId={cellId}
              onSelectZone={() => {}}
              onSelectCell={selectCell}
            />
          </ErrorBoundary>
          <Panel className="ml-side">
            <CellProfile cell={selectedCell} layerConfigs={layerConfigs} clusterLabels={clusterLabels} />
          </Panel>
        </div>
      </section>

      <section aria-labelledby="ml-plan-title">
        <SectionTitle
          id="ml-plan-title"
          title="Planting optimiser"
          description="Chooses where to plant a given number of trees to maximise priority-weighted cooling, with at least 10 trees per site and no zone getting more than 40% of the trees."
          actions={<button type="button" className="button button--secondary" onClick={exportPlan} disabled={!plan}><Download size={15} aria-hidden="true" /> Export plan CSV</button>}
        />
        <SegmentedControl
          label="Number of trees"
          options={(planting.tree_budgets || []).map((value) => ({ value, label: `${value} trees` }))}
          value={activeTrees}
          onChange={changeTrees}
        />
        {planState.status === "error" && <Alert tone="error" title="Plan unavailable">{planState.error}</Alert>}
        <div className="stat-grid ml-plan-stats">
          <StatTile icon={TreeDeciduous} label="Trees / sites" value={plan ? `${metrics.trees} / ${metrics.sites}` : "—"} loading={planState.status === "loading"} />
          <StatTile icon={Thermometer} label="Cooling in planted cells" value={formatNumber(metrics.mean_cooling_in_planted_cells_c, 2, { suffix: " °C", signed: true })}
            context="Average cell-level surface temperature change" loading={planState.status === "loading"} />
          <StatTile icon={Thermometer} label="Campus-wide average" value={formatNumber(metrics.campus_mean_cooling_c, 3, { suffix: " °C", signed: true })}
            context={metrics.campus_mean_cooling_ci95_low_c !== undefined ? `95% CI ${formatNumber(metrics.campus_mean_cooling_ci95_low_c, 3)} to ${formatNumber(metrics.campus_mean_cooling_ci95_high_c, 3)} °C` : "Cooling is local"}
            loading={planState.status === "loading"} />
          <StatTile icon={Sprout} label="Better than greedy" value={gain === null ? "—" : `${gain >= 0 ? "+" : ""}${formatNumber(gain, 1)}%`}
            context="vs planting the highest-priority cells first" loading={planState.status === "loading"} />
        </div>
        <div className="two-col">
          <Panel>
            <h3 className="ml-subhead">Trees by zone</h3>
            <div className="meter-list">
              {shares.map((row) => (
                <div key={row.zone}>
                  <div className="meter__row"><span>{officialByZone.get(row.zone)?.zone_name || row.zone}</span><strong>{row.trees}</strong></div>
                  <span className="meter__track"><span className="meter__fill" style={{ width: `${Math.round(row.share * 100)}%` }} /></span>
                </div>
              ))}
            </div>
            <p className="fine-print">
              Space per cell: {planting.capacity_rule || "—"}. Cooling: {formatNumber(planting.cooling_coefficient_c_per_ndvi_unit, 2)} °C per NDVI unit
              ({planting.cooling_coefficient_source || "—"}). {planting.caveat}
            </p>
          </Panel>
          <Panel>
            <h3 className="ml-subhead">Planting sites</h3>
            <div className="table-scroll">
              <table className="data-table data-table--compact">
                <thead>
                  <tr><th scope="col">Rank</th><th scope="col">Cell</th><th scope="col">Zone</th><th scope="col" className="num">Trees</th><th scope="col" className="num">Cooling</th><th scope="col"><span className="sr-only">Show</span></th></tr>
                </thead>
                <tbody>
                  {(plan?.sites || []).slice(0, 25).map((site) => (
                    <tr key={site.cell_id} className={String(site.cell_id) === String(cellId) ? "is-selected" : undefined}>
                      <td>{site.priority_rank ?? "—"}</td>
                      <td>{site.cell_id}</td>
                      <td>{site.zone_id}</td>
                      <td className="num">{site.planned_trees}</td>
                      <td className="num">{formatNumber(site.expected_cooling_c, 2, { suffix: " °C", signed: true })}</td>
                      <td>
                        <button type="button" className="button button--ghost button--sm" onClick={() => { selectCell(site.cell_id, site.zone_id); setActiveLayer("ml_plan"); }}>
                          Show
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(plan?.sites || []).length > 25 && <p className="fine-print">Showing 25 of {plan.sites.length} sites; the CSV export has all of them.</p>}
          </Panel>
        </div>
      </section>

      {decision.official_vs_new && (
        <section aria-labelledby="ml-ranking-title">
          <SectionTitle
            id="ml-ranking-title"
            title="Official zone ranking vs cell-level ranking"
            description="The new ranking averages the cell-level priority over each zone, using measured summer heat and only statistically confirmed decline."
          />
          <Panel>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr><th scope="col">Zone</th><th scope="col" className="num">Official rank</th><th scope="col" className="num">New rank</th><th scope="col">Change</th><th scope="col" className="num">Mean cell priority</th><th scope="col" className="num">Cells in top 40</th></tr>
                </thead>
                <tbody>
                  {(decision.zones || []).map((zone) => (
                    <tr key={zone.zone_id}>
                      <td>{zone.zone_name || zone.zone_id}</td>
                      <td className="num">{zone.official_rank ?? "—"}</td>
                      <td className="num">{zone.new_rank}</td>
                      <td><RankChange official={zone.official_rank} next={zone.new_rank} /></td>
                      <td className="num">{formatNumber(zone.mean_cell_priority, 1)}</td>
                      <td className="num">{zone.top_k_cells}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="fine-print">
              AHP weights: {Object.entries(decision.ahp?.weights || {}).map(([key, value]) => `${key.replace(/_/g, " ")} ${formatNumber(value * 100, 0)}%`).join(" · ")}
              {" "}(consistency ratio {formatNumber(decision.ahp?.consistency_ratio, 3)}). {decision.ahp?.source}
            </p>
          </Panel>
        </section>
      )}

      <section aria-labelledby="ml-cards-title">
        <SectionTitle id="ml-cards-title" title="Model cards" description="What each model does, how it was tested and what it was compared with." />
        <div className="ml-card-grid">
          {(summary.model_cards || []).map((card) => <ModelCard key={card.id} card={card} />)}
        </div>
      </section>

      {(summary.figures || []).length > 0 && (
        <section aria-labelledby="ml-figures-title">
          <SectionTitle id="ml-figures-title" title="Figures" description="Saved by the pipeline for the report." />
          <div className="ml-figures">
            {summary.figures.map((figure) => (
              <figure key={figure.name}>
                <a href={mlFigureUrl(figure.name)} target="_blank" rel="noreferrer">
                  <img src={mlFigureUrl(figure.name)} alt={figure.caption} loading="lazy" />
                </a>
                <figcaption>{figure.caption}</figcaption>
              </figure>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
