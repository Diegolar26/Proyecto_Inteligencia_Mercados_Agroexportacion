"""Build BACI-only tariff placeholder table.

Important:
- BACI does NOT provide tariff rates.
- This module creates a proxy/placeholder tariff table so the pipeline can run
  without WITS, preserving schema compatibility.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

LOGGER = logging.getLogger(__name__)


def build_baci_tariff_placeholder(
    trade_df: pd.DataFrame,
    default_mfn: float = 0.0,
    default_pref_ecuador: float = 0.0,
) -> pd.DataFrame:
    """Create tariff table with required schema from BACI trade keys.

    Output columns:
    - partner_iso3
    - hs6
    - year
    - tariff_mfn
    - tariff_pref_ecuador
    - tariff_source
    """
    required = {"partner_iso3", "hs6", "year"}
    missing = [c for c in required if c not in trade_df.columns]
    if missing:
        raise ValueError(f"Trade data missing required columns for tariff proxy: {missing}")

    keys = trade_df[["partner_iso3", "hs6", "year"]].drop_duplicates().copy()
    keys["tariff_mfn"] = float(default_mfn)
    keys["tariff_pref_ecuador"] = float(default_pref_ecuador)
    keys["tariff_source"] = "BACI_PROXY_NO_OBSERVED_TARIFF"

    keys["year"] = pd.to_numeric(keys["year"], errors="coerce")
    keys["hs6"] = keys["hs6"].astype(str).str.zfill(6)
    keys["partner_iso3"] = keys["partner_iso3"].astype(str).str.upper().str.strip()

    keys = keys.dropna(subset=["year", "hs6", "partner_iso3"]).reset_index(drop=True)
    return keys


def save_baci_tariff_placeholder(
    trade_csv_path: Path,
    tariff_csv_path: Path,
    default_mfn: float = 0.0,
    default_pref_ecuador: float = 0.0,
) -> pd.DataFrame:
    trade_csv_path = Path(trade_csv_path)
    tariff_csv_path = Path(tariff_csv_path)

    if not trade_csv_path.exists():
        raise FileNotFoundError(f"Trade CSV not found: {trade_csv_path}")

    trade_df = pd.read_csv(trade_csv_path)
    tariff_df = build_baci_tariff_placeholder(
        trade_df,
        default_mfn=default_mfn,
        default_pref_ecuador=default_pref_ecuador,
    )

    tariff_csv_path.parent.mkdir(parents=True, exist_ok=True)
    tariff_df.to_csv(tariff_csv_path, index=False)

    LOGGER.warning(
        "BACI tariff placeholder created at %s with %s rows. "
        "Note: BACI has no observed tariff rates.",
        tariff_csv_path,
        len(tariff_df),
    )

    return tariff_df
