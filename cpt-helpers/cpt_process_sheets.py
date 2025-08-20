"""Partition processed CPT data into named sheets based on filters and status."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

import pandas as pd

from utils.cpt_utils import (
    determine_catalog_sku_status,
    none_to_list,
)


def process_sheets(
    df: pd.DataFrame,
    _ph: List[str] | None,
    vendor_id: List[str] | None,
    product_hierarchy: List[str] | None,
    cage_code: List[str] | None,
    filename: str | None,
    uploader_name: str | None,
) -> Dict[str, pd.DataFrame]:
    """Create the sheet dataframes: ALL, OUTPUT, UNKNOWN, OTHERS, INACTIVE.

    Behavior:
      - Adds processing metadata (timestamp/date, uploader, filename, selected filters) to ALL.
      - Computes 'catalog_sku_status' per row using the selected filters.
      - Splits into:
          * INACTIVE: rows with sku_status == 'SKU is inactive'
          * UNKNOWN:  rows with sku_status == 'SKU to be created'
          * OUTPUT:   everything else (optionally filtered by the provided selections)
          * OTHERS:   leftovers not in OUTPUT/UNKNOWN/INACTIVE

    Args:
        df: Fully processed CPT dataframe (output of `processing()`).
        _ph, vendor_id, product_hierarchy, cage_code:
            Optional filters used to narrow the OUTPUT sheet.
        filename: The uploaded filename (stored on ALL).
        uploader_name: Initials or identifier of the uploader (stored on ALL).

    Returns:
        Dict mapping sheet name -> DataFrame with the expected columns.
    """
    # Work on a copy for ALL (we add metadata here).
    all_data = df.copy()

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------
    now = datetime.now()
    processing_timestamp = now.strftime("%Y-%m-%d %H:%M:%S")
    processing_date = now.date()

    n = len(all_data)
    all_data["uploader_name"] = uploader_name if uploader_name else "Unknown"
    all_data["upload_file_name"] = filename if filename else ""
    all_data["cpt_selected__phs"] = [_ph or []] * n
    all_data["cpt_selected_vendor_ids"] = [vendor_id or []] * n
    all_data["cpt_selected_cage_codes"] = [cage_code or []] * n
    all_data["cpt_selected_product_hierarchies"] = [product_hierarchy or []] * n
    all_data["processing_timestamp"] = processing_timestamp
    all_data["processing_datetime"] = processing_date

    # Catalog-level status driven by the selected filters
    all_data["catalog_sku_status"] = all_data.apply(determine_catalog_sku_status, axis=1)

    # ------------------------------------------------------------------
    # Base partitions by SKU status
    # ------------------------------------------------------------------
    inactive = df[df["sku_status"] == "SKU is inactive"]
    unknown = df[df["sku_status"] == "SKU to be created"]

    output = df[
        (df["sku_status"] != "SKU to be created") & (df["sku_status"] != "SKU is inactive")
    ].copy()

    # Normalize filter inputs to lists
    _ph = none_to_list(_ph)
    vendor_id = none_to_list(vendor_id)
    product_hierarchy = none_to_list(product_hierarchy)
    cage_code = none_to_list(cage_code)

    # ------------------------------------------------------------------
    # Apply filters to OUTPUT
    # ------------------------------------------------------------------
    if _ph or vendor_id:
        output = output[
            (output["_ph"].isin(_ph)) | (output["vendor"].isin(vendor_id))
        ]

    if product_hierarchy or cage_code:
        output = output[
            (output["ph3_descr"].isin(product_hierarchy)) | (output["cage_code"].isin(cage_code))
        ]

    # Everything else not in OUTPUT/UNKNOWN/INACTIVE
    others = df[
        ~df.index.isin(output.index)
        & ~df.index.isin(unknown.index)
        & ~df.index.isin(inactive.index)
    ].copy()

    return {
        "ALL": all_data,
        "OUTPUT": output,
        "UNKNOWN": unknown,
        "OTHERS": others,
        "INACTIVE": inactive,
    }
