"""Visibility / UI-toggling callbacks for the Cost Price Tool (CPT)."""

from __future__ import annotations

from typing import Dict, Tuple

from dash import Dash, Input, Output


def register_callbacks(app: Dash) -> None:
    """Register visibility-related callbacks for CPT."""

    @app.callback(
        Output("btn-clear", "style"),
        Output("process-and-initials-container-cpt", "style"),
        Input("upload-data", "contents"),
    )
    def toggle_cpt_clear_and_process_buttons(contents: str | None) -> Tuple[Dict, Dict]:
        """Show the Clear button and the initials+process container once a file is uploaded."""
        is_visible = bool(contents)
        base_style = {
            "display": "flex" if is_visible else "none",
            "justifyContent": "center",
            "alignItems": "center",
        }
        container_style = {"display": "flex" if is_visible else "none"}
        return base_style, container_style

    @app.callback(
        Output("cpt-download-and-link-buttons", "style"),
        Input("show-download-button", "data"),
    )
    def toggle_cpt_download_and_repo_buttons(show: bool | None) -> Dict:
        """Show/hide the Download + Save buttons after data has been processed."""
        if show:
            return {
                "display": "flex",
                "justifyContent": "center",
                "gap": "20px",
                "flexWrap": "wrap",
                "marginTop": "30px",
            }
        return {"display": "none"}
