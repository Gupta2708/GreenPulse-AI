import { useMemo, useState } from "react";
import { BellRing, Clock3, Flame, Info, RefreshCw, Trees, WifiOff, Wind } from "lucide-react";
import { useCopilotViewContext } from "../../context/CopilotContext";
import { useAirModels } from "../../hooks/useAirModels";
import {
  DEFAULT_STATION,
  STATIONS,
  airViewContext,
  burnSeasonRows,
  changeText,
  pValueText,
  lowHighText,
  seasonFacts,
  seasonRows,
  shapGroups,
  shareText,
  warningBadge,
  warningOutcome,
} from "../../lib/air";
import { AIR_QUALITY_LABEL } from "../../lib/constants";
import { formatNumber } from "../../lib/numbers";
import { formatDateTime } from "../../lib/time";
import { Alert, EmptyState, PageHeader, Panel, SectionTitle, SegmentedControl, Skeleton, StatTile } from "../common/Primitives";
import AirQualityChart from "../charts/AirQualityChart";
import { AirSeasonChart, BurnSeasonChart, FireTrendChart } from "../charts/AirModelCharts";
import "../../styles/air.css";

const RANGES = [
  { value: 24, label: "24H" },
  { value: 48, label: "48H" },
  { value: 168, label: "7D" },
];

const STATION_OPTIONS = STATIONS.map((value) => ({ value, label: value }));

export default function AirQualityView({ environment, freshness, loading, refreshing, refreshError, online, onRefresh }) {
  const [range, setRange] = useState(24);
  const [station, setStation] = useState(DEFAULT_STATION);
  useCopilotViewContext("air", airViewContext({ range, station }));
  const models = useAirModels(station);

  return (
    <div className="view view--air">
      <PageHeader
        id="view-title"
        eyebrow="Air quality"
        title="Air quality and crop fires"
        description="Why Punjab's air is bad in October and November, what crop fires add, and what trees can do. Shown as context only: air quality does not affect the priority."
      />

      <div className="disclaimer" role="note">
        <Info size={17} aria-hidden="true" />
        <p>
          <strong>Context, not a criterion.</strong> PM2.5 is measured and modelled for the whole region, so it cannot tell campus cells apart and
          does not change the priority. Fire shares and tree removals are model estimates, not proof of cause.
        </p>
      </div>

      <NowSection
        environment={environment}
        freshness={freshness}
        loading={loading}
        refreshing={refreshing}
        refreshError={refreshError}
        online={online}
        onRefresh={onRefresh}
        range={range}
        setRange={setRange}
      />

      {models.status === "loading" && <Skeleton className="skeleton--chart" label="Loading the air-quality models" />}
      {models.status === "error" && (
        <Alert tone="error" title="Air-quality models unavailable">{models.error} The live estimate above still works.</Alert>
      )}
      {models.status === "not_run" && (
        <EmptyState title="Air-quality models have not been run">{models.error || "Run python -m ml.air_models in backend/."}</EmptyState>
      )}
      {models.status === "ready" && (
        <>
          <DriversSection summary={models.summary} burn={models.burn} />
          <FireTrendSection trend={models.summary.fire_trend} burn={models.burn} />
          <SeasonSection season={models.season} station={station} setStation={setStation} />
          <TomorrowSection warning={models.warning} />
          <TreesSection trees={models.summary.trees} />
          <TestedSection summary={models.summary} />
        </>
      )}
    </div>
  );
}

