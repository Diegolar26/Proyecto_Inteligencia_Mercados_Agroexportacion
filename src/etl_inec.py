import re
from pathlib import Path
from typing import Iterable, List

import numpy as np
import pandas as pd


def parse_number(value):
    """Parse mixed numeric formats such as 1.234.567 and 1,234,567."""
    if pd.isna(value):
        return np.nan

    text = str(value).strip().replace(" ", "")
    if text in {"", "-", "--", "..."}:
        return np.nan

    text = re.sub(r"[^0-9,\.\-]", "", text)
    if text == "":
        return np.nan

    if "," in text and "." in text:
        decimal_sep = "," if text.rfind(",") > text.rfind(".") else "."
        thousand_sep = "." if decimal_sep == "," else ","
        text = text.replace(thousand_sep, "").replace(decimal_sep, ".")
    elif "," in text:
        if re.search(r",\d{3}$", text):
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
    elif "." in text:
        if re.search(r"\.\d{3}$", text):
            text = text.replace(".", "")

    try:
        return float(text)
    except ValueError:
        return np.nan


def _detect_header_row(df: pd.DataFrame, marker: str) -> int:
    mask = df[0].fillna("").astype(str).str.upper().str.contains(marker.upper(), na=False)
    matches = df.index[mask]
    if len(matches) == 0:
        raise ValueError(f"Could not detect header marker '{marker}'")
    return int(matches[0])


def _read_raw_csv(path: Path) -> pd.DataFrame:
    for enc in ("latin-1", "utf-8", "cp1252"):
        try:
            raw = pd.read_csv(path, sep=";", header=None, dtype=str, encoding=enc, engine="python")
            raw = raw.replace(r"^\s*$", np.nan, regex=True)
            return raw
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Unable to decode file: {path}")


def list_table_files(base_dir: Path, table_prefixes: Iterable[str]) -> List[Path]:
    table_prefixes = tuple(p.upper() for p in table_prefixes)
    return [
        p
        for p in base_dir.rglob("*.csv")
        if p.name.upper().startswith(table_prefixes)
    ]


def read_t2_or_t6(path: Path, year: int) -> pd.DataFrame:
    raw = _read_raw_csv(path)
    name = path.name.upper()

    if name.startswith("T2."):
        marker = "CULTIVOS PERMANENTES"
        cols = {
            0: "producto",
            1: "sistema",
            2: "sup_plantada_ha",
            3: "sup_edad_productiva_ha",
            4: "sup_cosechada_ha",
            5: "produccion_tm",
            6: "ventas_tm",
        }
    elif name.startswith("T6."):
        marker = "CULTIVOS TRANSITORIOS"
        cols = {
            0: "producto",
            1: "sistema",
            2: "sup_sembrada_ha",
            3: "sup_cosechada_ha",
            4: "produccion_tm",
            5: "ventas_tm",
        }
    else:
        raise ValueError(f"Unsupported table for this parser: {path.name}")

    header_row = _detect_header_row(raw, marker)
    data = raw.iloc[header_row + 2 :].copy()

    data[0] = data[0].ffill()
    data = data[~data[0].fillna("").str.upper().str.contains("TOTAL NACIONAL", na=False)]
    data = data[data[0].notna()]

    max_col = max(cols)
    data = data.iloc[:, : max_col + 1]
    data = data.rename(columns=cols)
    data = data[list(cols.values())].copy()

    data["producto"] = data["producto"].astype(str).str.strip().str.upper()
    data["sistema"] = data["sistema"].astype(str).str.strip().str.upper()
    data["sistema"] = data["sistema"].replace({"": np.nan})

    for c in data.columns:
        if c not in {"producto", "sistema"}:
            data[c] = data[c].map(parse_number)

    data["table_id"] = "T2" if name.startswith("T2.") else "T6"
    data["year"] = year

    # Keep only rows that represent product records and have meaningful values
    value_cols = [c for c in data.columns if c.endswith("_ha") or c.endswith("_tm")]
    data = data[data[value_cols].notna().any(axis=1)]

    return data.reset_index(drop=True)


def load_supply_tables(inec_dirs: dict, table_prefixes=("T2.", "T6.")) -> pd.DataFrame:
    frames = []
    for year, base in inec_dirs.items():
        files = list_table_files(Path(base), table_prefixes)
        for fp in files:
            try:
                frames.append(read_t2_or_t6(fp, year))
            except Exception as exc:
                print(f"[WARN] Skipping {fp.name}: {exc}")

    if not frames:
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    out["producto_key"] = (
        out["producto"]
        .str.normalize("NFKD")
        .str.encode("ascii", errors="ignore")
        .str.decode("ascii")
        .str.replace(r"[^A-Z0-9]+", "_", regex=True)
        .str.strip("_")
    )
    return out


def save_dataframe(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
