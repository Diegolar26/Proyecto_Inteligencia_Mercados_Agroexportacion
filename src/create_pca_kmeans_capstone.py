from __future__ import annotations

import logging
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
ANALYTIC_PATH = PROJECT_ROOT / "data" / "processed" / "analytic_base.csv"
OUTPUT_PNG = PROJECT_ROOT / "outputs" / "grafico_pca_kmeans_capstone.png"
OUTPUT_CSV = PROJECT_ROOT / "outputs" / "resumen_clusters_pca_kmeans.csv"
OUTPUT_DATA = PROJECT_ROOT / "outputs" / "dataset_pca_kmeans_capstone.csv"

FEATURE_COLS = [
    "import_value_usd",
    "import_growth_3y",
    "ecuador_share",
    "presence_gap",
    "oferta_ec_tm",
]
K_OPTIMO = 8


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def load_data() -> pd.DataFrame:
    df = pd.read_csv(ANALYTIC_PATH, dtype={"hs6": str})
    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
    return df


def prepare_matrix(df: pd.DataFrame) -> pd.DataFrame:
    X = df[FEATURE_COLS].copy()
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0)
    return X


def assign_cluster_interpretation(row: pd.Series, demand_q75: float, growth_q75: float, share_q75: float) -> str:
    if row["demanda_promedio_usd"] >= demand_q75 and row["participacion_promedio_ecuador"] < share_q75:
        return "Mercados grandes con baja presencia de Ecuador; alto potencial de expansion."
    if row["demanda_promedio_usd"] >= demand_q75 and row["participacion_promedio_ecuador"] >= share_q75:
        return "Mercados grandes donde Ecuador ya participa; foco en consolidacion."
    if row["crecimiento_promedio_importaciones"] >= growth_q75:
        return "Mercados emergentes con dinamismo alto; utiles para exploracion comercial."
    return "Mercados intermedios o maduros; prioridad media y seguimiento selectivo."


def run_pca_kmeans(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    X = prepare_matrix(df)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    pca = PCA(n_components=2, random_state=42)
    X_pca = pca.fit_transform(X_scaled)

    kmeans = KMeans(n_clusters=K_OPTIMO, random_state=42, n_init=20)
    labels = kmeans.fit_predict(X_scaled)

    out = df.copy()
    out["pca1"] = X_pca[:, 0]
    out["pca2"] = X_pca[:, 1]
    out["cluster_kmeans"] = labels

    summary = (
        out.groupby("cluster_kmeans", as_index=False)
        .agg(
            numero_observaciones=("partner_iso3", "size"),
            demanda_promedio_usd=("import_value_usd", "mean"),
            crecimiento_promedio_importaciones=("import_growth_3y", "mean"),
            participacion_promedio_ecuador=("ecuador_share", "mean"),
        )
        .sort_values("cluster_kmeans")
    )

    demand_q75 = summary["demanda_promedio_usd"].quantile(0.75)
    growth_q75 = summary["crecimiento_promedio_importaciones"].fillna(-np.inf).quantile(0.75)
    share_q75 = summary["participacion_promedio_ecuador"].quantile(0.75)
    summary["interpretacion_cluster"] = summary.apply(
        lambda row: assign_cluster_interpretation(row, demand_q75, growth_q75, share_q75),
        axis=1,
    )

    explained = pca.explained_variance_ratio_
    summary.attrs["pca1_var"] = float(explained[0])
    summary.attrs["pca2_var"] = float(explained[1])
    return out, summary


def save_scatter_plot(df: pd.DataFrame, summary: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid")

    fig, ax = plt.subplots(figsize=(12, 8))
    scatter = ax.scatter(
        df["pca1"],
        df["pca2"],
        c=df["cluster_kmeans"],
        cmap="tab10",
        s=np.clip(np.log1p(df["import_value_usd"]) * 3.5, 12, 100),
        alpha=0.72,
        edgecolors="white",
        linewidths=0.3,
    )

    centroids = df.groupby("cluster_kmeans", as_index=False)[["pca1", "pca2"]].mean()
    ax.scatter(
        centroids["pca1"],
        centroids["pca2"],
        s=220,
        c="#111111",
        marker="X",
        edgecolors="white",
        linewidths=1.0,
        label="Centroide",
        zorder=4,
    )

    for _, row in centroids.iterrows():
        ax.text(
            row["pca1"] + 0.05,
            row["pca2"] + 0.05,
            f"C{int(row['cluster_kmeans'])}",
            fontsize=10,
            weight="bold",
            color="#1F2933",
        )

    legend_clusters = ax.legend(*scatter.legend_elements(), title="Cluster K-Means", loc="upper right")
    ax.add_artist(legend_clusters)
    ax.legend(loc="lower left", frameon=True)

    pca1_var = summary.attrs.get("pca1_var", 0.0) * 100
    pca2_var = summary.attrs.get("pca2_var", 0.0) * 100
    ax.set_title(
        "Visualizacion PCA + K-Means de mercados internacionales\n"
        "Segmentacion del proyecto CAPSTONE",
        fontsize=16,
        weight="bold",
    )
    ax.set_xlabel(f"PCA 1 ({pca1_var:.1f}% de varianza explicada)")
    ax.set_ylabel(f"PCA 2 ({pca2_var:.1f}% de varianza explicada)")
    ax.grid(True, alpha=0.2)

    fig.text(
        0.01,
        0.01,
        "Variables usadas: demanda internacional, crecimiento de importaciones, participacion de mercado, "
        "brecha de presencia ecuatoriana y oferta exportable.",
        fontsize=10,
    )

    OUTPUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_PNG, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    setup_logging()
    LOGGER.info("Cargando dataset consolidado")
    df = load_data()

    LOGGER.info("Aplicando estandarizacion, PCA y K-Means con k=%s", K_OPTIMO)
    clustered_df, summary_df = run_pca_kmeans(df)

    OUTPUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    clustered_df.to_csv(OUTPUT_DATA, index=False, encoding="utf-8-sig")
    summary_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    save_scatter_plot(clustered_df, summary_df)
    LOGGER.info("Grafico guardado en %s", OUTPUT_PNG)
    LOGGER.info("Resumen por cluster guardado en %s", OUTPUT_CSV)


if __name__ == "__main__":
    main()
