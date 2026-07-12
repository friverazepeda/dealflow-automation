import os
import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def connect_sheet():
    creds = Credentials.from_service_account_file(
        os.environ.get("GOOGLE_CREDENTIALS_PATH", "google-credentials.json"),
        scopes=SCOPES,
    )
    client = gspread.authorize(creds)
    sheet = client.open_by_key(os.environ["SHEET_ID"])
    tab_name = os.environ.get("SHEET_TAB_NAME", "For Import")
    tab = next(ws for ws in sheet.worksheets() if ws.title == tab_name)
    return tab


def get_pending_rows(tab):
    """Return list of (row_index_1based, row_dict) for rows where V=1 and W≠1."""
    records = tab.get_all_records()
    pending = []
    for i, row in enumerate(records, start=2):  # row 1 = header
        v = str(row.get("Send to Airtable", "") or "").strip()
        w = str(row.get("In Airtable", "") or "").strip()
        if v in ("1", "1.0") and w not in ("1", "1.0"):
            pending.append((i, row))
    return pending


def write_back_success(tab, row_index, send_col_index=22, in_col_index=23):
    """Mark row as done: V=0, W=1. 1-based column indices."""
    tab.update_cell(row_index, send_col_index, 0)
    tab.update_cell(row_index, in_col_index, 1)


def batch_write_classification(tab, updates):
    """
    Write classification results back to sheet.
    updates: list of {"row": int, "J": str, "K": str, "L": str, "N": str_or_None}
    Column indices: J=10, K=11, L=12, N=14 (1-based)
    """
    col_map = {"J": 10, "K": 11, "L": 12, "N": 14}
    cell_updates = []
    for u in updates:
        for col_key, col_idx in col_map.items():
            if col_key in u and u[col_key] is not None:
                cell_updates.append(gspread.Cell(u["row"], col_idx, u[col_key]))
    if cell_updates:
        tab.update_cells(cell_updates)
