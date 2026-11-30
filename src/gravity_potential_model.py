"""Modelo gravitacional (PPML) y brecha de potencial exportador de Ecuador.

Para cada producto HS6 y anio se estima, con todos los exportadores del mundo:

    X_ij = exp( a_i + g_j + b1*log(dist_ij) + b2*contig_ij + b3*idioma_ij ) * e_ij

- a_i (efecto fijo exportador) recoge la capacidad exportadora de cada pais
  en ese producto, incluido Ecuador.
- g_j (efecto fijo importador) recoge el tamano de la demanda de cada mercado.
- Se estima por PPML (Poisson pseudo-maxima verosimilitud), que acepta flujos
  cero y es el estandar de la literatura (Santos Silva y Tenreyro, 2006).
- Se estima por separado para cada (HS6, anio), de modo que el potencial de un
  anio solo usa informacion de ese anio.

El flujo predicho de Ecuador hacia j es su "potencial": lo que venderia si se
comportara como el exportador tipico dada su capacidad, la distancia, la
frontera y el idioma. La brecha potencial - real es dinero no capturado.

Limitaciones: la distancia es entre capitales (no ponderada por poblacion) y
no se incluyen acuerdos comerciales. Con la base Gravity del CEPII
(data/external/) ambas cosas mejorarian.

Uso:
    python -m src.gravity_potential_model
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .gravity_covariates import build_pair_covariates, load_country_geo
except ImportError:  # pragma: no cover
    from src.gravity_covariates import build_pair_covariates, load_country_geo

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FLOWS_PATH = PROJECT_ROOT / "data" / "raw" / "baci_filtered_flows.csv"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
COEFFICIENTS_PATH = OUTPUTS_DIR / "gravity_coefficients.csv"
ECU_PANEL_PATH = PROCESSED_DIR / "gravity_ecuador_potential_panel.csv"
POTENTIAL_PATH = OUTPUTS_DIR / "gravity_export_potential.csv"

ECUADOR = "ECU"
REGRESSORS = ["log_dist", "contig", "common_language"]
RECENT_YEARS = (2022, 2023, 2024)
MIN_POTENTIAL_USD = 1_000_000


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")


def load_flows() -> pd.DataFrame:
    flows = pd.read_csv(FLOWS_PATH, dtype={"hs6": str})
    flows["hs6"] = flows["hs6"].str.zfill(6)
    flows["value_usd"] = flows["value_thousand_usd"] * 1000.0
    return flows[["year", "hs6", "exporter_iso3", "importer_iso3", "value_usd"]]


def build_grid(flows: pd.DataFrame, hs6: str, year: int, pairs: pd.DataFrame) -> pd.DataFrame:
    """Rejilla completa exportador x importador con ceros, solo paises activos."""
    sub = flows[(flows["hs6"] == hs6) & (flows["year"] == year)]
    exporters = sub["exporter_iso3"].unique()
    importers = sub["importer_iso3"].unique()
    grid = pairs[pairs["exporter_iso3"].isin(exporters) & pairs["importer_iso3"].isin(importers)].copy()
    grid = grid.merge(sub[["exporter_iso3", "importer_iso3", "value_usd"]], on=["exporter_iso3", "importer_iso3"], how="left")
    grid["value_usd"] = grid["value_usd"].fillna(0.0)
    grid["hs6"] = hs6
    grid["year"] = year
    return grid


def fit_ppml(grid: pd.DataFrame):
    import pyfixest as pf

    # Escala en millones de USD para estabilidad numerica.
    data = grid.assign(value_musd=grid["value_usd"] / 1e6)
    fml = "value_musd ~ " + " + ".join(REGRESSORS) + " | exporter_iso3 + importer_iso3"
    return pf.fepois(fml, data=data, vcov={"CRV1": "exporter_iso3"})


def estimate_all(flows: pd.DataFrame, pairs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    coef_rows, ecu_rows = [], []
    for hs6 in sorted(flows["hs6"].unique()):
        for year in sorted(flows["year"].unique()):
            grid = build_grid(flows, hs6, int(year), pairs)
            if grid.loc[grid["exporter_iso3"] == ECUADOR, "value_usd"].sum() <= 0:
                LOGGER.warning("Ecuador no exporta %s en %s; se omite", hs6, year)
                continue
            model = fit_ppml(grid)
            tidy = model.tidy().reset_index()
            for _, r in tidy.iterrows():
                coef_rows.append(
                    {
                        "hs6": hs6,
                        "year": int(year),
                        "variable": r["Coefficient"],
                        "estimate": r["Estimate"],
                        "std_error": r["Std. Error"],
                        "p_value": r["Pr(>|t|)"],
                        "n_obs": model._N,
                    }
                )
            ecu = grid[grid["exporter_iso3"] == ECUADOR].copy()
            ecu["potential_usd"] = np.asarray(model.predict(newdata=ecu.assign(value_musd=0.0), type="response")) * 1e6
            ecu_rows.append(ecu)
            LOGGER.info("PPML %s %s | n=%s", hs6, year, model._N)
    coefs = pd.DataFrame(coef_rows)
    panel = pd.concat(ecu_rows, ignore_index=True)
    panel = panel.rename(columns={"importer_iso3": "partner_iso3", "value_usd": "ecuador_exports_usd"})
    panel["potential_gap_usd"] = panel["potential_usd"] - panel["ecuador_exports_usd"]
    panel["realization_ratio"] = panel["ecuador_exports_usd"] / panel["potential_usd"].replace(0, np.nan)
    panel["log_realization_ratio"] = np.log1p(panel["ecuador_exports_usd"]) - np.log1p(panel["potential_usd"])
    return coefs, panel


def summarize_potential(panel: pd.DataFrame) -> pd.DataFrame:
    """Brecha promedio de los ultimos anios para suavizar ruido anual."""
    recent = panel[panel["year"].isin(RECENT_YEARS)]
    out = (
        recent.groupby(["partner_iso3", "hs6"], as_index=False)
        .agg(
            ecuador_exports_usd=("ecuador_exports_usd", "mean"),
            potential_usd=("potential_usd", "mean"),
            dist_km=("dist_km", "first"),
            contig=("contig", "first"),
            common_language=("common_language", "first"),
            years=("year", "nunique"),
        )
    )
    out["potential_gap_usd"] = out["potential_usd"] - out["ecuador_exports_usd"]
    out["realization_ratio"] = out["ecuador_exports_usd"] / out["potential_usd"].replace(0, np.nan)
    out = out[out["potential_usd"] >= MIN_POTENTIAL_USD]
    out["segment"] = np.select(
        [out["realization_ratio"] < 0.25, out["realization_ratio"] < 1.0],
        ["Nicho no explotado (<25% del potencial)", "Por debajo del potencial"],
        default="Por encima del potencial (consolidado)",
    )
    out = out.sort_values("potential_gap_usd", ascending=False).reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    out.insert(1, "rank_within_hs6", out.groupby("hs6").cumcount() + 1)
    return out


def main() -> None:
    setup_logging()
    flows = load_flows()
    pairs = build_pair_covariates(load_country_geo())
    coefs, panel = estimate_all(flows, pairs)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    coefs.to_csv(COEFFICIENTS_PATH, index=False, encoding="utf-8-sig")
    panel.to_csv(ECU_PANEL_PATH, index=False, encoding="utf-8-sig")
    potential = summarize_potential(panel)
    potential.to_csv(POTENTIAL_PATH, index=False, encoding="utf-8-sig")
    LOGGER.info("Coeficientes -> %s", COEFFICIENTS_PATH)
    LOGGER.info("Potencial exportador -> %s (%s mercados)", POTENTIAL_PATH, len(potential))


if __name__ == "__main__":
    main()
