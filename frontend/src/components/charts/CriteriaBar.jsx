import { useChartPalette } from "../../context/ThemeContext";
import { CRITERIA } from "../../lib/constants";
import { formatNumber, toNumber } from "../../lib/numbers";
import { pointsInOrder } from "../../lib/priority";

/**
 * Stacked bar of weighted criterion points (AHP weight × criterion score). Full width = `scale`
 * points (default 100), so the bar length is the priority itself. Segments keep CRITERIA order.
 */
export default function CriteriaBar({ parts, total, label = "Priority", scale = 100, showTotal = true, height = "md", decorative = false }) {
  const palette = useChartPalette();
  const value = toNumber(total);
  const ordered = value === null ? [] : pointsInOrder(parts || []);
  const description = value === null
    ? `${label}: not scored.`
    : `${label}: ${ordered.filter((part) => part.points !== null && part.points !== undefined).map((part) => `${part.label} ${formatNumber(part.points, 2)} points`).join(", ")}. Total ${formatNumber(value, 2)}.`;

  return (
    <div className={`contribution-bar contribution-bar--${height}`}>
      <div
        className={`contribution-bar__track${value === null ? " contribution-bar__track--unavailable" : ""}`}
        {...(decorative ? { "aria-hidden": "true" } : { role: "img", "aria-label": description })}
      >
        {ordered.map((part) =>
          !(toNumber(part.points) > 0) ? null : (
            <span
              key={part.key}
              className="contribution-bar__segment"
              style={{ width: `${(part.points / scale) * 100}%`, backgroundColor: palette.factors[part.index] }}
              title={`${part.label}: ${formatNumber(part.points, 2)} pts (score ${formatNumber(part.score, 1)} × weight ${formatNumber((part.weight ?? 0) * 100, 1)}%)`}
            />
          )
        )}
      </div>
      {showTotal && <span className="contribution-bar__total">{formatNumber(value, 2)}</span>}
    </div>
  );
}

export function CriteriaLegend({ compact = false, weights = null }) {
  const palette = useChartPalette();
  return (
    <ul className={`factor-legend${compact ? " factor-legend--compact" : ""}`} aria-label="Criterion colours">
      {CRITERIA.map((criterion, index) => (
        <li key={criterion.key}>
          <i style={{ backgroundColor: palette.factors[index] }} aria-hidden="true" />
          {criterion.label}
          {weights && typeof weights[criterion.key] === "number" && <span className="muted"> {formatNumber(weights[criterion.key] * 100, 1)}%</span>}
        </li>
      ))}
    </ul>
  );
}
