"""UN Comtrade downloader for agroexport market intelligence.

This module downloads trade data from official Comtrade API endpoints:
- Authenticated: https://comtradeapi.un.org/data/v1/get/{typeCode}/{freqCode}/{clCode}
- Public preview: https://comtradeapi.un.org/public/v1/preview/{typeCode}/{freqCode}/{clCode}

Designed for:
- Multi-HS6 downloads
- Multi-year downloads
- All reporters / partners
- Robust API handling (rate limits, retries, pagination)
- Output dataset ready for analysis
"""

from __future__ import annotations

import argparse
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd
import requests


BASE_URL_AUTH = "https://comtradeapi.un.org/data/v1/get"
BASE_URL_PUBLIC = "https://comtradeapi.un.org/public/v1/preview"
DEFAULT_HS6 = ["080390", "080440", "180100", "090111", "100610"]
DEFAULT_OUTPUT = Path("data/raw/comtrade_trade.csv")


@dataclass
class ComtradeConfig:
    type_code: str = "C"  # Goods
    freq_code: str = "A"  # Annual
    cl_code: str = "HS"
    flow_code: str = "M"  # Imports
    reporter_code: str = "0"
    partner_code: Optional[str] = None
    fmt: str = "JSON"
    max_records: int = 50000
    include_desc: Optional[bool] = None
    timeout_seconds: int = 60
    sleep_seconds: float = 0.4
    max_retries: int = 5
    backoff_base_seconds: float = 1.0
    subscription_key: Optional[str] = None


