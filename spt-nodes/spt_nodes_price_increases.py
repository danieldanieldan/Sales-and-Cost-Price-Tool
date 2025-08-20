from __future__ import annotations

import numpy as np
import pandas as pd
from utils.spt_utils import to_percentage_str


def price_increases_vps(
    determines_sales_price_df: pd.DataFrame,
    filter_prices_year_df: pd.DataFrame,
    filter_prices_year_cost_df: pd.DataFrame,
    info_per_SKU_df: pd.DataFrame,
    df_virtual_price_data: pd.DataFrame,
    df_cost_y1: pd.DataFrame,
) -> pd.DataFrame:
    """
    Build the 'Price Increases' sheet by comparing newly determined sales prices vs
    last year's sales prices and cost prices (incl. variant that excludes 001),
    adding checks, virtual price thresholds, and GM deltas.

    All behavior mirrors the original function; only readability & safety improved.
    """

    # -------------------------
    # Inputs (defensive copies)
    # -------------------------
    df_new = determines_sales_price_df.copy()
    df_sales_hist = filter_prices_year_df.copy()
    df_cost_hist = filter_prices_year_cost_df.copy()
    df_info = info_per_SKU_df.copy()
    df_virtual = df_virtual_price_data.copy()
    df_cost_y1_cp = df_cost_y1.copy()

    unique_sku = df_new[["SKU"]].drop_duplicates()

    # -------------------------
    # Step 1: Base new data
    # -------------------------
    base_cols = [
        "Cage_Code",
        "Part_Number",
        "SKU",
        "Price_breaks",
        "Condition_amount",
        "Sales_Price",
        "Price_Model_Used",
    ]
    df = df_new[base_cols].rename(
        columns={"Condition_amount": "New_Cost_Price", "Sales_Price": "New_Sales_Price"}
    )

    # -------------------------
    # Step 2: Join last year's Sales Price
    # -------------------------
    df_sales_hist["Scales_LastYear"] = df_sales_hist["Scales_LastYear"].replace(0, 1)
    df_sales_hist = df_sales_hist[
        ["SKU", "Price_LastYear", "Scales_LastYear", "Validity", "ValidTo_LastYear"]
    ].rename(
        columns={
            "Price_LastYear": "Old_Sales_Price",
            "Scales_LastYear": "Price_breaks",
            "Validity": "Old_Sales_Price_Validity",
            "ValidTo_LastYear": "Old_Sales_Price_Validity_Date",
        }
    )

    df_sales_hist = df_sales_hist.merge(unique_sku, on="SKU", how="inner")
    df_sales_hist = df_sales_hist.rename(columns={"SKU": "sku", "Price_breaks": "Price_break"})

    df = df.merge(
        df_sales_hist,
        left_on=["SKU", "Price_breaks"],
        right_on=["sku", "Price_break"],
        how="outer",
    )
    # Coalesce SKU and break
    df["SKU"] = df["SKU"].fillna(df["sku"])
    df["Price_breaks"] = df["Price_breaks"].fillna(df["Price_break"])
    df = df.drop(columns=["sku", "Price_break"])

    # Keep a separate column for scales used for cost joins
    df["Price_Scales"] = df["Price_breaks"]

    # Sales deltas
    df["New_Sales_Price"] = pd.to_numeric(df["New_Sales_Price"], errors="coerce")
    df["Old_Sales_Price"] = pd.to_numeric(df["Old_Sales_Price"], errors="coerce")
    df["Sales_Price_Increase"] = (df["New_Sales_Price"] - df["Old_Sales_Price"]) / df["Old_Sales_Price"]

    # -------------------------
    # Step 3: Join last year's Cost Price (incl. 001)
    # -------------------------
    df_cost_hist["Scales_LastYear"] = df_cost_hist["Scales_LastYear"].replace(0, 1)
    df_cost_hist = df_cost_hist[
        ["SKU", "Price_LastYear", "Scales_LastYear", "Validity", "Vendor_Code_Cost_Price", "ValidTo_LastYear"]
    ].rename(
        columns={
            "Price_LastYear": "Old_Cost_Price",
            "Scales_LastYear": "Price_breaks",
            "Validity": "Old_Cost_Price_Validity",
            "ValidTo_LastYear": "Old_Cost_Price_Validity_Date",
        }
    )
    df_cost_hist = df_cost_hist.merge(unique_sku, on="SKU", how="inner")
    df_cost_hist = df_cost_hist.rename(columns={"SKU": "sku", "Price_breaks": "Price_break"})

    df = df.merge(
        df_cost_hist,
        left_on=["SKU", "Price_Scales"],
        right_on=["sku", "Price_break"],
        how="outer",
    )
    df["SKU"] = df["SKU"].fillna(df["sku"])
    df["Price_Scales"] = df["Price_Scales"].fillna(df["Price_break"])
    df = df.drop(columns=["sku", "Price_break"])

    df["New_Cost_Price"] = pd.to_numeric(df["New_Cost_Price"], errors="coerce")
    df["Old_Cost_Price"] = pd.to_numeric(df["Old_Cost_Price"], errors="coerce")
    df["Cost_Price_Increase"] = (df["New_Cost_Price"] - df["Old_Cost_Price"]) / df["Old_Cost_Price"]

    # -------------------------
    # Step 3.5: Join last year's Cost Price (no 001)
    # -------------------------
    cols_no001 = [
        "SKU",
        "ValidTo_LastYear_not_001",
        "ValidFrom_LastYear_not_001",
        "Price_LastYear_not_001",
        "Scales_LastYear_not_001",
        "Validity_not_001",
        "Vendor_Code_Cost_Price_not_001",
    ]
    df_cost_no_001 = df_cost_y1_cp[cols_no001].copy()

    df_cost_no_001["Scales_LastYear_not_001"] = df_cost_no_001["Scales_LastYear_not_001"].replace(0, 1)
    df_cost_no_001 = df_cost_no_001[
        [
            "SKU",
            "Price_LastYear_not_001",
            "Scales_LastYear_not_001",
            "Validity_not_001",
            "Vendor_Code_Cost_Price_not_001",
            "ValidTo_LastYear_not_001",
        ]
    ].rename(
        columns={
            "Price_LastYear_not_001": "Old_Cost_Price_not_001",
            "Scales_LastYear_not_001": "Price_breaks_not_001",
            "Validity_not_001": "Old_Cost_Price_Validity_not_001",
            "ValidTo_LastYear_not_001": "Old_Cost_Price_Validity_Date_not_001",
        }
    )
    df_cost_no_001 = df_cost_no_001.merge(unique_sku, on="SKU", how="inner")
    df_cost_no_001 = df_cost_no_001.rename(columns={"SKU": "sku", "Price_breaks_not_001": "Price_break"})
    
    df["Price_Scales"] = pd.to_numeric(df["Price_Scales"], errors="coerce").astype("Int64")
    df_cost_no_001["Price_break"] = pd.to_numeric(df_cost_no_001["Price_break"], errors="coerce").astype("Int64")

    df = df.merge(
        df_cost_no_001,
        left_on=["SKU", "Price_Scales"],
        right_on=["sku", "Price_break"],
        how="outer",
    )
    df["SKU"] = df["SKU"].fillna(df["sku"])
    df["Price_Scales"] = df["Price_Scales"].fillna(df["Price_break"])
    df = df.drop(columns=["sku", "Price_break"])

    df["Old_Cost_Price_not_001"] = pd.to_numeric(df["Old_Cost_Price_not_001"], errors="coerce")
    df["Cost_Price_Increase_not_001"] = (df["New_Cost_Price"] - df["Old_Cost_Price_not_001"]) / df[
        "Old_Cost_Price_not_001"
    ]

    # -------------------------
    # Step 4: Ensure SKU parts
    # -------------------------
    parts = df["SKU"].astype(str).str.split(":", n=1, expand=True)
    df["Part_Number"] = parts[0]
    df["Cage_Code"] = parts[1].str[-5:] if parts.shape[1] > 1 else ""

    # -------------------------
    # Step 5: Join info_per_SKU
    # -------------------------
    info_cols = [
        "SKU",
        "PH3",
        "PH",
        "Vendor_ID",
        "Count_of_Customers",
        "Revenue_Last_365_Days",
        "Stock_Quantity",
        "Stock_Value",
    ]
    df = df.merge(df_info[info_cols], on="SKU", how="left")

    # -------------------------
    # Step 6: vendor code proximity match
    # -------------------------
    df["Vendor_ID"] = pd.to_numeric(df["Vendor_ID"], errors="coerce")
    df["Vendor_Code_Cost_Price"] = pd.to_numeric(df.get("Vendor_Code_Cost_Price"), errors="coerce")
    df["Vendor_Code_Cost_Price_not_001"] = pd.to_numeric(df.get("Vendor_Code_Cost_Price_not_001"), errors="coerce")

    df["difference"] = (df["Vendor_ID"] - df["Vendor_Code_Cost_Price"]).abs()
    df["difference_not_001"] = (df["Vendor_ID"] - df["Vendor_Code_Cost_Price_not_001"]).abs()

    df = df.sort_values(["SKU", "Price_Scales", "difference", "difference_not_001"])
    df["row_number"] = df.groupby(["SKU", "Price_Scales"]).cumcount()
    df = df[df["row_number"] == 0].drop(columns=["difference", "difference_not_001", "row_number"])

    # -------------------------
    # Step 7: checks & GMs
    # -------------------------
    df["Check_Customer"] = (pd.to_numeric(df["Count_of_Customers"], errors="coerce") >= 15).astype(int)
    df["Check_Revenue"] = (pd.to_numeric(df["Revenue_Last_365_Days"], errors="coerce") >= 50_000).astype(int)

    df["New_Price"] = np.where(pd.to_numeric(df["New_Sales_Price"], errors="coerce") > 0, df["New_Sales_Price"], np.nan)
    df["New_Price"] = pd.to_numeric(df["New_Price"], errors="coerce")
    df["Old_Sales_Price"] = pd.to_numeric(df["Old_Sales_Price"], errors="coerce")

    df["Check_Price_Decrease"] = ((df["Old_Sales_Price"].notna()) & (df["New_Price"] < df["Old_Sales_Price"])).astype(int)

    # Percentage change
    pct_change = np.where(
        (df["New_Price"] > 0) & (df["Old_Sales_Price"] > 0),
        (df["New_Price"] - df["Old_Sales_Price"]) / df["Old_Sales_Price"] * 100.0,
        np.nan,
    )
    df["Price_Percentage_Change"] = pd.to_numeric(pct_change, errors="coerce")

    # Join virtual price increase data by cage code
    df_virtual = df_virtual.rename(columns={"Cage": "Cage_Code"})
    df = df.merge(df_virtual, on="Cage_Code", how="left")

    # If missing, default threshold 0.1 → 10%
    df["Virtual_Price_Increase"] = pd.to_numeric(df.get("Virtual_Price_Increase"), errors="coerce").fillna(0.1) * 100.0

    df["Check_Price_Increase"] = (
        (df["New_Sales_Price"].notna())
        & (df["Old_Sales_Price"].notna())
        & df["Price_Percentage_Change"].notna()
        & (df["Price_Percentage_Change"] >= df["Virtual_Price_Increase"])
    ).astype(int)

    df["Total_Checks"] = df[
        ["Check_Customer", "Check_Revenue", "Check_Price_Decrease", "Check_Price_Increase"]
    ].sum(axis=1)

    # GMs
    df["New_GM"] = (df["New_Sales_Price"] - df["New_Cost_Price"]) / df["New_Sales_Price"]
    df["Old_GM"] = (df["Old_Sales_Price"] - df["Old_Cost_Price"]) / df["Old_Sales_Price"]

    df["Check_Marker"] = df["Total_Checks"].map(
        {4: "4 - Check immediately", 3: "3 - Check immediately", 2: "2 - Check", 1: "1 - Check", 0: "OK"}
    )

    # -------------------------
    # Step 8: MPG (from determined df)
    # -------------------------
    mpg_df = df_new.groupby("SKU")["MPG"].max().reset_index()
    df = df.merge(mpg_df, on="SKU", how="left")

    # -------------------------
    # Step 9: Formatting
    # -------------------------
    round_cols = [
        "New_Sales_Price",
        "New_Cost_Price",
        "Sales_Price_Increase",
        "Cost_Price_Increase",
        "Cost_Price_Increase_not_001",
        "New_GM",
        "Old_GM",
    ]
    for c in round_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").round(2)

    # Human-friendly flags
    for col in ["Check_Price_Increase", "Check_Price_Decrease", "Check_Revenue", "Check_Customer"]:
        df[col] = df[col].map({1: "Check", 0: "Ok"})

    df = df.rename(
        columns={
            "Sales_Price_Increase": "%_Sales_Price_Increase",
            "Cost_Price_Increase": "%_Cost_Price_Increase",
            "Cost_Price_Increase_not_001": "%_Cost_Price_Increase_not_001",
            "New_GM": "%_New_GM",
            "Old_GM": "%_Old_GM",
        }
    )

    # Percentage-string columns
    for col in ["%_Sales_Price_Increase", "%_New_GM", "%_Old_GM", "%_Cost_Price_Increase", "%_Cost_Price_Increase_not_001"]:
        df[col] = to_percentage_str(df[col])

    # Virtual threshold as integer percentage string
    vpi_num = pd.to_numeric(
        df["Virtual_Price_Increase"].astype(str).str.replace("%", "", regex=False).replace("nan", None),
        errors="coerce",
    ).round(0)
    df["Virtual_Price_Increase"] = vpi_num.astype("Int64").astype(str).where(vpi_num.notna(), "") + "%"

    # -------------------------
    # Step 10: Column ordering
    # -------------------------
    final_cols = [
        "Cage_Code",
        "Part_Number",
        "SKU",
        "PH3",
        "PH",
        "Count_of_Customers",
        "Revenue_Last_365_Days",
        "Stock_Quantity",
        "Stock_Value",
        "Price_Scales",
        "Price_Model_Used",
        "MPG",
        "New_Cost_Price",
        "Old_Cost_Price",
        "%_Cost_Price_Increase",
        "Old_Cost_Price_Validity",
        "Old_Cost_Price_Validity_Date",
        "Old_Cost_Price_not_001",
        "%_Cost_Price_Increase_not_001",
        "Old_Cost_Price_Validity_not_001",
        "Old_Cost_Price_Validity_Date_not_001",
        "New_Sales_Price",
        "Old_Sales_Price",
        "%_Sales_Price_Increase",
        "Virtual_Price_Increase",
        "Old_Sales_Price_Validity",
        "Old_Sales_Price_Validity_Date",
        "%_New_GM",
        "%_Old_GM",
        "Check_Marker",
        "Check_Price_Increase",
        "Check_Price_Decrease",
        "Check_Revenue",
        "Check_Customer",
        "Total_Checks",
        "Vendor_ID",
        "Vendor_Code_Cost_Price",
    ]

    # Ensure all final columns exist (create if missing to avoid KeyErrors)
    for c in final_cols:
        if c not in df.columns:
            df[c] = np.nan

    return df[final_cols]
