from __future__ import annotations

import logging
import os
from pathlib import Path
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INTERPRETATION_DIR = PROJECT_ROOT / "interpretacion_resultados"
RESULTS_DIR = PROJECT_ROOT / "resultados_modelo"
TOP_MARKETS_PATH = PROJECT_ROOT / "outputs" / "predictive_top_markets_2024.csv"
TEST_PRED_PATH = RESULTS_DIR / "predicciones_test_random_forest.csv"
METRICS_PATH = RESULTS_DIR / "metricas_clasificacion_random_forest.csv"
CROSSWALK_PATH = PROJECT_ROOT / "data" / "templates" / "crosswalk_producto_inec_hs6.csv"
COUNTRY_DIM_PATH = PROJECT_ROOT / "data" / "templates" / "dim_country_iso3.csv"
BACI_ZIP_PATH = Path(
    os.environ.get("AGRO_BACI_ZIP_PATH", PROJECT_ROOT / "data" / "external" / "BACI_HS17_V202601.zip")
)


REGION_MAP = {
    "ARE": "Medio Oriente",
    "AUS": "Oceania",
    "BEL": "Europa",
    "BGR": "Europa",
    "CAN": "Norteamerica",
    "CHE": "Europa",
    "CHN": "Asia",
    "CZE": "Europa",
    "DEU": "Europa",
    "DNK": "Europa",
    "ESP": "Europa",
    "FRA": "Europa",
    "GBR": "Europa",
    "GRC": "Europa",
    "HND": "Centroamerica",
    "ITA": "Europa",
    "JPN": "Asia",
    "KOR": "Asia",
    "MEX": "Norteamerica",
    "NIC": "Centroamerica",
    "NLD": "Europa",
    "NPL": "Asia",
    "NZL": "Oceania",
    "PAK": "Asia",
    "POL": "Europa",
    "PRT": "Europa",
    "ROU": "Europa",
    "RUS": "Europa/Asia",
    "S19": "Europa",
    "SAU": "Medio Oriente",
    "SLV": "Centroamerica",
    "SRB": "Europa",
    "SVN": "Europa",
    "SWE": "Europa",
    "THA": "Asia",
    "UKR": "Europa",
    "USA": "Norteamerica",
    "VEN": "Sudamerica",
    "ZAF": "Africa",
}

def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def ensure_dir() -> None:
    INTERPRETATION_DIR.mkdir(parents=True, exist_ok=True)


def load_metrics() -> pd.DataFrame:
    return pd.read_csv(METRICS_PATH)


def load_test_predictions() -> pd.DataFrame:
    return pd.read_csv(TEST_PRED_PATH, dtype={"hs6": str})


def load_top_markets() -> pd.DataFrame:
    df = pd.read_csv(TOP_MARKETS_PATH, dtype={"hs6": str})
    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
    return df


def load_product_map() -> pd.DataFrame:
    crosswalk = pd.read_csv(CROSSWALK_PATH, dtype=str)
    crosswalk["hs6"] = crosswalk["hs6"].astype(str).str.zfill(6)
    return crosswalk[["hs6", "producto_nombre"]].drop_duplicates()


def load_country_map() -> pd.DataFrame:
    if BACI_ZIP_PATH.exists():
        with ZipFile(BACI_ZIP_PATH, "r") as zf:
            member = next(
                m for m in zf.namelist()
                if Path(m).name.lower().startswith("country_codes") and m.lower().endswith(".csv")
            )
            with zf.open(member) as f:
                countries = pd.read_csv(f, dtype=str)
        countries = countries[["country_iso3", "country_name"]].drop_duplicates()
        countries["country_iso3"] = countries["country_iso3"].astype(str).str.upper().str.strip()
        countries = countries[~countries["country_name"].astype(str).str.contains(r"\.\.\.", regex=True, na=False)]
        countries = countries.drop_duplicates(subset=["country_iso3"], keep="first")
        return countries.rename(columns={"country_iso3": "partner_iso3"})

    countries = pd.read_csv(COUNTRY_DIM_PATH, dtype=str)
    countries["partner_iso3"] = countries["partner_iso3"].astype(str).str.upper().str.strip()
    return countries[["partner_iso3", "country_name"]].drop_duplicates()


