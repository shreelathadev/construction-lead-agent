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


def push_to_sheet(leads: list[dict]) -> None:
    """Appends each lead as a new row in the Google Sheet."""
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    creds = Credentials.from_service_account_file(GOOGLE_CREDS_PATH, scopes=scopes)
    gc = gspread.authorize(creds)

    sheet = gc.open_by_key(SHEET_ID).sheet1
    ensure_headers(sheet)

    for lead in leads:
        sheet.append_row([
            lead["permit_number"],
            lead["address"],
            lead["city"],
            lead["issue_date"],
            lead["project_type"],
            lead["interest_tier"],
            lead["summary"],
        ])

    print(f"Added {len(leads)} leads to the Google Sheet.")


def send_slack_digest(leads: list[dict]) -> None:
    """Posts a short summary message to Slack with the day's new leads."""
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

    response = requests.post(SLACK_WEBHOOK_URL, json={"text": text})
    if response.status_code == 200:
        print("Slack message sent.")
    else:
        print(f"Slack message failed: {response.status_code} {response.text}")


if __name__ == "__main__":
    leads = load_final_leads()
    push_to_sheet(leads)
    send_slack_digest(leads)