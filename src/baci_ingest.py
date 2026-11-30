"""BACI ingestion and transformation utilities.

Converts CEPII BACI bilateral flows into the trade table expected by this project:
- reporter_iso3
- partner_iso3
- hs6
- year
- import_value_usd
- export_value_usd
- ecuador_share

BACI reference:
- Variables: t, i, j, k, v, q
- v is reported in thousands of current USD.
"""

from __future__ import annotations

import argparse
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional
from zipfile import ZipFile

import pandas as pd


LOGGER = logging.getLogger(__name__)
DEFAULT_HS6 = ["080390", "080440", "180100", "090111", "100610"]


@dataclass
class BaciConfig:
    baci_root: Path = Path("data/raw/baci")
    hs_revision: int = 17
    years: tuple[int, ...] = (2021, 2022, 2023, 2024)
    hs6_codes: tuple[str, ...] = tuple(DEFAULT_HS6)
    chunksize: int = 1_000_000
    ecuador_iso3: str = "ECU"
    value_unit_output: str = "usd"  # usd | thousand_usd
    only_exporter_code: Optional[str] = None  # p. ej. "218" = Ecuador


@dataclass
class BaciSource:
    year: int
    archive_path: Path
    inner_member: Optional[str] = None


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def _extract_year(name: str) -> Optional[int]:
    m = re.search(r"_Y(\d{4})_", name)
    return int(m.group(1)) if m else None


def _is_trade_file(name: str, hs_revision: int, years_set: set[int]) -> bool:
    rev = f"HS{hs_revision:02d}"
    if rev not in name.upper():
        return False
    year = _extract_year(name)
    if year is None:
        return False
    return year in years_set and name.lower().endswith(".csv")


def discover_baci_sources(baci_root: Path, hs_revision: int, years: Iterable[int]) -> list[BaciSource]:
    years_set = {int(y) for y in years}
    if not baci_root.exists():
        raise FileNotFoundError(f"BACI root does not exist: {baci_root}")

    sources: list[BaciSource] = []

    # CSV files directly in folders
    for p in baci_root.rglob("*.csv"):
        if _is_trade_file(p.name, hs_revision, years_set):
            year = _extract_year(p.name)
            sources.append(BaciSource(year=year, archive_path=p, inner_member=None))

    # CSV files inside zip archives
    for z in baci_root.rglob("*.zip"):
        try:
            with ZipFile(z, "r") as zf:
                for member in zf.namelist():
                    member_name = Path(member).name
                    if _is_trade_file(member_name, hs_revision, years_set):
                        year = _extract_year(member_name)
                        sources.append(BaciSource(year=year, archive_path=z, inner_member=member))
        except Exception as exc:
            LOGGER.warning("Skipping unreadable zip '%s': %s", z, exc)

    # Deduplicate by (year, path, member)
    uniq = {(s.year, str(s.archive_path), s.inner_member): s for s in sources}
    out = list(uniq.values())
    out.sort(key=lambda s: (s.year, str(s.archive_path), s.inner_member or ""))

    return out


def _find_country_metadata_files(baci_root: Path) -> list[Path]:
    candidates = []
    for p in baci_root.rglob("*.csv"):
        if "country" in p.name.lower() and "code" in p.name.lower():
            candidates.append(p)
    return sorted(candidates)


