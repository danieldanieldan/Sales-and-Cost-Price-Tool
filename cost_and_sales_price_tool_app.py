"""Dash application entrypoint.

This module wires the Dash app, layout, and callbacks together,
and provides a simple CLI entrypoint.
"""

from __future__ import annotations

import os
from dash import Dash

from layout import layout
from data_sources import load_cpt_prod, get_historical_pricing_dataset

# Callback registrations
from cpt_callbacks.upload_and_process import (
    register_callbacks as register_upload_callbacks,
)
from cpt_callbacks.visibility import (
    register_callbacks as register_visibility_callbacks_cpt,
)
from cpt_callbacks.download import (
    register_callbacks as register_download_callbacks,
)
from cpt_callbacks.save_to_skywise import (
    register_callbacks as register_save_callbacks,
)
from spt_callbacks.spt_processing_callbacks import (
    register_sales_price_callbacks,
)
from spt_callbacks.spt_save_to_skywise import (
    register_spt_save_callback,
)
from spt_callbacks.spt_process_data_from_cpt import (
    register_handle_cpt_output_callbacks,
)
from spt_callbacks.spt_visibility_callbacks import (
    register_visibility_callbacks,
)


def create_app() -> Dash:
    """Create and configure the Dash application.

    Returns:
        A fully configured Dash app instance with layout and callbacks registered.
    """
    app = Dash(__name__, suppress_callback_exceptions=True)
    app.title = "Catalog & Sales Price Tool"
    app.layout = layout

    # Register callbacks
    # CPT (Cost Price Tool)
    register_upload_callbacks(app)
    register_download_callbacks(app)
    register_save_callbacks(app)
    register_visibility_callbacks_cpt(app)

    # SPT (Sales Price Tool)
    register_sales_price_callbacks(app)
    register_spt_save_callback(app)
    register_handle_cpt_output_callbacks(app)
    register_visibility_callbacks(app)

    return app


def warmup_data() -> None:
    """Warm up frequently used datasets or caches."""
    # These calls preload data sources to avoid cold start delays.
    load_cpt_prod()
    get_historical_pricing_dataset()


def main() -> None:
    """Application entrypoint for CLI execution."""
    warmup_data()
    app = create_app()

    debug = os.getenv("DEBUG", "true").lower() in {"1", "true", "yes", "y"}
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8050"))

    app.run(debug=debug, host=host, port=port)


if __name__ == "__main__":
    main()