class ComtradeDownloader:
    def __init__(self, config: Optional[ComtradeConfig] = None, logger: Optional[logging.Logger] = None):
        self.config = config or ComtradeConfig()
        self.logger = logger or logging.getLogger(__name__)
        self.session = requests.Session()

    @property
    def endpoint(self) -> str:
        c = self.config
        key = c.subscription_key or os.getenv("COMTRADE_API_KEY")
        base = BASE_URL_AUTH if key else BASE_URL_PUBLIC
        return f"{base}/{c.type_code}/{c.freq_code}/{c.cl_code}"

    def _request_page(self, period: int, hs6: str, offset: int) -> requests.Response:
        c = self.config
        key = c.subscription_key or os.getenv("COMTRADE_API_KEY")
        effective_max_records = c.max_records
        if not key:
            if effective_max_records > 500:
                self.logger.warning("Public preview mode caps maxRecords at 500. Adjusting from %s to 500.", effective_max_records)
            effective_max_records = min(effective_max_records, 500)

        params = {
            "period": str(period),
            "cmdCode": str(hs6),
            "flowCode": c.flow_code,
            "reportercode": c.reporter_code,
            "partnerCode": c.partner_code,
            "format": c.fmt,
            "maxRecords": effective_max_records,
            "offset": offset,
            "includeDesc": c.include_desc,
            "breakdownMode": None,
            "aggregateBy": None,
        }

        if key:
            # Official Comtrade API supports subscription-key in query string.
            params["subscription-key"] = key

        # Drop null query params for compatibility with preview endpoint.
        params = {k: v for k, v in params.items() if v is not None}

        last_err: Optional[Exception] = None
        for attempt in range(1, c.max_retries + 1):
            try:
                resp = self.session.get(self.endpoint, params=params, timeout=c.timeout_seconds)

                # Retryable statuses
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = c.backoff_base_seconds * (2 ** (attempt - 1))
                    self.logger.warning(
                        "Retryable status=%s period=%s hs6=%s offset=%s attempt=%s/%s wait=%.1fs",
                        resp.status_code,
                        period,
                        hs6,
                        offset,
                        attempt,
                        c.max_retries,
                        wait,
                    )
                    time.sleep(wait)
                    continue

                resp.raise_for_status()
                return resp

            except requests.RequestException as exc:
                last_err = exc
                wait = c.backoff_base_seconds * (2 ** (attempt - 1))
                self.logger.warning(
                    "Request error period=%s hs6=%s offset=%s attempt=%s/%s err=%s wait=%.1fs",
                    period,
                    hs6,
                    offset,
                    attempt,
                    c.max_retries,
                    exc,
                    wait,
                )
                time.sleep(wait)

        raise RuntimeError(
            f"Failed request after {c.max_retries} retries. period={period}, hs6={hs6}, offset={offset}, err={last_err}"
        )

    @staticmethod
    def _extract_records_from_json(payload: dict) -> list[dict]:
        if isinstance(payload, dict):
            for key in ("data", "dataset", "results", "items"):
                value = payload.get(key)
                if isinstance(value, list):
                    return value
        if isinstance(payload, list):
            return payload
        return []

    def fetch_one_year_hs6(self, period: int, hs6: str) -> pd.DataFrame:
        """Fetch all paginated rows for one (year, hs6)."""
        c = self.config
        offset = 0
        pages: list[pd.DataFrame] = []

        self.logger.info("Downloading year=%s hs6=%s", period, hs6)

        while True:
            response = self._request_page(period=period, hs6=hs6, offset=offset)

            if c.fmt.lower() == "csv":
                page_df = pd.read_csv(pd.io.common.StringIO(response.text))
            else:
                payload = response.json()
                records = self._extract_records_from_json(payload)
                page_df = pd.DataFrame(records)

            n_rows = len(page_df)
            self.logger.info("Received page year=%s hs6=%s offset=%s rows=%s", period, hs6, offset, n_rows)

            if n_rows == 0:
                break

            pages.append(page_df)

            if n_rows < c.max_records:
                break

            offset += c.max_records
            time.sleep(c.sleep_seconds)

        if not pages:
            return pd.DataFrame()

        out = pd.concat(pages, ignore_index=True)
        out["requested_year"] = int(period)
        out["requested_hs6"] = str(hs6).zfill(6)
        return out

    @staticmethod
    def _pick_col(df: pd.DataFrame, candidates: Iterable[str]) -> Optional[str]:
        cols_lower = {c.lower(): c for c in df.columns}
        for cand in candidates:
            c = cols_lower.get(cand.lower())
            if c:
                return c
        return None

    def clean_trade_columns(self, raw_df: pd.DataFrame) -> pd.DataFrame:
        """Normalize Comtrade response to required columns.

        Returns at least:
        - year
        - reporter_iso3
        - partner_iso3
        - hs6
        - import_value_usd
        """
        if raw_df.empty:
            return pd.DataFrame(columns=["year", "reporter_iso3", "partner_iso3", "hs6", "import_value_usd"])

        year_col = self._pick_col(raw_df, ["period", "refYear", "year", "requested_year"])
        reporter_iso_col = self._pick_col(raw_df, ["reporterISO", "reporterIso", "rt3ISO", "reporterCodeIsoAlpha3"])
        partner_iso_col = self._pick_col(raw_df, ["partnerISO", "partnerIso", "pt3ISO", "partnerCodeIsoAlpha3"])
        hs_col = self._pick_col(raw_df, ["cmdCode", "cmdcode", "productCode", "classificationCode", "requested_hs6"])
        value_col = self._pick_col(raw_df, ["primaryValue", "tradeValue", "TradeValue", "fobvalue", "cifvalue"])

        df = pd.DataFrame()
        df["year"] = raw_df[year_col] if year_col else raw_df.get("requested_year")
        df["reporter_iso3"] = raw_df[reporter_iso_col] if reporter_iso_col else None
        df["partner_iso3"] = raw_df[partner_iso_col] if partner_iso_col else None
        df["hs6"] = raw_df[hs_col] if hs_col else raw_df.get("requested_hs6")
        df["import_value_usd"] = raw_df[value_col] if value_col else None

        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
        df["hs6"] = df["hs6"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(6)
        df["reporter_iso3"] = df["reporter_iso3"].astype(str).str.upper().str.strip()
        df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
        df["import_value_usd"] = pd.to_numeric(df["import_value_usd"], errors="coerce")

        df = df.dropna(subset=["year", "hs6", "import_value_usd"]).copy()

        invalid_iso = {"", "NAN", "NULL", "ALL", "WLD"}
        df = df[~df["reporter_iso3"].isin(invalid_iso)]
        df = df[~df["partner_iso3"].isin(invalid_iso)]

        return df.reset_index(drop=True)

    def download_trade(self, years: Iterable[int], hs6_codes: Iterable[str]) -> pd.DataFrame:
        all_frames: list[pd.DataFrame] = []
        years = list(years)
        hs6_codes = [str(x).zfill(6) for x in hs6_codes]

        key = self.config.subscription_key or os.getenv("COMTRADE_API_KEY")
        if not key:
            self.logger.warning(
                "No COMTRADE API key detected. Using public preview endpoint which can limit returned records."
            )

        self.logger.info("Starting Comtrade download years=%s hs6_count=%s", years, len(hs6_codes))

        for year in years:
            for hs6 in hs6_codes:
                try:
                    raw = self.fetch_one_year_hs6(period=int(year), hs6=hs6)
                    if raw.empty:
                        self.logger.warning("No data for year=%s hs6=%s", year, hs6)
                        continue
                    clean = self.clean_trade_columns(raw)
                    clean["hs6"] = hs6
                    clean["year"] = int(year)
                    all_frames.append(clean)
                    self.logger.info("Appended year=%s hs6=%s rows=%s", year, hs6, len(clean))
                except Exception as exc:
                    self.logger.exception("Failed year=%s hs6=%s: %s", year, hs6, exc)

        if not all_frames:
            self.logger.warning("No rows downloaded from Comtrade.")
            return pd.DataFrame(columns=["year", "reporter_iso3", "partner_iso3", "hs6", "import_value_usd"])

        out = pd.concat(all_frames, ignore_index=True)
        out = out.drop_duplicates(subset=["year", "reporter_iso3", "partner_iso3", "hs6"], keep="last")
        out = out.sort_values(["year", "hs6", "reporter_iso3", "partner_iso3"]).reset_index(drop=True)
        return out

    @staticmethod
    def build_pipeline_trade_view(comtrade_df: pd.DataFrame, ecuador_iso3: str = "ECU") -> pd.DataFrame:
        """Create trade view compatible with current pipeline expectations."""
        if comtrade_df.empty:
            return pd.DataFrame(
                columns=[
                    "reporter_iso3",
                    "partner_iso3",
                    "hs6",
                    "year",
                    "import_value_usd",
                    "export_value_usd",
                    "ecuador_share",
                ]
            )

        total = (
            comtrade_df.groupby(["year", "reporter_iso3", "hs6"], as_index=False)["import_value_usd"]
            .sum()
            .rename(columns={"reporter_iso3": "partner_iso3"})
        )

        ecu = (
            comtrade_df[comtrade_df["partner_iso3"] == ecuador_iso3]
            .groupby(["year", "reporter_iso3", "hs6"], as_index=False)["import_value_usd"]
            .sum()
            .rename(columns={"reporter_iso3": "partner_iso3", "import_value_usd": "imports_from_ecu"})
        )

        out = total.merge(ecu, on=["year", "partner_iso3", "hs6"], how="left")
        out["imports_from_ecu"] = out["imports_from_ecu"].fillna(0.0)
        out["ecuador_share"] = out["imports_from_ecu"] / out["import_value_usd"].replace(0, pd.NA)
        out["ecuador_share"] = out["ecuador_share"].fillna(0.0)
        out["reporter_iso3"] = "WLD"
        out["export_value_usd"] = pd.NA

        out = out[[
            "reporter_iso3",
            "partner_iso3",
            "hs6",
            "year",
            "import_value_usd",
            "export_value_usd",
            "ecuador_share",
        ]]

        return out.sort_values(["year", "hs6", "partner_iso3"]).reset_index(drop=True)


def save_dataframe(df: pd.DataFrame, output_path: Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)


def build_year_range(start_year: int, end_year: int) -> list[int]:
    if end_year < start_year:
        raise ValueError("end_year must be >= start_year")
    return list(range(start_year, end_year + 1))


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download UN Comtrade trade data for multiple HS6/year combinations.")
    parser.add_argument("--start-year", type=int, default=2015)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument("--hs6", nargs="+", default=DEFAULT_HS6)
    parser.add_argument("--output", type=str, default=str(DEFAULT_OUTPUT))
    parser.add_argument("--api-key", type=str, default=os.getenv("COMTRADE_API_KEY"))
    parser.add_argument("--max-records", type=int, default=50000)
    parser.add_argument("--sleep-seconds", type=float, default=0.4)
    parser.add_argument("--log-level", type=str, default="INFO")
    parser.add_argument("--save-pipeline-view", action="store_true")
    parser.add_argument("--pipeline-output", type=str, default="data/wits/wits_trade.csv")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    setup_logging(args.log_level)
    logger = logging.getLogger("comtrade_downloader")

    years = build_year_range(args.start_year, args.end_year)

    cfg = ComtradeConfig(
        subscription_key=args.api_key,
        max_records=args.max_records,
        sleep_seconds=args.sleep_seconds,
        fmt="json",
    )

    downloader = ComtradeDownloader(config=cfg, logger=logger)
    trade_df = downloader.download_trade(years=years, hs6_codes=args.hs6)

    output_path = Path(args.output)
    save_dataframe(trade_df, output_path)
    logger.info("Saved raw Comtrade dataset -> %s | rows=%s", output_path, len(trade_df))

    if args.save_pipeline_view:
        pipe_df = downloader.build_pipeline_trade_view(trade_df)
        pipe_path = Path(args.pipeline_output)
        save_dataframe(pipe_df, pipe_path)
        logger.info("Saved pipeline trade view -> %s | rows=%s", pipe_path, len(pipe_df))


if __name__ == "__main__":
    main()


