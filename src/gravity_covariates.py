"""Covariables geograficas para el modelo gravitacional.

La base Gravity del CEPII (distancias ponderadas por poblacion, acuerdos
comerciales, idioma, colonia) es la fuente estandar. Mientras no este en el
repo, se construye una version aproximada con el paquete `countryinfo`:

- distancia gran-circulo entre capitales (km)
- frontera comun (contiguidad)
- idioma principal comun

El resultado se guarda en data/templates/country_geo.csv para que el modelo
no dependa del paquete en tiempo de ejecucion.

Uso:
    python -m src.gravity_covariates
"""

from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COUNTRY_GEO_PATH = PROJECT_ROOT / "data" / "templates" / "country_geo.csv"


def build_country_geo_table() -> pd.DataFrame:
    import countryinfo  # dependencia solo para regenerar el catalogo

    data_dir = os.path.join(os.path.dirname(countryinfo.__file__), "data")
    rows = []
    for fp in glob.glob(os.path.join(data_dir, "*.json")):
        with open(fp, encoding="utf-8") as f:
            v = json.load(f)
        iso3 = (v.get("ISO") or {}).get("alpha3")
        if not iso3:
            continue
        latlng = v.get("latlng") or [None, None]
        cap = v.get("capital_latlng") or [None, None]
        languages = v.get("languages") or []
        rows.append(
            {
                "iso3": iso3.upper(),
                "country_name": v.get("name"),
                "lat": cap[0] if cap and cap[0] is not None else latlng[0],
                "lon": cap[1] if cap and len(cap) > 1 and cap[1] is not None else (latlng[1] if len(latlng) > 1 else None),
                "borders": "|".join(v.get("borders") or []),
                "primary_language": languages[0] if languages else "",
                "region": v.get("region"),
                "subregion": v.get("subregion"),
            }
        )
    out = pd.DataFrame(rows).dropna(subset=["lat", "lon"])
    out = out.drop_duplicates("iso3").sort_values("iso3").reset_index(drop=True)
    return out


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def load_country_geo(path: Path = COUNTRY_GEO_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"No existe {path}. Ejecuta: python -m src.gravity_covariates")
    geo = pd.read_csv(path, keep_default_na=False, na_values=[""])
    geo["lat"] = pd.to_numeric(geo["lat"], errors="coerce")
    geo["lon"] = pd.to_numeric(geo["lon"], errors="coerce")
    geo = geo.dropna(subset=["lat", "lon"])
    geo["borders"] = geo["borders"].fillna("")
    geo["primary_language"] = geo["primary_language"].fillna("")
    return geo


def build_pair_covariates(geo: pd.DataFrame) -> pd.DataFrame:
    """Todas las parejas exportador-importador con distancia, contiguidad e idioma."""
    e = geo.add_prefix("exp_")
    i = geo.add_prefix("imp_")
    pairs = e.merge(i, how="cross")
    pairs = pairs[pairs["exp_iso3"] != pairs["imp_iso3"]].copy()
    pairs["dist_km"] = haversine_km(pairs["exp_lat"], pairs["exp_lon"], pairs["imp_lat"], pairs["imp_lon"])
    pairs["dist_km"] = pairs["dist_km"].clip(lower=50)  # vecinos con capitales muy cercanas
    pairs["log_dist"] = np.log(pairs["dist_km"])
    pairs["contig"] = [
        int(imp in str(b).split("|")) for imp, b in zip(pairs["imp_iso3"], pairs["exp_borders"])
    ]
    pairs["common_language"] = (
        (pairs["exp_primary_language"] != "") & (pairs["exp_primary_language"] == pairs["imp_primary_language"])
    ).astype(int)
    return pairs.rename(columns={"exp_iso3": "exporter_iso3", "imp_iso3": "importer_iso3"})[
        ["exporter_iso3", "importer_iso3", "dist_km", "log_dist", "contig", "common_language"]
    ]


def main() -> None:
    geo = build_country_geo_table()
    COUNTRY_GEO_PATH.parent.mkdir(parents=True, exist_ok=True)
    geo.to_csv(COUNTRY_GEO_PATH, index=False, encoding="utf-8")
    print(f"Guardado {COUNTRY_GEO_PATH} ({len(geo)} paises)")


if __name__ == "__main__":
    main()