function NowSection({ environment, freshness, loading, refreshing, refreshError, online, onRefresh, range, setRange }) {
  const records = environment?.records || [];
  const visible = records.slice(-range);
  const current = environment?.current || {};
  const averages = environment?.averages_24h || {};
  const quality = environment?.data_quality || {};
  const currentSource = current.source === "provider_current" ? "Provider current estimate" : current.source === "latest_hourly" ? "Latest hourly value" : "Unavailable";

  return (
    <section className="air-section" aria-labelledby="air-now-title">
      <SectionTitle
        id="air-now-title"
        title="Now"
        description="Modelled regional estimate near the campus from the Open-Meteo / CAMS model, refreshed hourly."
        actions={
          <button type="button" className="button button--primary" onClick={onRefresh} disabled={refreshing || loading}>
            <RefreshCw size={16} className={refreshing ? "is-spinning" : ""} aria-hidden="true" />
            {refreshing ? "Refreshing…" : "Refresh"}
          </button>
        }
      />
      <p className="air-note">
        <strong>{AIR_QUALITY_LABEL}</strong> Not an official regulatory AQI.
      </p>

      {!online && <Alert tone="warning" title="You are offline">Background refresh is paused. The last loaded values remain visible.</Alert>}
      {refreshError && (
        <Alert tone="error" title="Refresh failed">
          {refreshError} The previously loaded values are still shown with their original timestamps.
        </Alert>
      )}
      {freshness.providerError && (
        <Alert tone="warning" title={freshness.tone === "stale" ? "Provider unavailable — showing last good data" : "Provider issue"}>
          {freshness.providerError}
        </Alert>
      )}

      <Panel className="freshness-panel" aria-label="Data freshness">
        <div className={`freshness-badge freshness-badge--${freshness.tone}`}>
          {freshness.tone === "unavailable" ? <WifiOff size={16} aria-hidden="true" /> : <Clock3 size={16} aria-hidden="true" />}
          <div>
            <strong>{freshness.label}</strong>
            <span>{freshness.summary}</span>
          </div>
        </div>
        <dl className="freshness-panel__facts">
          <div><dt>Model time (latest value)</dt><dd>{freshness.modelTime || "Unavailable"}</dd></div>
          <div><dt>Last successful provider fetch</dt><dd>{freshness.fetched || "Never"}</dd></div>
          <div><dt>Checked by API</dt><dd>{formatDateTime(environment?.checked_at)}</dd></div>
          <div><dt>Effect on priority</dt><dd>None — regional context only</dd></div>
        </dl>
      </Panel>

      <section className="stat-grid stat-grid--5" aria-label="Particulate summary">
        <StatTile icon={Wind} label="Current PM2.5" loading={loading} value={formatNumber(current.pm2_5, 1)} unit="µg/m³" context={`${currentSource}${current.time ? ` · ${formatDateTime(current.time, { year: false })}` : ""}`} />
        <StatTile icon={Wind} label="Current PM10" loading={loading} value={formatNumber(current.pm10, 1)} unit="µg/m³" context={currentSource} />
        <StatTile label="24-h mean PM2.5" loading={loading} value={formatNumber(averages.pm2_5, 1)} unit="µg/m³" context={`${averages.record_count ?? 0} complete hourly records${averages.complete === false && averages.record_count ? " (partial)" : ""}`} />
        <StatTile label="24-h mean PM10" loading={loading} value={formatNumber(averages.pm10, 1)} unit="µg/m³" context={averages.window_start ? `${formatDateTime(averages.window_start, { year: false })} – ${formatDateTime(averages.window_end, { year: false })}` : "No averaging window"} />
        <StatTile label="Hourly records" loading={loading} value={String(records.length)} context={`${quality.forecast_records_excluded ?? 0} future hours excluded · ${quality.invalid_values ?? 0} invalid values`} />
      </section>

      <Panel aria-labelledby="pm-chart-title">
        <div className="chart-head">
          <div>
            <h3 id="pm-chart-title">PM2.5 and PM10 history</h3>
            <p>Hourly modelled concentrations, Asia/Kolkata time · forecast hours are excluded</p>
          </div>
          <SegmentedControl label="Chart range" value={range} onChange={setRange} options={RANGES} size="sm" />
        </div>
        {loading ? (
          <Skeleton className="skeleton--chart" label="Loading air-quality history" />
        ) : visible.length ? (
          <AirQualityChart records={visible} rangeHours={range} />
        ) : (
          <EmptyState title="No modelled history">The provider is unavailable and no cached response exists. The priority is unaffected: it does not use air quality.</EmptyState>
        )}
      </Panel>
    </section>
  );
}

