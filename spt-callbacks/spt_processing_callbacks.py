"""Callbacks for uploading, selecting sheets, processing, and exporting SPT data."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import base64
import io

import dash
import pandas as pd
from dash import Input, Output, State, dcc, no_update

from cpt-helpers.cpt_formatting import format_excel_worksheet
from spt-helpers.spt_formatting import apply_spt_formatting
from spt-helpers.spt_processing import spt_processing_vps
from utils.cpt_utils import columns_to_keep


def register_sales_price_callbacks(app: dash.Dash) -> None:
    """Register SPT upload/sheet-selection and processing/export callbacks."""

    @app.callback(
        Output("sheet-selection-spt", "options"),
        Output("sheet-selection-container-spt", "style"),
        Output("business-unit-selection-container", "style", allow_duplicate=True),
        Output("sales-upload-store", "data"),
        Output("sales-input-source", "data", allow_duplicate=True),
        Output("output-spt-process-msg-up", "children", allow_duplicate=True),
        Output("output-spt-process-msg-up", "className", allow_duplicate=True),
        Input("upload-sales-data", "contents"),
        Input("sheet-selection-spt", "value"),
        State("upload-sales-data", "filename"),
        State("sales-upload-store", "data"),
        State("sales-input-source", "data"),
        prevent_initial_call=True,
    )
    def handle_spt_upload_and_sheet_selection(
        contents: str | None,
        selected_sheet: str | None,
        filename: str | None,
        current_store: Dict[str, Any] | None,
        current_input_source: str | None,
    ) -> Tuple[Any, ...]:
        """Handle both uploading a file and choosing a sheet (if an Excel with multiple sheets)."""
        triggered_id = dash.ctx.triggered_id

        # -----------------------------
        # Handle file upload trigger
        # -----------------------------
        if triggered_id == "upload-sales-data":
            # If the upload originates from CPT piping, we just persist it and skip sheet handling here.
            if current_input_source == "cpt":
                temp_store = {"contents": contents, "filename": filename}
                return (
                    no_update,  # options
                    no_update,  # sheet container style
                    {"display": "block", "marginTop": "20px"},  # show business unit selection
                    temp_store,
                    no_update,  # keep sales-input-source as "cpt"
                    no_update,
                    no_update,
                )

            if contents is None:
                return (
                    [],  # options
                    {"display": "none"},  # sheet container style
                    {"display": "none"},  # business unit container style
                    None,  # store
                    None,  # input source
                    "Please upload a file.",
                    "notification-badge show",
                )

            # Decode and inspect file
            try:
                _, content_string = contents.split(",", 1)
            except ValueError:
                return (
                    [], {"display": "none"}, {"display": "none"}, None, None,
                    "Unsupported upload contents.", "notification-badge show"
                )

            decoded = base64.b64decode(content_string)
            file_io = io.BytesIO(decoded)

            temp_store: Dict[str, Any] = {"contents": contents, "filename": filename}

            if filename and "csv" in filename.lower():
                temp_store["selected_sheet"] = None
                return (
                    [],  # no sheet options for CSV
                    {"display": "none"},  # hide sheet selection
                    {"display": "block", "marginTop": "20px"},  # show business unit
                    temp_store,
                    "upload",
                    "CSV file uploaded successfully. Ready to process.",
                    "notification-badge show",
                )

            if filename and ("xls" in filename.lower()):
                try:
                    xls = pd.ExcelFile(file_io)
                    sheet_names = xls.sheet_names
                except Exception:
                    return (
                        [], {"display": "none"}, {"display": "none"}, None, None,
                        "Could not read Excel file.", "notification-badge show"
                    )

                if len(sheet_names) > 1:
                    options = [{"label": s, "value": s} for s in sheet_names]
                    temp_store["selected_sheet"] = None
                    return (
                        options,
                        {"display": "block"},  # show sheet dropdown
                        {"display": "none"},    # hide business unit until sheet chosen
                        temp_store,
                        "upload",
                        "Multiple sheets detected. Please select one to proceed.",
                        "notification-badge show",
                    )

                # Single-sheet Excel -> select it automatically
                only_sheet = sheet_names[0] if sheet_names else None
                temp_store["selected_sheet"] = only_sheet
                return (
                    [],  # no options to show
                    {"display": "none"},
                    {"display": "block", "marginTop": "20px"},
                    temp_store,
                    "upload",
                    "File with single sheet. Ready to process.",
                    "notification-badge show",
                )

            # Unsupported extension
            return (
                [], {"display": "none"}, {"display": "none"}, None, None,
                "Unsupported file format.", "notification-badge show"
            )

        # -----------------------------
        # Handle sheet selection trigger
        # -----------------------------
        if triggered_id == "sheet-selection-spt":
            if selected_sheet and current_store:
                current_store["selected_sheet"] = selected_sheet
                return (
                    no_update,
                    no_update,
                    {"display": "block", "marginTop": "20px"},
                    current_store,
                    no_update,  # keep current input source
                    "Ready to process.",
                    "notification-badge show",
                )
            return no_update, no_update, no_update, no_update, no_update, no_update, no_update

        # Fallback
        return no_update, no_update, no_update, no_update, no_update, no_update, no_update

    @app.callback(
        Output("spt-processed-store", "data", allow_duplicate=True),
        Output("output-spt-process-msg-proc", "children", allow_duplicate=True),
        Output("output-spt-process-msg-proc", "className", allow_duplicate=True),
        Output("output-data-upload-show-spin-spt", "style", allow_duplicate=True),
        Input("btn-process-sales", "n_clicks"),
        State("sales-upload-store", "data"),
        State("business-unit-selection", "value"),
        State("sales-input-source", "data"),
        State("filtered-data-store", "data"),
        State("upload-sales-data", "contents"),
        State("upload-sales-data", "filename"),
        prevent_initial_call=True,
    )
    def process_sales_data(
        n_clicks: int | None,
        uploaded_data: Dict[str, Any] | None,
        business_unit: str | None,
        input_source: str | None,
        filtered_data_store: Dict[str, Any] | None,
        upload_sales_data_contents: str | None,
        upload_sales_data_filename: str | None,
    ) -> Tuple[Dict[str, Any] | Any, str, str, Dict[str, Any]]:
        """Process uploaded file (or CPT output) and emit a formatted Excel + archive payload."""
        if not business_unit:
            return no_update, "Please select a Business Unit.", "notification-badge show", {}

        if not uploaded_data and input_source != "cpt":
            return no_update, "No file uploaded or CPT output selected.", "notification-badge show", {}

        filename: str | None = None
        base_sheets: Dict[str, pd.DataFrame]
        output_dict: Dict[str, Any]

        # ---------------------------------
        # Source: direct user upload
        # ---------------------------------
        if input_source == "upload":
            if not uploaded_data or not uploaded_data.get("contents"):
                return no_update, "No file uploaded.", "notification-badge show", {}

            contents = uploaded_data["contents"]
            filename = uploaded_data.get("filename")
            selected_sheet = uploaded_data.get("selected_sheet")

            try:
                _, content_string = contents.split(",", 1)
            except ValueError:
                return no_update, "Unsupported upload contents.", "notification-badge show", {}

            decoded = base64.b64decode(content_string)
            file_io = io.BytesIO(decoded)

            if filename and "csv" in filename.lower():
                df_input = pd.read_csv(file_io)
                base_sheets = {"Original": df_input}
            elif filename and ("xls" in filename.lower()):
                try:
                    df_input = pd.read_excel(file_io, sheet_name=selected_sheet)
                    file_io.seek(0)
                    base_sheets = pd.read_excel(file_io, sheet_name=None)
                except Exception as exc:
                    return no_update, f"Could not read Excel: {exc}", "notification-badge show", {}
            else:
                return no_update, "Unsupported file format.", "notification-badge show", {}

            output_dict = spt_processing_vps(df_input, business_unit)

        # ---------------------------------
        # Source: CPT output piped in
        # ---------------------------------
        elif input_source == "cpt":
            if not filtered_data_store:
                return no_update, "No CPT output available to append to.", "notification-badge show", {}

            if not upload_sales_data_contents or not upload_sales_data_filename:
                return no_update, "Missing CPT upload payload.", "notification-badge show", {}

            try:
                _, content_string = upload_sales_data_contents.split(",", 1)
            except ValueError:
                return no_update, "Invalid CPT upload contents.", "notification-badge show", {}

            decoded = base64.b64decode(content_string)
            file_io = io.BytesIO(decoded)
            filename_cpt = upload_sales_data_filename

            if "csv" in filename_cpt.lower():
                df_input = pd.read_csv(file_io)
                base_sheets = {"Original": df_input}
            elif "xls" in filename_cpt.lower():
                try:
                    base_sheets = pd.read_excel(file_io, sheet_name=None)
                    # Choose the first sheet as the input to the SPT pipeline
                    first_df = next(iter(base_sheets.values())) if base_sheets else pd.DataFrame()
                    df_input = first_df
                except Exception as exc:
                    return no_update, f"Could not read Excel from CPT: {exc}", "notification-badge show", {}
            else:
                return no_update, "Unsupported file format.", "notification-badge show", {}

            output_dict = spt_processing_vps(df_input, business_unit)
            # Bring over CPT sheets as DataFrames (already dict-of-lists)
            base_sheets = {k: pd.DataFrame(v) for k, v in (filtered_data_store or {}).items()}
            filename = filename_cpt

        else:
            return no_update, "Unknown input source.", "notification-badge show", {}

        # ---------------------------------
        # Build the final workbook
        # ---------------------------------
        output_excel = io.BytesIO()
        with pd.ExcelWriter(output_excel, engine="openpyxl") as writer:
            # 1) Original/CPT-based sheets
            for sheet_name, df in base_sheets.items():
                sheet_key = str(sheet_name).upper()
                df_to_write = df

                # When coming from CPT, normalize & format known CPT sheets
                if input_source == "cpt" and sheet_key in {"ALL", "OUTPUT", "UNKNOWN", "OTHERS", "INACTIVE"}:
                    df_to_write = columns_to_keep(pd.DataFrame(df_to_write))  # rename/keep
                df_to_write.to_excel(writer, sheet_name=str(sheet_name)[:31], index=False)

                if input_source == "cpt" and sheet_key in {"ALL", "OUTPUT", "UNKNOWN", "OTHERS", "INACTIVE"}:
                    ws = writer.sheets[str(sheet_name)[:31]]
                    format_excel_worksheet(ws, df_to_write)

            # 2) Derived SPT artifacts (skip the archive JSON list)
            for sheet_name, df in output_dict.items():
                if sheet_name == "archive":
                    continue
                pd.DataFrame(df).to_excel(writer, sheet_name=str(sheet_name)[:31], index=False)

            # 3) Apply SPT-specific formatting across certain sheets
            apply_spt_formatting(writer.book)

        output_excel.seek(0)
        encoded = base64.b64encode(output_excel.getvalue()).decode()

        # Decide filename for output
        out_filename = filename or "Sales_Tool_Output.xlsx"
        if out_filename == "Sales_Tool_Output.xlsx":
            final_name = "Processed_SPT_Output.xlsx"
        else:
            final_name = out_filename.replace(".xlsx", "_SPT.xlsx")

        return (
            {"content": encoded, "filename": final_name, "archive": output_dict.get("archive", None)},
            "Processed successfully. Ready to download.",
            "notification-badge show",
            {},
        )

    @app.callback(
        Output("spt-download", "data"),
        Input("btn-download-spt", "n_clicks"),
        State("spt-processed-store", "data"),
        prevent_initial_call=True,
    )
    def download_sales_output(n_clicks: int | None, stored_data: Dict[str, Any] | None):
        """Serve the processed workbook to the user."""
        if not stored_data:
            return no_update

        content = stored_data.get("content")
        filename = stored_data.get("filename", "Sales_Price_Tool_Output.xlsx")
        if not content:
            return no_update

        try:
            decoded = base64.b64decode(content)
        except Exception:
            return no_update

        buffer = io.BytesIO(decoded)
        return dcc.send_bytes(buffer.getvalue(), filename)
