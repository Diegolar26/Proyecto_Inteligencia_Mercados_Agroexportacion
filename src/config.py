import os
from pathlib import Path

# Raiz del repositorio, calculada desde la ubicacion de este archivo.
# Funciona en cualquier computador y sistema operativo sin editar rutas.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Datos externos que no viven en el repo (INEC ESPAC y el zip de BACI).
# Por defecto se buscan en data/external/. Se pueden sobreescribir con
# variables de entorno, por ejemplo:
#   AGRO_EXTERNAL_DATA_DIR="C:/Users/.../BASE DE DATOS"
#   AGRO_BACI_ZIP_PATH="C:/Users/.../BACI_HS17_V202601.zip"
EXTERNAL_DATA_DIR = Path(os.environ.get("AGRO_EXTERNAL_DATA_DIR", PROJECT_ROOT / "data" / "external"))
INEC_ROOT = Path(os.environ.get("AGRO_INEC_DIR", EXTERNAL_DATA_DIR / "INEC"))

INEC_DIRS = {
    2021: INEC_ROOT / "Tabulados CSV_2021",
    2022: INEC_ROOT / "Tabulados CSV 2022",
    2023: INEC_ROOT / "TABULADOS_CSV_2023",
    2024: INEC_ROOT / "TABULADOS_ESPAC_2024_CVS",
}

BACI_ZIP_PATH = Path(os.environ.get("AGRO_BACI_ZIP_PATH", EXTERNAL_DATA_DIR / "BACI_HS17_V202601.zip"))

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


