"""Create a combined visual for Ecuador production and top BACI exporters."""

from __future__ import annotations

import logging
from pathlib import Path
from textwrap import fill
from zipfile import ZipFile

import matplotlib.pyplot as plt
import pandas as pd


LOGGER = logging.getLogger(__name__)


PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
SUPPLY_PATH = PROJECT_ROOT / "data" / "processed" / "inec_supply_t2_t6.csv"
CROSSWALK_PATH = PROJECT_ROOT / "data" / "templates" / "crosswalk_producto_inec_hs6.csv"
BACI_FLOWS_PATH = PROJECT_ROOT / "data" / "raw" / "baci_filtered_flows.csv"
BACI_ZIP_PATH = Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\BACI_HS17_V202601.zip")
OUTPUT_IMG = PROJECT_ROOT / "outputs" / "grafica_produccion_ecuador_top_exportadores.png"
OUTPUT_PRODUCTION = PROJECT_ROOT / "outputs" / "resumen_produccion_ecuador.csv"
OUTPUT_EXPORTERS = PROJECT_ROOT / "outputs" / "top10_exportadores_productos_ecuador.csv"


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def load_country_names_from_baci_zip(zip_path: Path) -> pd.DataFrame:
    with ZipFile(zip_path, "r") as zf:
        member = next(
            m for m in zf.namelist()
            if Path(m).name.lower().startswith("country_codes")
            and m.lower().endswith(".csv")
        )
        with zf.open(member) as f:
            countries = pd.read_csv(f, dtype=str)

    countries = countries[["country_iso3", "country_name"]].drop_duplicates()
    countries["country_iso3"] = countries["country_iso3"].astype(str).str.upper().str.strip()
    return countries


def build_ecuador_production_summary() -> pd.DataFrame:
    supply = pd.read_csv(SUPPLY_PATH)
    crosswalk = pd.read_csv(CROSSWALK_PATH, dtype={"hs6": str})

    summary = (
        supply.groupby(["producto_key", "producto"], as_index=False)["produccion_tm"]
        .sum()
        .sort_values("produccion_tm", ascending=False)
        .reset_index(drop=True)
    )

    summary = summary.merge(
        crosswalk[["producto_key", "producto_nombre", "hs6"]],
        on="producto_key",
        how="left",
    )
    summary["producto_plot"] = summary["producto_nombre"].fillna(summary["producto"])
    summary["produccion_miles_tm"] = summary["produccion_tm"] / 1000.0
    summary["has_hs6_match"] = summary["hs6"].notna()
    return summary


def build_top_exporters_summary(exclude_ecuador: bool = True) -> pd.DataFrame:
    baci = pd.read_csv(BACI_FLOWS_PATH, dtype={"hs6": str})
    crosswalk = pd.read_csv(CROSSWALK_PATH, dtype={"hs6": str})
    countries = load_country_names_from_baci_zip(BACI_ZIP_PATH)

    baci["hs6"] = baci["hs6"].astype(str).str.zfill(6)
    baci["exporter_iso3"] = baci["exporter_iso3"].astype(str).str.upper().str.strip()

    merged = baci.merge(crosswalk[["hs6", "producto_nombre"]], on="hs6", how="left")
    merged = merged.merge(
        countries.rename(columns={"country_iso3": "exporter_iso3"}),
        on="exporter_iso3",
        how="left",
    )

    if exclude_ecuador:
        merged = merged[merged["exporter_iso3"] != "ECU"].copy()

    exporter_totals = (
        merged.groupby(["exporter_iso3", "country_name"], as_index=False)["value_thousand_usd"]
        .sum()
        .sort_values("value_thousand_usd", ascending=False)
        .head(10)
        .reset_index(drop=True)
    )

    top_isos = set(exporter_totals["exporter_iso3"])
    top_detail = merged[merged["exporter_iso3"].isin(top_isos)].copy()

    product_mix = (
        top_detail.groupby(["exporter_iso3", "producto_nombre"], as_index=False)["value_thousand_usd"]
        .sum()
        .sort_values(["exporter_iso3", "value_thousand_usd"], ascending=[True, False])
    )

    top_products = (
        product_mix.groupby("exporter_iso3", as_index=False)
        .apply(
            lambda g: ", ".join(
                f"{row.producto_nombre} ({row.value_thousand_usd / 1000:.1f} MUSD)"
                for _, row in g.head(3).iterrows()
            ),
            include_groups=False,
        )
        .rename(columns={None: "productos_principales"})
    )

    summary = exporter_totals.merge(top_products, on="exporter_iso3", how="left")
    summary["exportaciones_musd"] = summary["value_thousand_usd"] / 1000.0
    summary.insert(0, "rank", range(1, len(summary) + 1))
    return summary[
        ["rank", "exporter_iso3", "country_name", "exportaciones_musd", "productos_principales"]
    ]


