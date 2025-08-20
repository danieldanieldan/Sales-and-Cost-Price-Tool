"""Upload, preprocess, and filter callbacks for the Cost Price Tool (CPT)."""

from __future__ import annotations

import base64
from typing import Any, Dict, List, Tuple

import pandas as pd
from dash import Dash, Input, Output, State, ctx, no_update

from cpt-helpers.cpt_catalog_preprocessing import catalog_preprocessing
from cpt-helpers.cpt_processing import processing
from cpt-helpers.cpt_process_sheets import process_sheets
from data_sources import load_cpt_prod
from utils.cpt_utils import join_catalog_sw_data, parse_data

# ---------------------------------------------------------------------------
# Cached Skywise dataset (process-wide)
# ---------------------------------------------------------------------------
cpt_prod: pd.DataFrame = load_cpt_prod()


def _build_dropdown_options(
    df: pd.DataFrame,
) -> Tuple[
    List[Dict[str, str]],
    List[Dict[str, str]],
    List[Dict[str, str]],
    List[Dict[str, str]],
]:
    """Create dropdown option lists for  PH, Vendor ID, Cage Code, and PH name."""
    _ph_opts = [
        {"label": str(v), "value": str(v)} for v in df["_ph"].dropna().unique()
    ]
    vendor_id_opts = [
        {"label": str(v), "value": str(v)} for v in df["vendor"].dropna().unique()
    ]
    cage_code_opts = [
        {"label": str(v), "value": str(v)} for v in df["cage_code"].dropna().unique()
    ]
    product_hierarchy_opts = [
        {"label": str(v), "value": str(v)} for v in df["ph3_descr"].dropna().unique()
    ]
    return _ph_opts, vendor_id_opts, cage_code_opts, product_hierarchy_opts


def _process_single_sheet(
    contents: str, filename: str, selected_sheet: str | None
) -> pd.DataFrame:
    """Parse upload contents, run preprocessing + processing, and return a DataFrame."""
    if "," not in contents:
        raise ValueError("Invalid contents format (expected data URL).")
    df = parse_data(contents, filename, selected_sheet)
    df_pre = catalog_preprocessing(df)
    df_join = join_catalog_sw_data(df_pre, cpt_prod)
    df_proc = processing(df_join)
    return df_proc


