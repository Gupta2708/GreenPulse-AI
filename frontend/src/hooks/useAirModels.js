import { useEffect, useState } from "react";
import { getAirBurnSeasons, getAirSeason, getAirSummary, getAirWarning, isAbortError } from "../api";

/**
 * Loads the Part B results for the Air Quality page: summary, burning seasons and warning once,
 * and the daily season series for the selected monitor. Each part fails independently.
 */
export function useAirModels(station) {
  const [state, setState] = useState({ status: "loading", summary: null, burn: null, warning: null, error: null });
  // Keyed by monitor, so switching monitors shows "loading" without setting state inside the effect.
  const [loaded, setLoaded] = useState({ station: null, status: "loading", data: null, error: null });

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([getAirSummary(options), getAirBurnSeasons(options), getAirWarning(options)])
      .then(([summary, burn, warning]) => {
        const notRun = summary?.status === "not_run";
        setState({ status: notRun ? "not_run" : "ready", summary, burn, warning, error: notRun ? summary.note : null });
      })
      .catch((error) => {
        if (!isAbortError(error)) setState({ status: "error", summary: null, burn: null, warning: null, error: error.message });
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    getAirSeason(station, { signal: controller.signal })
      .then((data) => setLoaded({ station, status: data?.status === "not_run" ? "not_run" : "ready", data, error: null }))
      .catch((error) => {
        if (!isAbortError(error)) setLoaded({ station, status: "error", data: null, error: error.message });
      });
    return () => controller.abort();
  }, [station]);

  const season = loaded.station === station ? loaded : { station, status: "loading", data: null, error: null };
  return { ...state, season };
}
