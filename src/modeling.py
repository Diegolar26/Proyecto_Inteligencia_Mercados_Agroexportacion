"""Robust clustering utilities for market intelligence.

Notes on monetary units:
- `import_value_usd` and `export_value_usd` may be expressed either in USD or in
  thousands of USD, depending on prior ETL transformations.
- This module does not rescale monetary columns automatically; keep units
  consistent across the pipeline and document the chosen convention.
"""

from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


@dataclass
class ClusteringArtifacts:
    scaler: Optional[StandardScaler]
    pca: Optional[PCA]
    kmeans: Optional[KMeans]
    best_k: Optional[int]
    best_silhouette: float
    clustering_status: str
    warnings: List[str] = field(default_factory=list)
    n_samples: int = 0
    n_unique_rows: int = 0
    max_clusters_possible: int = 0
    k_values_evaluated: List[int] = field(default_factory=list)
    unit_note: str = (
        "import_value_usd/export_value_usd pueden estar en USD o miles de USD, "
        "segun transformacion previa."
    )


def _safe_matrix(df: pd.DataFrame, feature_cols: list) -> pd.DataFrame:
    missing = [c for c in feature_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing feature columns for clustering: {missing}")

    X = df[feature_cols].copy()
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0)
    return X


def _unique_rows_count(X: pd.DataFrame) -> int:
    if X.empty:
        return 0
    return int(np.unique(X.to_numpy(dtype=float), axis=0).shape[0])


def _fallback_output(
    df: pd.DataFrame,
    n_samples: int,
    n_unique_rows: int,
    warnings_list: List[str],
    status: str,
) -> tuple[pd.DataFrame, ClusteringArtifacts]:
    out = df.copy()
    out["cluster_kmeans"] = 0
    out["cluster_dbscan"] = 0
    out["cluster_hier"] = 0
    out["pc1"] = 0.0
    out["pc2"] = 0.0
    out["clustering_status"] = status

    artifacts = ClusteringArtifacts(
        scaler=None,
        pca=None,
        kmeans=None,
        best_k=None,
        best_silhouette=np.nan,
        clustering_status=status,
        warnings=warnings_list,
        n_samples=n_samples,
        n_unique_rows=n_unique_rows,
        max_clusters_possible=max(0, n_samples - 1),
        k_values_evaluated=[],
    )

    for w in warnings_list:
        print(f"[run_clustering][WARN] {w}")

    return out, artifacts