function DriversSection({ summary, burn }) {
  const fire = summary.drivers?.fire_contribution || {};
  const shap = shapGroups(summary.drivers?.shap_groups_oct_nov);
  const weather = shap.find((group) => group.key === "weather");
  const rows = useMemo(() => burnSeasonRows(burn?.rows), [burn]);
  return (
    <section className="air-section" aria-labelledby="air-why-title">
      <SectionTitle
        id="air-why-title"
        title="Why is the air bad?"
        description="A model of daily PM2.5 at 24 monitors (2018–2026) splits each October–November into what weather and season explain and what crop fires add."
      />
      <section className="stat-grid" aria-label="What drives October-November PM2.5">
        <StatTile icon={Flame} label="Fire share of Oct–Nov PM2.5" value={shareText(fire.share_of_oct_nov_pm25)} context="Model estimate, all monitors" />
        <StatTile label="PM2.5 from fires, all monitors" value={formatNumber(fire.ugm3_all_stations, 1)} unit="µg/m³" context="Oct–Nov average (estimate)" />
        <StatTile label="PM2.5 from fires, Patiala" value={formatNumber(fire.ugm3_patiala, 1)} unit="µg/m³" context="Nearest monitor to campus (estimate)" />
        <StatTile label="PM2.5 from fires, smoky days" value={formatNumber(fire.ugm3_smoky_days, 1)} unit="µg/m³" context="Top quarter of days by upwind fires" />
        <StatTile icon={Wind} label="Weather share (SHAP)" value={shareText(weather?.share)} context={shap.filter((group) => group.key !== "weather").map((group) => `${group.label} ${shareText(group.share)}`).join(" · ")} />
      </section>
      <Panel aria-labelledby="air-burn-chart-title">
        <div className="chart-head">
          <div>
            <h3 id="air-burn-chart-title">October–November PM2.5 by year</h3>
            <p>Bars: model estimate without fires plus the fire contribution. Dots: observed mean at the four CPCB monitors. Each year is predicted by a model that never saw it.</p>
          </div>
        </div>
        {rows.length ? <BurnSeasonChart rows={rows} /> : <EmptyState title="No yearly results" />}
      </Panel>
    </section>
  );
}

function FireTrendSection({ trend, burn }) {
  const rows = useMemo(() => burnSeasonRows(burn?.rows), [burn]);
  const change = trend?.change_pct || {};
  const trends = trend?.trends || {};
  return (
    <section className="air-section" aria-labelledby="air-trend-title">
      <SectionTitle id="air-trend-title" title="Fewer fires, cleaner air?" description="Crop fires near the monitors, against the PM2.5 they add and everything else, for each burning season." />
      <p className="air-finding">{trend?.finding}</p>
      <section className="stat-grid" aria-label="Change from 2018-19 to 2025-26">
        <StatTile icon={Flame} label="Fires within 200 km" value={changeText(change.fires_200km)} context="2018–19 to 2025–26" />
        <StatTile label="PM2.5 from fires" value={changeText(change.fire_part)} context="Model estimate" />
        <StatTile label="Observed Oct–Nov PM2.5" value={changeText(change.observed_pm25)} context="Measured" />
        <StatTile label="Other PM2.5" value={changeText(change.non_fire_pm25)} context="Observed minus the fire part" />
      </section>
      <Panel aria-labelledby="air-trend-chart-title">
        <div className="chart-head">
          <div>
            <h3 id="air-trend-chart-title">Fires vs smoke, 2018–2026</h3>
            <p>Bars: fires per day within 200 km (right axis). Lines: PM2.5 from fires and other PM2.5, µg/m³ (left axis).</p>
          </div>
        </div>
        {rows.length ? <FireTrendChart rows={rows} /> : <EmptyState title="No yearly results" />}
        <p className="air-small">
          Trend tests (Mann-Kendall): fires {pValueText(trends.fires_200km?.mann_kendall_p)}; PM2.5 from fires {pValueText(trends.fire_part?.mann_kendall_p)};
          observed PM2.5 {pValueText(trends.observed_pm25?.mann_kendall_p)}. Nine seasons only, so the tests have little power; the year-by-year
          picture is the main evidence.
        </p>
      </Panel>
    </section>
  );
}

