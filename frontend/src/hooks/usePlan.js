import { useEffect, useState } from "react";
import { getPlan, isAbortError } from "../api";

/**
 * Loads the precomputed planting plan for `trees` (one of the API's available budgets).
 * The previous plan stays visible while the next one loads. `trees = null` loads nothing.
 */
export function usePlan(trees) {
  const [state, setState] = useState({ trees: null, plan: null, error: null });
  useEffect(() => {
    if (!trees) return undefined;
    const controller = new AbortController();
    getPlan(trees, { signal: controller.signal })
      .then((plan) => setState({ trees, plan, error: null }))
      .catch((error) => {
        if (!isAbortError(error)) setState({ trees, plan: null, error: error.message });
      });
    return () => controller.abort();
  }, [trees]);
  const status = !trees ? "idle" : state.trees !== trees ? "loading" : state.error ? "error" : "ready";
  return { status, plan: state.plan, error: state.error };
}