def run_clustering(
    df: pd.DataFrame,
    feature_cols: list,
    random_state: int = 42,
    k_min: int = 2,
    k_max: int = 8,
):
    """Run robust unsupervised clustering.

    Behavior:
    - Validates sample size and unique rows before clustering.
    - Dynamically adjusts the evaluated k range.
    - Avoids throwing exceptions on very small datasets.
    - Returns controlled fallback output when clustering is not viable.

    Monetary unit note:
    - `import_value_usd` and `export_value_usd` can represent USD or thousands
      of USD if pre-transformed in ETL.
    """

    X = _safe_matrix(df, feature_cols)
    n_samples = int(len(X))
    n_unique_rows = _unique_rows_count(X)
    warnings_list: List[str] = []

    print(f"[run_clustering] Observations used: {n_samples}")
    print(f"[run_clustering] Unique rows in feature space: {n_unique_rows}")
    print(
        "[run_clustering] Unit note: import_value_usd/export_value_usd may be in "
        "USD or thousands of USD depending on prior transformations."
    )

    if n_samples < 3:
        warnings_list.append(
            "Insufficient rows for silhouette-based clustering (n_samples < 3)."
        )
        return _fallback_output(
            df=df,
            n_samples=n_samples,
            n_unique_rows=n_unique_rows,
            warnings_list=warnings_list,
            status="skipped_small_sample",
        )

    if n_unique_rows < 2:
        warnings_list.append(
            "Feature rows are too similar (n_unique_rows < 2). Clustering skipped."
        )
        return _fallback_output(
            df=df,
            n_samples=n_samples,
            n_unique_rows=n_unique_rows,
            warnings_list=warnings_list,
            status="skipped_low_variance",
        )

    max_clusters_possible = min(int(k_max), n_samples - 1, n_unique_rows)
    min_clusters_possible = int(k_min)

    if max_clusters_possible < min_clusters_possible:
        warnings_list.append(
            "No valid k range after constraints. Clustering skipped."
        )
        print(
            f"[run_clustering] k range invalid -> min={min_clusters_possible}, max={max_clusters_possible}"
        )
        return _fallback_output(
            df=df,
            n_samples=n_samples,
            n_unique_rows=n_unique_rows,
            warnings_list=warnings_list,
            status="skipped_invalid_k_range",
        )

    k_values = list(range(min_clusters_possible, max_clusters_possible + 1))
    print(f"[run_clustering] k range evaluated: {k_values}")

    scaler = StandardScaler()
    Xz = scaler.fit_transform(X)

    pca = None
    Xp = Xz
    try:
        n_components = min(Xz.shape[1], n_samples)
        if n_components >= 2:
            pca = PCA(n_components=0.90, random_state=random_state)
            Xp = pca.fit_transform(Xz)
            if Xp.ndim == 1:
                Xp = Xp.reshape(-1, 1)
        else:
            warnings_list.append("PCA skipped due to low dimensionality.")
    except Exception as exc:
        warnings_list.append(f"PCA failed; using standardized features instead. Reason: {exc}")
        Xp = Xz

    best_k = None
    best_s = np.nan
    best_model = None
    valid_k_values: List[int] = []

    for k in k_values:
        try:
            km = KMeans(n_clusters=k, random_state=random_state, n_init=20)
            labels = km.fit_predict(Xp)

            n_labels = int(len(np.unique(labels)))
            if n_labels < 2 or n_labels >= n_samples:
                warnings_list.append(
                    f"Skipping silhouette for k={k}: invalid label count ({n_labels})."
                )
                continue

            s = float(silhouette_score(Xp, labels))
            valid_k_values.append(k)

            if np.isnan(best_s) or s > best_s:
                best_k = k
                best_s = s
                best_model = km

        except Exception as exc:
            warnings_list.append(f"KMeans failed for k={k}: {exc}")

    out = df.copy()

    if best_model is None or best_k is None:
        warnings_list.append(
            "No valid KMeans model was found. Assigning a single fallback cluster."
        )
        out["cluster_kmeans"] = 0
        status = "fallback_single_cluster"
    else:
        try:
            out["cluster_kmeans"] = best_model.predict(Xp)
            status = "ok"
        except Exception as exc:
            warnings_list.append(f"KMeans prediction failed: {exc}. Using single cluster fallback.")
            out["cluster_kmeans"] = 0
            status = "fallback_single_cluster"

    # DBSCAN fallback-safe execution
    try:
        if n_samples >= 2:
            dbscan = DBSCAN(eps=0.8, min_samples=min(10, max(2, n_samples // 2)))
            out["cluster_dbscan"] = dbscan.fit_predict(Xp)
        else:
            out["cluster_dbscan"] = 0
    except Exception as exc:
        warnings_list.append(f"DBSCAN failed: {exc}. Using fallback cluster labels.")
        out["cluster_dbscan"] = 0

    # Hierarchical fallback-safe execution
    try:
        if best_k is not None and best_k >= 2 and n_samples > best_k:
            hier = AgglomerativeClustering(n_clusters=best_k, linkage="ward")
            out["cluster_hier"] = hier.fit_predict(Xp)
        else:
            out["cluster_hier"] = out["cluster_kmeans"]
    except Exception as exc:
        warnings_list.append(f"Hierarchical clustering failed: {exc}. Using KMeans labels.")
        out["cluster_hier"] = out["cluster_kmeans"]

    out["pc1"] = Xp[:, 0] if Xp.shape[1] > 0 else 0.0
    out["pc2"] = Xp[:, 1] if Xp.shape[1] > 1 else 0.0
    out["clustering_status"] = status

    artifacts = ClusteringArtifacts(
        scaler=scaler,
        pca=pca,
        kmeans=best_model,
        best_k=best_k,
        best_silhouette=best_s,
        clustering_status=status,
        warnings=warnings_list,
        n_samples=n_samples,
        n_unique_rows=n_unique_rows,
        max_clusters_possible=max_clusters_possible,
        k_values_evaluated=k_values,
    )

    for w in warnings_list:
        print(f"[run_clustering][WARN] {w}")

    return out, artifacts


def build_rankings(df: pd.DataFrame, top_n: Optional[int] = None, year: Optional[int] = None) -> pd.DataFrame:
    """Ranking de oportunidades: un solo anio y una fila por pais-producto.

    Antes se ordenaban todas las filas de 2021-2024 juntas, por lo que el mismo
    par pais-producto aparecia hasta 4 veces. Ahora se usa el anio mas reciente
    (o el indicado) y se deja una fila por (partner_iso3, hs6).
    """
    sort_cols = ["opportunity_score", "import_value_usd", "import_growth_3y"]
    ranking_year = int(df["year"].max()) if year is None else int(year)
    out = df[df["year"] == ranking_year].copy()
    out = out.sort_values(sort_cols, ascending=[False, False, False], na_position="last")
    out = out.drop_duplicates(subset=["partner_iso3", "hs6"], keep="first")
    if top_n is not None:
        out = out.head(top_n)
    out = out.copy()
    out.insert(0, "rank", range(1, len(out) + 1))
    out.insert(1, "rank_within_hs6", out.groupby("hs6").cumcount() + 1)
    return out.reset_index(drop=True)