function SeasonSection({ season, station, setStation }) {
  const rows = useMemo(() => seasonRows(season.data?.series), [season.data]);
  const threshold = season.data?.threshold_ugm3 ?? 60;
  const facts = seasonFacts(rows, threshold);
  return (
    <section className="air-section" aria-labelledby="air-season-title">
      <SectionTitle
        id="air-season-title"
        title={`${station} this season`}
        description="October–November 2026, a season the model never saw: it was trained on 2018–2025 only."
        actions={<SegmentedControl label="Monitor" value={station} onChange={setStation} options={STATION_OPTIONS} size="sm" />}
      />
      <Panel aria-labelledby="air-season-chart-title">
        <div className="chart-head">
          <div>
            <h3 id="air-season-chart-title">Daily PM2.5 at {season.data?.station || station}</h3>
            <p>
              {rows.length
                ? `${facts.days} days · ${facts.unhealthyDays} above ${formatNumber(threshold, 0)} µg/m³ · observed mean ${formatNumber(facts.observedMean, 1)}, model mean ${formatNumber(facts.modelMean, 1)} µg/m³`
                : "Observed, model, model without fires and CAMS; bars show fires upwind."}
            </p>
          </div>
        </div>
        {season.status === "loading" ? (
          <Skeleton className="skeleton--chart" label="Loading the season" />
        ) : season.status === "error" ? (
          <Alert tone="error" title="Season unavailable">{season.error}</Alert>
        ) : rows.length ? (
          <AirSeasonChart rows={rows} station={station} threshold={threshold} />
        ) : (
          <EmptyState title="No season data for this monitor" />
        )}
        {season.data?.note && <p className="air-small">{season.data.note}</p>}
      </Panel>
    </section>
  );
}

function TomorrowSection({ warning }) {
  const stations = warning?.stations || [];
  const skill = warning?.skill || {};
  const threshold = formatNumber(warning?.threshold_ugm3 ?? 60, 0);
  return (
    <section className="air-section" aria-labelledby="air-tomorrow-title">
      <SectionTitle
        id="air-tomorrow-title"
        title="Tomorrow"
        description={`Chance that tomorrow's PM2.5 is above ${threshold} µg/m³ (unhealthy), from today's PM2.5, fires and the next day's weather.`}
      />
      <Alert tone="warning" title="Not a live forecast">{warning?.note}</Alert>
      <div className="air-warning-grid">
        {stations.map((row) => {
          const badge = warningBadge(row.probability_unhealthy_next_day);
          const outcome = warningOutcome(row);
          return (
            <Panel as="article" key={row.station} className="air-warning" aria-label={`${row.station_short} next-day warning`}>
              <div className="air-warning__head">
                <h3>{row.station_short}</h3>
                <span className={`badge badge--${badge.tone}`}>
                  <BellRing size={13} aria-hidden="true" />
                  {badge.label}
                </span>
              </div>
              <p className="air-warning__value">
                {shareText(row.probability_unhealthy_next_day)}
                <span> chance unhealthy</span>
              </p>
              <p className="air-small">Today {formatNumber(row.pm25_today, 1)} µg/m³ · {row.date_label}</p>
              {outcome && <p className="air-small">{outcome.text}: {outcome.correct ? "warning was right" : "warning was wrong"}</p>}
            </Panel>
          );
        })}
      </div>
      <Panel aria-labelledby="air-skill-title">
        <h3 id="air-skill-title" className="air-subhead">How good is the warning?</h3>
        <SkillTable caption="All years, each predicted without its own data" rows={skill.all_years} />
        <SkillTable caption="Unseen October–November 2026 season" rows={skill.oct_nov_2026} />
        <p className="air-small">Hit rate: share of unhealthy days that were warned. False alarms: share of warnings that were wrong. F1 balances both (1 = perfect).</p>
      </Panel>
    </section>
  );
}

