from pathlib import Path

import pandas as pd

from .config import (
    BACI_DIR,
    CROSSWALK_PATH,
    INEC_DIRS,
    OUTPUTS_DIR,
    PROCESSED_DIR,
    REQUIRED_WITS_TARIFF_COLS,
    REQUIRED_WITS_TRADE_COLS,
    WITS_TARIFF_PATH,
    WITS_TRADE_PATH,
)
from .etl_inec import load_supply_tables, save_dataframe
from .etl_wits import load_crosswalk, load_wits_tariff, load_wits_trade
from .features import add_competitiveness_index, build_analytic_dataset, build_supply_hs_dataset
from .modeling import build_rankings, run_clustering


def _optional_build_trade_from_baci(
    use_baci: bool,
    baci_root: Path | None = None,
    hs6_codes: list[str] | None = None,
    start_year: int = 2021,
    end_year: int = 2024,
) -> dict:
    if not use_baci:
        return {"baci_used": False, "rows_baci_trade": None}

    from .baci_ingest import (
        BaciConfig,
        build_trade_table_from_baci,
        load_baci_filtered_flows,
        load_country_code_mapping,
        map_country_codes_to_iso3,
    )

    config = BaciConfig(
        baci_root=baci_root or BACI_DIR,
        hs_revision=17,
        years=tuple(range(start_year, end_year + 1)),
        hs6_codes=tuple(hs6_codes or ["080390", "080440", "180100", "090111", "100610"]),
        value_unit_output="usd",
    )

    flows = load_baci_filtered_flows(config)
    mapping = load_country_code_mapping(config.baci_root)
    flows_iso = map_country_codes_to_iso3(flows, mapping)
    trade = build_trade_table_from_baci(
        flows_iso,
        ecuador_iso3=config.ecuador_iso3,
        value_unit_output=config.value_unit_output,
    )

    save_dataframe(trade, WITS_TRADE_PATH)
    return {
        "baci_used": True,
        "rows_baci_trade": len(trade),
        "baci_root": str(config.baci_root),
    }


def _optional_build_tariff_proxy_from_baci(
    use_baci_tariff_proxy: bool,
    default_mfn: float = 0.0,
    default_pref_ecuador: float = 0.0,
) -> dict:
    if not use_baci_tariff_proxy:
        return {"baci_tariff_proxy_used": False, "rows_baci_tariff_proxy": None}

    from .baci_tariff_proxy import save_baci_tariff_placeholder

    tariff_df = save_baci_tariff_placeholder(
        trade_csv_path=WITS_TRADE_PATH,
        tariff_csv_path=WITS_TARIFF_PATH,
        default_mfn=default_mfn,
        default_pref_ecuador=default_pref_ecuador,
    )

    return {
        "baci_tariff_proxy_used": True,
        "rows_baci_tariff_proxy": len(tariff_df),
        "tariff_proxy_default_mfn": float(default_mfn),
        "tariff_proxy_default_pref": float(default_pref_ecuador),
    }


def run_end_to_end(
    use_baci_trade: bool = False,
    use_baci_tariff_proxy: bool = False,
    baci_root: Path | None = None,
    baci_hs6_codes: list[str] | None = None,
    baci_start_year: int = 2021,
    baci_end_year: int = 2024,
):
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    baci_info = _optional_build_trade_from_baci(
        use_baci=use_baci_trade,
        baci_root=baci_root,
        hs6_codes=baci_hs6_codes,
        start_year=baci_start_year,
        end_year=baci_end_year,
    )

    tariff_info = _optional_build_tariff_proxy_from_baci(
        use_baci_tariff_proxy=use_baci_tariff_proxy,
        default_mfn=0.0,
        default_pref_ecuador=0.0,
    )

    supply_cache = PROCESSED_DIR / "inec_supply_t2_t6.csv"
    inec_available = all(Path(p).exists() for p in INEC_DIRS.values())
    if inec_available or not supply_cache.exists():
        supply = load_supply_tables(INEC_DIRS, table_prefixes=("T2.", "T6."))
        save_dataframe(supply, supply_cache)
    else:
        # Sin las carpetas INEC originales se reutiliza la oferta ya procesada
        # que vive en el repo, para poder correr el pipeline en cualquier equipo.
        print(f"[pipeline] Carpetas INEC no encontradas; usando {supply_cache}")
        supply = pd.read_csv(supply_cache)

    crosswalk = load_crosswalk(CROSSWALK_PATH)
    trade = load_wits_trade(WITS_TRADE_PATH, REQUIRED_WITS_TRADE_COLS)
    tariff = load_wits_tariff(WITS_TARIFF_PATH, REQUIRED_WITS_TARIFF_COLS)

    supply_hs = build_supply_hs_dataset(supply, crosswalk)
    save_dataframe(supply_hs, PROCESSED_DIR / "supply_hs.csv")

    analytic = build_analytic_dataset(trade, tariff, supply_hs)
    save_dataframe(analytic, PROCESSED_DIR / "analytic_base.csv")
    analytic = add_competitiveness_index(analytic)

    feature_cols = [
        "import_value_usd",
        "import_growth_3y",
        "presence_gap",
        "tariff_advantage",
        "oferta_ec_tm",
        "hhi_importadores_hs6",
    ]
    clustered, artifacts = run_clustering(analytic, feature_cols=feature_cols)

    ranking = build_rankings(clustered)  # ultimo anio, una fila por pais-producto
    save_dataframe(clustered, PROCESSED_DIR / "dataset_clustered.csv")
    save_dataframe(ranking, OUTPUTS_DIR / "ranking_oportunidades_exportacion.csv")

    summary = {
        "rows_supply": len(supply),
        "rows_trade": len(trade),
        "rows_tariff": len(tariff),
        "rows_analytic": len(analytic),
        "rows_clustered": len(clustered),
        "best_k": artifacts.best_k,
        "best_silhouette": artifacts.best_silhouette,
        "clustering_status": artifacts.clustering_status,
    }
    summary.update(baci_info)
    summary.update(tariff_info)
    return summary


if __name__ == "__main__":
    result = run_end_to_end()
    print(result)