def _normalize_code_series(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip()
    # preserve alpha codes and strip decimal artifacts from numeric codes
    s = s.str.replace(r"\.0$", "", regex=True)
    return s


def _build_country_mapping_from_meta(meta: pd.DataFrame) -> dict[str, str]:
    code_candidates = ["country_code", "code", "id", "country_id", "numeric_code"]
    iso_candidates = [
        "country_iso3",
        "iso3",
        "iso_3digit_alpha",
        "iso_alpha3",
        "iso3_code",
        "country_code_iso3",
        "country_iso_alpha3",
    ]

    cols_lower = {c.lower(): c for c in meta.columns}
    code_col = next((cols_lower[c] for c in code_candidates if c in cols_lower), None)
    iso_col = next((cols_lower[c] for c in iso_candidates if c in cols_lower), None)

    if not code_col or not iso_col:
        return {}

    m = (
        meta[[code_col, iso_col]]
        .dropna()
        .assign(
            _code=lambda d: _normalize_code_series(d[code_col]),
            _iso=lambda d: d[iso_col].astype(str).str.upper().str.strip(),
        )
    )
    m = m[m["_iso"].str.len() == 3]
    return dict(zip(m["_code"], m["_iso"]))


def load_country_code_mapping(baci_root: Path) -> dict[str, str]:
    # First try plain CSV metadata files
    files = _find_country_metadata_files(baci_root)
    for f in files:
        try:
            meta = pd.read_csv(f, dtype=str)
            mapping = _build_country_mapping_from_meta(meta)
            if mapping:
                LOGGER.info("Loaded %s country mappings from %s", len(mapping), f)
                return mapping
        except Exception as exc:
            LOGGER.warning("Could not read country metadata %s: %s", f, exc)

    # Then try country code metadata embedded inside zip archives
    for z in baci_root.rglob("*.zip"):
        try:
            with ZipFile(z, "r") as zf:
                members = [
                    m for m in zf.namelist()
                    if m.lower().endswith(".csv")
                    and "country" in Path(m).name.lower()
                    and "code" in Path(m).name.lower()
                ]
                for member in members:
                    with zf.open(member) as f:
                        meta = pd.read_csv(f, dtype=str)
                    mapping = _build_country_mapping_from_meta(meta)
                    if mapping:
                        LOGGER.info("Loaded %s country mappings from %s::%s", len(mapping), z, member)
                        return mapping
        except Exception as exc:
            LOGGER.warning("Could not inspect zip for country metadata %s: %s", z, exc)

    LOGGER.warning("No usable country mapping found in BACI metadata files")
    return {}


def _read_csv_chunks(path: Path, chunksize: int):
    dtype = {"k": str, "i": str, "j": str}
    return pd.read_csv(path, dtype=dtype, chunksize=chunksize, low_memory=False)


def _read_zip_csv_chunks(zip_path: Path, member: str, chunksize: int):
    dtype = {"k": str, "i": str, "j": str}
    with ZipFile(zip_path, "r") as zf:
        with zf.open(member) as f:
            for chunk in pd.read_csv(f, dtype=dtype, chunksize=chunksize, low_memory=False):
                yield chunk


def _pick_col(df: pd.DataFrame, candidates: Iterable[str]) -> Optional[str]:
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        col = cols_lower.get(cand.lower())
        if col:
            return col
    return None


def _normalize_baci_chunk(chunk: pd.DataFrame, source_year: int) -> pd.DataFrame:
    year_col = _pick_col(chunk, ["t", "year"])
    exp_col = _pick_col(chunk, ["i", "exporter", "exporter_code"])
    imp_col = _pick_col(chunk, ["j", "importer", "importer_code"])
    hs_col = _pick_col(chunk, ["k", "hs6", "product_code", "product"])
    val_col = _pick_col(chunk, ["v", "value", "trade_value"])
    qty_col = _pick_col(chunk, ["q", "quantity"])

    missing = [
        name
        for name, col in {
            "year": year_col,
            "exporter": exp_col,
            "importer": imp_col,
            "hs6": hs_col,
            "value": val_col,
        }.items()
        if col is None
    ]
    if missing:
        raise ValueError(f"Missing BACI columns in chunk: {missing}")

    out = pd.DataFrame(
        {
            "year": chunk[year_col],
            "exporter_code": chunk[exp_col],
            "importer_code": chunk[imp_col],
            "hs6": chunk[hs_col],
            "value_thousand_usd": chunk[val_col],
        }
    )
    # q = cantidad en toneladas métricas (BACI). Se conserva para poder pasar a
    # equivalente primario con los factores de la correspondencia ESPAC-HS6.
    if qty_col is not None:
        out["quantity_tonnes"] = pd.to_numeric(chunk[qty_col], errors="coerce")

    out["year"] = pd.to_numeric(out["year"], errors="coerce").fillna(source_year).astype("Int64")
    out["hs6"] = out["hs6"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)
    out["exporter_code"] = _normalize_code_series(out["exporter_code"])
    out["importer_code"] = _normalize_code_series(out["importer_code"])
    out["value_thousand_usd"] = pd.to_numeric(out["value_thousand_usd"], errors="coerce")

    out = out.dropna(subset=["year", "hs6", "exporter_code", "importer_code", "value_thousand_usd"])
    return out


def load_baci_filtered_flows(config: BaciConfig) -> pd.DataFrame:
    hs6_set = {str(h).zfill(6) for h in config.hs6_codes}
    sources = discover_baci_sources(config.baci_root, config.hs_revision, config.years)

    if not sources:
        raise FileNotFoundError(
            "No BACI trade files found for requested years/revision. "
            f"Root={config.baci_root}, HS={config.hs_revision}, years={list(config.years)}"
        )

    LOGGER.info("Discovered %s BACI trade sources", len(sources))

    frames: list[pd.DataFrame] = []
    for src in sources:
        label = f"{src.archive_path}" + (f"::{src.inner_member}" if src.inner_member else "")
        LOGGER.info("Reading source year=%s file=%s", src.year, label)

        chunk_iter = (
            _read_zip_csv_chunks(src.archive_path, src.inner_member, config.chunksize)
            if src.inner_member
            else _read_csv_chunks(src.archive_path, config.chunksize)
        )

        kept = 0
        for chunk in chunk_iter:
            norm = _normalize_baci_chunk(chunk, source_year=src.year)
            norm = norm[norm["hs6"].isin(hs6_set)]
            if config.only_exporter_code is not None:
                norm = norm[norm["exporter_code"] == config.only_exporter_code]
            if not norm.empty:
                kept += len(norm)
                frames.append(norm)

        LOGGER.info("Filtered rows kept for year=%s: %s", src.year, kept)

    if not frames:
        LOGGER.warning("No BACI rows matched requested HS6 codes")
        return pd.DataFrame(
            columns=["year", "exporter_code", "importer_code", "hs6", "value_thousand_usd"]
        )

    out = pd.concat(frames, ignore_index=True)
    out = out.drop_duplicates(subset=["year", "exporter_code", "importer_code", "hs6"], keep="last")
    return out


def map_country_codes_to_iso3(flows: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    out = flows.copy()

    def is_alpha3(s: pd.Series) -> pd.Series:
        return s.astype(str).str.fullmatch(r"[A-Za-z]{3}")

    exporter_alpha = is_alpha3(out["exporter_code"])
    importer_alpha = is_alpha3(out["importer_code"])

    out["exporter_iso3"] = out["exporter_code"].map(mapping)
    out["importer_iso3"] = out["importer_code"].map(mapping)

    out.loc[exporter_alpha, "exporter_iso3"] = out.loc[exporter_alpha, "exporter_code"].str.upper()
    out.loc[importer_alpha, "importer_iso3"] = out.loc[importer_alpha, "importer_code"].str.upper()

    missing_exp = out["exporter_iso3"].isna().sum()
    missing_imp = out["importer_iso3"].isna().sum()
    if missing_exp or missing_imp:
        LOGGER.warning(
            "Unmapped country codes -> exporters: %s rows, importers: %s rows. "
            "Provide country_codes metadata to improve coverage.",
            int(missing_exp),
            int(missing_imp),
        )

    out = out.dropna(subset=["exporter_iso3", "importer_iso3"]).copy()
    out["exporter_iso3"] = out["exporter_iso3"].str.upper().str.strip()
    out["importer_iso3"] = out["importer_iso3"].str.upper().str.strip()
    return out


def build_trade_table_from_baci(flows: pd.DataFrame, ecuador_iso3: str = "ECU", value_unit_output: str = "usd") -> pd.DataFrame:
    out = flows.copy()

    if value_unit_output not in {"usd", "thousand_usd"}:
        raise ValueError("value_unit_output must be 'usd' or 'thousand_usd'")

    if value_unit_output == "usd":
        out["import_value_usd"] = out["value_thousand_usd"] * 1000.0
    else:
        out["import_value_usd"] = out["value_thousand_usd"]

    total = (
        out.groupby(["year", "importer_iso3", "hs6"], as_index=False)["import_value_usd"]
        .sum()
        .rename(columns={"importer_iso3": "partner_iso3"})
    )

    ecu = (
        out[out["exporter_iso3"].eq(ecuador_iso3)]
        .groupby(["year", "importer_iso3", "hs6"], as_index=False)["import_value_usd"]
        .sum()
        .rename(columns={"importer_iso3": "partner_iso3", "import_value_usd": "imports_from_ecu"})
    )

    trade = total.merge(ecu, on=["year", "partner_iso3", "hs6"], how="left")
    trade["imports_from_ecu"] = trade["imports_from_ecu"].fillna(0.0)

    denom = trade["import_value_usd"].replace(0, pd.NA)
    trade["ecuador_share"] = (trade["imports_from_ecu"] / denom).fillna(0.0)

    trade["reporter_iso3"] = "WLD"
    trade["export_value_usd"] = pd.NA

    trade = trade[
        [
            "reporter_iso3",
            "partner_iso3",
            "hs6",
            "year",
            "import_value_usd",
            "export_value_usd",
            "ecuador_share",
        ]
    ].sort_values(["year", "hs6", "partner_iso3"]).reset_index(drop=True)

    return trade


def save_dataframe(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transform BACI flows into project trade table format.")
    parser.add_argument("--baci-root", type=str, default="data/raw/baci")
    parser.add_argument("--hs-revision", type=int, default=17)
    parser.add_argument("--start-year", type=int, default=2021)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument("--hs6", nargs="+", default=DEFAULT_HS6)
    parser.add_argument(
        "--hs6-desde-correspondencia",
        type=str,
        default=None,
        help="CSV con columna hs6 (p. ej. data/templates/correspondencia_espac_hs6.csv). Reemplaza --hs6.",
    )
    parser.add_argument(
        "--solo-exportador",
        type=str,
        default=None,
        help="Código numérico BACI del exportador a conservar (Ecuador = 218). Reduce el archivo de salida.",
    )
    parser.add_argument(
        "--sin-tabla-trade",
        action="store_true",
        help="No regenera la tabla del modelo (--output-trade). Úsalo con --solo-exportador.",
    )
    parser.add_argument("--chunksize", type=int, default=1_000_000)
    parser.add_argument("--ecuador-iso3", type=str, default="ECU")
    parser.add_argument("--value-unit-output", choices=["usd", "thousand_usd"], default="usd")
    parser.add_argument("--output-trade", type=str, default="data/wits/wits_trade.csv")
    parser.add_argument("--output-flows", type=str, default="data/raw/baci_filtered_flows.csv")
    parser.add_argument("--log-level", type=str, default="INFO")
    return parser.parse_args()


def _hs6_desde_args(args: argparse.Namespace) -> tuple[str, ...]:
    if args.hs6_desde_correspondencia:
        corr = pd.read_csv(args.hs6_desde_correspondencia, dtype=str)
        codes = sorted({c.strip().zfill(6) for c in corr["hs6"].dropna() if c.strip()})
        return tuple(codes)
    return tuple(str(x).zfill(6) for x in args.hs6)


def main() -> None:
    args = parse_args()
    setup_logging(args.log_level)

    years = tuple(range(args.start_year, args.end_year + 1))
    config = BaciConfig(
        baci_root=Path(args.baci_root),
        hs_revision=int(args.hs_revision),
        years=years,
        hs6_codes=_hs6_desde_args(args),
        chunksize=int(args.chunksize),
        ecuador_iso3=args.ecuador_iso3.upper(),
        value_unit_output=args.value_unit_output,
        only_exporter_code=str(args.solo_exportador) if args.solo_exportador else None,
    )

    LOGGER.info(
        "Running BACI ingest | root=%s hs_revision=%s years=%s hs6=%s",
        config.baci_root,
        config.hs_revision,
        list(config.years),
        list(config.hs6_codes),
    )

    flows = load_baci_filtered_flows(config)
    LOGGER.info("Filtered BACI bilateral rows: %s", len(flows))

    mapping = load_country_code_mapping(config.baci_root)
    flows_iso = map_country_codes_to_iso3(flows, mapping)
    LOGGER.info("Rows after ISO3 mapping: %s", len(flows_iso))

    save_dataframe(flows_iso, Path(args.output_flows))
    LOGGER.info("Saved filtered BACI flows -> %s", args.output_flows)

    if args.sin_tabla_trade:
        LOGGER.info("--sin-tabla-trade: no se regenera %s", args.output_trade)
        return

    trade = build_trade_table_from_baci(
        flows_iso,
        ecuador_iso3=config.ecuador_iso3,
        value_unit_output=config.value_unit_output,
    )
    save_dataframe(trade, Path(args.output_trade))
    LOGGER.info("Saved pipeline trade table -> %s | rows=%s", args.output_trade, len(trade))

    LOGGER.info(
        "Unit note: BACI 'v' is in thousands of current USD. Output import_value_usd is in %s.",
        "USD" if config.value_unit_output == "usd" else "thousand USD",
    )


if __name__ == "__main__":
    main()
