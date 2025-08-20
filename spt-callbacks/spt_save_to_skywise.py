"""Callback to append processed SPT data into the Skywise repository."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import dash
from dash import Input, Output, State, no_update
from requests.exceptions import HTTPError

import pandas as pd

from data_sources import get_spt_repository


def register_spt_save_callback(app: dash.Dash) -> None:
    """Register the callback that writes SPT results to the Skywise dataset."""

    @app.callback(
        Output("spt-save-notification", "style"),
        Output("spt-hide-notification-interval", "disabled"),
        Output("spt-hide-notification-interval", "n_intervals"),
        Output("output-data-upload-show-spin-spt", "style", allow_duplicate=True),
        Output("output-spt-process-msg-save", "children", allow_duplicate=True),
        Output("output-spt-process-msg-save", "className", allow_duplicate=True),
        Input("btn-save-spt", "n_clicks"),
        Input("spt-hide-notification-interval", "n_intervals"),
        State("spt-processed-store", "data"),
        State("spt-save-notification", "style"),
        prevent_initial_call=True,
    )
    def save_spt_to_skywise(
        n_clicks: int | None,
        n_intervals: int | None,
        stored_data: Dict[str, Any] | None,
        style: Dict[str, Any] | None,
    ) -> Tuple[Dict[str, Any], bool, int, Dict[str, Any], Any, Any]:
        """Append processed SPT archive rows to the Skywise repository.

        Returns:
            - spt-save-notification.style
            - spt-hide-notification-interval.disabled
            - spt-hide-notification-interval.n_intervals
            - output-data-upload-show-spin-spt.style
            - output-spt-process-msg-save.children
            - output-spt-process-msg-save.className
        """
        trigger_id = (dash.ctx.triggered_id or "") if hasattr(dash, "ctx") else ""

        # Hide popup after timer fires
        if trigger_id == "spt-hide-notification-interval":
            style = (style or {}).copy()
            style["display"] = "none"
            return style, True, 0, {}, no_update, no_update

        # Save button pressed
        if trigger_id == "btn-save-spt":
            if not stored_data or "archive" not in stored_data:
                return {"display": "none"}, True, 0, {}, "Please upload and process a catalog", "notification-badge show"

            try:
                archive_df = pd.DataFrame(stored_data["archive"])
                if archive_df.empty:
                    return {"display": "none"}, True, 0, {}, "Archive data is empty", "notification-badge show"

                # Read existing; if the dataset exists but has no commits, start from empty
                try:
                    spt_repo = get_spt_repository()
                    existing = spt_repo.read_table(format="pandas")
                except HTTPError as e:
                    if "does not have any committed transaction" in str(e):
                        existing = pd.DataFrame(columns=archive_df.columns)
                    else:
                        raise

                combined = pd.concat([existing, archive_df], ignore_index=True)
                spt_repo.write_table(combined)

                # Success: show toast (separate global toast already shows message)
                popup_style = {"display": "none"}
                return popup_style, False, 0, {}, "Data successfully appended to Skywise!", "notification-badge show"

            except Exception as exc:
                return {"display": "none"}, True, 0, {}, f"Error: {exc}", "notification-badge show"

        # No relevant trigger -> no changes
        return no_update, no_update, no_update, {}, no_update, no_update
