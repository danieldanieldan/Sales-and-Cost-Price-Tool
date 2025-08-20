"""Excel worksheet formatting helpers for CPT exports."""

from __future__ import annotations

from typing import Optional

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.worksheet import Worksheet


def format_excel_worksheet(worksheet: Worksheet, df_sheet: pd.DataFrame) -> None:
    """Apply consistent formatting to a worksheet that already has `df_sheet` written.

    - Sets row heights (60 for header, 15 for body).
    - Auto-sizes columns based on cell content length (with sensible bounds).
    - Centers and wraps text for all cells.
    - Colors header sections by semantic ranges:
        * up to 'Vendor ID' (inclusive): yellow
        * between 'Vendor ID'+1 and 'Condition Type' (inclusive): blue
        * after 'Condition Type': green
      Also adds a light blue fill to the data cells under the blue header section.

    Args:
        worksheet: The openpyxl worksheet to format (already populated).
        df_sheet:   The DataFrame that was written into this worksheet.

    Returns:
        None. The worksheet is modified in-place.
    """
    # ---------- Basic alignment ----------
    center_wrap = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # ---------- Row heights ----------
    worksheet.row_dimensions[1].height = 60
    if worksheet.max_row and worksheet.max_row > 1:
        for row_idx in range(2, worksheet.max_row + 1):
            worksheet.row_dimensions[row_idx].height = 15

    # ---------- Auto-size columns ----------
    # Measure max string length per column; clamp to reasonable bounds.
    dims: dict[str, int] = {}
    for row in worksheet.iter_rows():
        for cell in row:
            if cell.value is not None:
                dims[cell.column_letter] = max(
                    dims.get(cell.column_letter, 0), len(str(cell.value))
                )
    for col_letter, length in dims.items():
        # Heuristic: ~1 char ≈ 1 unit; clamp to [8, 60]
        worksheet.column_dimensions[col_letter].width = max(8, min(length + 2, 60))

    # ---------- Align all cells ----------
    for cell in worksheet[1]:
        cell.alignment = center_wrap
    if worksheet.max_row and worksheet.max_column:
        for row in worksheet.iter_rows(
            min_row=2, max_row=worksheet.max_row, max_col=worksheet.max_column
        ):
            for cell in row:
                cell.alignment = center_wrap

    # ---------- Header coloring by semantic sections ----------
    columns = list(df_sheet.columns)
    # Indices in pandas are 0-based; openpyxl ranges are 1-based.
    vendor_idx = columns.index("Vendor ID") if "Vendor ID" in columns else -1
    cond_idx = columns.index("Condition Type") if "Condition Type" in columns else -1

    yellow = PatternFill(start_color="ffffd966", end_color="ffffd966", fill_type="solid")
    blue = PatternFill(start_color="ff9fc5e8", end_color="ff9fc5e8", fill_type="solid")
    green = PatternFill(start_color="ffb6d7a8", end_color="ffb6d7a8", fill_type="solid")
    blue_cells = PatternFill(start_color="ffd0e8f2", end_color="ffd0e8f2", fill_type="solid")

    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thick"),
    )

    if vendor_idx != -1 and cond_idx != -1:
        # 1) Yellow: from column 1 to 'Vendor ID' (inclusive)
        #    BUGFIX: add +1 because openpyxl is 1-based.
        for row in worksheet.iter_rows(min_row=1, max_row=1, max_col=vendor_idx + 1):
            for cell in row:
                cell.fill = yellow
                cell.border = thin_border
                cell.font = Font(b=True)

        # 2) Blue: from 'Vendor ID'+1 to 'Condition Type' (inclusive)
        for row in worksheet.iter_rows(
            min_row=1, max_row=1, min_col=vendor_idx + 2, max_col=cond_idx + 1
        ):
            for cell in row:
                cell.fill = blue
                cell.border = thin_border
                cell.font = Font(b=True)

        # Light blue fill for data cells under the blue section
        if worksheet.max_row and worksheet.max_row >= 2:
            for row in worksheet.iter_rows(
                min_row=2, max_row=len(df_sheet) + 1, min_col=vendor_idx + 2, max_col=cond_idx + 1
            ):
                for cell in row:
                    cell.fill = blue_cells

        # 3) Green: from column after 'Condition Type' to the end
        for row in worksheet.iter_rows(
            min_row=1, max_row=1, min_col=cond_idx + 2, max_col=len(columns)
        ):
            for cell in row:
                cell.fill = green
                cell.border = thin_border
                cell.font = Font(b=True)
