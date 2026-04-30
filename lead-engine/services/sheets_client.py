"""Append processed leads to a Google Sheet."""
import os
from datetime import datetime, timezone

import gspread

from .google_auth import get_credentials


def _open_worksheet():
    sheet_id = os.environ["GOOGLE_SHEET_ID"]
    tab = os.environ.get("GOOGLE_SHEET_TAB", "Leads")
    client = gspread.authorize(get_credentials())
    spreadsheet = client.open_by_key(sheet_id)
    try:
        return spreadsheet.worksheet(tab)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=tab, rows=1000, cols=10)
        ws.append_row(
            ["Logged At", "Email ID", "From", "Subject", "Summary", "Score", "Reason"]
        )
        return ws


def append_lead(lead: dict, summary: str, score: dict) -> None:
    ws = _open_worksheet()
    ws.append_row(
        [
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            lead.get("id", ""),
            lead.get("from", ""),
            lead.get("subject", ""),
            summary,
            score.get("score", ""),
            score.get("reason", ""),
        ],
        value_input_option="USER_ENTERED",
    )
