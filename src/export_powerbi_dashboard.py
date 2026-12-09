"""Genera las tablas del dashboard de Power BI (powerbi/datos/*.csv).

Reúne en un modelo estrella pequeño los resultados vigentes del proyecto:

- comercio BACI 2017-2024 (demanda de cada mercado y exportaciones de Ecuador),
- probabilidad de que Ecuador gane cuota en t+1 (clasificador principal,
  entrenado con todos los años etiquetados y aplicado a 2024),
- potencial gravitacional (PPML) y brecha frente a lo exportado,
- backtest del modelo frente a la regla ingenua,
- producción nacional ESPAC 2021-2025.

Uso:
    python -m src.export_powerbi_dashboard
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from . import predictive_opportunity_model as pom
    from .build_mapa_productos import nacional_2025
except ImportError:  # pragma: no cover
    from src import predictive_opportunity_model as pom
    from src.build_mapa_productos import nacional_2025

LOGGER = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi" / "datos"
ANALYTIC = ROOT / "data" / "processed" / "analytic_base.csv"
GRAVITY_PANEL = ROOT / "data" / "processed" / "gravity_ecuador_potential_panel.csv"
COUNTRY_GEO = ROOT / "data" / "templates" / "country_geo.csv"
WORLD_GEO = ROOT / "data" / "geo" / "mundo_naturalearth_110m.geojson"
INEC_2021_2024 = ROOT / "data" / "processed" / "inec_supply_t2_t6.csv"
BACKTEST = ROOT / "outputs" / "predictive_backtest_by_year.csv"

ULTIMO_ANIO = 2024
MIN_MERCADO_USD = 1_000_000  # igual que el target del modelo

PRODUCTOS = pd.DataFrame(
    [
        ("080390", "Banano", "Bananas y plátanos frescos", "BANANO", 1),
        ("180100", "Cacao", "Cacao en grano, crudo o tostado", "CACAO (ALMENDRA SECA)", 2),
        ("090111", "Café verde", "Café sin tostar, sin descafeinar", "CAFÉ (GRANO ORO)", 3),
        ("080440", "Aguacate", "Aguacates frescos o secos", "AGUACATE (FRUTA FRESCA)", 4),
        ("100610", "Arroz", "Arroz con cáscara (paddy)", "ARROZ (EN CÁSCARA)", 5),
    ],
    columns=["hs6", "producto", "descripcion_hs6", "producto_espac", "orden_producto"],
)

REGION_ES = {
    "Americas": "América",
    "Europe": "Europa",
    "Asia": "Asia",
    "Africa": "África",
    "Oceania": "Oceanía",
    "Antarctic": "Otros",
}

SEGMENTOS = [
    # (segmento, orden, descripción)
    ("Nicho prioritario", 1, "El modelo espera que Ecuador gane cuota y aún vende menos de la mitad de su potencial"),
    ("Consolidar", 2, "El modelo espera que Ecuador gane cuota y ya vende al menos la mitad de su potencial"),
    ("Potencial latente", 3, "El modelo no espera ganancia de cuota, pero Ecuador vende menos del 25 % de su potencial"),
    ("Monitorear", 4, "Ni impulso reciente ni brecha grande"),
]


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


# ------------------------------------------------------------------ dimensiones
def dim_pais(iso_en_uso: set[str]) -> pd.DataFrame:
    geo = pd.read_csv(COUNTRY_GEO, keep_default_na=False, na_values=[""])
    world = json.loads(WORLD_GEO.read_text(encoding="utf-8"))
    nombres_es = {}
    for f in world["features"]:
        p = f["properties"]
        for k in ("ISO_A3", "ADM0_A3", "ISO_A3_EH"):
            if p.get(k) and p[k] != "-99" and p.get("NAME_ES"):
                nombres_es.setdefault(p[k], p["NAME_ES"])
    d = geo.rename(columns={"iso3": "iso3", "country_name": "pais_en"})
    # BACI usa "S19" (Other Asia, nes) para Taiwán.
    twn = d[d["iso3"] == "TWN"].assign(iso3="S19")
    d = pd.concat([d, twn], ignore_index=True)
    nombres_es["S19"] = "Taiwán"
    d = d[d["iso3"].isin(iso_en_uso)].copy()
    d["pais"] = d["iso3"].map(nombres_es).fillna(d["pais_en"])
    d["region"] = d["region"].map(REGION_ES).fillna("Otros")
    d["subregion"] = d["subregion"].fillna("Otros")
    faltan = sorted(iso_en_uso - set(d["iso3"]))
    if faltan:
        LOGGER.warning("Países sin geografía (se agregan sin coordenadas): %s", faltan)
        extra = pd.DataFrame({"iso3": faltan, "pais": faltan, "pais_en": faltan, "region": "Otros", "subregion": "Otros"})
        d = pd.concat([d, extra], ignore_index=True)
    return d[["iso3", "pais", "pais_en", "region", "subregion", "lat", "lon"]].sort_values("iso3")


def dim_segmento() -> pd.DataFrame:
    return pd.DataFrame(SEGMENTOS, columns=["segmento", "orden_segmento", "descripcion_segmento"])


# ------------------------------------------------------------------ hechos
def fact_comercio() -> pd.DataFrame:
    a = pd.read_csv(ANALYTIC, dtype={"hs6": str})
    a = a[["year", "partner_iso3", "hs6", "import_value_usd", "ecuador_share", "hhi_importadores_hs6"]].copy()
    a["exportaciones_ecuador_usd"] = (a["import_value_usd"] * a["ecuador_share"]).round(2)
    a = a.rename(
        columns={
            "year": "anio",
            "partner_iso3": "iso3",
            "import_value_usd": "importaciones_usd",
            "ecuador_share": "cuota_ecuador",
            "hhi_importadores_hs6": "hhi_importadores",
        }
    )
    return a[["anio", "iso3", "hs6", "importaciones_usd", "exportaciones_ecuador_usd", "cuota_ecuador", "hhi_importadores"]]


def probabilidades_ultimo_anio() -> pd.DataFrame:
    """Entrena el clasificador principal con todos los años etiquetados y puntúa 2024."""
    config = pom.PredictiveConfig()
    supervised = pom.build_supervised_dataset(pom.load_analytic_base(), config)
    pipeline = pom.fit_full_model(supervised, "random_forest", pom.PRIMARY_TARGET)
    scored = pom.score_current_year(pipeline, config)
    return scored[["partner_iso3", "hs6", "predicted_opportunity_proba"]].rename(
        columns={"partner_iso3": "iso3", "predicted_opportunity_proba": "prob_ganar_cuota"}
    )


def fact_nichos(comercio: pd.DataFrame) -> pd.DataFrame:
    c = comercio.copy()
    ult = c[c["anio"] == ULTIMO_ANIO].copy()
    prev = c[c["anio"] == ULTIMO_ANIO - 1][["iso3", "hs6", "importaciones_usd", "cuota_ecuador"]]
    base5 = c[c["anio"] == ULTIMO_ANIO - 5][["iso3", "hs6", "importaciones_usd"]]
    n = ult.merge(prev, on=["iso3", "hs6"], how="left", suffixes=("", "_prev"))
    n = n.merge(base5.rename(columns={"importaciones_usd": "imp_base5"}), on=["iso3", "hs6"], how="left")

    n["crecimiento_importaciones_1a"] = n["importaciones_usd"] / n["importaciones_usd_prev"] - 1
    # CAGR 5 años solo con base mínima, para evitar crecimientos absurdos (p. ej. de 6 USD a 100 mil).
    ok = n["imp_base5"] >= 100_000
    n["cagr_importaciones_5a"] = np.where(ok, (n["importaciones_usd"] / n["imp_base5"]) ** (1 / 5) - 1, np.nan)
    n["cambio_cuota_1a_pp"] = (n["cuota_ecuador"] - n["cuota_ecuador_prev"]) * 100

    n = n[n["importaciones_usd"] >= MIN_MERCADO_USD].copy()

    prob = probabilidades_ultimo_anio()
    n = n.merge(prob, on=["iso3", "hs6"], how="left")

    g = pd.read_csv(GRAVITY_PANEL, dtype={"hs6": str})
    g = g[g["year"] == ULTIMO_ANIO][["partner_iso3", "hs6", "potential_usd", "dist_km"]]
    g = g.rename(columns={"partner_iso3": "iso3", "potential_usd": "potencial_gravitacional_usd", "dist_km": "distancia_km"})
    n = n.merge(g, on=["iso3", "hs6"], how="left")

    n["brecha_potencial_usd"] = (n["potencial_gravitacional_usd"] - n["exportaciones_ecuador_usd"]).clip(lower=0)
    n["ratio_realizacion"] = np.where(
        n["potencial_gravitacional_usd"] > 0, n["exportaciones_ecuador_usd"] / n["potencial_gravitacional_usd"], np.nan
    )

    p = n["prob_ganar_cuota"]
    r = n["ratio_realizacion"]
    n["segmento"] = np.select(
        [(p >= 0.5) & (r < 0.5), (p >= 0.5), (r < 0.25)],
        ["Nicho prioritario", "Consolidar", "Potencial latente"],
        default="Monitorear",
    )
    # Puntaje de nicho (heurístico, 0-100): impulso esperado x espacio por capturar.
    espacio = (1 - r.clip(upper=1)).fillna(0)
    n["puntaje_nicho"] = (100 * p.fillna(0) * espacio).round(2)
    n = n.sort_values(["puntaje_nicho", "brecha_potencial_usd"], ascending=[False, False]).reset_index(drop=True)
    n["rank_nicho"] = np.arange(1, len(n) + 1)
    n["anio"] = ULTIMO_ANIO
    cols = [
        "rank_nicho", "anio", "iso3", "hs6", "segmento", "puntaje_nicho", "prob_ganar_cuota",
        "importaciones_usd", "crecimiento_importaciones_1a", "cagr_importaciones_5a",
        "exportaciones_ecuador_usd", "cuota_ecuador", "cambio_cuota_1a_pp",
        "potencial_gravitacional_usd", "brecha_potencial_usd", "ratio_realizacion",
        "distancia_km", "hhi_importadores",
    ]
    return n[cols]


def fact_backtest() -> pd.DataFrame:
    b = pd.read_csv(BACKTEST)
    b = b[b["target"] == pom.PRIMARY_TARGET]
    nombres = {
        "random_forest": "Random Forest",
        "logistic_regression": "Regresión logística",
        "naive_baseline": "Regla ingenua (cuota actual)",
    }
    b = b.assign(modelo=b["model"].map(nombres))
    return b[["test_year", "modelo", "roc_auc", "average_precision", "positive_rate_test", "n_test"]].rename(
        columns={
            "test_year": "anio_prueba",
            "roc_auc": "auc_roc",
            "average_precision": "precision_promedio",
            "positive_rate_test": "tasa_positivos",
            "n_test": "n_mercados",
        }
    )


def fact_produccion() -> pd.DataFrame:
    d = pd.read_csv(INEC_2021_2024)
    d["producto"] = d["producto"].replace({"BANANO DE EXPORTACIÓN (FRUTA FRESCA)": "BANANO"})
    d["producto"] = d["producto"].replace({"BANANO (FRUTA FRESCA)": "BANANO"})
    g = d.groupby(["producto", "year"], as_index=False)["produccion_tm"].sum(min_count=1)
    g = g.rename(columns={"producto": "producto_espac", "year": "anio"})
    n25 = nacional_2025()
    filas = []
    for espac in PRODUCTOS["producto_espac"]:
        for k, v in n25.items():
            if k == espac or (espac == "BANANO" and k.startswith("BANANO")):
                filas.append({"producto_espac": espac, "anio": 2025, "produccion_tm": v["produccion_tm"]})
    g25 = pd.DataFrame(filas).groupby(["producto_espac", "anio"], as_index=False)["produccion_tm"].sum()
    g = pd.concat([g, g25], ignore_index=True)
    g = g.merge(PRODUCTOS[["hs6", "producto_espac"]], on="producto_espac", how="inner")
    g["nota"] = np.where(
        (g["producto_espac"] == "BANANO") & (g["anio"] <= 2023),
        "2021-2023 solo banano de exportación; desde 2024 incluye otros bananos",
        "",
    )
    return g[["anio", "hs6", "produccion_tm", "nota"]].sort_values(["hs6", "anio"])


def main() -> None:
    setup_logging()
    OUT.mkdir(parents=True, exist_ok=True)

    comercio = fact_comercio()
    nichos = fact_nichos(comercio)
    backtest = fact_backtest()
    produccion = fact_produccion()
    paises = dim_pais(set(comercio["iso3"]))
    # Etiqueta legible del par país-producto (para la matriz de nichos).
    etiqueta = nichos.merge(paises[["iso3", "pais"]], on="iso3", how="left").merge(
        PRODUCTOS[["hs6", "producto"]], on="hs6", how="left"
    )
    nichos.insert(4, "mercado", (etiqueta["pais"] + " · " + etiqueta["producto"]).values)
    anios = pd.DataFrame({"anio": sorted(set(comercio["anio"]) | set(produccion["anio"]))})

    tablas = {
        "dim_pais": paises,
        "dim_producto": PRODUCTOS,
        "dim_anio": anios,
        "dim_segmento": dim_segmento(),
        "fact_comercio": comercio,
        "fact_nichos_2024": nichos,
        "fact_backtest": backtest,
        "fact_produccion": produccion,
    }
    for nombre, df in tablas.items():
        ruta = OUT / f"{nombre}.csv"
        # Punto decimal y sin BOM: Power Query los lee igual en cualquier configuración regional
        # porque el modelo fija la cultura "en-US" al convertir tipos.
        df.round(8).to_csv(ruta, index=False, encoding="utf-8", float_format="%.8f")
        LOGGER.info("%-18s %6d filas -> %s", nombre, len(df), ruta.relative_to(ROOT))

    LOGGER.info("Segmentos 2024:\n%s", nichos["segmento"].value_counts().to_string())


if __name__ == "__main__":
    main()
