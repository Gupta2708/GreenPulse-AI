import { Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useChartPalette } from "../../context/ThemeContext";
import { usePreferences } from "../../context/PreferencesContext";
import { formatNumber } from "../../lib/numbers";
import ChartTooltip from "./ChartTooltip";

/** Part B charts for the Air Quality page. Data comes reshaped from lib/air.js; nothing is computed here. */

const ugm3 = (value) => (value === null || value === undefined ? "No data" : `${formatNumber(value, 1)} µg/m³`);
const perDay = (value) => (value === null || value === undefined ? "No data" : `${formatNumber(value, 0)} per day`);

function useAxes(palette) {
  return {
    grid: <CartesianGrid vertical={false} stroke={palette.grid} />,
    tick: { fill: palette.text, fontSize: 12 },
    legend: <Legend verticalAlign="top" align="right" wrapperStyle={{ fontSize: 12, color: palette.text, paddingBottom: 8 }} />,
    tooltipProps: { cursor: { fill: palette.grid, fillOpacity: 0.4 }, allowEscapeViewBox: { x: false, y: true }, wrapperStyle: { zIndex: 5, pointerEvents: "none" }, isAnimationActive: false },
  };
}

/** Oct-Nov mean PM2.5 by year: model "without fires" + "fire contribution" stacked, observed mean as a dot. */
export function BurnSeasonChart({ rows, height = 300 }) {
  const palette = useChartPalette();
  const { reducedMotion } = usePreferences();
  const axes = useAxes(palette);
  return (
    <div className="chart-frame" style={{ height }} role="img" aria-label="October-November mean PM2.5 by year, 2018 to 2026: model estimate without fires plus fire contribution, with the observed mean">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
          {axes.grid}
          <XAxis dataKey="year" tickLine={false} axisLine={{ stroke: palette.axis }} tick={axes.tick} />
          <YAxis tickLine={false} axisLine={false} width={44} tick={axes.tick} tickFormatter={(value) => formatNumber(value, 0)} />
          <Tooltip {...axes.tooltipProps} content={<ChartTooltip formatLabel={(value) => `Oct–Nov ${value}`} formatValue={ugm3} />} />
          {axes.legend}
          <Bar dataKey="withoutFires" name="Model without fires" stackId="pm" fill={palette.factors[1]} isAnimationActive={!reducedMotion} />
          <Bar dataKey="fireContribution" name="Fire contribution (estimate)" stackId="pm" fill={palette.pm10} radius={[3, 3, 0, 0]} isAnimationActive={!reducedMotion} />
          {/* Dots only: a line with no stroke (Recharts' Scatter marks each point role="img" without a name). */}
          <Line
            type="linear"
            dataKey="observed"
            name="Observed mean"
            stroke="none"
            legendType="circle"
            dot={{ r: 5, fill: palette.pm25, stroke: palette.surface, strokeWidth: 1.5 }}
            activeDot={{ r: 6, fill: palette.pm25, stroke: palette.surface }}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** B4: fires per day (bars, right axis) against the fire contribution and the other PM2.5 (lines, left axis). */
export function FireTrendChart({ rows, height = 300 }) {
  const palette = useChartPalette();
  const { reducedMotion } = usePreferences();
  const axes = useAxes(palette);
  return (
    <div className="chart-frame" style={{ height }} role="img" aria-label="Fires per day within 200 kilometres and October-November PM2.5 from fires and from other sources, 2018 to 2026">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 4, left: 0, bottom: 4 }}>
          {axes.grid}
          <XAxis dataKey="year" tickLine={false} axisLine={{ stroke: palette.axis }} tick={axes.tick} />
          <YAxis yAxisId="pm" tickLine={false} axisLine={false} width={40} tick={axes.tick} tickFormatter={(value) => formatNumber(value, 0)} />
          <YAxis yAxisId="fires" orientation="right" tickLine={false} axisLine={false} width={44} tick={axes.tick} tickFormatter={(value) => formatNumber(value, 0)} />
          <Tooltip
            {...axes.tooltipProps}
            content={<ChartTooltip formatLabel={(value) => `Oct–Nov ${value}`} formatValue={(value, item) => (item.dataKey === "firesPerDay" ? perDay(value) : ugm3(value))} />}
          />
          {axes.legend}
          <Bar yAxisId="fires" dataKey="firesPerDay" name="Fires within 200 km (per day, right axis)" fill={palette.pm10} fillOpacity={0.3} isAnimationActive={!reducedMotion} />
          <Line yAxisId="pm" type="linear" dataKey="fireContribution" name="PM2.5 from fires (estimate)" stroke={palette.pm10} strokeWidth={2.5} dot={{ r: 3 }} isAnimationActive={!reducedMotion} />
          <Line yAxisId="pm" type="linear" dataKey="otherPm25" name="Other PM2.5" stroke={palette.factors[1]} strokeWidth={2.5} dot={{ r: 3 }} isAnimationActive={!reducedMotion} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** One monitor, Oct-Nov 2026 (unseen season): observed, model, model without fires, CAMS, upwind fires, 60 µg/m³ line. */
export function AirSeasonChart({ rows, station, threshold = 60, height = 340 }) {
  const palette = useChartPalette();
  const { reducedMotion } = usePreferences();
  const axes = useAxes(palette);
  return (
    <div className="chart-frame" style={{ height }} role="img" aria-label={`${station}, October-November 2026: observed daily PM2.5, model estimate, model without fires and CAMS, with upwind fire counts`}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 4, left: 0, bottom: 4 }}>
          {axes.grid}
          <XAxis dataKey="label" tickLine={false} axisLine={{ stroke: palette.axis }} tick={axes.tick} minTickGap={28} />
          <YAxis yAxisId="pm" tickLine={false} axisLine={false} width={40} tick={axes.tick} tickFormatter={(value) => formatNumber(value, 0)} />
          <YAxis yAxisId="fires" orientation="right" tickLine={false} axisLine={false} width={36} tick={axes.tick} tickFormatter={(value) => formatNumber(value, 0)} />
          <Tooltip
            {...axes.tooltipProps}
            content={<ChartTooltip formatValue={(value, item) => (item.dataKey === "upwindFires" ? (value === null ? "No data" : `${formatNumber(value, 0)} fires`) : ugm3(value))} />}
          />
          {axes.legend}
          <Bar yAxisId="fires" dataKey="upwindFires" name="Upwind fires (right axis)" fill={palette.pm10} fillOpacity={0.28} isAnimationActive={!reducedMotion} />
          <ReferenceLine yAxisId="pm" y={threshold} stroke={palette.text} strokeDasharray="2 4" label={{ value: `${threshold} µg/m³`, position: "insideTopLeft", fill: palette.text, fontSize: 11 }} />
          <Line yAxisId="pm" type="linear" dataKey="observed" name="Observed" stroke={palette.pm25} strokeWidth={2.5} dot={false} connectNulls={false} isAnimationActive={!reducedMotion} />
          <Line yAxisId="pm" type="linear" dataKey="model" name="Model" stroke={palette.factors[0]} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={!reducedMotion} />
          <Line yAxisId="pm" type="linear" dataKey="withoutFires" name="Model without fires" stroke={palette.factors[1]} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={!reducedMotion} />
          <Line yAxisId="pm" type="linear" dataKey="cams" name="CAMS" stroke={palette.text} strokeWidth={1.5} strokeDasharray="3 3" dot={false} connectNulls={false} isAnimationActive={!reducedMotion} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
