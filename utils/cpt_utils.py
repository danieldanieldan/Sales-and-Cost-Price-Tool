"""Utility helpers for the Cost Price Tool (CPT).

This module centralizes parsing, normalization, joins with Skywise data,
light validation, and a few convenience helpers used by callbacks.
"""

from __future__ import annotations

import base64
import io
import re
from typing import Any, Dict, List, Tuple

import pandas as pd

from constants.cpt_constants import columns_to_keep_cpt
from data_sources import load_cpt_prod


# ---------------------------------------------------------------------------
# File parsing
# ---------------------------------------------------------------------------

def parse_data(contents: str, filename: str, sheet_name: str | None = None) -> pd.DataFrame:
    """Parse an uploaded CSV/XLS(X) data URL into a pandas DataFrame.

    Args:
        contents: Dash upload contents (data URL: "data:...;base64,<payload>").
        filename: Original filename; used to infer file type.
        sheet_name: Optional Excel sheet name to load.

    Returns:
        A pandas DataFrame.

    Raises:
        ValueError: If contents is malformed, filetype unsupported, or payload invalid.
    """
    if not contents or "," not in contents:
        raise ValueError("Invalid contents format (expected data URL).")

    _content_type, content_b64 = contents.split(",", 1)
    try:
        decoded = base64.b64decode(content_b64)
    except Exception as exc:
        raise ValueError("Uploaded content is not valid base64.") from exc

    file_io = io.BytesIO(decoded)
    lower_name = (filename or "").lower()

    if lower_name.endswith(".csv"):
        return pd.read_csv(file_io)
    if lower_name.endswith((".xls", ".xlsx", ".xlsm")):
        return pd.read_excel(file_io, sheet_name=sheet_name)

    raise ValueError("Unsupported file type. Please upload a CSV or Excel file.")


# ---------------------------------------------------------------------------
# Price breaks shaping
# ---------------------------------------------------------------------------

def price_breaker(df: pd.DataFrame) -> pd.DataFrame:
    """Transform wide price/scale columns into a long (SKU, Scale, Price) table.

    Expects columns like: Scale1, Scale2, ..., and Price1, Price2, ... paired.

    Args:
        df: Source DataFrame that includes 'SKU' and matching Scale*/Price* columns.

    Returns:
        DataFrame with columns: ['SKU', 'Scale_Price_Breaker', 'Price_Price_Breaker'].

    Raises:
        ValueError: If Scale* and Price* column counts do not match.
    """
    scale_columns = sorted([c for c in df.columns if str(c).startswith("Scale")])
    price_columns = sorted([c for c in df.columns if str(c).startswith("Price")])

    if len(scale_columns) != len(price_columns):
        raise ValueError("Mismatch between Scale* and Price* columns.")

    # Melt to long format
    df_scales = df[["SKU"] + scale_columns].melt(
        id_vars="SKU", var_name="Scale_Col", value_name="Scale"
    )
    df_prices = df[["SKU"] + price_columns].melt(
        id_vars="SKU", var_name="Price_Col", value_name="Price"
    )

    # Combine and clean
    long_df = pd.concat([df_scales[["SKU", "Scale"]], df_prices[["Price"]]], axis=1)
    long_df = long_df.dropna(subset=["Scale", "Price"])
    long_df = long_df[
        (long_df["Scale"].astype(str).str.strip() != "")
        & (long_df["Price"].astype(str).str.strip() != "")
    ]

    # Sort within SKU by numeric scale if possible
    long_df["Scale_int"] = pd.to_numeric(long_df["Scale"], errors="coerce")
    long_df = long_df.sort_values(by=["SKU", "Scale_int"])
    long_df["PriceScaleOrder"] = long_df.groupby("SKU").cumcount() + 1

    long_df = long_df.rename(
        columns={"Price": "Price_Price_Breaker", "Scale": "Scale_Price_Breaker"}
    )

    return long_df[["SKU", "Scale_Price_Breaker", "Price_Price_Breaker"]]


# ---------------------------------------------------------------------------
# Price normalization
# ---------------------------------------------------------------------------

