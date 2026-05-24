from pathlib import Path

import pandas as pd

from .config import OUTPUTS_DIR, PROCESSED_DIR


def export_powerbi_tables(
    clustered_path: Path | None = None,
    outputs_dir: Path | None = None,
) -> dict:
    clustered_path = clustered_path or (PROCESSED_DIR / "dataset_clustered.csv")
    outputs_dir = outputs_dir or OUTPUTS_DIR
    outputs_dir.mkdir(parents=True, exist_ok=True)

    if not clustered_path.exists():
        raise FileNotFoundError(
            f"No existe {clustered_path}. Ejecuta primero notebooks 01 y 02."
        )

    df = pd.read_csv(clustered_path)

    required = [
        "year",
        "partner_iso3",
        "hs6",
        "cluster_kmeans",
        "cluster_dbscan",
        "cluster_hier",
        "import_value_usd",
        "import_growth_3y",
        "ecuador_share",
        "tariff_mfn",
        "tariff_pref_ecuador",
        "tariff_advantage",
        "oferta_ec_tm",
        "hhi_importadores_hs6",
        "opportunity_score",
    ]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Columnas faltantes en dataset_clustered: {missing}")

    dashboard_market_product = df[required].copy()

    dashboard_summary_country = (
        dashboard_market_product.groupby(["year", "partner_iso3"], as_index=False)
        .agg(
            import_value_usd=("import_value_usd", "sum"),
            opportunity_score=("opportunity_score", "mean"),
            tariff_advantage=("tariff_advantage", "mean"),
        )
    )

    dashboard_summary_hs6 = (
        dashboard_market_product.groupby(["year", "hs6"], as_index=False)
        .agg(
            import_value_usd=("import_value_usd", "sum"),
            opportunity_score=("opportunity_score", "mean"),
            hhi_importadores_hs6=("hhi_importadores_hs6", "mean"),
        )
    )

    ranking = dashboard_market_product.sort_values(
        ["opportunity_score", "import_value_usd", "import_growth_3y"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    ranking.insert(0, "rank", ranking.index + 1)

    f1 = outputs_dir / "dashboard_market_product.csv"
    f2 = outputs_dir / "dashboard_summary_country.csv"
    f3 = outputs_dir / "dashboard_summary_hs6.csv"
    f4 = outputs_dir / "ranking_oportunidades_exportacion.csv"

    dashboard_market_product.to_csv(f1, index=False)
    dashboard_summary_country.to_csv(f2, index=False)
    dashboard_summary_hs6.to_csv(f3, index=False)
    ranking.to_csv(f4, index=False)

    return {
        "dashboard_market_product": str(f1),
        "dashboard_summary_country": str(f2),
        "dashboard_summary_hs6": str(f3),
        "ranking_oportunidades_exportacion": str(f4),
        "rows_market_product": len(dashboard_market_product),
        "rows_summary_country": len(dashboard_summary_country),
        "rows_summary_hs6": len(dashboard_summary_hs6),
        "rows_ranking": len(ranking),
    }


if __name__ == "__main__":
    result = export_powerbi_tables()
    print(result)
