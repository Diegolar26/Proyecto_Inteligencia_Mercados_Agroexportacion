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


# Crecimiento a 3 anios: solo se calcula cuando el mercado ya tenia un tamano
# minimo en el anio base. Con bases muy pequenas (p. ej. Sri Lanka cacao: 6 USD
# en 2021 -> 113.613 USD en 2024) el porcentaje explota (x18.934) y distorsiona
# el ranking. Luego se recorta a los percentiles 1-99 (winsorizacion).
GROWTH_MIN_BASE_USD = 100_000
GROWTH_WINSOR_QUANTILES = (0.01, 0.99)


def winsorize(series: pd.Series, lower_q: float, upper_q: float) -> pd.Series:
    valid = series.dropna()
    if valid.empty:
        return series
    lo, hi = valid.quantile(lower_q), valid.quantile(upper_q)
    return series.clip(lower=lo, upper=hi)


def compute_robust_growth(
    df: pd.DataFrame,
    periods: int = 3,
    min_base_usd: float = GROWTH_MIN_BASE_USD,
    quantiles: tuple = GROWTH_WINSOR_QUANTILES,
) -> pd.Series:
    """pct_change por (pais, HS6) con base minima y winsorizacion.

    Requiere que df este ordenado por partner_iso3, hs6, year.
    """
    grouped = df.groupby(["partner_iso3", "hs6"], dropna=False)["import_value_usd"]
    base_value = grouped.shift(periods)
    growth = df["import_value_usd"] / base_value - 1
    growth = growth.where(base_value >= min_base_usd)
    growth = growth.replace([np.inf, -np.inf], np.nan)
    return winsorize(growth, *quantiles)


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
    df["import_growth_3y"] = compute_robust_growth(df)

    df["presence_gap"] = 1 - df["ecuador_share"].fillna(0)
    df["tariff_advantage"] = df["tariff_mfn"] - df["tariff_pref_ecuador"]
    df["demand_supply_gap"] = df["import_value_usd"] - df["oferta_ec_tm"].fillna(0)

    hhi = compute_hhi(trade_df)
    df = df.merge(hhi, on=["hs6", "year"], how="left")

    return df


def add_competitiveness_index(df: pd.DataFrame) -> pd.DataFrame:
    """Score de oportunidad con z-scores calculados dentro de cada HS6.

    Antes los z-scores mezclaban los 5 productos, por lo que el producto con
    mercados mas grandes (cafe en EE.UU.) dominaba el ranking solo por escala.
    Al estandarizar dentro de cada HS6 se compara cada mercado contra los
    demas mercados del mismo producto.
    """
    out = df.copy()
    # El crecimiento es muy asimetrico (colas largas aun despues de winsorizar),
    # por eso se estandariza en escala log(1 + g).
    transformed = {"import_growth_3y": np.log1p(out["import_growth_3y"])}
    for col in ["import_value_usd", "import_growth_3y", "presence_gap", "tariff_advantage", "oferta_ec_tm"]:
        values = transformed.get(col, out[col])
        grouped = values.groupby(out["hs6"], dropna=False)
        mu = grouped.transform(lambda s: s.mean(skipna=True))
        sigma = grouped.transform(lambda s: s.std(skipna=True)).fillna(0)
        z = ((values - mu) / (sigma + 1e-9)).where(sigma > 0, 0.0)
        out[f"z_{col}"] = z.where(values.notna())

    out["opportunity_score"] = (
        0.30 * out["z_import_value_usd"].fillna(0)
        + 0.25 * out["z_import_growth_3y"].fillna(0)
        + 0.20 * out["z_presence_gap"].fillna(0)
        + 0.15 * out["z_tariff_advantage"].fillna(0)
        + 0.10 * out["z_oferta_ec_tm"].fillna(0)
    )
    return out
