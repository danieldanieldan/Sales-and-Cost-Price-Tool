"""Excel worksheet formatting helper for SPT exports."""

from openpyxl.styles import PatternFill, Border, Side, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl import load_workbook
from datetime import datetime
import io

def apply_spt_formatting(wb):
    
    # -----------------------------------------
    # Apply formatting using openpyxl
    # -----------------------------------------

    # Define fills
    dark_green_fill = PatternFill(start_color="C6E0B4", end_color="C6E0B4", fill_type="solid")
    light_green_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    light_blue_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    dark_red_fill = PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid")
    light_yellow_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
    dark_yellow_fill = PatternFill(start_color="FFE699", end_color="FFE699", fill_type="solid")
    brown_fill = PatternFill(start_color="C9B087", end_color="C9B087", fill_type="solid")  # earthy brown
    bright_red_fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")  # strong red

    # Define borders
    thick_border = Border(bottom=Side(style="thick"))
    
    # Deifine font styles
    bold = Font(bold=True)
    
    # Define alignment styles
    center_wrap_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    # Define default column width
    default_width = 10 
    
    # Define the custom header values (Price Increases)
    custom_headers_PI = [
        "Cage Code", "Part Number", "SKU", "PH3", "PH", "Count of Customers", "Revenue Last 365 Days",
        "Stock Quantity", "Stock Value", "Price Breaks", "Price Model Used", "MPG", "New Cost Price",
        "Old Cost Price", "Cost Price Increase (%)", "Old Cost Price Validity", "Old Cost Price Validity Date",
        "Old Cost Price not 001", "Cost Price Increase (%) not 001", "Old Cost Price Validity not 001", "Old Cost Price Validity Date not 001",
        "New Sales Price", "Old Sales Price", "Sales Price Increase (%)", "Virtual Price Increase (%)", "Old Sales Price Validity",
        "Old Sales Price Validity Date", "New GM (%)", "Old GM (%)", "Check Marker", "Check Price Increase",
        "Check Price Decrease", "Check Revenue", "Check Customer", "Total Checks", "Vendor ID", "Vendor Cost Price Input"
    ]

    # Define the custom header values (Loaded_vs_Priority_LY)
    custom_headers_PRIO = [
        "Cage Code", "Part Number", "All Active SKUs", "Status", "PH3", "PH", "Material Group", "MPG", "Plannability",
        "ZCON Lines", "Revenue Last 365 Days", "Stock Quantity", "Stock Value", "Priority",
        "Price Status", "Price Unit", "Price Break", "Sales Price Loaded", "Price Valid From",
        "Price Valid Until", "Last Year's Sales Price", "Last Year's Valid From",
        "Last Year's Valid Until", "Price Per Last Year", "Price Difference", "Price Difference (%)",
        "NextYear_Sales_Price", "NextYear_validity_from", "NextYear_validity_until", "Vendor ID"
    ]

    # Format Price Increases
    ws = wb["Price_Increases"]

    # Apply fill to header row A1 to AD1
    for col_idx, header in enumerate(custom_headers_PI, start=1):  # Columns A to AF
        col_letter = get_column_letter(col_idx)
        cell = ws[f"{col_letter}1"]
        
        # Determine fill color based on column index
        if 1 <= col_idx <= 12:  # A to L
            cell.fill = light_blue_fill
        elif 13 <= col_idx <= 21:  # M to U
            cell.fill = light_green_fill
        elif 22 <= col_idx <= 27:  # V to AA
            cell.fill = dark_red_fill
        elif 28 <= col_idx <= 29:  # AB to AC
            cell.fill = light_yellow_fill
        elif col_idx == 30:  # AD
            cell.fill = dark_yellow_fill
        elif 31 <= col_idx <= 35:  # AE to AI
            cell.fill = light_blue_fill
        elif 36 <= col_idx <= 37:  # AJ to AK
            cell.fill = light_green_fill
        else:
            cell.fill = light_green_fill  # fallback/default
            
        cell.border = thick_border
        cell.font = bold
        cell.alignment = center_wrap_alignment
        cell.value = header
        
        # Auto-adjust column width using row 2 and a default fallback
        row2_cell = ws[f"{col_letter}2"]
        content_length = len(str(row2_cell.value)) if row2_cell.value is not None else 0
        adjusted_width = max(content_length + 2, default_width)
        ws.column_dimensions[col_letter].width = adjusted_width

    # Set row height of first row
    ws.row_dimensions[1].height = 60
    
    # Conditional color coding
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        cell_o = row[13]   # Column O = index 14 → zero-based 13
        cell_t = row[23]   # Column X = index 24 → zero-based 23
        cell_y = row[29]   # Column AD = index 30 → zero-based 29
        cell_ae = row[35]  # Column AJ = 35
        cell_af = row[36]  # Column AK = 36

        # --- Column O: numeric rules ---
        val_o = cell_o.value
        if isinstance(val_o, (int, float)):
            if val_o > 0.1:
                cell_o.fill = light_yellow_fill
                cell_o.font = Font(bold=True)
            elif val_o < 0:
                cell_o.fill = dark_red_fill
                cell_o.font = Font(bold=True)

        # --- Column T: numeric rules ---
        val_t = cell_t.value
        if isinstance(val_t, (int, float)):
            if val_t > 0.1:
                cell_t.fill = light_yellow_fill
                cell_t.font = Font(bold=True)
            elif val_t < 0:
                cell_t.fill = dark_red_fill
                cell_t.font = Font(bold=True)

        # --- Column Y: string startswith rules ---
        val_y = str(cell_y.value).strip() if cell_y.value is not None else ""
        if val_y.startswith("1"):
            cell_y.fill = light_yellow_fill
        elif val_y.startswith("2"):
            cell_y.fill = dark_red_fill
        elif val_y.startswith("3"):
            cell_y.fill = brown_fill
            cell_y.font = Font(bold=True)
        elif val_y.startswith("4"):
            cell_y.fill = bright_red_fill
            cell_y.font = Font(bold=True)

        # --- Columns AE and AF: mismatch highlight ---
        val_ae = str(cell_ae.value).strip() if cell_ae.value is not None else ""
        val_af = str(cell_af.value).strip() if cell_af.value is not None else ""
        if val_ae != val_af:
            for cell in [cell_ae, cell_af]:
                cell.fill = bright_red_fill
                cell.font = Font(bold=True)


    # Format Loaded vs Priority LY
    ws = wb["Loaded_vs_Priority_LY"]

    # Apply fill to header row A1 to AD1
    for col_idx, header in enumerate(custom_headers_PRIO, start=1):  # Columns A to AD
        col_letter = get_column_letter(col_idx)
        cell = ws[f"{col_letter}1"]
        
        # Determine fill color based on column index
        if 1 <= col_idx <= 14:  # A to L
            cell.fill = light_blue_fill
        elif col_idx == 15:     # M
            cell.fill = light_green_fill
        elif 16 <= col_idx <= 20:  # N to R
            cell.fill = dark_red_fill
        elif 21 <= col_idx <= 24:  # S to V
            cell.fill = light_yellow_fill
        elif 25 <= col_idx <= 26:  # W to X
            cell.fill = dark_red_fill
        elif 27 <= col_idx <= 30:  # Y to AB
            cell.fill = light_blue_fill
        else:
            cell.fill = light_blue_fill  # fallback/default
            
        cell.border = thick_border
        cell.font = bold
        cell.alignment = center_wrap_alignment
        cell.value = header
        
        # Auto-adjust column width using row 2 and a default fallback
        row2_cell = ws[f"{col_letter}2"]
        content_length = len(str(row2_cell.value)) if row2_cell.value is not None else 0
        adjusted_width = max(content_length + 2, default_width)
        ws.column_dimensions[col_letter].width = adjusted_width
        
    # Set row height of first row
    ws.row_dimensions[1].height = 60
    
    # Conditional color coding
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        cell_w = row[22]   # Column W = index 23 → zero-based 22
        cell_x = row[23]   # Column X = index 24 → zero-based 23
        
        # --- Column W: numeric rules ---
        val_w = cell_w.value
        if isinstance(val_w, (int, float)):
            if val_w < 0:
                cell_w.fill = dark_red_fill
                cell_w.font = Font(bold=True)
                
        # --- Column X: numeric rules ---
        val_x = cell_x.value
        if isinstance(val_x, (int, float)):
            if val_x < 0:
                cell_x.fill = dark_red_fill
                cell_x.font = Font(bold=True)