"""Utilities for the Sales Price Tool (SPT)."""

from __future__ import annotations

import pandas as pd
from dash import html
import dash_svg as svg


def to_percentage_str(series: pd.Series) -> pd.Series:
    """Convert numeric-like values to percentage strings (e.g., 0.24 → '24%').

    - Accepts numeric or string inputs; invalid values become blank.
    - NaNs remain blank (''), not '%'.

    Args:
        series: Input Series containing numeric-like values in [0, 1] or already percent-ready.

    Returns:
        Series of dtype object with strings like '24%' or ''.
    """
    s = pd.to_numeric(series, errors="coerce").mul(100).round(0).astype("Int64")
    out = s.astype(str)
    out[s.isna()] = ""              # avoid '<NA>%'
    non_na_mask = s.notna()
    out[non_na_mask] = out[non_na_mask] + "%"
    return out


def drop_null_records_from_prefix(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """Select columns that start with `prefix`, drop rows where all are null, strip the prefix.

    Example:
        If df has columns 'PB_Scale1', 'PB_Scale2', 'PB_Price1',
        calling with prefix='PB_' returns those columns with the 'PB_' removed.

    Args:
        df: Source DataFrame.
        prefix: Column name prefix to match.

    Returns:
        Filtered DataFrame (may be empty if no columns match).
    """
    matched_cols = [col for col in df.columns if str(col).startswith(prefix)]
    if not matched_cols:
        # Return empty DataFrame with no columns if nothing matched
        return pd.DataFrame(index=df.index).iloc[0:0]

    subset = df[matched_cols].copy()
    subset = subset.dropna(how="all")
    subset.columns = [str(col)[len(prefix) :] for col in matched_cols]
    return subset


def process_separate_infos(df: pd.DataFrame, prefixes: list[str]) -> list[pd.DataFrame]:
    """Apply `drop_null_records_from_prefix` independently for each prefix.

    Args:
        df: Source DataFrame.
        prefixes: List of prefixes to extract.

    Returns:
        List of DataFrames (one per prefix), based on the original df.
    """
    return [drop_null_records_from_prefix(df, p) for p in prefixes]


def create_badge() -> html.Div:
    """Return a small circular checkmark badge element for use in the UI."""
    return html.Div(
        [
            svg.Svg(
                [
                    svg.Path(
                        d="M8 13.5l-3.5-3.5 1.41-1.41L8 10.67l4.09-4.09 1.41 1.41z"
                    )
                ],
                viewBox="0 0 16 16",
                xmlns="http://www.w3.org/2000/svg",
            )
        ],
        className="badge-indicator",
    )
