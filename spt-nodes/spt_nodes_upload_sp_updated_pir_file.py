"""SPT nodes for creating 'Updated PIR' and 'Upload Sales Prices' outputs."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Optional

import numpy as np
import pandas as pd


def updated_pir_file_vps(
    sales_price_input_df: pd.DataFrame,
    cost_price_df: pd.DataFrame,
    df_rates: pd.DataFrame,
) -> pd.DataFrame:
    """Return the subset of the original input that did NOT match last-year cost entries.

    Steps (keeping original behavior):
    - Normalize/clip price breaks to >= 1
    - Clean placeholder prices (0.01 or 1 JPY)
    - Move RA01 (supplier discount) onto PB00 then drop RA01 rows
    - Convert to USD using conversion rates
    - Join against last-year cost data on a strict key; keep only non-matching rows
    - Return the unmatched subset from the original *uploaded* data (minus helper cols)
    """
    # --- Normalize price breaks on the *original* input, keep for later filtering output
    spi = sales_price_input_df.copy()
    spi["Price_breaks"] = (
        pd.to_numeric(spi["Price_breaks"], errors="coerce")
        .fillna(1)
        .astype(int)
        .clip(lower=1)
    )

    # Work on a cleaned copy for the matching logic; drop helper columns if present
    df = spi.drop(columns=["Lot_Size", "CAGE_CODE_", "PART_NUMBER_"], errors="ignore").copy()
    df2 = cost_price_df.copy()

    # --- Clean duplicates / remove invalid prices
    df = df[~df["Condition_amount"].isin([0.01, "0.01"])]
    df = df[~((df["Condition_amount"] == 1) & (df["Currency"] == "JPY"))]

    df["Price_validity_from"] = pd.to_datetime(df["Price_validity_from"], errors="coerce")
    today = pd.to_datetime(datetime.today().date())
    df["Price_validity_from"] = df["Price_validity_from"].apply(lambda x: max(x, today) if pd.notna(x) else today)

    df["Original_Price"] = df["Condition_amount"]
    df = df.drop_duplicates()

    # --- Split SKU into Part_Number / Cage_Code
    splits = df["SKU"].astype(str).str.split(":", n=1, expand=True)
    df["Part_Number"] = splits[0]
    if splits.shape[1] > 1:
        df["Cage_Code"] = splits[1].str[-5:]
    else:
        df["Cage_Code"] = ""

    # --- Apply RA01 supplier discount to PB00, then remove RA01 rows
    ra01 = df[df["Condition_type"] == "RA01"].groupby("SKU")["Condition_amount"].first()
    discount_map = 1 - (ra01 / 100.0)
    df["discount_multiplier"] = df["SKU"].map(discount_map)

    mask_pb00 = (df["Condition_type"] == "PB00") & df["discount_multiplier"].notnull()
    df.loc[mask_pb00, "Condition_amount"] = (
        pd.to_numeric(df.loc[mask_pb00, "Condition_amount"], errors="coerce") * df.loc[mask_pb00, "discount_multiplier"]
    )

    df = df[df["Condition_type"] != "RA01"]
    df = df.drop(columns=["Condition_type", "discount_multiplier"], errors="ignore")

    # --- Convert to USD
    rates = df_rates.rename(columns={"CURRENCY": "Currency", "RATE": "Rate"})
    df = df.merge(rates, on="Currency", how="left")
    df["Condition_amount"] = pd.to_numeric(df["Condition_amount"], errors="coerce") * pd.to_numeric(
        df["Rate"], errors="coerce"
    )
    df = df.rename(columns={"Currency": "Old_Currency"})
    df["Currency"] = "USD"

    # --- Prepare matching join with last-year cost
    df["Condition_amount"] = df["Condition_amount"].round(1)
    df2["Price_LastYear"] = pd.to_numeric(df2["Price_LastYear"], errors="coerce").round(1)

    # Ensure string comparison where required in the strict join
    df = df.applymap(lambda x: str(x) if pd.notnull(x) else x)
    df2 = df2.applymap(lambda x: str(x) if pd.notnull(x) else x)

    keep_cols = [
        "SKU",
        "ValidTo_LastYear",
        "Purchasing_Group_Cost_Price",
        "Lead_Time_Cost_Price",
        "Vendor_Code_Cost_Price",
        "Scales_LastYear",
        "Price_LastYear",
        "Validity",
    ]
    df2 = df2[keep_cols]

    joined = df.merge(
        df2,
        left_on=[
            "SKU",
            "Price_validity_until",
            "Purchasing_Group",
            "Leadtime_from_vendor",
            "Vendor_account",
            "Price_breaks",
            "Condition_amount",
        ],
        right_on=[
            "SKU",
            "ValidTo_LastYear",
            "Purchasing_Group_Cost_Price",
            "Lead_Time_Cost_Price",
            "Vendor_Code_Cost_Price",
            "Scales_LastYear",
            "Price_LastYear",
        ],
        how="left",
    )

    # Keep only unmatched
    unmatched = joined[joined["Validity"].isnull()]

    # Identify unmatched (SKU, Price_breaks) pairs
    unique_sku_scale = unmatched[["SKU", "Price_breaks"]].drop_duplicates()

    # Filter the original (string-normalized) *input* to return only unmatched items
    spi_str = spi.applymap(lambda x: str(x) if pd.notnull(x) else x)
    final_df = spi_str.merge(unique_sku_scale, on=["SKU", "Price_breaks"], how="inner")

    return final_df.drop(columns=["Lot_Size", "CAGE_CODE_", "PART_NUMBER_"], errors="ignore")


def upload_sales_price_vps(
    determined_sales_price_df: pd.DataFrame,
    filter_prices_year_df: pd.DataFrame,
) -> pd.DataFrame:
    """Build the 'Upload Sales Prices' template from determined prices and last-year prices.

    Behavior preserved:
      - Filter out deletion-marked historical records, normalize scales,
      - Join for prior year comparison, keep rows with meaningful differences or new SKUs,
      - Pivot price breaks into columns (PRICEPER/NewPrice + numbered SCALESx/NewPricex),
      - Format validity dates and final column order.
    """
    df = determined_sales_price_df.copy()
    df4 = filter_prices_year_df.copy()

    # Only keep non-deleted historical prices
    df4 = df4[df4["condition_deletion_mark_cond"] == ""]
    df4 = df4.drop(columns=["Validity"], errors="ignore")
    df4["Scales_LastYear"] = df4["Scales_LastYear"].replace(0, 1)
    df4 = df4.rename(columns={"Scales_LastYear": "Price_breaks"})
    df4 = df4[["SKU", "Price_LastYear", "Price_breaks", "ValidTo_LastYear"]]

    # Restrict to SKUs present in current determination
    unique_sku = df["SKU"].drop_duplicates()
    df4 = df4[df4["SKU"].isin(unique_sku)]

    # Prepare join keys
    df4 = df4.rename(columns={"SKU": "sku2", "Price_breaks": "Price_break"})

    df = df.merge(
        df4,
        left_on=["SKU", "Price_breaks", "Price_validity_until"],
        right_on=["sku2", "Price_break", "ValidTo_LastYear"],
        how="left",
    )

    # Compute difference vs last year
    df["Sales_Price_Increase"] = df["Sales_Price"] - df["Price_LastYear"]
    df["Sales_Price_Increase"] = pd.to_numeric(df["Sales_Price_Increase"], errors="coerce").fillna(100.0)

    # Keep changes (>= 0.01 abs) or brand new (no last year)
    df = df[(df["sku2"].notna() & (df["Sales_Price_Increase"].abs() >= 0.01)) | df["sku2"].isna()]
    df = df.drop(columns=["sku2", "Price_break", "ValidTo_LastYear", "Price_LastYear", "Sales_Price_Increase"], errors="ignore")

    # Rank breaks per (Cage_Code, Part_Number) – preserved from original
    df["row_num"] = df.groupby(["Cage_Code", "Part_Number"])["Price_breaks"].rank(method="first").astype(int)
    max_price_breaks: int = int(df["row_num"].max()) if not df["row_num"].empty else 1

    # Pivot breaks to columns
    df_pivot = df.pivot_table(
        index=["Cage_Code", "Part_Number", "Price_validity_from", "Price_validity_until", "Currency", "Lot_Size"],
        columns="row_num",
        values=["Price_breaks", "Sales_Price"],
        aggfunc="first",
    )

    df_pivot.columns = [f"{col[1]}_{'Scales' if col[0] == 'Price_breaks' else 'NewPrice'}" for col in df_pivot.columns]
    df_pivot = df_pivot.reset_index()

    # Rename base fields and format
    df_pivot = df_pivot.rename(
        columns={
            "1_Scales": "PRICEPER",
            "1_NewPrice": "NewPrice",
            "Price_validity_from": "validfrom",
            "Price_validity_until": "validto",
            "Currency": "CURR",
        }
    )

    # Validity formatting
    df_pivot["validfrom"] = pd.to_datetime(df_pivot["validfrom"], errors="coerce").dt.strftime("%Y%m%d")
    df_pivot["validto"] = (
        pd.to_datetime(df_pivot["validto"].astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y%m%d")
    )

    # Round main price
    df_pivot["NewPrice"] = pd.to_numeric(df_pivot["NewPrice"], errors="coerce").round(2)

    # For additional breaks, create NewPrice1/SCALES1, NewPrice2/SCALES2, ...
    for i in range(2, max_price_breaks + 1):
        np_col = f"{i}_NewPrice"
        sc_col = f"{i}_Scales"
        if np_col in df_pivot.columns:
            df_pivot[f"NewPrice{i-1}"] = pd.to_numeric(df_pivot[np_col], errors="coerce").round(2)
            df_pivot[f"SCALES{i-1}"] = df_pivot.get(sc_col)
            df_pivot.drop(columns=[np_col, sc_col], inplace=True, errors="ignore")

    # Final shape & order
    df_pivot = df_pivot.drop(columns="Lot_Size", errors="ignore").rename(columns={"Cage_Code": "Cage", "Part_Number": "PN"})
    df_pivot = df_pivot.sort_values(by=["NewPrice"], na_position="last")
    df_pivot["NewPrice"] = df_pivot["NewPrice"].where(df_pivot["NewPrice"].notna(), "Price could not be calculated")

    base_cols = ["Cage", "PN", "NewPrice", "PRICEPER", "validfrom", "validto", "CURR"]

    # Gather SCALESx/NewPricex pairs in numeric order (SCALES before NewPrice at each x)
    suffix_cols = sorted(
        [c for c in df_pivot.columns if re.match(r"(SCALES|NewPrice)\d+$", c)],
        key=lambda c: (int(re.search(r"\d+", c).group()), 0 if c.startswith("SCALES") else 1),
    )

    ordered_cols = [c for c in base_cols + suffix_cols if c in df_pivot.columns]
    df_pivot = df_pivot[ordered_cols]

    # Stable sort by PN for readability
    df_pivot = df_pivot.sort_values(by="PN", ascending=True)

    return df_pivot
