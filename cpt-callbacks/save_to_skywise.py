"""Callbacks to append processed CPT data to the Skywise repository."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import pandas as pd
from dash import Dash, Input, Output, State, ctx, no_update

from constants.cpt_constants import rename_columns
from data_sources import get_historical_pricing_dataset

# Reuse the Dataset handle process-wide
historical_pricing_catalogs_all = get_historical_pricing_dataset()


def register_callbacks(app: Dash) -> None:
    """Register 'Save to Skywise' callbacks on the provided Dash app."""

    @app.callback(
        Output("hide-notification-interval", "disabled"),
        Output("hide-notification-interval", "n_intervals"),
        Output("output-data-upload-save", "children", allow_duplicate=True),
        Output("output-data-upload-save", "className", allow_duplicate=True),
        Output("output-data-upload-show-spin", "style", allow_duplicate=True),
        Input("btn-save-all", "n_clicks"),
        Input("hide-notification-interval", "n_intervals"),
        State("filtered-data-store", "data"),
        prevent_initial_call=True,
    )
    def save_to_skywise(
        n_clicks: int | None,
        n_intervals: int | None,
        processed_data: Dict[str, Any] | None,
    ) -> Tuple[bool | Any, int | Any, Any, Any, Dict[str, Any]]:
        """Append the 'ALL' sheet to the Skywise dataset.

        Behavior:
        - When triggered by the save button, validates and serializes the 'ALL' sheet,
          aligns columns to the expected schema, appends to existing data, and writes.
        - When triggered by the interval, hides the notification again.

        Returns:
            Tuple of (interval_disabled, interval_count, toast_message, toast_class, spinner_style).
        """
        trigger_id = ctx.triggered_id

        # Interval tick → hide notification by disabling it and reset its counter.
        if trigger_id == "hide-notification-interval":
            return True, 0, no_update, no_update, {}

        # Save button clicked
        if trigger_id == "btn-save-all":
            # Validate presence of processed data with an 'ALL' sheet.
            if not processed_data or "ALL" not in processed_data:
                return True, 0, None, no_update, {}

            df_all = pd.DataFrame(processed_data["ALL"])
            if df_all.empty:
                return True, 0, None, no_update, {}

            # Normalize raw supplier columns to strings for consistency when appending.
            raw_sup_cols = [
                "sup_pn", "macro_pn", "sup_descr", "sup_price", "sup_curr",
                "sup_LT_WKs", "sup_LT_BDs", "sup_LT_CDs", "sup_cage",
                "sup_valid_from", "sup_valid_to", "sup_MOQ", "sup_SPQ",
                "sup_MOV", "sup_UoM",
            ]
            for col in raw_sup_cols:
                if col in df_all.columns:
                    df_all[col] = df_all[col].astype(str)

            # Read existing data (or start from empty if read fails or empty dataset).
            try:
                existing = historical_pricing_catalogs_all.read_table(format="pandas")
            except Exception:
                existing = pd.DataFrame()

            # Align columns to the expected schema (subset of keys present).
            cols_expected = list(rename_columns.keys())
            cols_present = [c for c in cols_expected if c in df_all.columns]
            df_all_filtered = df_all[cols_present].copy()

            # Append and write back
            combined = (
                pd.concat([existing, df_all_filtered], ignore_index=True)
                if not existing.empty
                else df_all_filtered
            )
            try:
                historical_pricing_catalogs_all.write_table(combined)
            except Exception as exc:
                return True, 0, f"Error: {exc}", "notification-badge-left show", {}

            # Start the hide-notification timer (enable interval)
            return (
                False,  # enable interval
                0,      # reset counter
                "Data successfully appended to Skywise!",
                "notification-badge-left show",
                {},     # spinner off
            )

        # Fallback: no actionable trigger
        return no_update, no_update, no_update, no_update, {}