def register_callbacks(app: Dash) -> None:
    """Register CPT upload/process/clear callbacks on the provided Dash app."""

    @app.callback(
        Output("sheet-selection", "options"),
        Output("sheet-selection-container", "style"),
        Output("processed-data-store", "data"),
        Output("filtered-data-store", "data"),
        Output("-ph-selection", "options"),
        Output("vendor-id-selection", "options"),
        Output("cage-code-selection", "options"),
        Output("product-hierarchy-selection", "options"),
        Output("-ph-selection-container", "style"),
        Output("vendor-id-selection-container", "style"),
        Output("cage-code-selection-container", "style"),
        Output("product-hierarchy-selection-container", "style"),
        Output("output-data-upload", "children"),
        Output("output-data-upload", "className"),
        Output("output-data-upload-2", "children"),
        Output("output-data-upload-2", "className"),
        Output("output-data-upload-3", "children"),
        Output("output-data-upload-3", "className"),
        Output("output-data-upload-4", "children"),
        Output("output-data-upload-4", "className"),
        Output("output-data-upload-5", "children"),
        Output("output-data-upload-5", "className"),
        Output("output-data-upload-6", "children"),
        Output("output-data-upload-6", "className"),
        Output("output-data-upload-show-spin", "style"),
        Output("show-download-button", "data"),
        Input("upload-data", "contents"),
        Input("btn-process", "n_clicks"),
        Input("btn-clear", "n_clicks"),
        State("upload-data", "filename"),
        State("sheet-selection", "value"),
        State("processed-data-store", "data"),
        State("-ph-selection", "value"),
        State("vendor-id-selection", "value"),
        State("cage-code-selection", "value"),
        State("product-hierarchy-selection", "value"),
        State("file-type-store", "data"),
        State("user-name", "value"),
        prevent_initial_call=True,
    )
    def handle_upload_process_clear(
        contents: str | None,
        n_clicks_process: int | None,
        n_clicks_clear: int | None,
        filename: str | None,
        selected_sheet: str | None,
        processed_data: Dict[str, Any] | None,
        _ph: List[str] | None,
        vendor_id: List[str] | None,
        cage_code: List[str] | None,
        product_hierarchy: List[str] | None,
        file_type: Dict[str, Any] | None,  # kept for signature compatibility
        uploader_name: str | None,
    ):
        """Main handler for upload, process, and clear actions."""
        trigger_id = ctx.triggered_id

        # ----------------------------------------
        # Clear action
        # ----------------------------------------
        if trigger_id == "btn-clear":
            return (
                [], {"display": "none"}, None, None,
                [], [], [], [],
                {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                "Cleared. Please upload a file.", "notification-badge-left show",
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                {}, None,
            )

        # ----------------------------------------
        # Upload action
        # ----------------------------------------
        if trigger_id == "upload-data":
            # Validate minimal inputs
            if not contents or not filename:
                return (
                    [], {"display": "none"}, None, None,
                    [], [], [], [],
                    {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                    "Please upload a valid Excel file.", "notification-badge-left show",
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    {}, None,
                )

            # Excel with multiple sheets → ask user to choose a sheet.
            if "xls" in filename:
                try:
                    # Decode and inspect sheet names without processing
                    _ctype, content_b64 = contents.split(",", 1)
                    decoded = base64.b64decode(content_b64)
                    xls = pd.ExcelFile(decoded)
                    if len(xls.sheet_names) > 1:
                        sheet_options = [{"label": s, "value": s} for s in xls.sheet_names]
                        return (
                            sheet_options, {"display": "block", "marginBottom": "30px"},
                            None, None,
                            [], [], [], [],
                            {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                            no_update, no_update,
                            "Multiple sheets detected. Please select one to process.", "notification-badge-left show",
                            no_update, no_update,
                            no_update, no_update,
                            no_update, no_update,
                            no_update, no_update,
                            {}, None,
                        )
                    elif len(xls.sheet_names) == 1:
                        selected_sheet = xls.sheet_names[0]
                except Exception:
                    # Fallback: treat as single-sheet flow if inspection fails
                    pass

            # Single-sheet flow (or inferred single sheet)
            try:
                df_processed = _process_single_sheet(contents, filename, selected_sheet)
            except Exception:
                # Graceful no-op on parse/processing errors
                return (
                    [], {"display": "none"}, None, None,
                    [], [], [], [],
                    {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                    "Failed to process file. Please check the format.", "notification-badge-left show",
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    {}, None,
                )

            _opts, vendor_opts, cage_opts, ph_opts = _build_dropdown_options(df_processed)
            dropdown_visible = {"display": "block"}

            return (
                [], {"display": "none"},
                df_processed.to_dict("records"), None,
                _opts, vendor_opts, cage_opts, ph_opts,
                dropdown_visible, dropdown_visible, dropdown_visible, dropdown_visible,
                no_update, no_update,
                no_update, no_update,
                "File successfully processed. Please select filters.", "notification-badge-left show",
                no_update, no_update,
                no_update, no_update,
                {}, True,
            )

        # ----------------------------------------
        # Process action — filter using existing processed data
        # ----------------------------------------
        if trigger_id == "btn-process" and processed_data:
            df = pd.DataFrame.from_records(processed_data)
            filtered_sheets = process_sheets(
                df, _ph, vendor_id, product_hierarchy, cage_code, filename, uploader_name
            )
            filtered_data_serialized = {
                key: sheet_df.to_dict("records") for key, sheet_df in filtered_sheets.items()
            }

            return (
                no_update, {"display": "none"},
                no_update, filtered_data_serialized,
                no_update, no_update, no_update, no_update,
                {"display": "block"}, {"display": "block"}, {"display": "block"}, {"display": "block"},
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                "Data filtered successfully. Ready for download.", "notification-badge-left show",
                no_update, no_update,
                no_update, no_update,
                {}, True,
            )

        # ----------------------------------------
        # Process action — specific sheet chosen (no processed store yet)
        # ----------------------------------------
        if trigger_id == "btn-process" and selected_sheet:
            if not contents or not filename:
                return (
                    [], {"display": "none"}, None, None,
                    [], [], [], [],
                    {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                    "Please upload a valid Excel file.", "notification-badge-left show",
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    {}, None,
                )

            try:
                df_processed = _process_single_sheet(contents, filename, selected_sheet)
            except Exception:
                return (
                    [], {"display": "none"}, None, None,
                    [], [], [], [],
                    {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
                    "Failed to process sheet. Please check the format.", "notification-badge-left show",
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    no_update, no_update,
                    {}, None,
                )

            _opts, vendor_opts, cage_opts, ph_opts = _build_dropdown_options(df_processed)
            dropdown_visible = {"display": "block"}

            return (
                [], {"display": "none"},
                df_processed.to_dict("records"), None,
                _opts, vendor_opts, cage_opts, ph_opts,
                dropdown_visible, dropdown_visible, dropdown_visible, dropdown_visible,
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                no_update, no_update,
                "Sheet processed successfully. Please select filters.", "notification-badge-left show",
                no_update, no_update,
                {}, None,
            )

        # ----------------------------------------
        # Fallback — nothing actionable
        # ----------------------------------------
        return (
            [], {"display": "none"}, None, None,
            [], [], [], [],
            {"display": "none"}, {"display": "none"}, {"display": "none"}, {"display": "none"},
            no_update, no_update,
            no_update, no_update,
            no_update, no_update,
            no_update, no_update,
            no_update, no_update,
            "Please upload and process a file.", "notification-badge-left show",
            {}, None,
        )
