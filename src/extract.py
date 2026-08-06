"""
extract.py
----------
This file's job: take the messy raw permit records we saved in Phase 1,
and turn each one into a clean, useful "lead" - with the AI reading the
free-text description and making a judgement call on what it really is.

Why do we need AI for this, instead of just rules? Because the city's
description field is written in plain human sentences, in totally
different styles each time. A human judgement call ("is this a big
project or a small repair?") is exactly what a language model is good at.
"""

import os
import json
import glob
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

# This is the exact "form" we want the AI to fill in for every permit -
# it MUST return data in this shape, nothing else.
LEAD_SCHEMA = {
    "type": "object",
    "properties": {
        "project_type": {
            "type": "string",
            "enum": ["new_construction", "addition", "major_renovation", "minor_repair", "other"],
        },
        "summary": {"type": "string"},
        "interest_tier": {
            "type": "string",
            "enum": ["high", "medium", "low"],
        },
        "reasoning": {"type": "string"},
    },
    "required": ["project_type", "summary", "interest_tier", "reasoning"],
}

PROMPT_TEMPLATE = """You are helping a construction material supplier find good sales
leads from public building permits.

Read this permit's work description and classify it.

Address: {address}
Permit type: {permit_type}
Work description: {work_description}

Decide:
- project_type: what kind of work is this really?
- summary: one plain-English sentence describing the project
- interest_tier: how valuable is this as a sales lead?
  (high = new build/addition/major renovation, medium = moderate remodel,
   low = small repair like a simple reroof)
- reasoning: one short sentence on why you picked that tier
"""


def classify_permit(record: dict) -> dict:
    """Sends one permit record to Gemini and gets back a clean, structured lead."""
    prompt = PROMPT_TEMPLATE.format(
        address=record.get("address", "unknown"),
        permit_type=record.get("permitType", "unknown"),
        work_description=record.get("workDescription", ""),
    )

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=LEAD_SCHEMA,
        ),
    )

    ai_result = json.loads(response.text)

    # Merge the AI's judgement with the original permit facts we already had
    return {
        "permit_number": record.get("permitNumber"),
        "address": record.get("address"),
        "city": record.get("city"),
        "issue_date": record.get("issueDate"),
        **ai_result,
    }


def latest_raw_file() -> str:
    """Finds the most recently saved raw data file from ingest.py."""
    files = glob.glob("output/raw_permits_*.json")
    return max(files, key=os.path.getctime)


if __name__ == "__main__":
    raw_path = latest_raw_file()
    print(f"Reading raw data from {raw_path}")

    with open(raw_path) as f:
        raw_records = json.load(f)

    leads = []
    for record in raw_records:
        print(f"Classifying: {record.get('address')}")
        lead = classify_permit(record)
        leads.append(lead)

    out_path = "output/qualified_leads.json"
    with open(out_path, "w") as f:
        json.dump(leads, f, indent=2)

    print(f"Saved {len(leads)} classified leads to {out_path}")