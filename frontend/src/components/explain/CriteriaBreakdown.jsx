import { useChartPalette } from "../../context/ThemeContext";
import { inlineLabel } from "../../lib/analysis";
import { CRITERIA } from "../../lib/constants";
import { formatNumber } from "../../lib/numbers";
import { topCriteria } from "../../lib/priority";
import CriteriaBar from "../charts/CriteriaBar";

const ORDER = new Map(CRITERIA.map((criterion, index) => [criterion.key, index]));

/**
 * Criterion-by-criterion explanation of a cell or zone priority: score (0–100) × AHP weight = points.
 * `parts` come from cellContributions / zoneContributions (largest first).
 */
export default function CriteriaBreakdown({ parts, total, totalLabel = "Priority", showRaw = false, note = null }) {
  const palette = useChartPalette();
  const drivers = topCriteria(parts, 2);
  return (
    <div className="score-breakdown" data-tour="score-breakdown">
      <CriteriaBar parts={parts} total={total} label={totalLabel} />
      {drivers.length > 0 && (
        <p className="score-breakdown__summary">
          Main drivers: {drivers.map((driver) => `${inlineLabel(driver.label)} (${formatNumber(driver.points, 2)} pts)`).join(" and ")}.
        </p>
      )}
      <table className="data-table data-table--compact breakdown-table">
        <caption className="sr-only">Criterion scores, AHP weights and weighted points</caption>
        <thead>
          <tr>
            <th scope="col">Criterion</th>
            <th scope="col" className="num">Score × weight</th>
            <th scope="col" className="num">Points</th>
          </tr>
        </thead>
        <tbody>
          {parts.map((part) => (
            <tr key={part.key}>
              <th scope="row">
                <span className="factor-name" title={part.description}>
                  <i style={{ backgroundColor: palette.factors[ORDER.get(part.key) ?? 0] }} aria-hidden="true" />
                  <span>
                    {part.label}
                    {showRaw && part.raw !== null && part.raw !== undefined && (
                      <small>{formatNumber(part.raw, part.rawDecimals ?? 2, { suffix: part.rawUnit || "" })}</small>
                    )}
                  </span>
                </span>
              </th>
              <td className="num">{formatNumber(part.score, 1)} × {formatNumber((part.weight ?? 0) * 100, 1)}%</td>
              <td className="num"><strong>{formatNumber(part.points, 2)}</strong></td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={2}>{totalLabel}</th>
            <td className="num"><strong>{formatNumber(total, 2)}</strong></td>
          </tr>
        </tfoot>
      </table>
      <p className="fine-print">
        {note || "Each criterion is scaled 0–100 across the 403 scored cells; weights come from the AHP pairwise comparison. Points may differ from the total by ±0.05 due to rounding."}
      </p>
    </div>
  );
}