def metric_interpretation(metric: str, value: float) -> tuple[str, str]:
    mapping = {
        "accuracy": (
            f"El modelo clasifica correctamente el {value:.1%} de los casos del conjunto de prueba.",
            "Con pocas oportunidades reales la accuracy sobrestima el desempeno; leer junto a precision y recall.",
        ),
        "precision": (
            f"Cuando el modelo marca una oportunidad, acierta en aproximadamente el {value:.1%} de los casos.",
            "Reduce falsos positivos y mejora la eficiencia de la prospeccion comercial.",
        ),
        "recall": (
            f"El modelo detecta aproximadamente el {value:.1%} de las oportunidades reales.",
            "Minimiza el riesgo de dejar fuera mercados potencialmente atractivos.",
        ),
        "f1_score": (
            f"El equilibrio entre precision y recall es de {value:.3f}, lo que indica desempeno consistente.",
            "Permite balancear entre capturar oportunidades y evitar ruido excesivo.",
        ),
        "roc_auc": (
            f"El ROC AUC de {value:.3f} indica la capacidad de separar mercados donde Ecuador gana cuota de los demas.",
            "Debe compararse con roc_auc_naive_baseline: el aporte del modelo es la diferencia entre ambos.",
        ),
        "average_precision": (
            f"El Average Precision de {value:.3f} mide la calidad del ranking para los casos positivos.",
            "Compararlo con la tasa base y con la regla simple indica cuanto ayuda el modelo a focalizar la prospeccion.",
        ),
        "balanced_accuracy": (
            f"La balanced accuracy de {value:.3f} muestra que el modelo no depende solo de la clase mayoritaria.",
            "Aporta estabilidad en escenarios donde las oportunidades reales son menos frecuentes.",
        ),
        "positive_rate_test": (
            f"Solo el {value:.1%} de los mercados del anio de prueba registran ganancia de cuota de Ecuador.",
            "Es el acierto esperado si se eligieran mercados al azar; cualquier modelo util debe superarlo.",
        ),
        "roc_auc_naive_baseline": (
            f"Una regla simple (ordenar por cuota actual de Ecuador) ya alcanza ROC AUC {value:.3f}.",
            "Es la vara minima: el modelo solo agrega valor en la medida en que la supere.",
        ),
        "average_precision_naive_baseline": (
            f"La misma regla simple obtiene Average Precision {value:.3f}.",
            "La diferencia frente al AP del modelo es su aporte real para priorizar mercados.",
        ),
    }
    return mapping.get(metric, ("Interpretacion no definida.", "Implicacion de negocio no definida."))


