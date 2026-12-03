import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { installMatchMedia, renderWithProviders } from "../../test/utils";

vi.mock("../../api", async () => {
  const actual = await vi.importActual("../../api");
  return { ...actual, getMlSummary: vi.fn(), getMlCells: vi.fn(), getMlPlan: vi.fn() };
});

// Leaflet needs a real layout engine; a stand-in map lets the test click a cell.
vi.mock("../map/CampusMap", () => ({
  default: ({ cellGeojson, activeLayer, onSelectCell }) => (
    <div data-testid="ml-map" data-layer={activeLayer}>
      {(cellGeojson?.features || []).map((feature) => (
        <button type="button" key={feature.id} onClick={() => onSelectCell(feature.properties.cell_id, feature.properties.zone_id)}>
          cell {feature.properties.cell_id} trees {String(feature.properties.ml_planned_trees)}
        </button>
      ))}
    </div>
  ),
}));

const api = await import("../../api");
const { default: MLView } = await import("./MLView");

const summary = {
  available: true,
  disclaimer: "Experimental, offline ML and statistics layer. It does not change the official rule-based zone score.",
  run: { run_at_utc: "2026-11-30T00:00:00+00:00", modules: ["M1 trends"] },
  headline: [{ id: "decline", label: "Real declines vs endpoint method", value: "30 vs 101", detail: "Mann-Kendall", source: "M1 trend test" }],
  model_cards: [
    { id: "M4-relative", name: "Next-season NDVI forecast (relative)", kind: "supervised", method: "ridge", data: "rows", validation: "2025 test",
      baseline: "Persistence", verdict: "Does not beat persistence (reported as a negative result)", metrics: { mae_2025: 0.0511 }, limitations: "8 points" },
  ],
  decision: {
    ahp: { weights: { heat: 0.35, built_up: 0.11 }, consistency_ratio: 0.004, source: "DRAFT" },
    zones: [{ zone_id: "Z03", zone_name: "Central Zone", official_rank: 3, new_rank: 1, mean_cell_priority: 50.4, top_k_cells: 13 }],
    official_vs_new: { official_order: ["Z01"], new_order: ["Z03"] },
  },
  planting: { default_tree_budget: 200, tree_budgets: [50, 200, 500], capacity_rule: "fallback", cooling_coefficient_c_per_ndvi_unit: -3.69 },
  figures: [{ name: "15_priority_map.png", caption: "Cell-level priority score" }],
};
const cells = {
  available: true,
  cluster_labels: { 0: "Stable", 1: "Declining" },
  cells: [{ cell_id: "C_1,1", zone_id: "Z03", ml_priority_score: 86.2, ml_priority_rank: 1, ml_top_k_probability: 1, ml_s2_trend: "significant decline",
            ml_cluster: 1, ml_lst_mean: 42.9, ml_planned_trees: 10, ml_capacity_trees: 10, ml_expected_cooling_c: -0.12 }],
};
const plan = (trees) => ({
  tree_budget: trees,
  metrics: { trees, sites: trees / 10, mean_cooling_in_planted_cells_c: -0.18, campus_mean_cooling_c: -0.009, milp_objective: 106, greedy_priority_objective: 100 },
  trees_by_zone: { Z03: trees },
  sites: [{ cell_id: "C_1,1", zone_id: "Z03", planned_trees: trees === 500 ? 20 : 10, expected_cooling_c: -0.12, priority_rank: 1 }],
});
const props = {
  zones: { status: "ready", geojson: { type: "FeatureCollection", features: [] } },
  cells: { status: "ready", data: { geojson: { type: "FeatureCollection", features: [
    { type: "Feature", id: "C_1,1", properties: { cell_id: "C_1,1", zone_id: "Z03", zone_name: "Central Zone" }, geometry: null },
  ] } } },
};

describe("MLView", () => {
  beforeEach(() => {
    installMatchMedia();
    vi.mocked(api.getMlSummary).mockResolvedValue(summary);
    vi.mocked(api.getMlCells).mockResolvedValue(cells);
    vi.mocked(api.getMlPlan).mockImplementation(async (trees) => plan(trees));
  });

  it("shows findings, the default plan, the ranking comparison and model cards", async () => {
    renderWithProviders(<MLView {...props} />);
    expect(await screen.findByRole("heading", { name: "ML Intelligence" })).toBeInTheDocument();
    expect(screen.getByText("30 vs 101")).toBeInTheDocument();
    expect(screen.getByText(/does not change the official rule-based zone score/i)).toBeInTheDocument();
    await waitFor(() => expect(api.getMlPlan).toHaveBeenCalledWith(200, expect.anything()));
    expect(await screen.findByText("200 / 20")).toBeInTheDocument();
    expect(screen.getByText("+6.0%")).toBeInTheDocument();
    expect(screen.getByText("Does not beat persistence (reported as a negative result)")).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Central Zone" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Cell-level priority score" })).toBeInTheDocument();
  });

  it("switches the number of trees and shows the plan on the map", async () => {
    renderWithProviders(<MLView {...props} />);
    await screen.findByText("200 / 20");
    fireEvent.click(screen.getByRole("button", { name: "500 trees" }));
    expect(await screen.findByText("500 / 50")).toBeInTheDocument();
    expect(screen.getByTestId("ml-map")).toHaveAttribute("data-layer", "ml_plan");
    expect(screen.getByRole("button", { name: /cell C_1,1 trees 20/ })).toBeInTheDocument();
  });

  it("shows a cell's ML profile when a cell is selected", async () => {
    const onSelectCell = vi.fn();
    renderWithProviders(<MLView {...props} onSelectCell={onSelectCell} />);
    fireEvent.click(await screen.findByRole("button", { name: /cell C_1,1/ }));
    expect(await screen.findByText(/C_1,1 · Central Zone/)).toBeInTheDocument();
    expect(screen.getByText("Declining")).toBeInTheDocument();
    expect(onSelectCell).toHaveBeenCalledWith("C_1,1", "Z03", "map");
  });

  it("explains how to create results when none exist", async () => {
    vi.mocked(api.getMlSummary).mockResolvedValue({ available: false, note: "ML results not found. Run `python -m ml run` in the backend folder." });
    renderWithProviders(<MLView {...props} />);
    expect(await screen.findByText("No ML results yet")).toBeInTheDocument();
    expect(api.getMlPlan).not.toHaveBeenCalled();
  });

  it("reports a failed request", async () => {
    vi.mocked(api.getMlSummary).mockRejectedValue(new api.ApiError("Could not reach the GreenPulse API."));
    renderWithProviders(<MLView {...props} />);
    expect(await screen.findByText("ML results could not be loaded")).toBeInTheDocument();
  });
});
