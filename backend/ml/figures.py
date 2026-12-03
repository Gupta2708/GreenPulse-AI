"""Report figures for ML phase 2 (PNG, saved to data/ml/figures)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def make_figures(output_dir: Path, audit: dict, trends: pd.DataFrame, clusters: pd.DataFrame,
                 selection: pd.DataFrame, anomalies: pd.DataFrame, master: pd.DataFrame,
                 forecast: dict | None = None) -> list[Path]:
    # Object-oriented Matplotlib (no pyplot): never changes the notebook's
    # backend, works headless, and leaks no open figures.
    from types import SimpleNamespace

    from matplotlib.figure import Figure

    def _subplots(nrows=1, ncols=1, figsize=(6, 4)):
        fig = Figure(figsize=figsize)
        return fig, fig.subplots(nrows, ncols)

    plt = SimpleNamespace(subplots=lambda *a, **k: _subplots(*a, **k), close=lambda fig: None)

    fig_dir = output_dir / "figures"
    fig_dir.mkdir(exist_ok=True)
    coords = master.set_index("cell_id")[["centroid_longitude", "centroid_latitude"]]
    saved = []

    def save(fig, name):
        for axis in fig.axes:
            try:  # show real lon/lat instead of "+3.035e1" offsets
                axis.ticklabel_format(useOffset=False, style="plain")
            except AttributeError:  # categorical axes (bar charts) have no offset
                pass
        path = fig_dir / name
        fig.tight_layout()
        fig.savefig(path, dpi=150)
        plt.close(fig)
        saved.append(path)

    # 1. Campus mean NDVI by year, both sensors
    fig, ax = plt.subplots(figsize=(7, 4))
    s2 = audit["sentinel2"]["campus_mean_ndvi_by_year"]
    ax.plot(list(map(int, s2)), list(s2.values()), "o-", label="Sentinel-2 (10 m)")
    if "landsat" in audit:
        ls = audit["landsat"]["campus_mean_ndvi_by_year"]
        ax.plot(list(map(int, ls)), list(ls.values()), "s--", label="Landsat 8/9 (30 m)")
    for shift in audit["sentinel2"]["campus_shifts"]:
        ax.axvline(shift["year"], color="red", alpha=0.3, lw=8)
    ax.set(xlabel="Year (Oct-Dec composite)", ylabel="Campus mean NDVI", title="Campus-wide NDVI by year (red = flagged shift)")
    ax.legend()
    save(fig, "01_campus_ndvi_by_year.png")

    # 2. Trend map
    t = trends.set_index("cell_id").join(coords)
    fig, ax = plt.subplots(figsize=(6.5, 6))
    sc = ax.scatter(t["centroid_longitude"], t["centroid_latitude"], c=t["s2_sen_slope"], cmap="RdYlGn", s=38,
                    vmin=-0.02, vmax=0.02, marker="s")
    sig = t[t["s2_trend"] == "significant decline"]
    ax.scatter(sig["centroid_longitude"], sig["centroid_latitude"], facecolors="none", edgecolors="black", s=60, lw=1.2,
               label="significant decline (MK p<0.05)")
    fig.colorbar(sc, ax=ax, label="Sen's slope (NDVI / year)")
    ax.set(title="NDVI trend 2018-2025 per 50 m cell", xlabel="Longitude", ylabel="Latitude")
    ax.legend(loc="lower left", fontsize=8)
    save(fig, "02_trend_map.png")

    # 3. Endpoint vs Mann-Kendall
    fig, ax = plt.subplots(figsize=(6, 4))
    counts = {
        "Endpoint drop\n> 0.10": int(trends["endpoint_decline_flag"].sum()),
        "MK significant\ndecline": int((trends["s2_trend"] == "significant decline").sum()),
    }
    if "confirmed_decline" in trends:
        counts["Confirmed by\nLandsat"] = int(trends["confirmed_decline"].sum())
    ax.bar(list(counts), list(counts.values()), color=["#c0504d", "#4f81bd", "#2e7d32"][: len(counts)])
    for i, v in enumerate(counts.values()):
        ax.text(i, v + 1, str(v), ha="center")
    ax.set(ylabel="Cells", title="Cells flagged as declining, by method")
    save(fig, "03_decline_by_method.png")

    # 4. Sensor agreement
    if "landsat_overlap_sen_slope" in trends:
        both = trends[["s2_sen_slope", "landsat_overlap_sen_slope"]].dropna()
        fig, ax = plt.subplots(figsize=(5, 5))
        ax.scatter(both["s2_sen_slope"], both["landsat_overlap_sen_slope"], s=10, alpha=0.6)
        lim = [both.min().min(), both.max().max()]
        ax.plot(lim, lim, "k--", lw=1)
        r = both.corr().iloc[0, 1]
        ax.set(xlabel="Sentinel-2 Sen's slope", ylabel="Landsat Sen's slope", title=f"Per-cell trend agreement 2018-2025 (r = {r:.2f})")
        save(fig, "04_sensor_agreement.png")

    # 5. k selection
    fig, ax1 = plt.subplots(figsize=(6.5, 4))
    ax1.plot(selection["k"], selection["silhouette"], "o-", label="silhouette")
    ax1.plot(selection["k"], selection["stability_ari"], "s--", label="bootstrap ARI")
    sel = selection[selection["selected"]]
    ax1.axvline(int(sel["k"].iloc[0]), color="green", alpha=0.3, lw=10)
    ax1.set(xlabel="k", ylabel="score", title="K-Means model selection (green = chosen k)")
    ax1.legend()
    save(fig, "05_k_selection.png")

    # 6. Cluster map
    c = clusters.set_index("cell_id").join(coords)
    fig, ax = plt.subplots(figsize=(6.5, 6))
    for cid, group in c.groupby("cluster"):
        ax.scatter(group["centroid_longitude"], group["centroid_latitude"], s=38, marker="s", label=f"cluster {cid} ({len(group)})")
    ax.set(title="Data-driven environmental clusters", xlabel="Longitude", ylabel="Latitude")
    ax.legend(fontsize=8)
    save(fig, "06_cluster_map.png")

    # 7. Anomaly map
    a = anomalies.set_index("cell_id").join(coords)
    fig, ax = plt.subplots(figsize=(6.5, 6))
    sc = ax.scatter(a["centroid_longitude"], a["centroid_latitude"], c=a["anomaly_score"], cmap="magma_r", s=38, marker="s")
    top = a[a["anomaly_rank"] <= 20]
    ax.scatter(top["centroid_longitude"], top["centroid_latitude"], facecolors="none", edgecolors="cyan", s=70, lw=1.4, label="top-20 shortlist")
    fig.colorbar(sc, ax=ax, label="Isolation Forest anomaly score")
    ax.set(title="Anomaly scores per cell", xlabel="Longitude", ylabel="Latitude")
    ax.legend(loc="lower left", fontsize=8)
    save(fig, "07_anomaly_map.png")

    if forecast:
        # 8. Forecast MAE on the untouched 2025 test year
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        for ax, target in zip(axes, ("absolute", "relative")):
            res = forecast[target]
            names = list(res["baselines"]) + list(res["models"])
            maes = [res["baselines"][n]["test_2025"]["mae"] for n in res["baselines"]] + \
                   [res["models"][n]["test_2025"]["mae"] for n in res["models"]]
            colors = ["#9e9e9e"] * len(res["baselines"]) + ["#4f81bd"] * len(res["models"])
            ax.barh(names, maes, color=colors)
            ax.axvline(res["baselines"]["persistence"]["test_2025"]["mae"], color="red", ls="--", lw=1)
            ax.invert_yaxis()
            ax.set(title=f"{target.capitalize()} NDVI - 2025 test", xlabel="MAE (lower is better; red = persistence)")
        save(fig, "08_forecast_mae.png")

        # 9. Permutation importance of the selected absolute-NDVI model
        imp = forecast["absolute"]["best_model_explanation"]["permutation_importance_mae"]
        fig, ax = plt.subplots(figsize=(6.5, 4))
        ax.barh(list(imp), [v["mean"] for v in imp.values()], xerr=[v["std"] for v in imp.values()], color="#2e7d32")
        ax.invert_yaxis()
        ax.set(title=f"Feature importance ({forecast['absolute']['best_model_by_validation']}, 2025 test)",
               xlabel="Increase in MAE when feature is shuffled")
        save(fig, "09_forecast_importance.png")
    return saved
