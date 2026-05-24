import numpy as np
import pandas as pd


def build_supply_hs_dataset(supply_df: pd.DataFrame, crosswalk_df: pd.DataFrame) -> pd.DataFrame:
    merged = supply_df.merge(crosswalk_df[["producto_key", "hs6", "categoria"]], on="producto_key", how="left")

    value_cols = [c for c in merged.columns if c.endswith("_ha") or c.endswith("_tm")]
    agg = (
        merged.groupby(["year", "hs6", "categoria"], dropna=False)[value_cols]
        .sum(min_count=1)
        .reset_index()
    )
    return agg


def compute_hhi(trade_df: pd.DataFrame) -> pd.DataFrame:
    base = trade_df.copy()
    base = base[base["reporter_iso3"].str.upper() == "WLD"].copy()
    base["import_share"] = base.groupby(["hs6", "year"])["import_value_usd"].transform(
        lambda s: np.where(s.sum() > 0, s / s.sum(), np.nan)
    )
    hhi = (
        base.groupby(["hs6", "year"], dropna=False)["import_share"]
        .apply(lambda s: np.nansum(np.square(s)))
        .reset_index(name="hhi_importadores_hs6")
    )
    return hhi


def build_analytic_dataset(
    trade_df: pd.DataFrame,
    tariff_df: pd.DataFrame,
    supply_hs_df: pd.DataFrame,
) -> pd.DataFrame:
    df = trade_df.merge(
        tariff_df,
        on=["partner_iso3", "hs6", "year"],
        how="left",
    )

    supply_for_merge = supply_hs_df.groupby(["year", "hs6"], dropna=False)[[c for c in supply_hs_df.columns if c.endswith("_tm")]].sum().reset_index()
    supply_for_merge = supply_for_merge.rename(columns={"year": "year", "produccion_tm": "oferta_ec_tm"})
    if "oferta_ec_tm" not in supply_for_merge.columns:
        supply_for_merge["oferta_ec_tm"] = np.nan

    df = df.merge(supply_for_merge[["year", "hs6", "oferta_ec_tm"]], on=["year", "hs6"], how="left")

    df = df.sort_values(["partner_iso3", "hs6", "year"]).reset_index(drop=True)
    df["import_growth_3y"] = (
        df.groupby(["partner_iso3", "hs6"], dropna=False)["import_value_usd"]
        .pct_change(periods=3)
    )

    df["presence_gap"] = 1 - df["ecuador_share"].fillna(0)
    df["tariff_advantage"] = df["tariff_mfn"] - df["tariff_pref_ecuador"]
    df["demand_supply_gap"] = df["import_value_usd"] - df["oferta_ec_tm"].fillna(0)

    hhi = compute_hhi(trade_df)
    df = df.merge(hhi, on=["hs6", "year"], how="left")

    return df


def add_competitiveness_index(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ["import_value_usd", "import_growth_3y", "presence_gap", "tariff_advantage", "oferta_ec_tm"]:
        mu = out[col].mean(skipna=True)
        sigma = out[col].std(skipna=True)
        out[f"z_{col}"] = (out[col] - mu) / (sigma + 1e-9)

    out["opportunity_score"] = (
        0.30 * out["z_import_value_usd"].fillna(0)
        + 0.25 * out["z_import_growth_3y"].fillna(0)
        + 0.20 * out["z_presence_gap"].fillna(0)
        + 0.15 * out["z_tariff_advantage"].fillna(0)
        + 0.10 * out["z_oferta_ec_tm"].fillna(0)
    )
    return out
