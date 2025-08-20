"""Sales Price Tool (SPT) processing orchestrator.

Given an input price DataFrame and a chosen business unit, this module:
- Loads the necessary reference/auxiliary datasets (from Foundry via `data_sources`).
- Splits the "separate infos" table into multiple logical frames by prefix.
- Runs the appropriate pricing pipeline (fixed GM, fixed prices, or standard).
- Builds the downstream report artifacts (upload payloads, PIR updates, deltas, archives).

Returns a dict of DataFrames (plus a JSON-serializable archive list) consumed by callbacks.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

import data_sources
from spt-nodes.spt_nodes_archive_remove_mpg import (
    archive_vps,
    material_group_changes_vps,
    prices_to_remove_vps,
)
from spt-nodes.spt_nodes_db_fixed_gm import process_fixed_gm
from spt-nodes.spt_nodes_db_fixed_sales_prices import process_fixed_sales_prices
from spt-nodes.spt_nodes_price_increases import price_increases_vps
from spt-nodes.spt_nodes_prio_ly import loaded_vs_priority_and_ly_vps
from spt-nodes.spt_nodes_process_sales_prices import process_sales_prices
from spt-nodes.spt_nodes_upload_sp_updated_pir_file import (
    updated_pir_file_vps,
    upload_sales_price_vps,
)
from utils.spt_utils import process_separate_infos


def spt_processing_vps(input_df: pd.DataFrame, business_unit: str | None) -> Dict[str, Any]:
    """Run the SPT pipeline for the selected business unit.

    Args:
        input_df: The uploaded/processed input pricing DataFrame for SPT.
        business_unit: One of:
            - "Vendor Parts"
            - "Distribution Business"
            - "Fixed GM"
            - "Fixed Sales Prices"

    Returns:
        A dictionary with these keys:
            - "Upload_Sales_Prices": DataFrame
            - "Updated_PIR_File": DataFrame
            - "Prices_To_Remove": DataFrame
            - "Price_Increases": DataFrame
            - "MPG_Changes": DataFrame
            - "Loaded_vs_Priority_LY": DataFrame
            - "archive": list[dict]  (JSON-serializable)
    """
    if not business_unit:
        return {"error": "Please select your business unit."}

    # ------------------------------------------------------------------
    # Prepare input/reference frames
    # ------------------------------------------------------------------
    prefixes: List[str] = [
        "IPP_Price_Model_",
        "Currency_Conversion_Rates_",
        "MPG_Exceptions_",
        "IPP_Price_Model_05_",
        "IPP_Pricing_Model_",
        "Filter_Prices_For_Year_Cost_",
        "Filter_Prices_For_Year_",
        "Filter_Prices_For_Year_2_",
        "Filter_Prices_For_Year_plus1_",
        "VPS_Virtual_Price_Increases_",
    ]

    if business_unit == "Vendor Parts":
        vps_separate_infos = data_sources.load_spt_separate_infos_production_vps()
    else:
        # Covers "Distribution Business" and any other DB-type pipeline
        vps_separate_infos = data_sources.load_spt_separate_infos_production_db()

    separate_infos = process_separate_infos(vps_separate_infos, prefixes)

    # Unpack by the agreed prefix order
    IPP_Price_Model_df = separate_infos[0]
    Currency_Conversion_Rates_df = separate_infos[1]
    MPG_Exceptions_df = separate_infos[2]
    IPP_Price_Model_05_df = separate_infos[3]
    IPP_Pricing_Model_df = separate_infos[4]
    df_cost_y1 = separate_infos[5]
    df_sales_y1 = separate_infos[6]
    df_sales_y2 = separate_infos[7]
    df_sales_y1p = separate_infos[8]
    df_virtual_price_data = separate_infos[9]

    # Cost org subset used by PIR updates & price deltas
    df_cost_org = df_cost_y1[
        [
            "SKU",
            "ValidTo_LastYear",
            "ValidFrom_LastYear",
            "Price_LastYear",
            "Scales_LastYear",
            "Validity",
            "Vendor_Code_Cost_Price",
            "Purchasing_Group_Cost_Price",
            "Lead_Time_Cost_Price",
        ]
    ].copy()

    # Currency conversion normalization
    Currency_Conversion_Rates_df = Currency_Conversion_Rates_df.rename(
        columns={"from_currency__fxr": "CURRENCY", "exchange_rate__fxr": "RATE"}
    ).copy()
    if "RATE" in Currency_Conversion_Rates_df.columns:
        Currency_Conversion_Rates_df["RATE"] = pd.to_numeric(
            Currency_Conversion_Rates_df["RATE"], errors="coerce"
        )

    # SKU info + exceptions
    SKU_info_df = data_sources.load_spt_sku_info_production().copy()
    SKU_info_df["PH"] = SKU_info_df.get("ph", pd.Series(index=SKU_info_df.index))
    SKU_info_df["PH3"] = SKU_info_df.get("ph3_name", pd.Series(index=SKU_info_df.index))

    SKU_Exceptions_df = (
        SKU_info_df[["SKU", "SKU_Exception_GM"]]
        .dropna(axis=0, subset=["SKU_Exception_GM"])
        .rename(columns={"SKU_Exception_GM": "GM"})
        .copy()
    )

    # ------------------------------------------------------------------
    # Core processing by business unit
    # ------------------------------------------------------------------
    if business_unit == "Fixed GM":
        processed_df = process_fixed_gm(input_df, Currency_Conversion_Rates_df)
    elif business_unit == "Fixed Sales Prices":
        processed_df = process_fixed_sales_prices(input_df, Currency_Conversion_Rates_df)
    else:
        # Default to the standard pricing model (covers "Vendor Parts" and "Distribution Business")
        processed_df = process_sales_prices(
            input_df,
            Currency_Conversion_Rates_df,
            IPP_Price_Model_df,
            SKU_Exceptions_df,
            IPP_Pricing_Model_df,
            IPP_Price_Model_05_df,
        )

    # ------------------------------------------------------------------
    # Report artifacts
    # ------------------------------------------------------------------
    out_prices_to_remove = prices_to_remove_vps(input_df, df_sales_y2)
    out_upload_sales_prices = upload_sales_price_vps(processed_df, df_sales_y1)
    out_updated_pir_file = updated_pir_file_vps(input_df, df_cost_org, Currency_Conversion_Rates_df)
    out_price_increases = price_increases_vps(
        processed_df, df_sales_y1, df_cost_org, SKU_info_df, df_virtual_price_data, df_cost_y1
    )
    out_MPG_changes = material_group_changes_vps(processed_df, MPG_Exceptions_df, SKU_info_df)
    out_loaded_vs_priority_and_ly = loaded_vs_priority_and_ly_vps(
        processed_df, df_sales_y1, df_sales_y1p, SKU_info_df
    )
    out_archive = archive_vps(processed_df, input_df, SKU_info_df)

    return {
        "Upload_Sales_Prices": out_upload_sales_prices,
        "Updated_PIR_File": out_updated_pir_file,
        "Prices_To_Remove": out_prices_to_remove,
        "Price_Increases": out_price_increases,
        "MPG_Changes": out_MPG_changes,
        "Loaded_vs_Priority_LY": out_loaded_vs_priority_and_ly,
        "archive": out_archive.to_dict(orient="records"),
    }