function SkillTable({ caption, rows }) {
  if (!rows?.length) return null;
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
      <table className="data-table data-table--compact">
        <caption>{caption}</caption>
        <thead>
          <tr><th scope="col">Method</th><th scope="col">Hit rate</th><th scope="col">False alarms</th><th scope="col">F1</th><th scope="col">Days</th></tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row">{row.label}</th>
              <td>{formatNumber(row.hit_rate, 2)}</td>
              <td>{formatNumber(row.false_alarm_ratio, 2)}</td>
              <td>{formatNumber(row.f1, 2)}</td>
              <td>{formatNumber(row.days, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TreesSection({ trees }) {
  if (!trees) return null;
  return (
    <section className="air-section" aria-labelledby="air-trees-title">
      <SectionTitle id="air-trees-title" title="Trees and air" description="How much PM2.5 leaves can catch, from a standard dry-deposition estimate (low, central and high assumptions)." />
      <div className="stat-grid">
        <StatTile
          icon={Trees}
          label={`Existing campus canopy (${formatNumber(trees.campus_canopy_ha, 0)} ha)`}
          value={formatNumber(trees.campus_kg_per_year?.central, 0)}
          unit="kg/yr"
          context={`Estimate; range ${lowHighText(trees.campus_kg_per_year, 0)}`}
        />
        <StatTile
          icon={Trees}
          label="200-tree planting plan"
          value={formatNumber(trees.plan_kg_per_year?.central, 1)}
          unit="kg/yr"
          context={`Estimate; range ${lowHighText(trees.plan_kg_per_year, 1)} · ${formatNumber(trees.plan_new_canopy_m2, 0)} m² of new canopy`}
        />
        <StatTile label="Patiala mean PM2.5" value={formatNumber(trees.patiala_mean_pm25, 1)} unit="µg/m³" context="Concentration used in the estimate" />
      </div>
      <p className="air-finding air-finding--calm">{trees.interpretation}</p>
    </section>
  );
}

function TestedSection({ summary }) {
  const baselines = summary.drivers?.baselines || [];
  return (
    <section className="air-section" aria-labelledby="air-tested-title">
      <SectionTitle
        id="air-tested-title"
        title="How we tested it"
        description={`${summary.drivers?.validation || ""} The model beats the station-month average in ${summary.drivers?.years_model_beats_average || "N/A"} burning seasons.`}
      />
      <Panel aria-labelledby="air-baselines-title">
        <h3 id="air-baselines-title" className="air-subhead">Average daily error (MAE, µg/m³; lower is better)</h3>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Daily PM2.5 model against baselines">
          <table className="data-table data-table--compact">
            <thead>
              <tr><th scope="col">Method</th><th scope="col">All days</th><th scope="col">Oct–Nov</th><th scope="col">Unseen 2026 season</th></tr>
            </thead>
            <tbody>
              {baselines.map((row) => (
                <tr key={row.key}>
                  <th scope="row">{row.label}</th>
                  <td>{formatNumber(row.mae_all, 1)}</td>
                  <td>{formatNumber(row.mae_oct_nov, 1)}</td>
                  <td>{formatNumber(row.mae_2026_unseen, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="air-small">{summary.drivers?.data?.cams_note}</p>
      </Panel>
      <Panel aria-labelledby="air-limits-title">
        <h3 id="air-limits-title" className="air-subhead">Limits</h3>
        <ul className="air-list">
          {(summary.limits || []).map((limit) => <li key={limit}>{limit}</li>)}
        </ul>
        <h3 className="air-subhead">Data</h3>
        <ul className="air-list">
          {(summary.sources || []).map((source) => (
            <li key={source.name}><strong>{source.name}</strong> ({source.period}): {source.detail}</li>
          ))}
        </ul>
        <p className="air-small">
          Model cards B1–B4 and figures 20–24 are on the <a href="#/models">Models &amp; validation</a> page.
        </p>
      </Panel>
    </section>
  );
}
