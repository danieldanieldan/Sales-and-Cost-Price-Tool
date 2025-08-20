"""Download callbacks for the Cost Price Tool (CPT).

Provides a single download action that appends processed sheets to the
original uploaded Excel file and returns a new *_CPT.xlsx for the user.
"""

from __future__ import annotations

import base64
import io
from typing import Any, Dict, Tuple

import pandas as pd
from dash import Dash, Input, Output, State, dcc, no_update

from cpt-helpers.cpt_formatting import format_excel_worksheet
from utils.cpt_utils import columns_to_keep


def register_callbacks(app: Dash) -> None:
    """Register CPT download-related Dash callbacks.

    Args:
        app: The Dash app instance.
    """

    @app.callback(
        Output("download-file", "data", allow_duplicate=True),
        Output("output-data-upload-show-spin-download", "style", allow_duplicate=True),
        Input("btn-download-excel", "n_clicks"),
        State("filtered-data-store", "data"),
        State("upload-data", "contents"),
        State("upload-data", "filename"),
        prevent_initial_call=True,
    )
    def download_file(
        n_clicks_excel: int | None,
        processed_data: Dict[str, Any] | None,
        contents: str | None,
        filename: str | None,
    ) -> Tuple[Any, Dict[str, Any]]:
        """Append processed sheets to the uploaded Excel and return a download.

        Behavior:
        - Reads the user's uploaded Excel file from `upload-data.contents`.
        - Appends each sheet in `filtered-data-store` (after column filtering).
        - Applies worksheet formatting via `format_excel_worksheet`.
        - Returns a new Excel file named with a `_CPT.xlsx` suffix.

        Returns:
            A tuple of (download payload or no_update, spinner style dict).
        """
        # Guard conditions: nothing to process or no file uploaded.
        if not processed_data or not contents or not filename:
            return no_update, {}

        # Expect a base64-encoded data URL.
        if "," not in contents:
            # Unexpected format; do nothing.
            return no_update, {}
        _content_type, content_b64 = contents.split(",", 1)

        try:
            original_bytes = base64.b64decode(content_b64)
        except Exception:
            # Invalid base64; do nothing.
            return no_update, {}

        # Load the original Excel into a buffer we can append to.
        # Note: openpyxl supports append (mode="a") when a valid workbook is present.
        output = io.BytesIO(original_bytes)

        try:
            with pd.ExcelWriter(output, engine="openpyxl", mode="a") as writer:
                for sheet_name, sheet_data in processed_data.items():
                    df_sheet = pd.DataFrame(sheet_data)
                    df_sheet = columns_to_keep(df_sheet)

                    # Excel sheet names are limited to 31 chars.
                    safe_sheet_name = sheet_name[:31]
                    df_sheet.to_excel(writer, sheet_name=safe_sheet_name, index=False)

                    worksheet = writer.sheets[safe_sheet_name]
                    format_excel_worksheet(worksheet, df_sheet)
        except Exception:
            # If anything goes wrong writing the workbook, do nothing gracefully.
            return no_update, {}

        output.seek(0)
        safe_name = filename.rsplit(".xlsx", 1)[0] + "_CPT.xlsx"
        return dcc.send_bytes(output.read(), safe_name), {}
