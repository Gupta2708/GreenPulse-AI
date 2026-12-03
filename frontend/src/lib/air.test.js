import { describe, expect, it } from "vitest";
import {
  DEFAULT_STATION,
  airViewContext,
  burnSeasonRows,
  changeText,
  headline,
  lowHighText,
  pValueText,
  rangeText,
  seasonFacts,
  seasonRows,
  shapGroups,
  shareText,
  shortDate,
  warningBadge,
  warningOutcome,
} from "./air";

describe("air helpers", () => {
  it("formats shares, changes and p-values", () => {
    expect(shareText(0.262)).toBe("26%");
    expect(shareText(null)).toBe("N/A");
    expect(changeText(-58.2)).toBe("−58%");
    expect(changeText(1.8)).toBe("+2%");
    expect(changeText(0.2)).toBe("0%");
    expect(changeText(undefined)).toBe("N/A");
    expect(pValueText(0.047604)).toBe("p = 0.048 (significant)");
    expect(pValueText(0.916965)).toBe("p = 0.92 (not significant)");
    expect(pValueText(0.00002)).toBe("p < 0.001 (significant)");
  });

  it("reshapes burning-season rows and drops rows without a year", () => {
    const rows = burnSeasonRows([
      { year: 2018, without_fires: 50.1, fire_part: 22.6, observed_pm25: 61.2, fires_200km: 1331.8, non_fire_pm25: 38.6, unhealthy_share: 0.43 },
      { year: null },
    ]);
    expect(rows).toEqual([{ year: "2018", withoutFires: 50.1, fireContribution: 22.6, observed: 61.2, firesPerDay: 1331.8, otherPm25: 38.6, unhealthyShare: 0.43 }]);
    expect(burnSeasonRows(undefined)).toEqual([]);
  });

  it("reshapes the season series and keeps missing values as null", () => {
    const rows = seasonRows([
      { date: "2026-10-01", observed: 70, model: 65, model_without_fires: 50, cams: null, upwind_fires: 12 },
      { date: "2026-10-02", observed: 40, model: 45, model_without_fires: 40, cams: 55, upwind_fires: 0 },
    ]);
    expect(rows[0]).toMatchObject({ label: "1 Oct", observed: 70, cams: null, withoutFires: 50, upwindFires: 12 });
    expect(seasonFacts(rows, 60)).toEqual({ days: 2, unhealthyDays: 1, observedMean: 55, modelMean: 55 });
    expect(seasonFacts([], 60).observedMean).toBeNull();
    expect(shortDate("2026-11-27")).toBe("27 Nov");
  });

  it("labels the warning and checks it against the next day", () => {
    expect(warningBadge(0.94)).toEqual({ label: "Unhealthy likely", tone: "high" });
    expect(warningBadge(0.2).label).toBe("Unhealthy unlikely");
    expect(warningBadge(null).tone).toBe("neutral");
    const station = { likely_unhealthy: true, observed_unhealthy_next_day: true, observed_next_day: 69.6 };
    expect(warningOutcome(station)).toEqual({ correct: true, text: "Next day: 69.6 µg/m³ (unhealthy)" });
    expect(warningOutcome({ likely_unhealthy: true, observed_unhealthy_next_day: null })).toBeNull();
  });

  it("formats ranges, SHAP groups and headline lookups", () => {
    const range = { low: 212, central: 942.3, high: 5889.4 };
    expect(rangeText(range, { toTonnes: true })).toBe("0.9 t (0.2–5.9 t)");
    expect(lowHighText(range, 0)).toBe("212–5889 kg/yr");
    expect(shapGroups({ fires: 0.208, weather: 0.358, location: 0.141 }).map((group) => group.label)).toEqual(["Weather", "Fires", "Location"]);
    expect(headline({ headline: [{ id: "trees", value: 0.9 }] }, "trees").value).toBe(0.9);
    expect(headline({}, "trees")).toBeNull();
  });

  it("shares only a known monitor with the Copilot", () => {
    expect(airViewContext({ range: 48, station: "Khanna" })).toEqual({ range: 48, station: "Khanna" });
    expect(airViewContext({ range: 24, station: "Delhi" }).station).toBe(DEFAULT_STATION);
  });
});
