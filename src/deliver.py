"""
deliver.py
----------
This file's job: take the final shortlist of leads and put them where a
real person will actually see them - a Google Sheet (for a running
record) and a Slack message (for an immediate "here's what's new" ping).
"""

import os
import json
import requests
import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials

load_dotenv()

GOOGLE_CREDS_PATH = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "service_account.json")
SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

SHEET_HEADERS = ["Permit Number", "Address", "City", "Issue Date", "Project Type", "Interest Tier", "Summary"]


def load_final_leads(path="output/final_leads.json") -> list[dict]:
    with open(path) as f:
        return json.load(f)


def ensure_headers(sheet) -> None:
    """Adds the header row at the very top, but only if it's not already there."""
    first_cell = sheet.acell("A1").value
    if first_cell != SHEET_HEADERS[0]:
        sheet.insert_row(SHEET_HEADERS, index=1)


def push_to_sheet(leads: list[dict], sheet_id: str = None, creds_path: str = None) -> list[dict]:
    """
    Appends each lead as a new row in the Google Sheet - but skips any
    permit that's already in the sheet, so re-running the pipeline on
    the same data never creates duplicate rows.

    sheet_id / creds_path let a caller (like main.py, running this for
    a specific client) point at THAT client's own sheet. If not given,
    falls back to the values in .env - useful for quick manual testing.

    Returns only the leads that were actually NEW (not already present),
    so the Slack digest can report just what's genuinely new today.
    """
    sheet_id = sheet_id or SHEET_ID
    creds_path = creds_path or GOOGLE_CREDS_PATH

    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
    gc = gspread.authorize(creds)

    sheet = gc.open_by_key(sheet_id).sheet1
    ensure_headers(sheet)

    # Column A holds permit numbers - read them all once, skip the header row
    existing_permit_numbers = set(sheet.col_values(1)[1:])

    new_leads = []
    skipped_count = 0
    for lead in leads:
        if lead["permit_number"] in existing_permit_numbers:
            skipped_count += 1
            continue

        sheet.append_row([
            lead["permit_number"],
            lead["address"],
            lead["city"],
            lead["issue_date"],
            lead["project_type"],
            lead["interest_tier"],
            lead["summary"],
        ])
        existing_permit_numbers.add(lead["permit_number"])
        new_leads.append(lead)

    print(f"Added {len(new_leads)} new leads to the Google Sheet ({skipped_count} already existed, skipped).")
    return new_leads


def send_slack_digest(leads: list[dict], webhook_url: str = None) -> None:
    """Posts a short summary message to Slack with the day's new leads.
    webhook_url lets a caller point this at a specific client's channel;
    falls back to .env for standalone testing."""
    webhook_url = webhook_url or SLACK_WEBHOOK_URL

    if not leads:
        text = "No new high-value construction leads today."
    else:
        lines = [f"*{len(leads)} new construction lead(s) found:*"]
        for lead in leads:
            lines.append(
                f"- *{lead['address']}* ({lead['project_type']}, {lead['interest_tier']} interest)\n"
                f"  {lead['summary']}"
            )
        text = "\n".join(lines)

    response = requests.post(webhook_url, json={"text": text})
    if response.status_code == 200:
        print("Slack message sent.")
    else:
        print(f"Slack message failed: {response.status_code} {response.text}")


if __name__ == "__main__":
    leads = load_final_leads()
    new_leads = push_to_sheet(leads)
    send_slack_digest(new_leads)