def save_key_inferences(metrics_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in metrics_df.iterrows():
        stat_interp, biz_imp = metric_interpretation(row["metric"], float(row["value"]))
        rows.append(
            {
                "Metrica": row["metric"],
                "Valor": float(row["value"]),
                "Interpretacion_estadistica": stat_interp,
                "Implicacion_para_el_negocio": biz_imp,
            }
        )
    out = pd.DataFrame(rows)
    out.to_csv(INTERPRETATION_DIR / "tabla_inferencias_clave_modelo.csv", index=False, encoding="utf-8-sig")
    return out


def save_probability_distribution(test_pred: pd.DataFrame) -> pd.DataFrame:
    out = test_pred[["y_true", "y_proba"]].copy()
    out["grupo_real"] = out["y_true"].map({0: "No oportunidad real", 1: "Oportunidad real"})
    out.to_csv(INTERPRETATION_DIR / "distribucion_probabilidades_datos.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(9, 5.5))
    sns.histplot(
        data=out,
        x="y_proba",
        hue="grupo_real",
        bins=25,
        stat="density",
        common_norm=False,
        alpha=0.45,
        palette=["#A7C7E7", "#0B3C5D"],
        ax=ax,
    )
    ax.set_title("Distribucion de probabilidad predicha vs oportunidades reales")
    ax.set_xlabel("Probabilidad predicha de oportunidad")
    ax.set_ylabel("Densidad")
    ax.grid(True, alpha=0.2)
    fig.savefig(INTERPRETATION_DIR / "distribucion_probabilidad_predicha_vs_real.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return out


def save_market_ranking(top_markets: pd.DataFrame, product_map: pd.DataFrame, country_map: pd.DataFrame) -> pd.DataFrame:
    ranking = top_markets.copy()
    ranking = ranking.merge(product_map, on="hs6", how="left")
    ranking = ranking.merge(country_map, on="partner_iso3", how="left")
    ranking["producto_nombre"] = ranking["producto_nombre"].fillna(ranking["hs6"])
    ranking["country_name"] = ranking["country_name"].fillna(ranking["partner_iso3"])
    ranking["mercado_label"] = ranking["country_name"] + " - " + ranking["producto_nombre"]

    ranking = ranking.sort_values("predicted_opportunity_proba", ascending=False).reset_index(drop=True)
    ranking["rank"] = ranking.index + 1
    ranking_out = ranking[
        ["rank", "country_name", "producto_nombre", "hs6", "predicted_opportunity_proba", "import_value_usd", "ecuador_share"]
    ].rename(
        columns={
            "country_name": "pais_destino",
            "producto_nombre": "producto",
            "predicted_opportunity_proba": "probabilidad_predicha",
            "import_value_usd": "demanda_internacional_usd",
            "ecuador_share": "presencia_relativa_ecuador",
        }
    )
    ranking_out.to_csv(INTERPRETATION_DIR / "ranking_mercados_probabilidad_predicha.csv", index=False, encoding="utf-8-sig")

    top_plot = ranking.head(12).copy()
    top_plot = top_plot.sort_values("predicted_opportunity_proba", ascending=True).reset_index(drop=True)
    top_plot["label_plot"] = top_plot.apply(
        lambda row: f"{int(row.name + 1):02d}. {row['country_name']}\n{row['producto_nombre']}",
        axis=1,
    )

    product_palette = {
        "Cafe grano oro": "#0B3C5D",
        "Aguacate fruta fresca": "#2F7FB3",
        "Arroz en cascara": "#5AA4D6",
    }
    top_plot["color"] = top_plot["producto_nombre"].map(product_palette).fillna("#7EA8C9")
    size_scale = np.interp(
        top_plot["import_value_usd"],
        (top_plot["import_value_usd"].min(), top_plot["import_value_usd"].max()),
        (180, 850),
    )

    x_min = max(0.0, float(top_plot["predicted_opportunity_proba"].min()) - 0.01)
    x_max = min(1.0, float(top_plot["predicted_opportunity_proba"].max()) + 0.004)

    fig, ax = plt.subplots(figsize=(13.5, 8.5))
    y_pos = np.arange(len(top_plot))
    ax.hlines(y=y_pos, xmin=x_min, xmax=top_plot["predicted_opportunity_proba"], color="#C9D7E3", linewidth=2.2)
    ax.scatter(
        top_plot["predicted_opportunity_proba"],
        y_pos,
        s=size_scale,
        c=top_plot["color"],
        edgecolor="white",
        linewidth=1.2,
        alpha=0.95,
        zorder=3,
    )

    for idx, (_, row) in enumerate(top_plot.iterrows()):
        ax.text(
            row["predicted_opportunity_proba"] + 0.0006,
            idx,
            f"{row['predicted_opportunity_proba']:.3f}",
            va="center",
            ha="left",
            fontsize=10,
            color="#23313F",
            weight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(top_plot["label_plot"])
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel("Probabilidad predicha de oportunidad")
    ax.set_ylabel("")
    ax.set_title(
        "Ranking de mercados segun probabilidad predicha\n"
        "Color = producto | Tamaño del punto = demanda internacional",
        fontsize=16,
        weight="bold",
    )
    ax.grid(True, axis="x", alpha=0.2)
    ax.grid(False, axis="y")

    legend_handles = []
    for product, color in product_palette.items():
        if product in top_plot["producto_nombre"].unique():
            legend_handles.append(
                plt.Line2D([0], [0], marker="o", color="w", label=product, markerfacecolor=color, markersize=10)
            )
    if legend_handles:
        ax.legend(handles=legend_handles, title="Producto", loc="lower right", frameon=True)

    fig.text(
        0.01,
        0.01,
        "Nota: se muestran los 12 mercados con mayor probabilidad predicha. "
        "La escala del eje X se ajusta para resaltar diferencias finas entre probabilidades altas.",
        fontsize=9.5,
    )
    fig.savefig(INTERPRETATION_DIR / "ranking_mercados_probabilidad_predicha.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return ranking_out


def save_region_grouping(top_markets: pd.DataFrame, product_map: pd.DataFrame, country_map: pd.DataFrame) -> pd.DataFrame:
    regional = top_markets.copy()
    regional = regional.merge(product_map, on="hs6", how="left")
    regional = regional.merge(country_map, on="partner_iso3", how="left")
    regional["country_name"] = regional["country_name"].fillna(regional["partner_iso3"])
    regional["producto_nombre"] = regional["producto_nombre"].fillna(regional["hs6"])
    regional["region"] = regional["partner_iso3"].map(REGION_MAP).fillna("Otras regiones")

    summary = (
        regional.groupby("region", as_index=False)
        .agg(
            numero_oportunidades=("partner_iso3", "size"),
            probabilidad_promedio=("predicted_opportunity_proba", "mean"),
            demanda_promedio_usd=("import_value_usd", "mean"),
            presencia_promedio_ecuador=("ecuador_share", "mean"),
        )
        .sort_values(["numero_oportunidades", "probabilidad_promedio"], ascending=[False, False])
    )

    top_products = (
        regional.groupby(["region", "producto_nombre"], as_index=False)
        .size()
        .sort_values(["region", "size"], ascending=[True, False])
        .drop_duplicates("region")
        .rename(columns={"producto_nombre": "producto_lider", "size": "conteo_producto_lider"})
    )
    summary = summary.merge(top_products[["region", "producto_lider"]], on="region", how="left")
    summary.to_csv(INTERPRETATION_DIR / "oportunidades_por_region.csv", index=False, encoding="utf-8-sig")

    plot_df = summary.sort_values(["numero_oportunidades", "probabilidad_promedio"], ascending=[True, True]).reset_index(drop=True)
    plot_df["label_plot"] = plot_df.apply(
        lambda row: f"{row['region']}\n{row['producto_lider']}",
        axis=1,
    )
    y_pos = np.arange(len(plot_df))
    size_scale = np.interp(
        plot_df["demanda_promedio_usd"],
        (plot_df["demanda_promedio_usd"].min(), plot_df["demanda_promedio_usd"].max()),
        (220, 1500),
    )

    fig, ax = plt.subplots(figsize=(12.5, 7.5))
    ax.hlines(
        y=y_pos,
        xmin=0,
        xmax=plot_df["numero_oportunidades"],
        color="#C9D7E3",
        linewidth=2.2,
        zorder=1,
    )
    scatter = ax.scatter(
        plot_df["numero_oportunidades"],
        y_pos,
        c=plot_df["probabilidad_promedio"],
        s=size_scale,
        cmap="Blues",
        alpha=0.95,
        edgecolor="white",
        linewidth=1.2,
        zorder=3,
    )

    for idx, (_, row) in enumerate(plot_df.iterrows()):
        ax.text(
            row["numero_oportunidades"] + 0.45,
            idx,
            f"{int(row['numero_oportunidades'])} | p={row['probabilidad_promedio']:.3f}",
            va="center",
            ha="left",
            fontsize=10,
            color="#23313F",
            weight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(plot_df["label_plot"])
    ax.set_xlabel("Numero de oportunidades predictivas")
    ax.set_ylabel("")
    ax.set_title(
        "Oportunidades predictivas agrupadas por region\n"
        "Color = probabilidad promedio | Tamaño = demanda promedio",
        fontsize=16,
        weight="bold",
    )
    ax.grid(True, axis="x", alpha=0.2)
    ax.grid(False, axis="y")
    ax.set_xlim(0, plot_df["numero_oportunidades"].max() + 5)

    cbar = fig.colorbar(scatter, ax=ax, shrink=0.86, pad=0.02)
    cbar.set_label("Probabilidad promedio predicha")

    fig.text(
        0.01,
        0.01,
        "Nota: cada region se representa con un punto. El color resume el potencial promedio del conjunto "
        "de mercados y el tamaño del punto refleja la demanda promedio asociada.",
        fontsize=9.5,
    )
    fig.savefig(INTERPRETATION_DIR / "oportunidades_por_region.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return summary


def export_summary_markdown(inferences: pd.DataFrame, region_summary: pd.DataFrame) -> None:
    md_path = INTERPRETATION_DIR / "resumen_interpretacion.md"
    with md_path.open("w", encoding="utf-8") as f:
        f.write("# Interpretacion complementaria de resultados\n\n")
        f.write("## Inferencias clave del modelo\n\n")
        for _, row in inferences.iterrows():
            f.write(f"- **{row['Metrica']}** ({row['Valor']:.3f}): {row['Interpretacion_estadistica']} ")
            f.write(f"Implicacion: {row['Implicacion_para_el_negocio']}\n")
        f.write("\n## Lectura regional\n\n")
        if not region_summary.empty:
            top_region = region_summary.iloc[0]
            f.write(
                f"La region con mayor numero de oportunidades en el ranking actual es **{top_region['region']}**, "
                f"con {int(top_region['numero_oportunidades'])} mercados priorizados y una probabilidad promedio "
                f"de {top_region['probabilidad_promedio']:.3f}.\n"
            )


def main() -> None:
    setup_logging()
    ensure_dir()
    sns.set_theme(style="whitegrid")

    LOGGER.info("Cargando archivos base de interpretacion")
    metrics_df = load_metrics()
    test_pred = load_test_predictions()
    top_markets = load_top_markets()
    product_map = load_product_map()
    country_map = load_country_map()

    LOGGER.info("Generando tabla de inferencias clave")
    inferences = save_key_inferences(metrics_df)

    LOGGER.info("Generando distribucion de probabilidades")
    save_probability_distribution(test_pred)

    LOGGER.info("Generando ranking de mercados")
    save_market_ranking(top_markets, product_map, country_map)

    LOGGER.info("Generando agrupacion regional")
    region_summary = save_region_grouping(top_markets, product_map, country_map)

    export_summary_markdown(inferences, region_summary)
    LOGGER.info("Resultados exportados en %s", INTERPRETATION_DIR)


if __name__ == "__main__":
    main()
