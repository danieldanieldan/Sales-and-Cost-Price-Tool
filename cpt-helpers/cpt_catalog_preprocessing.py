"""Catalog preprocessing for the Cost Price Tool (CPT).

- Renames incoming supplier/catalog columns to legacy names expected downstream.
- Normalizes CAGE codes, validity dates, and lead time fields.
- Extracts numeric parts from MOQ/SPQ/MOV and LT fields into *_processed columns.
"""

from __future__ import annotations

from datetime import date
from typing import Dict

import numpy as np
import pandas as pd

from utils.cpt_utils import check_null_like


# ---------------------------------------------------------------------------

def catalog_preprocessing(df_raw_catalog: pd.DataFrame) -> pd.DataFrame:
    """Normalize and clean raw catalog data prior to joining/processing.

    Steps:
      1) Rename incoming columns to legacy field names used by CPT.
      2) Truncate CAGE to 5 chars when present.
      3) Parse `sup_valid_from` / `sup_valid_to` using common formats.
      4) Create processed LT/quantity fields containing only digits.
      5) Preserve original string values when parsing fails.

    Args:
        df_raw_catalog: Raw catalog DataFrame.

    Returns:
        Cleaned DataFrame with *_processed columns added.
    """
    df = df_raw_catalog.copy()

    # 1) Rename to legacy names (only those present are renamed)
    rename_map: Dict[str, str] = {
        "Supplier_PN": "sup_pn",
        "Macro_PN": "macro_pn",
        "Price": "sup_price",
        "Currency": "sup_curr",
        "Cage_Code": "sup_cage",
        "LT_Weeks": "sup_LT_WKs",
        "LT_Bus_Days": "sup_LT_BDs",
        "LT_Cal_Days": "sup_LT_CDs",
        "Description": "sup_descr",
        "Valid_From": "sup_valid_from",
        "Valid_To": "sup_valid_to",
        "MOQ": "sup_MOQ",
        "SPQ": "sup_SPQ",
        "MOV": "sup_MOV",
        "UoM": "sup_UoM",
    }
    df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns}, inplace=True)

    # Ensure presence (as strings) for date fields even if missing
    for col in ("sup_valid_from", "sup_valid_to"):
        if col in df.columns:
            df[col] = df[col].astype(str)

    # 2) Normalize CAGE (first 5 chars when non-null-like)
    if "sup_cage" in df.columns:
        df["sup_cage"] = np.where(
            ~check_null_like(df["sup_cage"]),
            df["sup_cage"].astype(str).str[:5],
            "",
        )

    # Prepare processed columns as strings
    for col in ("sup_LT_CDs", "sup_LT_BDs", "sup_LT_WKs", "sup_MOQ", "sup_SPQ", "sup_MOV"):
        if col in df.columns:
            df[col] = df[col].astype(str)

    df["sup_LT_CDs_processed"] = df.get("sup_LT_CDs", pd.Series("", index=df.index)).astype(str)
    df["sup_LT_BDs_processed"] = df.get("sup_LT_BDs", pd.Series("", index=df.index)).astype(str)
    df["sup_LT_WKs_processed"] = df.get("sup_LT_WKs", pd.Series("", index=df.index)).astype(str)

    df["sup_MOQ"] = df.get("sup_MOQ", pd.Series("", index=df.index)).astype(str)
    df["sup_SPQ"] = df.get("sup_SPQ", pd.Series("", index=df.index)).astype(str)
    df["sup_MOV"] = df.get("sup_MOV", pd.Series("", index=df.index)).astype(str)

    df["sup_valid_from_processed"] = df.get("sup_valid_from", pd.Series("", index=df.index)).astype(str)
    df["sup_valid_to_processed"] = df.get("sup_valid_to", pd.Series("", index=df.index)).astype(str)

    # 3) Parse common date formats for validity and LT (calendar days)
    date_patterns = {
        r"\d{1,2}/\d{1,2}/\d{4}": "%d/%m/%Y",
        r"\d{1,2}-\d{1,2}-\d{4}": "%d-%m-%Y",
        r"\d{4}/\d{1,2}/\d{1,2}": "%Y/%m/%d",
        r"\d{4}-\d{1,2}-\d{1,2}": "%Y-%m-%d",
    }

    for pattern, fmt in date_patterns.items():
        # valid_from
        if "sup_valid_from" in df.columns:
            mask_from = df["sup_valid_from"].astype(str).str.match(pattern)
            df.loc[mask_from, "sup_valid_from_processed"] = pd.to_datetime(
                df.loc[mask_from, "sup_valid_from"], format=fmt, errors="coerce"
            ).dt.date

        # valid_to
        if "sup_valid_to" in df.columns:
            mask_to = df["sup_valid_to"].astype(str).str.match(pattern)
            df.loc[mask_to, "sup_valid_to_processed"] = pd.to_datetime(
                df.loc[mask_to, "sup_valid_to"], format=fmt, errors="coerce"
            ).dt.date

        # LT in calendar days: interpret date-like entries as a date, then compute delta from today
        if "sup_LT_CDs" in df.columns:
            mask_ltc = df["sup_LT_CDs"].astype(str).str.match(pattern)
            parsed = pd.to_datetime(df.loc[mask_ltc, "sup_LT_CDs"], format=fmt, errors="coerce").dt.date
            df.loc[mask_ltc, "sup_LT_CDs_processed"] = (parsed - date.today())

    # Fallbacks: if parsing yielded NA, keep original strings
    if "sup_valid_from_processed" in df.columns:
        unmatched_from = pd.isna(df["sup_valid_from_processed"])
        df.loc[unmatched_from, "sup_valid_from_processed"] = df.loc[unmatched_from, "sup_valid_from"]

    if "sup_valid_to_processed" in df.columns:
        unmatched_to = pd.isna(df["sup_valid_to_processed"])
        df.loc[unmatched_to, "sup_valid_to_processed"] = df.loc[unmatched_to, "sup_valid_to"]

    if "sup_LT_CDs_processed" in df.columns:
        unmatched_ltc = pd.isna(df["sup_LT_CDs_processed"])
        df.loc[unmatched_ltc, "sup_LT_CDs_processed"] = df.loc[unmatched_ltc, "sup_LT_CDs"]

    # 4) Extract digits from LT / MOQ / SPQ / MOV into processed fields
    # NOTE: Fixes a bug where BD digits were extracted from CD values.
    digit = r"(\d+)"
    if "sup_LT_CDs_processed" in df.columns:
        df["sup_LT_CDs_processed"] = df["sup_LT_CDs_processed"].astype(str).str.extract(digit, expand=False)
    if "sup_LT_BDs_processed" in df.columns:
        df["sup_LT_BDs_processed"] = df["sup_LT_BDs_processed"].astype(str).str.extract(digit, expand=False)
    if "sup_LT_WKs_processed" in df.columns:
        df["sup_LT_WKs_processed"] = df["sup_LT_WKs_processed"].astype(str).str.extract(digit, expand=False)
    if "sup_MOQ" in df.columns:
        df["sup_MOQ"] = df["sup_MOQ"].astype(str).str.extract(digit, expand=False)
    if "sup_SPQ" in df.columns:
        df["sup_SPQ"] = df["sup_SPQ"].astype(str).str.extract(digit, expand=False)
    if "sup_MOV" in df.columns:
        df["sup_MOV"] = df["sup_MOV"].astype(str).str.extract(digit, expand=False)

    return df
