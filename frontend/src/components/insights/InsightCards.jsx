import { ArrowDownRight, Grid3X3, Leaf, MapPin, ShieldCheck, Sprout, Thermometer } from "lucide-react";
import { Skeleton } from "../common/Primitives";

const ICONS = {
  "highest-priority": MapPin,
  "top-cell": Grid3X3,
  "robust-cells": ShieldCheck,
  "confirmed-decline": ArrowDownRight,
  "hottest-cell": Thermometer,
  "lowest-green": Leaf,
  "plantable-potential": Sprout,
};

export default function InsightCards({ insights, loading, onOpenZone, showEvidence = false }) {
  if (loading) {
    return (
      <div className="insight-grid">
        {[0, 1, 2, 3].map((index) => <Skeleton key={index} className="skeleton--card" />)}
      </div>
    );
  }
  if (!insights.length) return <p className="muted">Insights appear when the decision-engine results load.</p>;
  return (
    <div className="insight-grid">
      {insights.map((insight) => {
        const Icon = ICONS[insight.id] || MapPin;
        return (
          <article className={`insight insight--${insight.tone}`} key={insight.id}>
            <div className="insight__head">
              <span className="insight__icon"><Icon size={16} aria-hidden="true" /></span>
              <p>{insight.title}</p>
            </div>
            <p className="insight__value">
              {insight.value}
              {insight.unit && <span>{insight.unit}</span>}
            </p>
            {insight.zoneId && onOpenZone ? (
              <button type="button" className="link-button insight__location" onClick={() => onOpenZone(insight.zoneId, insight.cellId)}>{insight.location}</button>
            ) : (
              <p className="insight__location">{insight.location}</p>
            )}
            <p className="insight__detail">{insight.detail}</p>
            {showEvidence && (
              <p className="insight__evidence">
                <span>Evidence:</span> {insight.evidence.join(" · ")}
              </p>
            )}
          </article>
        );
      })}
    </div>
  );
}
