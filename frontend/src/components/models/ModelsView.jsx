import { useEffect, useState } from "react";
import { BrainCircuit, ShieldCheck } from "lucide-react";
import { getMlSummary, isAbortError, mlFigureUrl } from "../../api";
import { CRITERIA } from "../../lib/constants";
import { formatMetric, metricLabel, verdictTone } from "../../lib/ml";
import { formatNumber } from "../../lib/numbers";
import Badge from "../common/Badge";
import { Alert, EmptyState, PageHeader, Panel, SectionTitle, Skeleton, StatTile } from "../common/Primitives";
import "../../styles/ml.css";

const LABELS = new Map(CRITERIA.map((criterion) => [criterion.key, criterion.label]));
const judgementLabel = (pair) => pair.split(" vs ").map((key) => LABELS.get(key) || key).join(" vs ");

function useMlSummary() {
  const [state, setState] = useState({ status: "loading", summary: null, error: null });
  useEffect(() => {
    const controller = new AbortController();
    getMlSummary({ signal: controller.signal })
      .then((summary) => setState({ status: "ready", summary, error: null }))
      .catch((error) => {
        if (!isAbortError(error)) setState({ status: "error", summary: null, error: error.message });
      });
    return () => controller.abort();
  }, []);
  return state;
}

export function ModelCard({ card }) {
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

/** How the priority is built: AHP weights, consistency, pairwise judgements and the robustness tests. */
function MethodPanel({ method }) {
  if (!method) return null;
  const ahp = method.ahp || {};
  const robustness = method.robustness || {};
  const judgements = Object.entries(ahp.judgements || {});
  return (
    <section aria-labelledby="method-title">
      <SectionTitle id="method-title" title="Decision engine" description={method.formula} />
      <div className="two-col">
        <Panel>
          <h3 className="ml-subhead">AHP weights</h3>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="AHP weights">
            <table className="data-table data-table--compact">
              <caption className="sr-only">Criteria, AHP weights and data sources</caption>
              <thead><tr><th scope="col">Criterion</th><th scope="col" className="num">Weight</th><th scope="col">Data</th></tr></thead>
              <tbody>
                {(method.criteria || []).map((criterion) => (
                  <tr key={criterion.key}>
                    <th scope="row">{LABELS.get(criterion.key) || criterion.label}</th>
                    <td className="num">{formatNumber(criterion.weight * 100, 1)}%</td>
                    <td>{criterion.data || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="fine-print">
            Consistency ratio {formatNumber(ahp.consistency_ratio, 4)} (λmax {formatNumber(ahp.lambda_max, 3)}); judgements are consistent below 0.10. {method.scaling} {method.zone_rule}.
          </p>
          {ahp.source && <p className="fine-print">Judgements: {ahp.source}</p>}
        </Panel>
        <Panel>
          <h3 className="ml-subhead">Pairwise judgements (Saaty 1–9)</h3>
          <ul className="plain-list">
            {judgements.map(([pair, value]) => (
              <li key={pair}>{judgementLabel(pair)}: <strong>{value}</strong>{value === 1 ? " (equal)" : ` (first is ${value}× as important)`}</li>
            ))}
          </ul>
        </Panel>
      </div>
      <div className="stat-grid">
        <StatTile icon={ShieldCheck} label="Rank stability" value={formatNumber(robustness.median_spearman_vs_base, 3)} context={`Median Spearman over ${robustness.monte_carlo_runs ?? "—"} random weight draws`} />
        <StatTile label={`Top-${robustness.top_k ?? 40} overlap`} value={formatNumber(robustness.mean_top_k_jaccard_vs_base, 2)} context="Mean Jaccard vs the official top set" />
        <StatTile label="Robust top cells" value={String(robustness.cells_in_top_k_in_at_least_80pct_of_runs ?? "—")} context={`In the top ${robustness.top_k ?? 40} in ≥ 80% of draws`} />
        <StatTile label="TOPSIS agreement" value={formatNumber(robustness.topsis_spearman_vs_ahp, 3)} context={`Spearman; top-${robustness.top_k ?? 40} Jaccard ${formatNumber(robustness.topsis_top_k_jaccard, 2)}`} />
        <StatTile label="Equal-weights agreement" value={formatNumber(robustness.equal_weights_spearman_vs_ahp, 3)} context={`Spearman; top-${robustness.top_k ?? 40} Jaccard ${formatNumber(robustness.equal_weights_top_k_jaccard, 2)}`} />
      </div>
    </section>
  );
}

export default function ModelsView({ method }) {
  const results = useMlSummary();
  const summary = results.summary;

  if (results.status === "loading") {
    return (
      <div className="view">
        <Skeleton className="skeleton--title" label="Loading model results" />
        <Skeleton className="skeleton--chart" />
      </div>
    );
  }
  if (results.status === "error") {
    return (
      <div className="view">
        <PageHeader id="view-title" eyebrow="Models & validation" title="How the models were built and tested" />
        <Alert tone="error" title="Model results could not be loaded">{results.error}</Alert>
      </div>
    );
  }
  if (!summary?.available) {
    return (
      <div className="view">
        <PageHeader id="view-title" eyebrow="Models & validation" title="How the models were built and tested" />
        <EmptyState title="No model results yet" icon={BrainCircuit}>{summary?.note || "Run `python -m ml run` in the backend folder."}</EmptyState>
      </div>
    );
  }

  return (
    <div className="view view--ml">
      <PageHeader
        id="view-title"
        eyebrow="Models & validation"
        title="How the models were built and tested"
        description="Each model was trained offline on satellite data and compared with a simple baseline. The decision engine combines their outputs into the cell priority."
      />

      <div className="disclaimer" role="note">
        <ShieldCheck size={17} aria-hidden="true" />
        <p>
          {summary.disclaimer}
          {summary.run?.run_at_utc && <span className="ml-run"> Last run: {new Date(summary.run.run_at_utc).toLocaleString()}.</span>}
        </p>
      </div>

      <section aria-labelledby="ml-findings">
        <SectionTitle id="ml-findings" title="Key findings" description="Each number comes from a saved, reproducible pipeline run." />
        <div className="stat-grid ml-findings">
          {(summary.headline || []).map((item) => (
            <StatTile key={item.id} label={item.label} value={item.value} context={item.detail} footer={<p className="ml-source">{item.source}</p>} />
          ))}
        </div>
      </section>

      <MethodPanel method={method} />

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
