"""Core processing pipeline for the Cost Price Tool (CPT).

Transforms a pre-joined catalog dataframe into a normalized, validated,
and enriched table ready for filtering/export.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from utils.cpt_utils import (
    check_null_like,
    price_breaker,
    process_cost_price,
    safe_float_conversion,
)


def processing(df: pd.DataFrame) -> pd.DataFrame:
    """Run the CPT processing pipeline on a pre-joined dataset.

    Expected input:
        - Columns such as: macro_pn, sup_cage, cage_code, sku_status, has_active_sku,
          cross_plant_material_status, src_vendor_number, sup_price, sup_curr,
          RA01_discount, sup_MOV, sup_SPQ, sup_MOQ, sup_LT_* processed fields,
          validity processed fields, planned_delivery_time_in_days, plannability_from_lotsize, etc.

    Returns:
        Processed DataFrame suitable for downstream filtering/export.
    """
    df = df.copy()

    # ------------------------------------------------------------------
    # Normalize object dtypes (trim whitespace)
    # ------------------------------------------------------------------
    df_obj = df.select_dtypes("object")
    df[df_obj.columns] = df_obj.apply(lambda s: s.astype(str).str.strip())

    # ------------------------------------------------------------------
    # SKU construction (prefer mm03 cage_code; fallback to supplier cage)
    # ------------------------------------------------------------------
    df["SKU"] = np.where(
        df["cage_code"].isnull() | (df["cage_code"] == "") | check_null_like(df["cage_code"]),
        df["macro_pn"].astype(str) + ":" + df["sup_cage"].astype(str),
        df["macro_pn"].astype(str) + ":" + df["cage_code"].astype(str),
    )

    # ------------------------------------------------------------------
    # Reduce rows: keep active + first non_active per part_number (by ranking)
    # ------------------------------------------------------------------
    # Treat status code as string consistently
    df["cross_plant_material_status"] = df["cross_plant_material_status"].astype(str)

    # Filter: keep non_active only when has_active_sku == 0; allow null/empty sku_status through
    df = df[
        ((df["sku_status"] != "non_active") | check_null_like(df["sku_status"]))
        | ((df["has_active_sku"] == 0) & (df["sku_status"] == "non_active"))
    ]

    # Ranking: prefer '40' over '30' over '50' (as in original mapping)
    ranking_map = {"40": 1, "30": 2, "50": 3}
    df["ranking"] = df["cross_plant_material_status"].map(ranking_map).fillna(0)

    # Collect all inactive cage codes per PN if needed
    df["all_inactive_cage_codes"] = np.where(
        (df["sku_status"] == "non_active") & (df["has_active_sku"] == 0),
        df.groupby("part_number")["cage_code"].transform(lambda s: ", ".join(s.dropna().astype(str).unique())),
        np.nan,
    )

    df["row"] = df.groupby("part_number")["ranking"].rank(method="first")
    df = df[
        ((df["row"] == 1) & (df["sku_status"] == "non_active"))
        | (df["sku_status"] == "active")
        | check_null_like(df["sku_status"])
    ].drop(columns=["row"])

    # Map status codes to user-friendly labels
    sku_conditions = [
        ((df["sku_status"] == "active") & (df["cross_plant_material_status"] == "20")),
        ((df["sku_status"] == "non_active") & (df["cross_plant_material_status"] == "30")),
        ((df["sku_status"] == "non_active") & (df["cross_plant_material_status"] == "40")),
        ((df["sku_status"] == "non_active") & (df["cross_plant_material_status"] == "50")),
        ((df["sku_status"] == "active") & (df["cross_plant_material_status"] == "60")),
        ((df["sku_status"] == "active") & (df["cross_plant_material_status"] == "70")),
        (df["cross_plant_material_status"] == "31"),
        check_null_like(df["sku_status"]),
    ]
    sku_values = [
        "SKU is active",
        "SKU is on hold",
        "SKU is active (use up stock)",
        "SKU is inactive",
        "SKU is active (Oxygen)",
        "SKU is active (block)",
        "A220 CRM",
        "SKU to be created",
    ]
    df["sku_status"] = np.select(sku_conditions, sku_values, default="SKU to be created")

    # Drop duplicate SKUs (prefer higher src_vendor_number)
    df = df.sort_values("src_vendor_number", ascending=False).drop_duplicates(["SKU"])

    # ------------------------------------------------------------------
    # Price normalization and currency
    # ------------------------------------------------------------------
    df["calc_cost_price"] = df["sup_price"].apply(process_cost_price)  # string "0.00" or ""
    df["calc_cost_price_num"] = df["calc_cost_price"].apply(safe_float_conversion)  # numeric for math

    df["curr"] = np.where(
        df["sup_curr"].isnull() | (df["sup_curr"] == ""),
        "check sup_curr",
        df["sup_curr"].astype(str).str.upper(),
    )

    # Numeric coercions
    for col in ("RA01_discount", "sup_MOV", "sup_SPQ", "sup_MOQ"):
        if col in df.columns:
            df[col] = df[col].apply(safe_float_conversion)

    # RA01 net price (only when discount is negative)
    df["RA01_cost_price"] = np.where(
        (~check_null_like(df["calc_cost_price"]))
        & (~check_null_like(df["RA01_discount"]))
        & (df["RA01_discount"] < 0.00),
        df["calc_cost_price_num"] * (1 - (-1 * df["RA01_discount"] / 100.0)),
        np.nan,
    )
    df["RA01_cost_price"] = df["RA01_cost_price"].apply(lambda x: f"{x:.2f}" if not pd.isnull(x) else "")

    # ------------------------------------------------------------------
    # Lead time calculation (CD priority, then BD → CD, then Wks → CD)
    # ------------------------------------------------------------------
    # Ensure *_processed are string-like for checks
    for col in ("sup_LT_CDs_processed", "sup_LT_BDs_processed", "sup_LT_WKs_processed"):
        if col in df.columns:
            df[col] = df[col].astype(str)

    df["calc_LT"] = np.where(
        ~check_null_like(df["sup_LT_CDs_processed"]),
        df["sup_LT_CDs_processed"],
        np.where(
            ~check_null_like(df["sup_LT_BDs_processed"]),
            np.ceil(pd.to_numeric(df["sup_LT_BDs_processed"], errors="coerce") / (5 / 7.0)),
            np.where(
                ~check_null_like(df["sup_LT_WKs_processed"]),
                pd.to_numeric(df["sup_LT_WKs_processed"], errors="coerce") * 7,
                "",
            ),
        ),
    )

    # Minimum lead time 7 days if 0
    df["calc_LT"] = np.where(df["calc_LT"].astype(str) == "0", "7", df["calc_LT"])
    df["calc_LT"] = pd.to_numeric(df["calc_LT"], errors="coerce")

    # ------------------------------------------------------------------
    # Validity windows
    # ------------------------------------------------------------------
    today = date.today()
    current_year = today.year
    next_year = current_year + 1

    # Inputs may be strings or dates; leave as-is when present
    df["calc_valid_from"] = np.where(
        (df["sup_valid_from_processed"].isnull() | (df["sup_valid_from_processed"] == ""))
        & (10 <= today.month <= 12),
        date(next_year, 1, 1),
        np.where(
            df["sup_valid_from_processed"].isnull() & (today.month < 10),
            date(current_year, 1, 1),
            df["sup_valid_from_processed"],
        ),
    )

    df["calc_valid_to"] = np.where(
        (df["sup_valid_to_processed"].isnull() | (df["sup_valid_to_processed"] == ""))
        & (10 <= today.month <= 12),
        date(next_year, 12, 31),
        np.where(
            df["sup_valid_to_processed"].isnull() & (today.month < 10),
            date(current_year, 12, 31),
            df["sup_valid_to_processed"],
        ),
    )

    # Format YYYYMMDD when given a 'YYYY-MM-DD' string
    df["calc_valid_from"] = np.where(
        df["calc_valid_from"].astype(str).str.match(r"\d{4}-\d{1,2}-\d{1,2}"),
        df["calc_valid_from"].astype(str).str.replace("-", "", regex=False),
        df["calc_valid_from"],
    )
    df["calc_valid_to"] = np.where(
        df["calc_valid_to"].astype(str).str.match(r"\d{4}-\d{1,2}-\d{1,2}"),
        df["calc_valid_to"].astype(str).str.replace("-", "", regex=False),
        df["calc_valid_to"],
    )

    # ------------------------------------------------------------------
    # MOQ/SPQ/MOV logic
    # ------------------------------------------------------------------
    # calc_cost_price_num already numeric
    df["calculated_MOQ_MOV"] = np.where(
        (df["calc_cost_price_num"] == 0.01),
        1,
        np.where(
            df["sup_MOV"].notnull() & df["calc_cost_price_num"].notnull(),
            np.where(
                df["sup_SPQ"].notnull()
                & (
                    np.ceil(df["sup_MOV"] / df["calc_cost_price_num"])
                    % (df["sup_SPQ"].replace(0, np.nan))
                    != 0
                ),
                np.ceil(df["sup_MOV"] / df["calc_cost_price_num"])
                + df["sup_SPQ"]
                - (np.ceil(df["sup_MOV"] / df["calc_cost_price_num"]) % df["sup_SPQ"].replace(0, np.nan)),
                np.ceil(df["sup_MOV"] / df["calc_cost_price_num"]),
            ),
            df["sup_MOV"],
        ),
    )

    df["calc_MOQ_SPQ"] = np.where(
        df[["calculated_MOQ_MOV", "sup_MOQ", "sup_SPQ"]].max(axis=1, skipna=True) > 1,
        df[["calculated_MOQ_MOV", "sup_MOQ", "sup_SPQ"]].max(axis=1, skipna=True),
        1,
    )

    df["calc_MOQ_MPQ"] = np.where(df["calc_MOQ_SPQ"] > 1, df["calc_MOQ_SPQ"], np.nan)

    # SPQ rounding profile
    spq_tmp = df["sup_SPQ"].copy()
    spq_tmp = spq_tmp.fillna(9999999).astype("Int64")
    df["calculated_SPQ_rounding_profile"] = np.where(
        (spq_tmp.isna()) | (spq_tmp == 9999999),
        "0001",
        spq_tmp.astype(str).str.pad(4, fillchar="0"),
    )
    df["sup_SPQ"] = np.where(spq_tmp == 9999999, "", spq_tmp)

    # ------------------------------------------------------------------
    # Quality checks
    # ------------------------------------------------------------------
    df["cage_code_check"] = np.where(
        (df["cage_code"] == "") | (df["cage_code"].isnull()),
        "no matching cage code from mm03",
        np.where(
            (df["sup_cage"] == "") | (df["sup_cage"].isnull()),
            "no supplier cage code",
            "cage code found",
        ),
    )

    df["SKU_count"] = df.groupby("SKU")["SKU"].transform("count")
    df["pn_count"] = df.groupby("part_number")["part_number"].transform("count")

    df["sku_duplicate_check"] = np.where(
        df["SKU_count"].astype(int) > 1, "SKU has a duplicate", "SKU has NO duplicates"
    )
    df["part_number_duplicate_check"] = np.where(
        df["pn_count"].astype(int) > 1, "part number has a duplicate", "part number has NO duplicates"
    )
    df = df.drop(columns=["SKU_count", "pn_count"])

    df["MOQ_check"] = np.where(
        df["sup_MOQ"].isnull() | (df["sup_MOQ"] == ""), "check MOQ", "MOQ is good"
    )

    try:
        df["price_validity_check"] = np.where(
            (df["sup_valid_from_processed"] < df["sup_valid_to_processed"])
            & (df["sup_valid_to_processed"] > date.today()),
            "supplier validity dates are good",
            "check price validity dates",
        )
    except Exception:
        df["price_validity_check"] = "check price validity dates"

    df["price_check"] = np.where(
        (df["calc_cost_price_num"].isnull()) | (df["calc_cost_price_num"] <= 0.03),
        "check price",
        "price is good",
    )

    df["leadtime_check"] = np.where(
        (df["sup_LT_CDs"].isnull() | (df["sup_LT_CDs"] == ""))
        & (df["sup_LT_BDs"].isnull() | (df["sup_LT_BDs"] == ""))
        & (df["sup_LT_WKs"].isnull() | (df["sup_LT_WKs"] == "")),
        "no supplier lead time",
        np.where(
            (df["calc_LT"] == 0) | (df["calc_LT"] > 365),
            "check calc_LT",
            np.where(
                (df["calc_LT"] == 199) | (df["calc_LT"] > 999),
                "dummy leadtime",
                "lead time is good",
            ),
        ),
    )

    # ------------------------------------------------------------------
    # Planned delivery fallback logic & final LT coercions
    # ------------------------------------------------------------------
    df["planned_delivery_time_in_days"] = pd.to_numeric(
        df["planned_delivery_time_in_days"], errors="coerce"
    )

    df["calc_LT"] = np.where(
        (df["plannability_from_lotsize"] == "plannable")
        & ((df["leadtime_check"] == "no supplier lead time") | (df["leadtime_check"] == "dummy leadtime")),
        df["planned_delivery_time_in_days"],
        np.where(
            (df["plannability_from_lotsize"] == "non plannable")
            & ((df["leadtime_check"] == "no supplier lead time") | (df["leadtime_check"] == "dummy leadtime"))
            & (df["planned_delivery_time_in_days"] > 199),
            df["planned_delivery_time_in_days"],
            np.where(
                (df["plannability_from_lotsize"] == "non plannable")
                & ((df["leadtime_check"] == "no supplier lead time") | (df["leadtime_check"] == "dummy leadtime"))
                & (df["planned_delivery_time_in_days"] <= 199),
                "199",
                np.where(
                    (df["calc_LT"] < 7) & (df["calc_LT"] != 0),
                    "7",
                    np.where(
                        (df["sku_status"] == "SKU to be created") & df["calc_LT"].isnull(),
                        "199",
                        df["calc_LT"],
                    ),
                ),
            ),
        ),
    )

    df["calc_LT"] = pd.to_numeric(df["calc_LT"], errors="coerce")
    df["planned_delivery_time_in_days"] = pd.to_numeric(
        df["planned_delivery_time_in_days"], errors="coerce"
    )

    df["LT_difference_%"] = ((df["calc_LT"] - df["planned_delivery_time_in_days"]) / df["planned_delivery_time_in_days"]) * 100
    df["LT_difference_%"] = np.where(
        df["planned_delivery_time_in_days"] == 0, np.nan, df["LT_difference_%"].round(2)
    )

    # ------------------------------------------------------------------
    # Final tidy-ups
    # ------------------------------------------------------------------
    df["cage_code"] = np.where(
        df["cage_code"].isnull() | (df["cage_code"] == ""),
        df["sup_cage"],
        df["cage_code"],
    )

    df["calc_LT"] = df["calc_LT"].apply(safe_float_conversion).astype("Int64")

    df["manu_MN"] = ""
    df["price_breaks"] = ""
    df["price_unit"] = "1"
    df["cond_type"] = "PB00"

    # Replace 'nan'/'NaN' strings with blank across object columns
    obj_cols = df.select_dtypes(include=["object"]).columns
    df[obj_cols] = df[obj_cols].replace({np.nan: "", "nan": "", "NaN": ""})

    # Price breaks: only if we have matrix columns like 'Scale2', 'Price*'
    if "Scale2" in df.columns:
        price_cols = [c for c in df.columns if str(c).startswith("Price")]
        for col in price_cols:
            df[col] = df[col].apply(process_cost_price)

        df["Scale1"] = df["calc_MOQ_SPQ"]
        df["Price1"] = df["calc_cost_price"]

        df_long = price_breaker(df)  # SKU, Scale_Price_Breaker, Price_Price_Breaker
        df = df_long.merge(df, on="SKU", how="left")

        df["price_breaks"] = df["Scale_Price_Breaker"]
        df["calc_cost_price"] = df["Price_Price_Breaker"]

        # Drop helper columns and any Scale*/Price* grids
        df = df.drop(columns=["Price_Price_Breaker", "Scale_Price_Breaker"], errors="ignore")
        scale_cols = [c for c in df.columns if str(c).startswith("Scale")]
        price_cols = [c for c in df.columns if str(c).startswith("Price")]
        df = df.drop(columns=scale_cols + price_cols, errors="ignore")

        # Finalize validity strings (if were date objects earlier)
        df["calc_valid_from"] = df["calc_valid_from"].astype(str)
        df["calc_valid_to"] = df["calc_valid_to"].astype(str)

    df = df.drop(columns="calc_cost_price_num", errors="ignore")
        
    return df