def create_visual(production_df: pd.DataFrame, exporters_df: pd.DataFrame) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    fig = plt.figure(figsize=(26, 16), constrained_layout=True)
    gs = fig.add_gridspec(2, 1, height_ratios=[1.35, 1.0])

    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[1, 0])

    bar_colors = [
        "#1B7F5B" if has_match else "#A8D5C2"
        for has_match in production_df["has_hs6_match"]
    ]
    x_positions = range(len(production_df))

    ax1.bar(
        x_positions,
        production_df["produccion_miles_tm"],
        color=bar_colors,
        edgecolor="#175C44",
        linewidth=0.6,
    )
    ax1.set_title(
        "Produccion acumulada en Ecuador por producto\n(2021-2024, toneladas metricas)",
        fontsize=15,
        weight="bold",
    )
    ax1.set_ylabel("Miles de toneladas metricas")
    ax1.set_xlabel("Productos")
    ax1.set_xticks(list(x_positions))
    ax1.set_xticklabels(
        [fill(label, width=16) for label in production_df["producto_plot"]],
        rotation=70,
        ha="right",
        fontsize=8,
    )

    max_value = production_df["produccion_miles_tm"].max()
    for idx, value in enumerate(production_df["produccion_miles_tm"]):
        if idx < 12 or value >= max_value * 0.15:
            ax1.text(
                idx,
                value + max_value * 0.01,
                f"{value:,.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
                rotation=90,
            )

    ax1.legend(
        handles=[
            plt.Rectangle((0, 0), 1, 1, color="#1B7F5B", label="Con cruce HS6 disponible"),
            plt.Rectangle((0, 0), 1, 1, color="#A8D5C2", label="Sin cruce HS6 en el proyecto"),
        ],
        loc="upper right",
        frameon=True,
    )

    ax2.axis("off")
    ax2.set_title(
        "Top 10 paises exportadores mundiales\n"
        "de los productos con cruce HS6 disponible (BACI, excluye Ecuador)",
        fontsize=14,
        weight="bold",
        pad=20,
    )

    table_df = exporters_df.copy()
    table_df["exportaciones_musd"] = table_df["exportaciones_musd"].map(lambda x: f"{x:,.1f}")
    table_df = table_df.rename(
        columns={
            "country_name": "Pais",
            "exporter_iso3": "ISO3",
            "exportaciones_musd": "Exportaciones\n(MUSD)",
            "productos_principales": "Productos principales dentro del grupo",
            "rank": "Rank",
        }
    )

    table = ax2.table(
        cellText=table_df.values,
        colLabels=table_df.columns,
        loc="center",
        cellLoc="left",
        colLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.6)

    for (row, col), cell in table.get_celld().items():
        if row == 0:
            cell.set_facecolor("#1B7F5B")
            cell.set_text_props(color="white", weight="bold")
        else:
            cell.set_facecolor("#F5FBF8" if row % 2 else "#E8F5EE")

    fig.suptitle(
        "Produccion agropecuaria de Ecuador y competidores exportadores",
        fontsize=18,
        weight="bold",
    )
    fig.text(
        0.01,
        0.01,
        "Fuente: INEC ESPAC 2021-2024 y BACI HS17 2021-2024. "
        "La barra superior muestra todos los productos del INEC; "
        "la tabla inferior resume competidores para los productos con cruce INEC-HS6 disponible.",
        fontsize=10,
    )

    OUTPUT_IMG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_IMG, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    setup_logging()
    LOGGER.info("Building Ecuador production summary")
    production_df = build_ecuador_production_summary()

    LOGGER.info("Building top exporters summary")
    exporters_df = build_top_exporters_summary(exclude_ecuador=True)

    production_df.to_csv(OUTPUT_PRODUCTION, index=False, encoding="utf-8-sig")
    exporters_df.to_csv(OUTPUT_EXPORTERS, index=False, encoding="utf-8-sig")
    create_visual(production_df, exporters_df)

    LOGGER.info("Saved production summary -> %s", OUTPUT_PRODUCTION)
    LOGGER.info("Saved exporters summary -> %s", OUTPUT_EXPORTERS)
    LOGGER.info("Saved figure -> %s", OUTPUT_IMG)


if __name__ == "__main__":
    main()
