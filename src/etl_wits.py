from pathlib import Path

import pandas as pd


def _assert_required_columns(df: pd.DataFrame, required_cols: list, dataset_name: str) -> None:
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"{dataset_name} is missing columns: {missing}")


def load_wits_trade(path: Path, required_cols: list) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError(f"WITS trade file not found: {path}")

    df = pd.read_csv(path)
    _assert_required_columns(df, required_cols, "wits_trade")

    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["year"] = pd.to_numeric(df["year"], errors="coerce")

    numeric_cols = ["import_value_usd", "export_value_usd", "ecuador_share"]
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    return df


def load_wits_tariff(path: Path, required_cols: list) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError(f"WITS tariff file not found: {path}")

    df = pd.read_csv(path)
    _assert_required_columns(df, required_cols, "wits_tariff")

    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["year"] = pd.to_numeric(df["year"], errors="coerce")

    for c in ["tariff_mfn", "tariff_pref_ecuador"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    return df


def load_crosswalk(path: Path) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError(f"Crosswalk file not found: {path}")

    df = pd.read_csv(path)
    required = ["producto_key", "hs6", "producto_nombre", "categoria"]
    _assert_required_columns(df, required, "crosswalk_producto_inec_hs6")

    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["producto_key"] = df["producto_key"].astype(str).str.upper()
    return df
