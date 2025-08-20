"""Visibility + small UX callbacks for the Sales Price Tool (SPT)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import dash
from dash import Input, Output, State, no_update

from utils.spt_utils import create_badge


def register_visibility_callbacks(app: dash.Dash) -> None:
    """Register SPT visibility and small UX callbacks."""

    @app.callback(
        Output("sales-tool-cpt-output-container", "style"),
        Input("show-download-button", "data"),
    )
    def toggle_cpt_output_button(filtered_data: Any) -> Dict[str, Any]:
        """Show the 'Use Output from CPT' button group when CPT has produced data."""
        if filtered_data:
            return {
                "display": "flex",
                "gap": "12px",
                "alignItems": "center",
                "flexShrink": "0",
                "whiteSpace": "nowrap",
            }
        return {"display": "none"}

    @app.callback(
        Output("btn-process-sales", "disabled"),
        Input("sales-upload-store", "data"),
    )
    def disable_process_button(upload_data: Dict[str, Any] | None) -> bool:
        """Disable Process button until an upload (or CPT piping) is present."""
        return not bool(upload_data)

    @app.callback(
        Output("show-cpt-confirmation", "data"),
        Input("btn-use-cpt-output", "n_clicks"),
        Input("cancel-cpt-confirm", "n_clicks"),
        prevent_initial_call=True,
    )
    def toggle_modal(btn_click: int | None, cancel_click: int | None) -> bool | Any:
        """Open/close the CPT confirmation modal."""
        triggered_id = dash.ctx.triggered_id
        if triggered_id == "btn-use-cpt-output":
            return True
        if triggered_id == "cancel-cpt-confirm":
            return False
        return no_update

    @app.callback(
        Output("cpt-confirmation-modal", "style"),
        Input("show-cpt-confirmation", "data"),
    )
    def toggle_modal_visibility(show: bool | None) -> Dict[str, Any]:
        """Control modal visibility via inline style."""
        return {
            "position": "absolute",
            "top": 0,
            "left": 0,
            "right": 0,
            "bottom": 0,
            "backgroundColor": "rgba(0, 0, 0, 0.5)",
            "zIndex": 1000,
            "justifyContent": "center",
            "alignItems": "center",
            "display": "flex" if show else "none",
        }

    @app.callback(
        Output("show-cpt-confirmation", "data", allow_duplicate=True),
        Output("cpt-confirmed", "data", allow_duplicate=True),
        Input("confirm-cpt-confirm", "n_clicks"),
        prevent_initial_call=True,
    )
    def confirm_and_continue(n_clicks: int | None) -> Tuple[bool, bool]:
        """On confirm, hide modal and flag that CPT output should be used."""
        return False, True

    @app.callback(
        Output("spt-download-and-link-buttons", "style"),
        Input("spt-processed-store", "data"),
    )
    def toggle_spt_download_and_repo_buttons(show: Dict[str, Any] | None) -> Dict[str, Any]:
        """Show Download/Save buttons after processing completes."""
        return {"display": "flex"} if show else {"display": "none"}

    @app.callback(
        Output("btn-clear-sales-upload", "style"),
        Input("upload-sales-data", "contents"),
    )
    def toggle_clear_button(show: str | None) -> Dict[str, Any]:
        """Show the Clear button when there is uploaded content."""
        return {
            "display": "flex" if show else "none",
            "textAlign": "center",
            "justifyContent": "center",
            "alignItems": "center",
        }

    @app.callback(
        Output("upload-badge", "children"),
        Output("cpt-badge", "children"),
        Input("sales-input-source", "data"),
    )
    def update_badges(source: str | None):
        """Render a small badge next to whichever source is active (upload vs CPT)."""
        if source == "upload":
            return create_badge(), None
        if source == "cpt":
            return None, create_badge()
        return None, None

    @app.callback(
        Output("upload-sales-data", "contents", allow_duplicate=True),
        Output("upload-sales-data", "filename", allow_duplicate=True),
        Output("sales-upload-store", "data", allow_duplicate=True),
        Input("btn-clear-sales-upload", "n_clicks"),
        prevent_initial_call=True,
    )
    def clear_sales_upload(n_clicks: int | None):
        """Clear the upload component and its backing store."""
        return None, None, {}

    @app.callback(
        Output("sales-input-source", "data", allow_duplicate=True),
        Output("business-unit-selection-container", "style", allow_duplicate=True),
        Input("btn-clear-sales-upload", "n_clicks"),
        prevent_initial_call=True,
    )
    def clear_sales_input_source(n_clicks: int | None):
        """Reset the sales input source and hide the business unit container on clear."""
        if n_clicks:
            return None, {"display": "none"}
        return no_update, no_update
