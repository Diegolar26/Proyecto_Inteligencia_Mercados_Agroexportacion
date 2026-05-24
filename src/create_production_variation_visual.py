from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
SUPPLY_PATH = PROJECT_ROOT / "data" / "processed" / "inec_supply_t2_t6.csv"
PRODUCTION_SUMMARY_PATH = PROJECT_ROOT / "outputs" / "resumen_produccion_ecuador.csv"
OUTPUT_CSV = PROJECT_ROOT / "outputs" / "variacion_produccion_anual_productos.csv"
OUTPUT_IMG = PROJECT_ROOT / "outputs" / "grafica_variacion_produccion_productos_por_anio.png"
GROUPED_OUTPUT_CSV = PROJECT_ROOT / "outputs" / "variacion_produccion_anual_hs6_vs_otros.csv"
GROUPED_OUTPUT_IMG = PROJECT_ROOT / "outputs" / "grafica_variacion_produccion_hs6_vs_otros.png"


def build_label(text: str, limit: int = 34) -> str:
    clean = " ".join(str(text).title().split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def build_annual_production_table() -> tuple[pd.DataFrame, pd.DataFrame]:
    supply = pd.read_csv(SUPPLY_PATH)

    annual = (
        supply.groupby(["producto_key", "producto", "year"], as_index=False)["produccion_tm"]
        .sum()
        .rename(columns={"produccion_tm": "produccion_tm_anual"})
    )
    annual["produccion_miles_tm_anual"] = annual["produccion_tm_anual"] / 1000.0

    totals = (
        annual.groupby(["producto_key", "producto"], as_index=False)["produccion_tm_anual"]
        .sum()
        .rename(columns={"produccion_tm_anual": "produccion_tm_total_2021_2024"})
        .sort_values("produccion_tm_total_2021_2024", ascending=False)
    )

    annual = annual.merge(totals, on=["producto_key", "producto"], how="left")
    annual["producto_plot"] = annual["producto"].map(build_label)
    annual = annual.sort_values(
        ["produccion_tm_total_2021_2024", "producto_plot", "year"],
        ascending=[False, True, True],
    ).reset_index(drop=True)

    wide = (
        annual.pivot_table(
            index=["producto_key", "producto", "producto_plot", "produccion_tm_total_2021_2024"],
            columns="year",
            values="produccion_miles_tm_anual",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
        .sort_values("produccion_tm_total_2021_2024", ascending=False)
    )

    return annual, wide


def build_hs6_grouped_table(annual: pd.DataFrame) -> pd.DataFrame:
    summary = pd.read_csv(PRODUCTION_SUMMARY_PATH)
    hs6_products = (
        summary.loc[summary["has_hs6_match"] == True, ["producto_key", "producto_plot"]]
        .drop_duplicates()
        .rename(columns={"producto_plot": "group_name"})
    )

    grouped = annual.merge(hs6_products, on="producto_key", how="left")
    grouped["group_name"] = grouped["group_name"].fillna("Otros")

    grouped = (
        grouped.groupby(["group_name", "year"], as_index=False)["produccion_tm_anual"]
        .sum()
        .rename(columns={"produccion_tm_anual": "produccion_tm_grupo"})
    )
    grouped["produccion_miles_tm_anual"] = grouped["produccion_tm_grupo"] / 1000.0

    totals = (
        grouped.groupby("group_name", as_index=False)["produccion_tm_grupo"]
        .sum()
        .rename(columns={"produccion_tm_grupo": "produccion_tm_total_2021_2024"})
    )
    grouped = grouped.merge(totals, on="group_name", how="left")

    order = (
        totals.sort_values("produccion_tm_total_2021_2024", ascending=False)["group_name"].tolist()
    )
    special_order = [name for name in order if name != "Otros"]
    if "Otros" in order:
        special_order.append("Otros")

    grouped["group_name"] = pd.Categorical(grouped["group_name"], categories=special_order, ordered=True)
    grouped = grouped.sort_values(["group_name", "year"]).reset_index(drop=True)
    return grouped


def create_visual(annual: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid")

    top_products = (
        annual[["producto_key", "producto_plot", "produccion_tm_total_2021_2024"]]
        .drop_duplicates()
        .sort_values("produccion_tm_total_2021_2024", ascending=False)
        .head(10)
    )

    top_lines = annual[annual["producto_key"].isin(top_products["producto_key"])].copy()
    top_order = top_products["producto_plot"].tolist()

    heatmap_df = (
        annual.pivot_table(
            index="producto_plot",
            columns="year",
            values="produccion_miles_tm_anual",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reindex(annual["producto_plot"].drop_duplicates().tolist())
    )

    colors = [
        "#0B3C5D",
        "#1D5F8C",
        "#2F7FB3",
        "#5AA4D6",
        "#7EBCE6",
        "#95C8EB",
        "#B5DAF2",
        "#2A4D69",
        "#4B86B4",
        "#ADCBE3",
    ]

    fig = plt.figure(figsize=(19, 22), constrained_layout=True)
    gs = fig.add_gridspec(2, 1, height_ratios=[1.0, 2.2])

    ax1 = fig.add_subplot(gs[0, 0])
    for idx, product in enumerate(top_order):
        data = top_lines[top_lines["producto_plot"] == product].sort_values("year")
        ax1.plot(
            data["year"],
            data["produccion_miles_tm_anual"],
            marker="o",
            linewidth=2.5,
            markersize=7,
            color=colors[idx % len(colors)],
            label=product,
        )

    ax1.set_title(
        "Variacion anual de la produccion agricola en Ecuador\nTop 10 productos por produccion acumulada",
        fontsize=17,
        weight="bold",
    )
    ax1.set_xlabel("Año")
    ax1.set_ylabel("Produccion anual (miles de TM)")
    ax1.set_xticks(sorted(annual["year"].unique()))
    ax1.legend(title="Producto", bbox_to_anchor=(1.01, 1), loc="upper left", frameon=True)

    ax2 = fig.add_subplot(gs[1, 0])
    sns.heatmap(
        heatmap_df,
        cmap=sns.light_palette("#0B3C5D", as_cmap=True),
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "Produccion anual (miles de TM)"},
        ax=ax2,
    )
    ax2.set_title(
        "Mapa de calor de produccion anual para todos los productos agricolas",
        fontsize=16,
        weight="bold",
    )
    ax2.set_xlabel("Año")
    ax2.set_ylabel("Producto")

    fig.suptitle(
        "Evolucion de la produccion agricola por producto\nEcuador, 2021-2024",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.01,
        0.01,
        "Fuente: INEC ESPAC 2021-2024. La figura combina un grafico de lineas para los productos lideres "
        "y un mapa de calor con todos los productos agregados en toneladas metricas.",
        fontsize=10,
    )

    OUTPUT_IMG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT_IMG, dpi=220, bbox_inches="tight")
    plt.close(fig)


def create_grouped_visual(grouped: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid")

    pivot = (
        grouped.pivot_table(
            index="group_name",
            columns="year",
            values="produccion_miles_tm_anual",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reindex(grouped["group_name"].cat.categories.tolist())
    )

    colors = {
        "Banano de exportacion fruta fresca": "#0B3C5D",
        "Arroz en cascara": "#1D5F8C",
        "Cacao almendra seca": "#2F7FB3",
        "Aguacate fruta fresca": "#5AA4D6",
        "Cafe grano oro": "#7EBCE6",
        "Otros": "#B8C7D9",
    }

    fig = plt.figure(figsize=(18, 12), constrained_layout=True)
    gs = fig.add_gridspec(2, 1, height_ratios=[1.15, 1.0])

    ax1 = fig.add_subplot(gs[0, 0])
    for group_name in grouped["group_name"].cat.categories:
        data = grouped[grouped["group_name"] == group_name].sort_values("year")
        ax1.plot(
            data["year"],
            data["produccion_miles_tm_anual"],
            marker="o",
            linewidth=3 if group_name != "Otros" else 3.5,
            markersize=8,
            color=colors.get(group_name, "#4B86B4"),
            label=group_name,
        )

    ax1.set_title(
        "Variacion anual de la produccion agricola\nProductos con HS6 y grupo consolidado de Otros",
        fontsize=17,
        weight="bold",
    )
    ax1.set_xlabel("Año")
    ax1.set_ylabel("Produccion anual (miles de TM)")
    ax1.set_xticks(sorted(grouped["year"].unique()))
    ax1.legend(title="Grupo", bbox_to_anchor=(1.01, 1), loc="upper left", frameon=True)

    ax2 = fig.add_subplot(gs[1, 0])
    sns.heatmap(
        pivot,
        cmap=sns.light_palette("#0B3C5D", as_cmap=True),
        linewidths=0.6,
        linecolor="white",
        annot=True,
        fmt=".0f",
        cbar_kws={"label": "Produccion anual (miles de TM)"},
        ax=ax2,
    )
    ax2.set_title(
        "Mapa de calor de produccion anual por grupo",
        fontsize=16,
        weight="bold",
    )
    ax2.set_xlabel("Año")
    ax2.set_ylabel("Grupo")

    fig.suptitle(
        "Evolucion de la produccion agricola agrupada por productos estrategicos\nEcuador, 2021-2024",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.01,
        0.01,
        "Fuente: INEC ESPAC 2021-2024. Se muestran de forma individual los cinco productos con cruce HS6 "
        "disponible en el proyecto y el resto de productos se consolida en el grupo 'Otros'.",
        fontsize=10,
    )

    GROUPED_OUTPUT_IMG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(GROUPED_OUTPUT_IMG, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    annual, wide = build_annual_production_table()
    wide.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    create_visual(annual)
    grouped = build_hs6_grouped_table(annual)
    grouped.to_csv(GROUPED_OUTPUT_CSV, index=False, encoding="utf-8-sig")
    create_grouped_visual(grouped)


if __name__ == "__main__":
    main()
