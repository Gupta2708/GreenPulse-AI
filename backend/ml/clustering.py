"""M2 - unsupervised clustering of cells into data-driven environmental profiles.

K-Means is the primary method; a Gaussian Mixture Model is fitted at the
selected k as a cross-check. k is chosen from silhouette, minimum cluster
size and bootstrap stability (adjusted Rand index), never by eye.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from . import config


def select_features(frame: pd.DataFrame, candidates: list[str]) -> tuple[list[str], list[dict]]:
    """Keep candidates in priority order, dropping any redundant with an earlier kept one."""
    kept: list[str] = []
    dropped: list[dict] = []
    for name in candidates:
        if name not in frame.columns or frame[name].isna().all():
            dropped.append({"feature": name, "reason": "not available"})
            continue
        clash = None
        for other in kept:
            r = frame[[name, other]].corr().iloc[0, 1]
            if abs(r) > config.CLUSTER_REDUNDANT_CORRELATION:
                clash = (other, r)
                break
        if clash:
            dropped.append({"feature": name, "reason": f"redundant with {clash[0]} (r={clash[1]:.2f})"})
        else:
            kept.append(name)
    return kept, dropped


def _stability(X: np.ndarray, k: int, reference: np.ndarray, rng: np.random.Generator) -> float:
    scores = []
    n = len(X)
    size = int(n * config.CLUSTER_STABILITY_SAMPLE)
    for run in range(config.CLUSTER_STABILITY_RUNS):
        idx = rng.choice(n, size=size, replace=False)
        model = KMeans(n_clusters=k, n_init=10, random_state=int(rng.integers(1_000_000))).fit(X[idx])
        scores.append(adjusted_rand_score(reference, model.predict(X)))
    return float(np.mean(scores))


def _describe(centroid: pd.Series, reference: pd.DataFrame) -> str:
    """Plain-language description of a centroid relative to campus terciles."""
    parts = []
    if "ndvi_mean_2018_2025" in centroid:
        lo, hi = reference["ndvi_mean_2018_2025"].quantile([1 / 3, 2 / 3])
        v = centroid["ndvi_mean_2018_2025"]
        parts.append("low vegetation" if v < lo else "high vegetation" if v > hi else "moderate vegetation")
    if "s2_sen_slope" in centroid:
        lo, hi = reference["s2_sen_slope"].quantile([1 / 3, 2 / 3])
        v = centroid["s2_sen_slope"]
        parts.append("declining" if v < lo else "improving" if v > hi else "stable")
    if "ndvi_residual_std" in centroid:
        hi = reference["ndvi_residual_std"].quantile(2 / 3)
        if centroid["ndvi_residual_std"] > hi:
            parts.append("volatile year to year")
    if "mean_ndbi" in centroid:
        hi = reference["mean_ndbi"].quantile(2 / 3)
        if centroid["mean_ndbi"] > hi:
            parts.append("built-up signal")
    return ", ".join(parts).capitalize()


def run_clustering(cells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """cells: one row per included cell with trend + snapshot features.

    Returns (cell assignments, k-selection table, cluster profiles, summary).
    """
    features, dropped = select_features(cells, config.CLUSTER_FEATURE_CANDIDATES)
    data = cells.dropna(subset=features).copy()
    X = StandardScaler().fit_transform(data[features].to_numpy())
    rng = np.random.default_rng(config.SEED)

    rows = []
    labels_by_k = {}
    for k in config.CLUSTER_K_RANGE:
        model = KMeans(n_clusters=k, n_init=config.CLUSTER_N_INIT, random_state=config.SEED).fit(X)
        labels = model.labels_
        labels_by_k[k] = labels
        sizes = np.bincount(labels, minlength=k)
        rows.append({
            "k": k,
            "silhouette": silhouette_score(X, labels),
            "davies_bouldin": davies_bouldin_score(X, labels),
            "calinski_harabasz": calinski_harabasz_score(X, labels),
            "inertia": float(model.inertia_),
            "min_cluster_share": float(sizes.min() / len(labels)),
            "stability_ari": _stability(X, k, labels, rng),
            "gmm_bic": GaussianMixture(n_components=k, covariance_type="full", random_state=config.SEED, n_init=3).fit(X).bic(X),
        })
    selection = pd.DataFrame(rows)
    eligible = selection[
        (selection["min_cluster_share"] >= config.CLUSTER_MIN_SIZE_SHARE)
        & (selection["stability_ari"] >= config.CLUSTER_MIN_STABILITY_ARI)
    ]
    pool = eligible if not eligible.empty else selection
    best_k = int(pool.sort_values("silhouette", ascending=False).iloc[0]["k"])
    selection["selected"] = selection["k"] == best_k
    selection["eligible"] = selection["k"].isin(eligible["k"])

    labels = labels_by_k[best_k]
    # Re-number clusters by mean NDVI (0 = least vegetated) so IDs are stable and readable.
    order = data.assign(_c=labels).groupby("_c")["ndvi_mean_2018_2025"].mean().sort_values().index.tolist() \
        if "ndvi_mean_2018_2025" in features else list(range(best_k))
    remap = {old: new for new, old in enumerate(order)}
    labels = np.array([remap[c] for c in labels])

    gmm = GaussianMixture(n_components=best_k, covariance_type="full", random_state=config.SEED, n_init=5).fit(X)
    gmm_labels = gmm.predict(X)
    gmm_confidence = gmm.predict_proba(X).max(axis=1)
    pcs = PCA(n_components=2, random_state=config.SEED).fit(X)
    coords = pcs.transform(X)

    data["cluster"] = labels
    data["gmm_cluster"] = gmm_labels
    data["gmm_confidence"] = gmm_confidence
    data["pc1"], data["pc2"] = coords[:, 0], coords[:, 1]

    profiles = data.groupby("cluster")[features].mean()
    profiles["cells"] = data.groupby("cluster").size()
    profiles["share"] = profiles["cells"] / len(data)
    profiles["description"] = [_describe(profiles.loc[c, features], data) for c in profiles.index]
    if "s2_trend" in data:
        profiles["significant_decline_cells"] = data.groupby("cluster")["s2_trend"].apply(lambda s: int((s == "significant decline").sum()))
    zone_mix = pd.crosstab(data["cluster"], data["zone_id"])
    profiles = profiles.join(zone_mix.add_prefix("cells_in_"))

    summary = {
        "features_used": features,
        "features_dropped": dropped,
        "cells_clustered": int(len(data)),
        "selected_k": best_k,
        "selection_rule": (
            f"highest silhouette among k with min cluster share >= {config.CLUSTER_MIN_SIZE_SHARE} "
            f"and bootstrap ARI >= {config.CLUSTER_MIN_STABILITY_ARI}"
        ),
        "selected_metrics": selection[selection["selected"]].drop(columns=["selected"]).round(4).to_dict(orient="records")[0],
        "kmeans_vs_gmm_ari": round(float(adjusted_rand_score(labels, gmm_labels)), 3),
        "clusters_vs_admin_zones_ari": round(float(adjusted_rand_score(labels, data["zone_id"])), 3),
        "pca_explained_variance": [round(float(v), 3) for v in pcs.explained_variance_ratio_],
        "note": "Cluster descriptions are rule-based summaries of centroids; verify on imagery before naming.",
    }
    keep_cols = ["cell_id", "zone_id", "cluster", "gmm_cluster", "gmm_confidence", "pc1", "pc2"] + features
    return data[keep_cols], selection.round(4), profiles.reset_index().round(4), summary
