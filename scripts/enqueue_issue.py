#!/usr/bin/env python3
"""
scripts/enqueue_issue.py
Mengubah GitHub Issue (form 'Episode baru') menjadi baris antrean di Google Sheet.
Dipanggil oleh .github/workflows/enqueue_from_issue.yml.
"""
import json
import os
import re
import sys

import gspread
from google.oauth2.service_account import Credentials

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gh_issue import comment  # noqa: E402


def parse_issue_form(body: str) -> dict:
    """Pecah isi Issue Form ('### Label' diikuti nilai) menjadi dict."""
    fields, current = {}, None
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.*)$", line.strip())
        if m:
            current = m.group(1).strip()
            fields[current] = []
        elif current is not None:
            fields[current].append(line)
    out = {}
    for k, v in fields.items():
        text = "\n".join(v).strip()
        out[k] = "" if text == "_No response_" else text
    return out


def build_row(headers: list, values: dict) -> list:
    return [values.get(h, "") for h in headers]


def main():
    event = json.loads(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8").read())
    issue = event["issue"]
    number = issue["number"]
    form = parse_issue_form(issue.get("body", ""))
    topik = form.get("Topik Masalah", "").strip()
    if not topik:
        comment(number, "Topik Masalah kosong; episode tidak diantrekan.")
        return

    creds = Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_CREDENTIALS_JSON"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    sh = gspread.authorize(creds).open_by_key(os.environ["GOOGLE_SHEET_ID"])
    tab = os.environ.get("WAYANG_SHEET_TAB", "Pipeline")
    try:
        ws = sh.worksheet(tab)
    except gspread.WorksheetNotFound:
        ws = sh.sheet1
    headers = ws.row_values(1)
    note = form.get("Catatan", "").strip()
    topic_full = f"{topik}. Catatan: {note}" if note else topik
    row = build_row(headers, {
        "ID_Konten": f"WAY-I{number}",
        "Topik_Masalah": topic_full,
        "Tokoh_Utama": form.get("Tokoh Utama", "").strip(),
        "Status_Gate": "READY_TO_RENDER",
        "Issue_No": str(number),
    })
    ws.append_row(row, value_input_option="USER_ENTERED")
    comment(number, f"Masuk antrean sebagai **WAY-I{number}**. Render berjalan otomatis; hasil akan dikomentari di sini.")
    print(f"Diantrekan: WAY-I{number}")


if __name__ == "__main__":
    main()
