from __future__ import annotations

import numpy as np
import pandas as pd
from datetime import datetime


def process_fixed_sales_prices(
    Sales_Price_Input: pd.DataFrame,
    Conversion_Rates: pd.DataFrame
) -> pd.DataFrame:
    """
    Fixed Sales Price flow:
      - Clean input (dedupe, drop invalid), normalize break scales
      - Apply RA01 to PB00 as netting discount on cost
      - Convert cost to USD
      - Convert given Sales_Price to USD (from Sales_Price_Currency)
      - Normalize price breaks (keep highest <= Lot_Size; strictly increasing)
    """
    df = Sales_Price_Input.drop(columns=["CAGE_CODE_", "PART_NUMBER_"], errors="ignore").copy()
    rates_cost = Conversion_Rates.copy()
    rates_sales = Conversion_Rates.copy()

    # 1) Clean / de-dup / validity-from clamp to today
    df = df[~df["Condition_amount"].isin([0.01, "0.01"])]
    df = df[~((df["Condition_amount"] == 1) & (df["Currency"] == "JPY"))]
    df["Price_validity_from"] = pd.to_datetime(df["Price_validity_from"], errors="coerce")
    df["Price_validity_from"] = df["Price_validity_from"].apply(
        lambda x: max(x, pd.to_datetime(datetime.today().date())) if pd.notnull(x) else pd.to_datetime(datetime.today().date())
    )
    df["Original_Price"] = df["Condition_amount"]
    df = df.drop_duplicates()

    # 2) SKU split
    parts = df["SKU"].astype(str).str.split(":", n=1, expand=True)
    df["Part_Number"] = parts[0]
    df["Cage_Code"] = parts[1].str[-5:] if parts.shape[1] > 1 else ""

    # 3) Fix breaks
    df["Price_breaks"] = pd.to_numeric(df["Price_breaks"], errors="coerce").fillna(1).astype(int)
    df["Price_breaks"] = df["Price_breaks"].apply(lambda x: max(x, 1))

    # 4) Apply RA01 → PB00 netting on cost
    ra01 = df[df["Condition_type"] == "RA01"].groupby("SKU")["Condition_amount"].first()
    discount_map = (1 - pd.to_numeric(ra01, errors="coerce") / 100.0)
    df["discount_multiplier"] = df["SKU"].map(discount_map)
    mask_net = (df["Condition_type"] == "PB00") & df["discount_multiplier"].notnull()
    df.loc[mask_net, "Condition_amount"] = (
        pd.to_numeric(df.loc[mask_net, "Condition_amount"], errors="coerce") * df.loc[mask_net, "discount_multiplier"]
    )
    df = df[df["Condition_type"] != "RA01"].drop(columns=["Condition_type", "discount_multiplier"], errors="ignore")

    # 5) Convert Cost Price to USD
    rates_cost = rates_cost.rename(columns={"CURRENCY": "Currency", "RATE": "Rate"})
    df = df.merge(rates_cost, on="Currency", how="left")
    df["Condition_amount"] = pd.to_numeric(df["Condition_amount"], errors="coerce") * pd.to_numeric(df["Rate"], errors="coerce")
    df = df.rename(columns={"Currency": "Old_Currency"})
    df["Currency"] = "USD"

    # 6) Convert Sales Price to USD (from Sales_Price_Currency)
    #    Expect columns: Sales_Price (value), Sales_Price_Currency (ISO code)
    rates_sales = rates_sales.rename(columns={"CURRENCY": "Sales_Price_Currency", "RATE": "Sales_Price_Rate"})
    df = df.merge(rates_sales, on="Sales_Price_Currency", how="left")
    df["Sales_Price"] = pd.to_numeric(df["Sales_Price"], errors="coerce") * pd.to_numeric(df["Sales_Price_Rate"], errors="coerce")
    df = df.rename(columns={"Sales_Price_Currency": "Old_Sales_Price_Currency"})
    df["Sales_Price_Currency"] = "USD"

    # 7) Create informational columns (not used in fixed sales price flow)
    df["Price_Model"] = "Not Used due to fixed sales prices"
    df["GM_SKU_Exception"] = "Not Used due to fixed sales prices"
    df["Pricing_Model"] = "Not Used due to fixed sales prices"
    df["MPG"] = "Not Used due to fixed sales prices"
    df["Greater_or_Equal"] = "Not Used due to fixed sales prices"
    df["GM_1_to_4"] = "Not Used due to fixed sales prices"
    df["GM_Model_05"] = "Not Used due to fixed sales prices"
    df["Final_GM"] = "Not Used due to fixed sales prices"
    df["Price_Model_Used"] = "Not Used due to fixed sales prices"

    # Break logic: keep highest price break ≤ Lot_Size per SKU, then ensure strictly increasing sequence
    df["Lot_Size"] = pd.to_numeric(df.get("Lot_Size"), errors="coerce")
    df["is_lot_gte_price"] = df["Lot_Size"] >= df["Price_breaks"]

    lot_gte = df[df["is_lot_gte_price"]].copy()
    lot_gte["rank"] = lot_gte.groupby("SKU")["Price_breaks"].rank(method="first", ascending=False)
    lot_gte = lot_gte[lot_gte["rank"] == 1].drop(columns="rank")

    lot_lt = df[~df["is_lot_gte_price"]].copy()
    df = pd.concat([lot_lt, lot_gte], ignore_index=True).drop(columns="is_lot_gte_price", errors="ignore")

    # Ensure min price break == 1
    df = df.sort_values(["SKU", "Price_breaks"])
    min_idx = df.groupby("SKU")["Price_breaks"].idxmin()
    df.loc[min_idx, "Price_breaks"] = 1

    # Enforce strictly increasing sales prices with breaks (remove non-increasing)
    df = df.sort_values(["SKU", "Price_breaks"])
    df["prev_Sales_Price"] = df.groupby("SKU")["Sales_Price"].shift()
    df["flag"] = (df["prev_Sales_Price"].notna()) & (df["Sales_Price"] >= df["prev_Sales_Price"])
    df["cumulative_flag"] = df.groupby("SKU")["flag"].transform(lambda s: s.cumsum().gt(0))
    df = df[df["cumulative_flag"] == False].copy()
    df = df.drop(columns=["prev_Sales_Price", "flag", "cumulative_flag"], errors="ignore")

    # Final: ensure first price break per SKU is 1 again
    df = df.sort_values(["SKU", "Price_breaks"])
    min_idx = df.groupby("SKU")["Price_breaks"].idxmin()
    df.loc[min_idx, "Price_breaks"] = 1

    return df.reset_index(drop=True)
