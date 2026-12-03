import { zoneLabel } from "../../lib/analysis";
import { DEFAULT_TOP_K } from "../../lib/constants";
import { formatNumber, formatPercent } from "../../lib/numbers";
import { zoneContributions } from "../../lib/priority";
import { EmptyState } from "../common/Primitives";
import CriteriaBar from "../charts/CriteriaBar";

/** Zone ranking by area-weighted mean cell priority. Rows are flattened engine zones. */
export default function ZoneRankingTable({ records, selectedZoneId, onSelectZone }) {
  if (!records?.length) {
    return <EmptyState title="Ranking unavailable">The zone ranking appears when the decision-engine results load.</EmptyState>;
  }

  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Zone ranking table">
      <table className="data-table priority-table">
        <caption className="sr-only">Zone priority ranking (area-weighted mean of the 50 m cell priorities). Select a zone to inspect it.</caption>
        <thead>
          <tr>
            <th scope="col" className="num">Rank</th>
            <th scope="col">Zone</th>
            <th scope="col" className="col-bar">Zone priority (weighted criteria)</th>
            <th scope="col" className="num">Top-{DEFAULT_TOP_K} cells</th>
            <th scope="col" className="num">Best cell</th>
            <th scope="col" className="num">Scored cells</th>
            <th scope="col" className="num">Green cover</th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => {
            const selected = String(record.zone_id) === String(selectedZoneId);
            return (
              <tr key={record.zone_id} className={selected ? "is-selected" : undefined} onClick={() => onSelectZone(String(record.zone_id))}>
                <td className="num"><span className="rank">{record.rank ?? "—"}</span></td>
                <th scope="row">
                  <button
                    type="button"
                    className="link-button"
                    aria-pressed={selected}
                    onClick={(event) => {
                      event.stopPropagation();
                      onSelectZone(String(record.zone_id));
                    }}
                  >
                    {zoneLabel(record)}
                  </button>
                  <small className="row-meta">{record.zone_id}</small>
                </th>
                <td className="col-bar"><CriteriaBar parts={zoneContributions(record)} total={record.mean_priority} label={zoneLabel(record)} height="sm" /></td>
                <td className="num">{record.top_k_cells ?? "—"}</td>
                <td className="num">{record.best_cell_rank ? `#${record.best_cell_rank}` : "—"}</td>
                <td className="num">{formatNumber(record.cells, 0)}</td>
                <td className="num">{formatPercent(record.green_cover_percent)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
