"""Loaded vs Priority & Last Year comparison for SPT."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from utils.spt_utils import to_percentage_str


def loaded_vs_priority_and_ly_vps(
    Determines_Sales_Price: pd.DataFrame,
    Filter_Prices_For_Year: pd.DataFrame,
    Filter_Prices_For_Year_plus1: pd.DataFrame,
    info_per_SKU: pd.DataFrame,
) -> pd.DataFrame:
    """Produce the 'Loaded vs Priority & LY' report.

    Args:
        Determines_Sales_Price: Current year pricing determinations (SKU, MPG, Price fields, etc.).
        Filter_Prices_For_Year: Last-year filtered prices (must include Scales_LastYear, Price_LastYear, ValidFrom/To_LastYear).
        Filter_Prices_For_Year_plus1: Next-year filtered prices (must include Scales_NextYear, Price_NextYear, ValidFrom/To_NextYear).
        info_per_SKU: SKU master info (Priority, ph, status, revenue, stock, etc.).

    Returns:
        A DataFrame with columns expected by the SPT workbook (Loaded_vs_Priority_LY sheet).
    """
    # ---------------------------------------------------------------------
    # Build "Loaded_SKUs_vs_Priority": all SKUs on cage codes included + priority + MPG
    # ---------------------------------------------------------------------
    info_per_SKU_filtered = info_per_SKU[info_per_SKU["cross_plant_material_status"] != 50]
    distinct_cage_codes = Determines_Sales_Price[["Cage_Code"]].drop_duplicates()
    info_per_SKU_filtered_merged = info_per_SKU_filtered.merge(distinct_cage_codes, on="Cage_Code", how="inner")

    info_per_SKU_filtered_merged_selected = info_per_SKU_filtered_merged[["SKU", "Priority"]]
    Determines_Sales_Price_selected = Determines_Sales_Price[["SKU", "MPG"]]
    Loaded_SKUs_vs_Priority = info_per_SKU_filtered_merged_selected.merge(
        Determines_Sales_Price_selected, on="SKU", how="outer"
    )

    # ---------------------------------------------------------------------
    # Prepare base DataFrame for price comparisons
    # ---------------------------------------------------------------------
    df = Determines_Sales_Price[
        ["Cage_Code", "Part_Number", "SKU", "Price_unit", "Price_breaks", "Sales_Price", "Price_validity_from", "Price_validity_until"]
    ].copy()

    unique_cage = df[["Cage_Code"]].drop_duplicates()

    # ---- Join last-year prices (df2) on cage codes, keep Scales_LastYear
    df2 = Filter_Prices_For_Year.drop(columns=["Validity", "condition_deletion_mark_cond"], errors="ignore").copy()
    df2["Cage_Code"] = df2["SKU"].astype(str).str.split(":").str[1].str[-5:]

    # Remove status 50 SKUs before joining
    status_map = info_per_SKU[["SKU", "cross_plant_material_status"]].drop_duplicates()
    df2 = df2.merge(status_map, on="SKU", how="left")
    df2 = df2[df2["cross_plant_material_status"] != 50].drop(columns=["cross_plant_material_status"])

    # Join by cage and normalize scales
    df2 = unique_cage.merge(df2, on="Cage_Code", how="left")
    df2["Scales_LastYear"] = pd.to_numeric(df2["Scales_LastYear"], errors="coerce").fillna(1).replace(0, 1).astype(int)

    df2 = df2.rename(columns={"SKU": "sku"})
    df = df.merge(df2, left_on=["SKU", "Price_breaks"], right_on=["sku", "Scales_LastYear"], how="outer")

    # Coalesce SKU + Price_breaks after the merge
    df["SKU"] = df["SKU"].combine_first(df["sku"])
    df["Price_breaks"] = df["Price_breaks"].combine_first(df["Scales_LastYear"])
    df = df.drop(columns=["sku", "Scales_LastYear"], errors="ignore")

    # Price numeric coercions & differences
    df["Sales_Price"] = pd.to_numeric(df["Sales_Price"], errors="coerce")
    df["Price_LastYear"] = pd.to_numeric(df["Price_LastYear"], errors="coerce")
    df["Price_Difference"] = df["Sales_Price"] - df["Price_LastYear"]
    df["Price_Difference_Pct"] = df["Price_Difference"] / df["Price_LastYear"]

    # ---- Join next-year prices (df6)
    df6 = Filter_Prices_For_Year_plus1.drop(columns=["Validity", "condition_deletion_mark_cond"], errors="ignore").copy()
    df6["Cage_Code"] = df6["SKU"].astype(str).str.split(":").str[1].str[-5:]
    df6 = unique_cage.merge(df6, on="Cage_Code", how="left")
    df6["Scales_NextYear"] = pd.to_numeric(df6["Scales_NextYear"], errors="coerce").fillna(1).replace(0, 1).astype(int)

    df6 = df6.rename(columns={"SKU": "sku"})
    df = df.merge(df6, left_on=["SKU", "Price_breaks"], right_on=["sku", "Scales_NextYear"], how="outer")

    # Coalesce again and drop helper cols
    df["SKU"] = df["SKU"].combine_first(df["sku"])
    df["Price_breaks"] = df["Price_breaks"].combine_first(df["Scales_NextYear"])
    df = df.drop(columns=["sku", "Scales_NextYear", "PricePer_NextYear"], errors="ignore")

    # Rebuild PN and Cage from SKU (safety after outer merges)
    df["Part_Number"] = df["SKU"].astype(str).str.split(":").str[0]
    df["Cage_Code"] = df["SKU"].astype(str).str.split(":").str[1].str[-5:]

    # Round numeric fields
    for c in ["Sales_Price", "Price_Difference", "Price_Difference_Pct"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").round(2)

    # ---------------------------------------------------------------------
    # Final shaping
    # ---------------------------------------------------------------------
    Loaded_SKUs_vs_Priority = Loaded_SKUs_vs_Priority.drop_duplicates()
    final_df = Loaded_SKUs_vs_Priority.merge(df, on="SKU", how="outer")

    final_df = final_df.rename(
        columns={
            "Price_LastYear": "LastYear_Sales_Price",
            "ValidFrom_LastYear": "LastYear_validity_from",
            "ValidTo_LastYear": "LastYear_validity_until",
            "Price_NextYear": "NextYear_Sales_Price",
            "ValidFrom_NextYear": "NextYear_validity_from",
            "ValidTo_NextYear": "NextYear_validity_until",
        }
    )

    # Bring in additional info
    info_cols = [
        "SKU",
        "Vendor_ID",
        "PH3",
        "PH",
        "planning_classification",
        "cross_plant_material_status",
        "description_of_material_group_4",
        "Revenue_Last_365_Days",
        "ZCON_Lines",
        "Stock_Value",
        "Stock_Quantity",
    ]
    info_per_SKU_join = info_per_SKU[info_cols]
    final_df = final_df.merge(info_per_SKU_join, on="SKU", how="left")

    final_df = final_df.rename(
        columns={
            "cross_plant_material_status": "Status",
            "planning_classification": "Plannability",
            "description_of_material_group_4": "Material_Group",
        }
    )

    # Keep only base price breaks 0/1 (or NaN)
    final_df = final_df[final_df["Price_breaks"].isin([0, 1]) | final_df["Price_breaks"].isna()]

    # Price status classification
    conditions = [
        final_df["Sales_Price"].isna() & final_df["LastYear_Sales_Price"].isna(),
        final_df["Sales_Price"].notna() & final_df["LastYear_Sales_Price"].isna(),
        final_df["Sales_Price"].isna() & final_df["LastYear_Sales_Price"].notna(),
    ]
    choices = ["No Price Found", "Only This Year Price Found", "Only Last Year Price Found"]
    final_df["Price_Status"] = np.select(conditions, choices, default="Price Found for Both Years")

    # Percentage formatting
    final_df["Price_Difference_Pct"] = to_percentage_str(final_df["Price_Difference_Pct"])

    # Final date formatting (YYYYMMDD strings)
    date_cols = ["Price_validity_from", "Price_validity_until", "LastYear_validity_from", "LastYear_validity_until"]
    for col in date_cols:
        final_df[col] = pd.to_datetime(final_df[col].astype(str), errors="coerce").dt.strftime("%Y%m%d")

    # Column order
    final_columns = [
        "Cage_Code",
        "Part_Number",
        "SKU",
        "Status",
        "PH3",
        "PH",
        "Material_Group",
        "MPG",
        "Plannability",
        "ZCON_Lines",
        "Revenue_Last_365_Days",
        "Stock_Quantity",
        "Stock_Value",
        "Priority",
        "Price_Status",
        "Price_unit",
        "Price_breaks",
        "Sales_Price",
        "Price_validity_from",
        "Price_validity_until",
        "LastYear_Sales_Price",
        "LastYear_validity_from",
        "LastYear_validity_until",
        "Price_Difference",
        "Price_Difference_Pct",
        "PricePer_LastYear",
        "NextYear_Sales_Price",
        "NextYear_validity_from",
        "NextYear_validity_until",
        "Vendor_ID",
    ]
    # Some columns may be missing due to joins; select safely
    final_df = final_df.reindex(columns=[c for c in final_columns if c in final_df.columns])

    # Re-derive PN/Cage and rename SKU for final sheet semantics
    final_df["Part_Number"] = final_df["SKU"].astype(str).str.split(":").str[0]
    final_df["Cage_Code"] = final_df["SKU"].astype(str).str.split(":").str[1].str[-5:]
    final_df = final_df.rename(columns={"SKU": "All_Active_SKUs", "Sales_Price": "Price_Loaded_Now"})

    # Defaults & filters
    final_df["Priority"] = final_df["Priority"].fillna("4")
    final_df = final_df[final_df["Status"] != "50"]

    return final_df