def process_cost_price(price: Any) -> str:
    """Normalize cost price-like values to a '0.00' string.

    Rules (in order):
      - Nulls → '' (empty string)
      - '0', '0.0', '0.00' → '0.01' (minimum)
      - Accepts EU-style '1.234,56', US-style '1,234.56', integers, and decimals
      - Non-parseable values → '0.01'

    Args:
        price: Any price-like input.

    Returns:
        Normalized price string with two decimals.
    """
    if pd.isnull(price):
        return ""

    raw = str(price).strip()

    # Zero/placeholder handling
    if raw in {"0", "0.0", "0.00"}:
        return "0.01"

    # Remove all but digits, comma, dot
    cleaned = re.sub(r"[^\d,\.]", "", raw)

    # Integer only
    if re.fullmatch(r"^\d+$", cleaned):
        return f"{safe_float_conversion(cleaned):.2f}"

    # EU format: 1.234,56
    if re.fullmatch(r"^\d{1,3}(\.\d{3})*(,\d+)+$", cleaned):
        converted = cleaned.replace(".", "").replace(",", ".")
        return f"{safe_float_conversion(converted):.2f}"

    # US format: 1,234.56
    if re.fullmatch(r"^\d{1,3}(,\d{3})+(\.\d+)+$", cleaned):
        converted = cleaned.replace(",", "")
        return f"{safe_float_conversion(converted):.2f}"

    # Plain decimal: 1234.56
    if re.fullmatch(r"^\d+\.\d+$", cleaned):
        return f"{safe_float_conversion(cleaned):.2f}"

    # Plain decimal with comma: 1234,56
    if re.fullmatch(r"^\d+,\d+$", cleaned):
        converted = cleaned.replace(",", ".")
        return f"{safe_float_conversion(converted):.2f}"

    # Fallback
    return "0.01"


def safe_float_conversion(value: str) -> float:
    """Convert string to float; fallback to minimal value if it fails."""
    try:
        return float(value)
    except Exception:
        return 0.01


# ---------------------------------------------------------------------------
# Data checks and joins
# ---------------------------------------------------------------------------

def check_null_like(series: pd.Series) -> pd.Series:
    """Boolean mask of NA-like values: NA, empty string, or 'nan' (case-insensitive)."""
    return series.isna() | (series == "") | (series.astype(str).str.lower() == "nan")


def join_catalog_sw_data(df_raw_catalog: pd.DataFrame, cpt_prod_df: pd.DataFrame) -> pd.DataFrame:
    """Left-join catalog rows with Skywise CPT production data on macro part number.

    Requires:
        - df_raw_catalog['macro_pn']
        - cpt_prod_df['part_number']

    Args:
        df_raw_catalog: Parsed and preprocessed catalog.
        cpt_prod_df: Skywise CPT production dataset (cached).

    Returns:
        Joined DataFrame.

    Raises:
        ValueError: If required columns are missing.
    """
    if "macro_pn" in df_raw_catalog.columns and "part_number" in cpt_prod_df.columns:
        df_raw_catalog["macro_pn"] = df_raw_catalog["macro_pn"].astype(str)
        return df_raw_catalog.merge(
            cpt_prod_df,
            left_on="macro_pn",
            right_on="part_number",
            how="left",
        )
    raise ValueError(
        "Required columns missing: 'macro_pn' in catalog or 'part_number' in CPT dataset."
    )


def columns_to_keep(data: pd.DataFrame) -> pd.DataFrame:
    """Project and rename columns to a stable CPT output schema.

    - Keeps only keys present in `columns_to_keep_cpt`.
    - Renames them to the human-friendly labels.
    - Adds a 'Vendor ID Copy' helper column if 'Vendor ID' exists.

    Args:
        data: Source DataFrame.

    Returns:
        Projected and renamed DataFrame.
    """
    mapping = columns_to_keep_cpt
    existing = [col for col in mapping.keys() if col in data.columns]
    df = data[existing].rename(columns=mapping)

    if "Vendor ID" in df.columns:
        df["Vendor ID Copy"] = df["Vendor ID"]

    return df


def validate_required_columns(df: pd.DataFrame, required_columns: List[str]) -> List[str]:
    """Return a list of columns missing from `df`."""
    return [col for col in required_columns if col not in df.columns]


def determine_catalog_sku_status(row: pd.Series) -> str | None:
    """Derive catalog-level SKU status string from row context."""
    sku_status = row.get("sku_status")
    cage_code = row.get("cage_code")
    ph = row.get("ph")
    selected_cages = row.get("cpt_selected_cage_codes", [])
    selected_phs = row.get("cpt_selected_product_hierarchies", [])

    if sku_status == "SKU to be created":
        return "new SKU"
    if sku_status == "SKU is inactive":
        if cage_code in selected_cages or ph in selected_phs:
            return "inactive SKU - matching filters"
        return "inactive SKU - non-matching filters"
    if sku_status == "SKU is active":
        if cage_code in selected_cages or ph in selected_phs:
            return "ready to load"
        return "do not load"
    return None


def none_to_list(variable: Any) -> list:
    """Return [] when given None; otherwise return the original value."""
    return [] if variable is None else variable
