"""Dash app layout.

This file defines the full page layout for the Cost Price Tool (CPT) and Sales
Price Tool (SPT). The structure, IDs, and CSS classes intentionally match the
existing app to avoid breaking callbacks or styling.
"""

from __future__ import annotations

from dash import dcc, html

# External links kept as constants to avoid inline magic strings.
SKYWISE_CPT_REPO_URL = (
    "https://core.skywise.com/workspace/dataset/preview/"
    "ri.foundry.main.dataset.8919960a-ca30-4e52-8385-2780382c9afd/master"
)
SKYWISE_SPT_REPO_URL = (
    "https://core.skywise.com/workspace/dataset/preview/"
    "ri.foundry.main.dataset.c7d00597-6599-47d8-99c8-5b9eb5c7e747/master"
)

# Expose `layout` as a module-level variable to preserve imports elsewhere.
layout: html.Div = html.Div(
    [
        # --- Global notifications & shared stores (CPT & SPT) ---
        html.Div(id="output-spt-process-msg", className="notification-badge"),
        html.Div(id="output-spt-process-msg-save", className="notification-badge"),
        html.Div(id="output-spt-process-msg-proc", className="notification-badge"),
        html.Div(id="output-spt-process-msg-up", className="notification-badge"),
        html.Div(id="output-data-upload", className="notification-badge-left"),
        html.Div(id="output-data-upload-2", className="notification-badge-left"),
        html.Div(id="output-data-upload-3", className="notification-badge-left"),
        html.Div(id="output-data-upload-4", className="notification-badge-left"),
        html.Div(id="output-data-upload-5", className="notification-badge-left"),
        html.Div(id="output-data-upload-6", className="notification-badge-left"),
        html.Div(id="output-data-upload-save", className="notification-badge-left"),
        dcc.Store(id="notification-store-cpt"),

        html.Div(
            [
                # ---------------- Cost Price Tool ---------------- #
                html.Div(
                    [
                        html.Div(
                            [
                                dcc.Loading(
                                    id="loading-spinner",
                                    type="circle",
                                    children=html.Div(id="output-data-upload-show-spin"),
                                    className="ring-spinner",
                                )
                            ],
                            className="loading-container-container",
                        ),
                        html.Div(
                            [
                                dcc.Loading(
                                    id="loading-spinner-cpt-2",
                                    type="circle",
                                    children=html.Div(
                                        id="output-data-upload-show-spin-download"
                                    ),
                                    className="ring-spinner",
                                )
                            ],
                            className="loading-container-container",
                        ),
                        html.Div(
                            [
                                html.H1("Cost Price Tool", className="app-title"),
                                html.Div(
                                    style={"height": "1px", "backgroundColor": "#333"}
                                ),
                            ],
                            className="header",
                            style={"marginTop": "0"},
                        ),
                        html.Div(
                            [
                                dcc.Upload(
                                    id="upload-data",
                                    children=html.Div(
                                        [
                                            "Drag and drop your catalog or ",
                                            html.A("Browse", className="upload-link"),
                                        ]
                                    ),
                                    className="upload-box",
                                ),
                                html.Button(
                                    "Clear",
                                    id="btn-clear",
                                    className="button primary full-width",
                                    style={"display": "none"},
                                ),
                            ],
                            style={"marginBottom": "30px"},
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="sheet-selection",
                                            placeholder="Select a Sheet",
                                            className="dropdown",
                                        )
                                    ],
                                    id="sheet-selection-container",
                                    style={"display": "none"},
                                )
                            ]
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                dcc.Input(
                                                    id="user-name",
                                                    type="text",
                                                    placeholder=(
                                                        "Please enter your initials "
                                                        "e.g. LIAU"
                                                    ),
                                                    className="input-box-with-icon",
                                                ),
                                                html.Span(
                                                    "i",
                                                    className="tooltip-icon inside-input",
                                                ),
                                                html.Div(
                                                    [
                                                        html.Div(
                                                            [
                                                                html.Ul(
                                                                    [
                                                                        html.Li(
                                                                            "Use 'test' if experimenting. "
                                                                            "Otherwise, provide your initials."
                                                                        )
                                                                    ]
                                                                )
                                                            ],
                                                            className="tooltip-content",
                                                        )
                                                    ],
                                                    className="tooltip-container",
                                                ),
                                            ],
                                            style={
                                                "position": "relative",
                                                "flex": "1",
                                            },
                                        ),
                                        html.Button(
                                            ["Process"],
                                            id="btn-process",
                                            className="button danger",
                                        ),
                                    ],
                                    className="input-row",
                                    style={
                                        "display": "flex",
                                        "alignItems": "center",
                                        "gap": "12px",
                                        "marginBottom": "30px",
                                        "width": "100%",
                                    },
                                )
                            ],
                            id="process-and-initials-container-cpt",
                            style={"display": "none", "width": "100%"},
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="cage-code-selection",
                                            placeholder="Select a Cage Code",
                                            multi=True,
                                            className="dropdown",
                                        )
                                    ],
                                    id="cage-code-selection-container",
                                    className="dropdown-contianer",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="vendor-id-selection",
                                            placeholder="Select a Vendor ID",
                                            multi=True,
                                            className="dropdown",
                                        )
                                    ],
                                    id="vendor-id-selection-container",
                                    className="dropdown-contianer",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="ph-selection",
                                            placeholder="Select a PH",
                                            multi=True,
                                            className="dropdown",
                                        )
                                    ],
                                    id="ph-selection-container",
                                    className="dropdown-contianer",
                                    style={"display": "none"},
                                ),
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="product-hierarchy-selection",
                                            placeholder="Select a Product Hierarchy",
                                            multi=True,
                                            className="dropdown",
                                        )
                                    ],
                                    id="product-hierarchy-selection-container",
                                    className="dropdown-contianer",
                                    style={"display": "none"},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Button(
                                    "Download Full Extract",
                                    id="btn-download-excel",
                                    className="button secondary",
                                ),
                                html.Button(
                                    "Save to Skywise",
                                    id="btn-save-all",
                                    className="button save",
                                ),
                            ],
                            id="cpt-download-and-link-buttons",
                            style={"display": "none"},
                            className="button-group",
                        ),
                        html.Div(
                            [
                                html.A(
                                    "Link to Skywise Repository",
                                    href=SKYWISE_CPT_REPO_URL,
                                    target="_blank",
                                    className="link",
                                )
                            ],
                            className="button-group",
                        ),
                        dcc.Interval(
                            id="hide-notification-interval",
                            interval=3000,
                            n_intervals=0,
                            max_intervals=1,
                            disabled=True,
                        ),
                        dcc.Loading(
                            id="loading-save",
                            type="circle",
                            children=html.Div(id="loading-output"),
                        ),
                        dcc.Store(id="processed-data-store", data={}),
                        dcc.Store(id="file-type-store", data={}),
                        dcc.Store(id="filtered-data-store", data={}),
                        dcc.Store(id="show-download-button", data={}),
                        dcc.Download(id="download-file"),
                    ],
                    className="tool-box",
                ),

                # ---------------- Sales Price Tool ---------------- #
                html.Div(
                    [
                        html.Div(
                            [
                                dcc.Loading(
                                    id="loading-spinner-spt",
                                    type="circle",
                                    children=html.Div(
                                        id="output-data-upload-show-spin-spt"
                                    ),
                                    className="ring-spinner",
                                )
                            ],
                            className="loading-container-container",
                        ),
                        html.Div(
                            [
                                html.H1("Sales Price Tool", className="app-title"),
                                html.Div(
                                    style={"height": "1px", "backgroundColor": "#333"}
                                ),
                            ],
                            className="header",
                            style={"marginTop": "0"},
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        dcc.Upload(
                                            id="upload-sales-data",
                                            children=html.Div(
                                                [
                                                    "Drag and drop your catalog or ",
                                                    html.A(
                                                        "Browse", className="upload-link"
                                                    ),
                                                ]
                                            ),
                                            className="upload-box",
                                        ),
                                        html.Div(id="upload-badge"),
                                    ],
                                    className="badge-container",
                                    style={"marginBottom": "30px"},
                                ),
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                dcc.Store(id="cpt-confirmed", data=False),
                                                html.Button(
                                                    "Use Output from the Cost Price Tool",
                                                    id="btn-use-cpt-output",
                                                    className="button danger full-width",
                                                ),
                                                html.Div(
                                                    id="cpt-badge",
                                                    style={
                                                        "position": "absolute",
                                                        "top": "0",
                                                        "right": "0",
                                                        "transform": "translateY(-50%)",
                                                        "zIndex": "2000",
                                                    },
                                                ),
                                            ],
                                            style={
                                                "position": "relative",
                                                "width": "100%",
                                            },
                                        )
                                    ],
                                    id="sales-tool-cpt-output-container",
                                    className="badge-container",
                                    style={
                                        "display": "none",
                                        "flexShrink": "0",
                                        "whiteSpace": "nowrap",
                                        "alignItems": "center",
                                        "marginBottom": "0px",
                                        "paddingBottom": "0px",
                                        "width": "100%",
                                    },
                                ),
                                html.Div(
                                    [
                                        html.Button(
                                            "Clear",
                                            id="btn-clear-sales-upload",
                                            className="button primary full-width",
                                            style={"display": "none"},
                                        )
                                    ],
                                    style={"marginBottom": "30px", "marginTop": "30px"},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        dcc.Dropdown(
                                            id="sheet-selection-spt",
                                            placeholder="Select a Sheet",
                                            className="dropdown",
                                        )
                                    ],
                                    id="sheet-selection-container-spt",
                                    style={"display": "none"},
                                )
                            ]
                        ),
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                dcc.Dropdown(
                                                    id="business-unit-selection",
                                                    placeholder="Select Business Unit",
                                                    options=[
                                                        {
                                                            "label": "Vendor Parts",
                                                            "value": "Vendor Parts",
                                                        },
                                                        {
                                                            "label": "Distribution Business",
                                                            "value": "Distribution Business",
                                                        },
                                                        {
                                                            "label": "Fixed GM",
                                                            "value": "Fixed GM",
                                                        },
                                                        {
                                                            "label": "Fixed Sales Prices",
                                                            "value": "Fixed Sales Prices",
                                                        },
                                                    ],
                                                    className="dropdown",
                                                )
                                            ],
                                            style={"position": "relative", "flex": "1"},
                                        ),
                                        html.Button(
                                            ["Process"],
                                            id="btn-process-sales",
                                            className="button danger",
                                        ),
                                    ],
                                    className="input-row",
                                    style={
                                        "display": "flex",
                                        "alignItems": "center",
                                        "gap": "12px",
                                    },
                                )
                            ],
                            id="business-unit-selection-container",
                            style={"display": "none"},
                        ),
                        html.Div(
                            [dcc.Loading(id="loading-spt-process", type="circle")]
                        ),
                        html.Div(
                            [
                                html.Button(
                                    "Download Result",
                                    id="btn-download-spt",
                                    className="button secondary",
                                ),
                                dcc.Download(id="spt-download"),
                                dcc.Store(id="spt-processed-store"),
                                html.Button(
                                    "Save to Skywise",
                                    id="btn-save-spt",
                                    className="button save",
                                ),
                            ],
                            className="button-group",
                            id="spt-download-and-link-buttons",
                            style={"display": "none"},
                        ),
                        html.Div(
                            [
                                html.A(
                                    "Link to Skywise Repository",
                                    href=SKYWISE_SPT_REPO_URL,
                                    target="_blank",
                                    className="link",
                                )
                            ],
                            className="button-group",
                        ),
                        html.Div(
                            id="spt-save-notification",
                            children="Data successfully appended to Skywise!",
                            style={
                                "display": "none",
                                "position": "fixed",
                                "top": "50%",
                                "left": "50%",
                                "transform": "translate(-50%, -50%)",
                                "background-color": "#2ECC71",
                                "color": "white",
                                "padding": "15px 25px",
                                "border-radius": "0",
                                "box-shadow": "0px 8px 16px rgba(0, 0, 0, 0.2)",
                                "z-index": "1000",
                                "font-size": "18px",
                                "font-weight": "bold",
                                "text-align": "center",
                                "opacity": "0",
                                "transition": "opacity 0.5s ease-in-out",
                            },
                        ),
                        dcc.Interval(
                            id="spt-hide-notification-interval",
                            interval=3000,
                            n_intervals=0,
                            max_intervals=1,
                            disabled=True,
                        ),
                        dcc.Loading(
                            id="spt-loading-save",
                            type="circle",
                            children=html.Div(id="spt-loading-output"),
                        ),
                        html.Div(
                            id="cpt-confirmation-modal",
                            children=[
                                html.Div(
                                    children=[
                                        html.H2(
                                            "⚠ Be aware",
                                            style={
                                                "marginBottom": "10px",
                                                "color": "#000000",
                                            },
                                        ),
                                        html.P(
                                            "All lot sizes will be set to the MOQ value and no RA01 conditions will be "
                                            "inserted if you proceed with the CPT output directly.",
                                            style={"color": "#000000"},
                                        ),
                                        html.Div(
                                            [
                                                html.Button(
                                                    "Cancel",
                                                    id="cancel-cpt-confirm",
                                                    className="button secondary",
                                                ),
                                                html.Button(
                                                    ["Confirm"],
                                                    id="confirm-cpt-confirm",
                                                    className="button danger",
                                                ),
                                            ],
                                            style={
                                                "marginTop": "20px",
                                                "display": "flex",
                                                "gap": "12px",
                                                "justifyContent": "center",
                                            },
                                        ),
                                    ],
                                    style={
                                        "backgroundColor": "white",
                                        "padding": "30px",
                                        "borderRadius": "8px",
                                        "boxShadow": "0 4px 12px rgba(0, 0, 0, 0.2)",
                                        "maxWidth": "500px",
                                        "width": "90%",
                                        "textAlign": "center",
                                    },
                                )
                            ],
                            style={
                                "display": "none",
                                "position": "absolute",
                                "top": 0,
                                "left": 0,
                                "right": 0,
                                "bottom": 0,
                                "backgroundColor": "rgba(0, 0, 0, 0.5)",
                                "zIndex": 1000,
                                "justifyContent": "center",
                                "alignItems": "center",
                            },
                        ),
                        dcc.Store(id="show-cpt-confirmation", data=False),
                        dcc.Store(id="sales-input-source"),
                        dcc.Store(id="sales-upload-store"),
                    ],
                    className="tool-box",
                ),
            ],
            style={"display": "flex", "gap": "40px", "justifyContent": "center"},
        ),
    ],
    className="app-container-wrapper",
)
