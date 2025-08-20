"""Callbacks to feed CPT output directly into the SPT upload input."""

from __future__ import annotations

from typing import Any, Tuple

import dash
from dash import Input, Output, State, dcc, no_update
from dash.exceptions import PreventUpdate

from spt-helpers.spt_import_from_cpt import process_cpt_output_for_spt


def register_handle_cpt_output_callbacks(app: dash.Dash) -> None:
    """Register callbacks that convert CPT OUTPUT into an SPT upload payload."""

    @app.callback(
        Output("upload-sales-data", "contents", allow_duplicate=True),
        Output("upload-sales-data", "filename", allow_duplicate=True),
        Output("output-spt-process-msg", "children", allow_duplicate=True),
        Output("output-spt-process-msg", "className", allow_duplicate=True),
        Output("sales-input-source", "data", allow_duplicate=True),
        Output("output-data-upload-show-spin-spt", "style", allow_duplicate=True),
        Input("cpt-confirmed", "data"),
        State("filtered-data-store", "data"),
        prevent_initial_call=True,
    )
    def handle_cpt_processing(confirmed: bool, cpt_data: dict | None) -> Tuple[Any, ...]:
        """When user confirms, transform CPT OUTPUT sheet into SPT upload contents.

        Returns:
            contents: data URL (xlsx, base64)
            filename: string for the virtual upload
            toast text + className for success
            a tag for 'sales-input-source' to track origin ("cpt")
            spinner style ({} to hide)
        """
        if not confirmed:
            raise PreventUpdate

        if not cpt_data:
            # No CPT data available -> do not overwrite existing upload UI
            return (
                no_update,
                no_update,
                "No CPT data found to use.",
                "notification-badge show",
                no_update,
                {},
            )

        try:
            output = process_cpt_output_for_spt(cpt_data)
        except Exception as exc:
            # Graceful failure: keep current upload, show a toast
            return (
                no_update,
                no_update,
                f"Could not prepare CPT output for SPT: {exc}",
                "notification-badge show",
                no_update,
                {},
            )

        contents = (
            "data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,"
            f"{output['content']}"
        )
        filename = output.get("filename", "CPT_output.xlsx")

        return (
            contents,
            filename,
            "Cost Price Tool output processed and ready.",
            "notification-badge show",
            "cpt",
            {},
        )
