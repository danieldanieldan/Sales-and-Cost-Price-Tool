"""Core pricing pipeline for determining Sales Prices (SPT)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import numpy as np
import pandas as pd


def process_sales_prices(
    Sales_Price_Input: pd.DataFrame,
    Conversion_Rates: pd.DataFrame,
    IPP_Price_model: pd.DataFrame,
    SKU_Exceptions_1: pd.DataFrame,
    IPP_Pricing_Model: pd.DataFrame,
    IPP_Price_Model_05: pd.DataFrame,
) -> pd.DataFrame:
    """Process uploaded cost/pricing input into final Sales Prices.

    The function:
      1) Drops placeholder/invalid prices (0.01 or 1 JPY),
      2) Normalizes dates and basic fields (SKU split, price breaks),
      3) Applies RA01 supplier discount to PB00, removes RA01 rows,
      4) Converts cost to USD using conversion rates,
      5) Attaches IPP price models and SKU exception GMs,
      6) Chooses final GM (exception > 1–4 model > model 05),
      7) Computes sales prices, enforces monotonic price breaks per SKU,
      8) Returns cleaned DataFrame ready for downstream steps.

    Returns:
        pd.DataFrame: processed output with the same columns as the original
        (plus derived ones like Sales_Price, Price_Model_Used, etc.), index reset.
    """
    # Copies for safety
    df = Sales_Price_Input.copy()
    df_rates = Conversion_Rates.copy()
    df_model = IPP_Price_model.copy()
    df_sku_exceptions = SKU_Exceptions_1.copy()
    df_pricing_model = IPP_Pricing_Model.copy()
    df_model_05 = IPP_Price_Model_05.copy()

    # ---------------------------------------------------------------------
    # 1) Clean duplicates & remove invalid “placeholder” prices
    # ---------------------------------------------------------------------
    df = df[~df["Condition_amount"].isin([0.01, "0.01"])]
    df = df[~((df["Condition_amount"] == 1) & (df["Currency"] == "JPY"))]

    df["Price_validity_from"] = pd.to_datetime(df["Price_validity_from"], errors="coerce")
    today = pd.to_datetime(datetime.today().date())
    df["Price_validity_from"] = df["Price_validity_from"].apply(lambda x: max(x, today) if pd.notna(x) else today)

    df["Original_Price"] = df["Condition_amount"]
    df = df.drop_duplicates()

    # ---------------------------------------------------------------------
    # 2) Split SKU into Part_Number and Cage_Code
    # ---------------------------------------------------------------------
    # Assumes SKU is in the form "<PN>:<CAGE...>"
    splits = df["SKU"].astype(str).str.split(":", n=1, expand=True)
    df["Part_Number"] = splits[0]
    df["Cage_Code"] = splits[1].str[-5:] if splits.shape[1] > 1 else ""

    # ---------------------------------------------------------------------
    # 3) Normalize price breaks
    # ---------------------------------------------------------------------
    df["Price_breaks"] = pd.to_numeric(df["Price_breaks"], errors="coerce").fillna(1).astype(int)
    df["Price_breaks"] = df["Price_breaks"].clip(lower=1)

    # ---------------------------------------------------------------------
    # 4) Apply RA01 supplier discount to PB00, then remove RA01
    # ---------------------------------------------------------------------
    # Take first RA01 per SKU (original logic)
    ra01 = df[df["Condition_type"] == "RA01"].groupby("SKU")["Condition_amount"].first()
    discount_multiplier = 1 - (ra01 / 100.0)  # if RA01 = -10, multiplier becomes 1.10? (matches original math)
    df["discount_multiplier"] = df["SKU"].map(discount_multiplier)

    mask_pb00 = (df["Condition_type"] == "PB00") & df["discount_multiplier"].notnull()
    df.loc[mask_pb00, "Condition_amount"] = (
        pd.to_numeric(df.loc[mask_pb00, "Condition_amount"], errors="coerce") * df.loc[mask_pb00, "discount_multiplier"]
    )

    df = df[df["Condition_type"] != "RA01"]
    df = df.drop(columns=["Condition_type", "discount_multiplier"], errors="ignore")

    # ---------------------------------------------------------------------
    # 5) Convert to USD
    # ---------------------------------------------------------------------
    df_rates = df_rates.rename(columns={"CURRENCY": "Currency", "RATE": "Rate"})
    df = df.merge(df_rates, on="Currency", how="left")
    df["Condition_amount"] = pd.to_numeric(df["Condition_amount"], errors="coerce") * pd.to_numeric(
        df["Rate"], errors="coerce"
    )
    df = df.rename(columns={"Currency": "Old_Currency"})
    df["Currency"] = "USD"

    # ---------------------------------------------------------------------
    # 6) Attach IPP Price Model (by Cage_Code)
    # ---------------------------------------------------------------------
    df_model = df_model.rename(columns={"2024_Price_Model": "Price_Model"})
    df = df.merge(df_model[["Cage_Code", "Price_Model"]], on="Cage_Code", how="left")
    df["Price_Model"] = pd.to_numeric(df["Price_Model"], errors="coerce")

    # ---------------------------------------------------------------------
    # 7) SKU Exceptions GM
    # ---------------------------------------------------------------------
    df_sku_exceptions = df_sku_exceptions.rename(columns={"GM": "GM_SKU_Exception"})
    df = df.merge(df_sku_exceptions[["SKU", "GM_SKU_Exception"]], on="SKU", how="left")

    # ---------------------------------------------------------------------
    # 8) GM from Pricing Model 1–4 (piecewise by Condition_amount)
    # ---------------------------------------------------------------------
    df["Condition_amount"] = pd.to_numeric(df["Condition_amount"], errors="coerce")

    df_pricing_model = df_pricing_model.rename(columns={"GM": "GM_1_to_4"})
    df_pricing_model["Greater_or_Equal"] = pd.to_numeric(df_pricing_model["Greater_or_Equal"], errors="coerce")

    def _find_gm_1_to_4(row: pd.Series) -> pd.Series:
        subset = df_pricing_model[
            (df_pricing_model["Pricing_Model"] == row["Price_Model"])
            & (row["Condition_amount"] >= df_pricing_model["Greater_or_Equal"])
        ]
        if not subset.empty:
            best = subset.loc[subset["Greater_or_Equal"].idxmax()]
            # Return same structure as original: GM, Pricing_Model, MPG, Greater_or_Equal
            return pd.Series(
                [best["GM_1_to_4"], best["Pricing_Model"], best.get("MPG"), best["Greater_or_Equal"]],
                index=["GM_1_to_4", "Pricing_Model", "MPG", "Greater_or_Equal"],
            )
        return pd.Series([np.nan, np.nan, np.nan, np.nan], index=["GM_1_to_4", "Pricing_Model", "MPG", "Greater_or_Equal"])

    df[["GM_1_to_4", "Pricing_Model", "MPG", "Greater_or_Equal"]] = df.apply(_find_gm_1_to_4, axis=1)

    # ---------------------------------------------------------------------
    # 9) GM from Model 05
    # ---------------------------------------------------------------------
    df_model_05 = df_model_05.rename(columns={"GM_Target": "GM_Model_05", "Cage_code": "Cage_Code"})
    df = df.merge(df_model_05[["Cage_Code", "GM_Model_05"]], on="Cage_Code", how="left")

    # ---------------------------------------------------------------------
    # 10) Determine Final GM precedence: SKU exception > 1–4 > model 05
    # ---------------------------------------------------------------------
    df["Final_GM"] = df["GM_Model_05"]
    df.loc[df["GM_1_to_4"].notnull(), "Final_GM"] = df["GM_1_to_4"]
    df.loc[df["GM_SKU_Exception"].notnull(), "Final_GM"] = df["GM_SKU_Exception"]

    df["Price_Model_Used"] = df["Price_Model"].astype("object")
    df.loc[df["GM_SKU_Exception"].notnull(), "Price_Model_Used"] = "SKU Exception"

    # ---------------------------------------------------------------------
    # 11) Compute Sales Price and enforce monotonic price breaks per SKU
    # ---------------------------------------------------------------------
    # Guard against divide-by-zero / null GMs
    df["Sales_Price"] = df["Condition_amount"] / (1 - pd.to_numeric(df["Final_GM"], errors="coerce"))

    # Keep the highest break <= Lot_Size per SKU, but also keep higher breaks that exceed Lot_Size
    df["is_lot_gte_price"] = pd.to_numeric(df["Lot_Size"], errors="coerce") >= pd.to_numeric(
        df["Price_breaks"], errors="coerce"
    )

    # Highest valid break per SKU (<= Lot_Size)
    lot_gte = df[df["is_lot_gte_price"]].copy()
    lot_gte["rank"] = lot_gte.groupby("SKU")["Price_breaks"].rank(method="first", ascending=False)
    lot_gte = lot_gte[lot_gte["rank"] == 1].drop(columns="rank")

    # Breaks where Lot_Size < Price_breaks
    lot_lt = df[~df["is_lot_gte_price"]].copy()

    # Combine and clean
    df = pd.concat([lot_lt, lot_gte], ignore_index=True).drop(columns="is_lot_gte_price", errors="ignore")

    # Ensure the smallest Price_break per SKU is 1
    df = df.sort_values(by=["SKU", "Price_breaks"])
    min_idx = df.groupby("SKU")["Price_breaks"].idxmin()
    df.loc[min_idx, "Price_breaks"] = 1

    # Remove rows where a higher break has >= previous Sales_Price
    df = df.sort_values(by=["SKU", "Price_breaks"])
    df["prev_Sales_Price"] = df.groupby("SKU")["Sales_Price"].shift()
    df["flag"] = df["prev_Sales_Price"].notna() & (df["Sales_Price"] >= df["prev_Sales_Price"])
    df["cumulative_flag"] = df.groupby("SKU")["flag"].transform(lambda s: s.cumsum().gt(0))
    df = df[df["cumulative_flag"] == False].copy()  # noqa: E712 (keep exact boolean comparison as original)
    df = df.drop(columns=["prev_Sales_Price", "flag", "cumulative_flag"], errors="ignore")

    # Ensure first price break per SKU is 1 again (after filtering)
    df = df.sort_values(by=["SKU", "Price_breaks"])
    min_idx2 = df.groupby("SKU")["Price_breaks"].idxmin()
    df.loc[min_idx2, "Price_breaks"] = 1

    return df.reset_index(drop=True)
