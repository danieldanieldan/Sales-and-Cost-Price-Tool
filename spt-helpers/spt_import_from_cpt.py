"""Data parsing helper that prepares the CPT data to be used by the SPT"""

import pandas as pd
import io
import base64

def process_cpt_output_for_spt(sheet_dict: dict) -> dict:
    """
    Prepares the CPT output for processing by the SPT 
    when the user chooses it for processing.

    Parameters:
    - sheet_dict (dict): Dictionary with sheet names as keys and sheet DataFrames as values.

    Returns:
    - dict: A dictionary in the format required by spt-processed-store, containing:
        - 'content': base64-encoded Excel file
        - 'filename': a default filename string
        - 'archive': the raw dict version of the transformed DataFrame (for possible storage)
    """
    SHEET_NAME = "OUTPUT"
    
    # Only keep the PIR OUTPUT sheet
    if SHEET_NAME not in sheet_dict:
        raise ValueError(f"'{SHEET_NAME}' sheet not found in CPT output.")

    df = pd.DataFrame(sheet_dict[SHEET_NAME])

    # Required columns
    required_columns = [
        "vendor",
        "SKU",
        "plant",
        "calc_MOQ_MPQ",
        "calc_MOQ_SPQ",
        "calc_LT",
        "curr",
        "calculated_SPQ_rounding_profile",
        "purchasing_group",
        "manu_MN",
        "price_unit",
        "calc_valid_from",
        "calc_valid_to",
        "price_breaks",
        "calc_cost_price",
        "cond_type"
    ]
    
    df = df[required_columns]

    # Add required columns
    df["Lot_Size"] = df["calc_MOQ_SPQ"]
    df["Lot_Size"] = df["Lot_Size"].replace("", 1)
    df["Lot_Size"] = pd.to_numeric(df["Lot_Size"], errors="coerce").fillna(1)
    df["PART_NUMBER_"] = pd.NA
    df["CAGE_CODE_"] = pd.NA

    # Rename columns    
    rename_map = {
        "vendor": "Vendor_account",
        "SKU": "SKU",
        "plant": "Plant",
        "calc_MOQ_MPQ": "Minimum_Purchase_Qty",
        "calc_MOQ_SPQ": "Standard_Purchase_Qty",
        "calc_LT": "Leadtime_from_vendor",
        "curr": "Currency",
        "calculated_SPQ_rounding_profile": "Rounding_profile",
        "purchasing_group": "Purchasing_Group",
        "manu_MN": "Manufacturer_Material_Number",
        "price_unit": "Price_unit",
        "calc_valid_from": "Price_validity_from",
        "calc_valid_to": "Price_validity_until",
        "price_breaks": "Price_breaks",
        "calc_cost_price": "Condition_amount",
        "cond_type": "Condition_type"
    }

    df = df.rename(columns=rename_map)

    # Reorder to match SPT expectations, if needed
    df = df[list(rename_map.values()) + ["Lot_Size", "PART_NUMBER_", "CAGE_CODE_"]]

    # Prepare in-memory Excel file
    output_io = io.BytesIO()
    df.to_excel(output_io, index=False, sheet_name="Sheet1")
    output_io.seek(0)

    encoded_excel = base64.b64encode(output_io.read()).decode()

    return {
        "content": encoded_excel,
        "filename": "CPT_output.xlsx",
        "archive": df.to_dict(orient="records")
    }