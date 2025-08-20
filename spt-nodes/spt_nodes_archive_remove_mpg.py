"""SPT nodes for archive creation, price removals, and MPG changes."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd


def prices_to_remove_vps(
    sales_price_input_df: pd.DataFrame, filter_prices_year_2_df: pd.DataFrame
) -> pd.DataFrame:
    """Build PR00 removals for SKUs priced at 0.01 (or 1 JPY) using last-year data.

    Returns a DataFrame with columns:
        ["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"]
    """
    # Base copy; drop helper CPT cols if present
    df = sales_price_input_df.drop_duplicates().copy()
    df = df.drop(columns=["CAGE_CODE_", "PART_NUMBER_"], errors="ignore")

    if df.empty:
        return pd.DataFrame(columns=["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"])

    # Determine the year to filter against from the input's validity_until
    if "Price_validity_until" not in df.columns:
        return pd.DataFrame(columns=["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"])

    df["Price_validity_until"] = pd.to_datetime(df["Price_validity_until"], errors="coerce")
    year_mode = df["Price_validity_until"].dt.year.dropna()
    if year_mode.empty:
        return pd.DataFrame(columns=["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"])
    year_to_filter = int(year_mode.mode()[0])

    # Prepare last-year filter data
    df2 = filter_prices_year_2_df.copy()
    if not df2.empty:
        df2["Scales_LastYear"] = df2["Scales_LastYear"].replace(0, 1)
        df2["ValidTo_LastYear"] = pd.to_datetime(df2["ValidTo_LastYear"], errors="coerce")
        df2 = df2[df2["ValidTo_LastYear"].dt.year == year_to_filter]

    # Filter SKUs with cost == 0.01 (string or float) or cost == 1 in JPY
    # Keep parity with original behavior (string compare included).
    mask_low = (
        (df["Condition_amount"] == 0.01)
        | (df["Condition_amount"] == "0.01")
        | ((df["Condition_amount"] == 1) & (df.get("Currency", "") == "JPY"))
    )
    df = df[mask_low]
    if df.empty:
        return pd.DataFrame(columns=["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"])

    # Join last-year prices
    df = df[["SKU", "Currency"]].merge(df2, on="SKU", how="left")
    df = df[df["Price_LastYear"].notna()]
    if df.empty:
        return pd.DataFrame(columns=["SKU", "PR00_price", "Price_Per", "USD", "Valid_from", "Valid_to"])

    # Split SKU
    df["Part_Number"] = df["SKU"].astype(str).str.split(":").str[0]
    df["Cage_Code"] = df["SKU"].astype(str).str.split(":").str[1].str[-5:]

    # Rename to expected names
    df = df.rename(
        columns={
            "Scales_LastYear": "Price_breaks",
            "ValidFrom_LastYear": "Price_validity_from",
            "ValidTo_LastYear": "Price_validity_until",
            "Price_LastYear": "Sales_Price",
        }
    )

    df["Lot_Size"] = None

    # Rank price breaks per (Cage_Code, Part_Number)
    df["row_num"] = df.groupby(["Cage_Code", "Part_Number"])["Price_breaks"].rank(method="first").astype(int)
    max_price_breaks = int(df["row_num"].max()) if not df["row_num"].empty else 1

    # Pivot to wide (first price per break rank)
    df_pivot = df.pivot_table(
        index=[
            "SKU",
            "Cage_Code",
            "Part_Number",
            "Price_validity_from",
            "Price_validity_until",
            "Currency",
            "Lot_Size",
        ],
        columns="row_num",
        values=["Price_breaks", "Sales_Price"],
        aggfunc="first",
    )

    # Flatten multi-index columns
    df_pivot.columns = [
        f"{int(level)}_{'Scales' if root == 'Price_breaks' else 'NewPrice'}" for root, level in df_pivot.columns
    ]
    df_pivot = df_pivot.reset_index()

    # Rename and final formatting
    df_pivot = df_pivot.rename(
        columns={
            "1_Scales": "PRICEPER",
            "1_NewPrice": "NewPrice",
            "Price_validity_from": "validfrom",
            "Price_validity_until": "validto",
            "Currency": "CURR",
        }
    )

    # Dates and rounding
    df_pivot["validfrom"] = pd.to_datetime(df_pivot["validfrom"], errors="coerce").dt.strftime("%Y%m%d")
    df_pivot["validto"] = pd.to_datetime(df_pivot["validto"], errors="coerce").dt.strftime("%Y%m%d")
    if "NewPrice" in df_pivot.columns:
        df_pivot["NewPrice"] = pd.to_numeric(df_pivot["NewPrice"], errors="coerce").round(2)

    for i in range(2, max_price_breaks + 1):
        col_np = f"{i}_NewPrice"
        if col_np in df_pivot.columns:
            df_pivot[col_np] = pd.to_numeric(df_pivot[col_np], errors="coerce").round(2)

    # Final selection/rename
    df_final = df_pivot[["SKU", "NewPrice", "PRICEPER", "CURR", "validfrom", "validto"]].copy()
    df_final = df_final.rename(
        columns={
            "NewPrice": "PR00_price",
            "PRICEPER": "Price_Per",
            "CURR": "USD",
            "validto": "Valid_to",
            "validfrom": "Valid_from",
        }
    )

    return df_final


def material_group_changes_vps(
    determines_sales_price_df: pd.DataFrame, mpg_exceptions_df: pd.DataFrame, info_per_SKU_df: pd.DataFrame
) -> pd.DataFrame:
    """Compute KONDM (MPG) changes per SKU, honoring exceptions and excluding C6182.

    Returns:
        DataFrame with columns ["MATNR", "VKORG", "KONDM"] (VKORG in {1100, 2100, 3100}),
        zero-padded KONDM strings.
    """
    df = determines_sales_price_df.copy()
    info_df = info_per_SKU_df.copy()
    ex_df = mpg_exceptions_df.copy()

    # Join PH3 and Current MPG
    info_subset = info_df[["SKU", "product_hierachy_text", "Current_MPG"]].rename(
        columns={"product_hierachy_text": "PH3"}
    )
    df = df.merge(info_subset, on="SKU", how="left")

    # Filter out Price Model 5 rows not in exceptions
    ex_df_flagged = ex_df.copy()
    ex_df_flagged["Ex"] = "Flag"
    ex_df_flagged = ex_df_flagged.rename(columns={"Cage_Code": "Cage_Code_Both", "PH3": "PH3_Both"})
    df = df.merge(
        ex_df_flagged[["Cage_Code_Both", "PH3_Both", "Ex"]],
        left_on=["Cage_Code", "PH3"],
        right_on=["Cage_Code_Both", "PH3_Both"],
        how="left",
    )
    df = df[~((df.get("Price_Model") == 5) & (df["Ex"].isna()))].drop(columns=["Ex", "Cage_Code_Both", "PH3_Both"])

    # Remove C6182 Cage Code
    df = df[df["Cage_Code"] != "C6182"]

    # Keep one MPG per SKU (max)
    df = df.groupby("SKU", as_index=False).agg({"MPG": "max"})

    # Re-join info for PH3/Current_MPG if needed
    df = df.merge(info_subset, on="SKU", how="left")

    # Parse MPG numerics
    df["MPG"] = pd.to_numeric(df["MPG"], errors="coerce")
    df["Current_MPG"] = pd.to_numeric(df["Current_MPG"], errors="coerce")

    # Cage code from SKU
    df["Cage_Code"] = df["SKU"].astype(str).str.split(":").str[1].str[-5:]

    # MPG exceptions precedence: BOTH > PH3 > CAGE
    only_ph3 = ex_df[ex_df["Cage_Code"].isna()][["PH3", "MPG"]].rename(columns={"MPG": "PH3_MPG"})
    only_cage = ex_df[ex_df["PH3"].isna()][["Cage_Code", "MPG"]].rename(columns={"MPG": "CAGE_MPG"})
    both = ex_df[ex_df["Cage_Code"].notna() & ex_df["PH3"].notna()][["Cage_Code", "PH3", "MPG"]].rename(
        columns={"MPG": "BOTH_MPG", "Cage_Code": "Cage_Code_Both", "PH3": "PH3_Both"}
    )

    df = df.merge(only_ph3, on="PH3", how="left")
    df = df.merge(only_cage, on="Cage_Code", how="left")
    df = df.merge(both, left_on=["Cage_Code", "PH3"], right_on=["Cage_Code_Both", "PH3_Both"], how="left").drop(
        columns=["Cage_Code_Both", "PH3_Both"]
    )

    df["Ex_MPG"] = df["BOTH_MPG"].combine_first(df["PH3_MPG"]).combine_first(df["CAGE_MPG"])
    df = df.drop(columns=["BOTH_MPG", "PH3_MPG", "CAGE_MPG"])

    df["MPG_Final"] = df["Ex_MPG"].combine_first(df["MPG"])

    # Keep only changed rows
    df = df[df["MPG_Final"].fillna(-1).astype(int) != df["Current_MPG"].fillna(-1).astype(int)]

    # Upload format (MATNR, VKORG, KONDM)
    out = df[["SKU", "MPG_Final"]].rename(columns={"SKU": "MATNR", "MPG_Final": "KONDM"}).copy()

    k = pd.to_numeric(out["KONDM"], errors="coerce").replace([np.inf, -np.inf], pd.NA)
    out["KONDM"] = k.astype("Int64").astype("string").fillna("").str.zfill(2)

    # Duplicate for VKORGs 1100/2100/3100
    frames = [out.assign(VKORG=v) for v in (1100, 2100, 3100) if not out.empty]
    if frames:
        result = pd.concat(frames, ignore_index=True)
    else:
        result = pd.DataFrame(columns=["MATNR", "KONDM", "VKORG"])

    return result[["MATNR", "VKORG", "KONDM"]].sort_values(by="MATNR")


def archive_vps(
    Determines_Sales_Price: pd.DataFrame, Sales_Price_Input: pd.DataFrame, info_per_SKU: pd.DataFrame
) -> pd.DataFrame:
    """Prepare a flat archive of each load for bookkeeping (strings only)."""
    df = Determines_Sales_Price.copy()
    df2 = Sales_Price_Input.copy()
    df_info = info_per_SKU.copy()

    # Clean input helper columns and scales
    df2 = df2.drop(columns=["CAGE_CODE_", "PART_NUMBER_"], errors="ignore")
    df2["Price_breaks"] = pd.to_numeric(df2["Price_breaks"], errors="coerce").fillna(1).astype(int)
    df2["Price_breaks"] = df2["Price_breaks"].replace(0, 1)
    df2 = df2.drop_duplicates()

    # Minimum RA01 condition per SKU (supplier discount); keep original behavior
    df_supDisc = df2[df2["Condition_type"] == "RA01"].groupby("SKU")["Condition_amount"].min().reset_index()
    df_supDisc = df_supDisc.rename(columns={"Condition_amount": "Supplier_Discount"})

    df = df.merge(df_supDisc, on="SKU", how="left")
    df = df.rename(columns={"Original_Price": "Costprice_LocalCurrency"})

    # Apply discount as in original (note: not (1 - disc) style)
    df["Costpriceafterdiscount_LocalCurrency"] = df.apply(
        lambda x: x["Costprice_LocalCurrency"] * x["Supplier_Discount"] / 100
        if pd.notnull(x["Supplier_Discount"])
        else x["Costprice_LocalCurrency"],
        axis=1,
    )

    df["CostPriceinUSD_BeforeDisc"] = df["Costprice_LocalCurrency"] * df["Rate"]
    df["CostPriceinUSD_AfterDisc"] = df.apply(
        lambda x: x["CostPriceinUSD_BeforeDisc"] * x["Supplier_Discount"] / 100
        if pd.notnull(x["Supplier_Discount"])
        else x["CostPriceinUSD_BeforeDisc"],
        axis=1,
    )

    df = df.rename(
        columns={
            "Leadtime_from_vendor": "SupplierLead-time_CalendarDays",
            "Minimum_Purchase_Qty": "MOQ",
            "Standard_Purchase_Qty": "StdPack",
            "Old_Currency": "LocalCurrency",
            "Rate": "Exchange_Rate",
            "Price_breaks": "Price_Scales",
        }
    )

    df["PricePrepared"] = pd.Timestamp.today().strftime("%Y-%m-%d")
    df["NetCostPriceUSD"] = df["CostPriceinUSD_AfterDisc"]
    df["GP"] = df["Sales_Price"] - df["NetCostPriceUSD"]
    df["GM"] = (df["Sales_Price"] - df["NetCostPriceUSD"]) / df["NetCostPriceUSD"]

    # Join descriptive metadata
    df = df.merge(
        df_info[["SKU", "material_description", "product_hierachy_text", "unit_of_measure", "SupplierName"]],
        on="SKU",
        how="left",
    )

    df = df.rename(
        columns={
            "material_description": "Description",
            "product_hierachy_text": "PH3_Name",
            "unit_of_measure": "UM",
        }
    )

    final_cols = [
        "Cage_Code",
        "SupplierName",
        "Part_Number",
        "SKU",
        "Price_Scales",
        "PH3_Name",
        "Description",
        "Costprice_LocalCurrency",
        "LocalCurrency",
        "Supplier_Discount",
        "Costpriceafterdiscount_LocalCurrency",
        "Exchange_Rate",
        "CostPriceinUSD_BeforeDisc",
        "CostPriceinUSD_AfterDisc",
        "UM",
        "Lot_Size",
        "StdPack",
        "MOQ",
        "SupplierLead-time_CalendarDays",
        "NetCostPriceUSD",
        "Sales_Price",
        "GP",
        "GM",
        "Price_validity_from",
        "Price_validity_until",
        "MPG",
        "Price_Model",
        "PricePrepared",
    ]
    df = df[final_cols]

    # Round select numeric columns
    round_cols = [
        "Costpriceafterdiscount_LocalCurrency",
        "CostPriceinUSD_BeforeDisc",
        "CostPriceinUSD_AfterDisc",
        "NetCostPriceUSD",
        "GP",
        "GM",
        "Sales_Price",
    ]
    for c in round_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").round(2)

    # Archive as strings
    return df.astype(str)
