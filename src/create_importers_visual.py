"""Create a visual of the largest importers of Ecuadorian products with HS6 coherence."""

from __future__ import annotations

import logging
from pathlib import Path
from zipfile import ZipFile

import matplotlib.pyplot as plt
import pandas as pd


LOGGER = logging.getLogger(__name__)


PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
PRODUCTION_SUMMARY_PATH = PROJECT_ROOT / "outputs" / "resumen_produccion_ecuador.csv"
BACI_FLOWS_PATH = PROJECT_ROOT / "data" / "raw" / "baci_filtered_flows.csv"
BACI_ZIP_PATH = Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\BACI_HS17_V202601.zip")
OUTPUT_IMG = PROJECT_ROOT / "outputs" / "grafica_paises_importadores_productos_ecuatorianos.png"
OUTPUT_IMPORTERS = PROJECT_ROOT / "outputs" / "top10_importadores_productos_ecuatorianos.csv"
OUTPUT_DETAIL = PROJECT_ROOT / "outputs" / "importaciones_ecuador_por_pais_producto.csv"


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def load_country_names_from_baci_zip(zip_path: Path) -> pd.DataFrame:
    with ZipFile(zip_path, "r") as zf:
        member = next(
            m
            for m in zf.namelist()
            if Path(m).name.lower().startswith("country_codes") and m.lower().endswith(".csv")
        )
        with zf.open(member) as f:
            countries = pd.read_csv(f, dtype=str)

    countries = countries[["country_iso3", "country_name"]].drop_duplicates()
    countries["country_iso3"] = countries["country_iso3"].astype(str).str.upper().str.strip()
    countries = countries[~countries["country_name"].astype(str).str.contains(r"\.\.\.", regex=True, na=False)]
    countries = countries.drop_duplicates(subset=["country_iso3"], keep="first")
    return countries


def load_coherent_products() -> pd.DataFrame:
    production = pd.read_csv(PRODUCTION_SUMMARY_PATH, dtype={"hs6": str})
    coherent = production[production["has_hs6_match"] == True].copy()
    coherent["hs6"] = coherent["hs6"].astype(str).str.zfill(6)
    coherent = coherent[["hs6", "producto_plot", "produccion_miles_tm"]].drop_duplicates()
    coherent = coherent.sort_values("produccion_miles_tm", ascending=False).reset_index(drop=True)
    return coherent


def build_importers_dataset() -> tuple[pd.DataFrame, pd.DataFrame]:
    coherent = load_coherent_products()
    countries = load_country_names_from_baci_zip(BACI_ZIP_PATH)
    baci = pd.read_csv(BACI_FLOWS_PATH, dtype={"hs6": str})

    baci["hs6"] = baci["hs6"].astype(str).str.zfill(6)
    baci["exporter_iso3"] = baci["exporter_iso3"].astype(str).str.upper().str.strip()
    baci["importer_iso3"] = baci["importer_iso3"].astype(str).str.upper().str.strip()

    ecu = baci[baci["exporter_iso3"] == "ECU"].copy()
    ecu = ecu[ecu["importer_iso3"] != "ECU"].copy()
    ecu = ecu.merge(coherent, on="hs6", how="inner")
    ecu = ecu.merge(
        countries.rename(columns={"country_iso3": "importer_iso3"}),
        on="importer_iso3",
        how="left",
    )

    ecu["import_value_musd"] = ecu["value_thousand_usd"] / 1000.0

    detail = (
        ecu.groupby(["importer_iso3", "country_name", "producto_plot"], as_index=False)["import_value_musd"]
        .sum()
        .sort_values(["importer_iso3", "import_value_musd"], ascending=[True, False])
    )

    top_importers = (
        detail.groupby(["importer_iso3", "country_name"], as_index=False)["import_value_musd"]
        .sum()
        .sort_values("import_value_musd", ascending=False)
        .head(10)
        .reset_index(drop=True)
    )

    top_importers.insert(0, "rank", range(1, len(top_importers) + 1))
    return top_importers, detail


def create_visual(top_importers: pd.DataFrame, detail: pd.DataFrame) -> None:
    top_isos = set(top_importers["importer_iso3"])
    plot_df = detail[detail["importer_iso3"].isin(top_isos)].copy()

    pivot = (
        plot_df.pivot_table(
            index=["importer_iso3", "country_name"],
            columns="producto_plot",
            values="import_value_musd",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
    )

    pivot = pivot.merge(
        top_importers[["importer_iso3", "rank", "import_value_musd"]],
        on="importer_iso3",
        how="left",
    ).sort_values("rank")

    product_cols = [c for c in pivot.columns if c not in {"importer_iso3", "country_name", "rank", "import_value_musd"}]
    product_order = (
        plot_df.groupby("producto_plot", as_index=False)["import_value_musd"]
        .sum()
        .sort_values("import_value_musd", ascending=False)["producto_plot"]
        .tolist()
    )
    product_cols = [c for c in product_order if c in product_cols]

    colors = ["#0B3C5D", "#1D5F8C", "#2F7FB3", "#5AA4D6", "#9CC9E8"]

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, ax = plt.subplots(figsize=(18, 10), constrained_layout=True)

    left = pd.Series(0.0, index=pivot.index)
    for idx, product in enumerate(product_cols):
        ax.barh(
            pivot["country_name"],
            pivot[product],
            left=left,
            color=colors[idx % len(colors)],
            edgecolor="white",
            linewidth=0.7,
            label=product,
        )
        left = left + pivot[product]

    ax.invert_yaxis()
    ax.set_title(
        "Principales paises importadores de productos ecuatorianos\n"
        "(productos con coherencia INEC-HS6-BACI, 2021-2024)",
        fontsize=16,
        weight="bold",
    )
    ax.set_xlabel("Importaciones desde Ecuador (millones de USD)")
    ax.set_ylabel("")

    for _, row in pivot.iterrows():
        ax.text(
            row["import_value_musd"] + max(pivot["import_value_musd"]) * 0.01,
            row["country_name"],
            f"{row['import_value_musd']:,.1f}",
            va="center",
            fontsize=10,
        )

    ax.legend(
        title="Producto ecuatoriano",
        bbox_to_anchor=(1.01, 1),
        loc="upper left",
        frameon=True,
    )

    fig.text(
        0.01,
        0.01,
        "Fuente: INEC ESPAC 2021-2024 y BACI HS17 2021-2024. "
        "La visual considera solo productos con cruce INEC-HS6 disponible y mide importaciones desde Ecuador.",
        fontsize=10,
    )

    OUTPUT_IMG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_IMG, dpi=220, bbox_inches="tight")
    plt.close(fig)


def save_outputs(top_importers: pd.DataFrame, detail: pd.DataFrame) -> None:
    top_importers.to_csv(OUTPUT_IMPORTERS, index=False, encoding="utf-8-sig")
    detail.to_csv(OUTPUT_DETAIL, index=False, encoding="utf-8-sig")


def main() -> None:
    setup_logging()
    LOGGER.info("Building top importers dataset")
    top_importers, detail = build_importers_dataset()

    save_outputs(top_importers, detail)
    create_visual(top_importers, detail)

    LOGGER.info("Saved top importers summary -> %s", OUTPUT_IMPORTERS)
    LOGGER.info("Saved importer detail -> %s", OUTPUT_DETAIL)
    LOGGER.info("Saved figure -> %s", OUTPUT_IMG)


if __name__ == "__main__":
    main()
