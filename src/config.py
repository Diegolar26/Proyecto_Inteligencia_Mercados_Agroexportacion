from pathlib import Path

PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")

INEC_DIRS = {
    2021: Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\INEC\Tabulados CSV_2021"),
    2022: Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\INEC\Tabulados CSV 2022"),
    2023: Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\INEC\TABULADOS_CSV_2023"),
    2024: Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\INEC\TABULADOS_ESPAC_2024_CVS"),
}

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
WITS_DIR = DATA_DIR / "wits"
PROCESSED_DIR = DATA_DIR / "processed"
TEMPLATES_DIR = DATA_DIR / "templates"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

# Catalog and mapping templates
CROSSWALK_PATH = TEMPLATES_DIR / "crosswalk_producto_inec_hs6.csv"
WITS_TRADE_PATH = WITS_DIR / "wits_trade.csv"
WITS_TARIFF_PATH = WITS_DIR / "wits_tariff.csv"
BACI_DIR = RAW_DIR / "baci"
BACI_FILTERED_FLOWS_PATH = RAW_DIR / "baci_filtered_flows.csv"

TABLE_PREFIXES_SUPPLY = ("T2.", "T6.")

REQUIRED_WITS_TRADE_COLS = [
    "reporter_iso3",
    "partner_iso3",
    "hs6",
    "year",
    "import_value_usd",
    "export_value_usd",
    "ecuador_share",
]

REQUIRED_WITS_TARIFF_COLS = [
    "partner_iso3",
    "hs6",
    "year",
    "tariff_mfn",
    "tariff_pref_ecuador",
]


