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
import time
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
Status: {status}
Work description: {work_description}

If the status indicates the permit is cancelled, withdrawn, expired, or
otherwise no longer active, this is NOT a viable lead regardless of the
project's scope - set interest_tier to "low" and say why in reasoning.

Decide:
- project_type: what kind of work is this really?
- summary: one plain-English sentence describing the project
- interest_tier: how valuable is this as a sales lead?
  (high = new build/addition/major renovation, medium = moderate remodel,
   low = small repair like a simple reroof, or a dead/cancelled permit)
- reasoning: one short sentence on why you picked that tier
"""

# --- Status-based filter (checked FIRST, before anything else) ---
# Real data showed permits whose status is cancelled/withdrawn still
# had their description scored as a good lead, because the AI wasn't
# reliably catching "CANCELLED" buried in a long paragraph. This is a
# hard rule based on the permit's actual structured status field - far
# more reliable than hoping the AI notices it in free text, and it's
# unambiguous enough to be safe to automate (unlike guessing project
# value from wording).
INACTIVE_STATUSES = {
    "cancelled", "canceled", "withdrawn", "expired",
    "closed", "revoked", "void", "denied", "inactive",
}


def is_inactive_permit(status: str) -> bool:
    """True if the permit's own status says it's no longer live."""
    return status.strip().lower() in INACTIVE_STATUSES

# --- Rule-based pre-filter ---
# Real permit data (from our own test runs) showed a clear pattern: most
# "just a reroof" permits are short and use one of these exact phrases,
# with no mention of anything bigger. Catching these with a plain rule
# means we skip an AI call entirely for the majority of low-value noise -
# the system deciding WHEN AI is actually needed, not just what it decides.

OBVIOUS_LOW_VALUE_TERMS = [
    "reroof", "re-roof", "re roof", "roof replacement",
    "roof repair", "roofing overlay", "overlay",
]

# If ANY of these appear, we do NOT trust the rule - always let the AI
# look, since these signal a bigger project might be hiding in the text
# (this is exactly the "roof deck" trap we saw back in Phase 2).
COMPLEXITY_SIGNALS = [
    "addition", "remodel", "reconfigur", "new construction", "structural",
    "second story", "second-story", "stairway", "layout", "load bearing",
    "load-bearing", "hvac", "electrical", "plumbing",
]


def is_obviously_low_value(description: str) -> bool:
    """Cheap rule check, no AI call. Deliberately conservative: only
    returns True for short descriptions that ONLY mention simple
    reroofing terms, with no complexity signals at all. Any doubt,
    and it still goes to the AI - a wrong rule-based call is worse
    than spending one extra AI call."""
    text = description.lower()

    if len(text) > 100:
        return False  # longer text might hide real complexity, let AI look

    if any(signal in text for signal in COMPLEXITY_SIGNALS):
        return False  # any hint of something bigger, don't risk it

    return any(term in text for term in OBVIOUS_LOW_VALUE_TERMS)


def rule_based_lead(record: dict, reason: str) -> dict:
    """Builds a lead dict directly from a rule, with no AI call at all."""
    return {
        "permit_number": record.get("permitNumber"),
        "address": record.get("address"),
        "city": record.get("city"),
        "issue_date": record.get("issueDate"),
        "project_type": "minor_repair",
        "interest_tier": "low",
        "summary": record.get("workDescription", "")[:150],
        "reasoning": reason,
    }


def classify_permit(record: dict, max_retries: int = 3) -> dict:
    """Sends one permit record to Gemini and gets back a clean, structured lead.

    If Gemini's free-tier rate limit is hit (a 429 error), this waits and
    tries again instead of crashing the whole run - rate limits are a
    "slow down" signal, not a real failure."""
    prompt = PROMPT_TEMPLATE.format(
        address=record.get("address", "unknown"),
        permit_type=record.get("permitType", "unknown"),
        status=record.get("status", "unknown"),
        work_description=record.get("workDescription", ""),
    )

    for attempt in range(1, max_retries + 1):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=LEAD_SCHEMA,
                    temperature=0.1,
                ),
            )
            ai_result = json.loads(response.text)
            break
        except Exception as error:
            is_rate_limit = "RESOURCE_EXHAUSTED" in str(error) or "429" in str(error)
            if is_rate_limit and attempt < max_retries:
                wait_seconds = 20 * attempt  # wait longer each retry
                print(f"  Rate limit hit, waiting {wait_seconds}s before retrying...")
                time.sleep(wait_seconds)
            else:
                raise

    # Merge the AI's judgement with the original permit facts we already had
    return {
        "permit_number": record.get("permitNumber"),
        "address": record.get("address"),
        "city": record.get("city"),
        "issue_date": record.get("issueDate"),
        **ai_result,
    }


def classify_permits(records: list[dict], pace_seconds: float = 4.5) -> list[dict]:
    """Classifies a whole batch of permits. Each one first gets checked
    against the cheap rule - only permits the rule can't confidently
    call get sent to the AI (with pacing between AI calls, to respect
    Gemini's free-tier rate limit)."""
    leads = []
    rule_filtered_count = 0
    ai_classified_count = 0

    for record in records:
        description = record.get("workDescription", "")
        status = record.get("status", "")

        if is_inactive_permit(status):
            print(f"  Rule-filtered (dead permit, status={status}): {record.get('address')}")
            leads.append(rule_based_lead(record, f"Permit status is '{status}' - no longer active, not a viable lead."))
            rule_filtered_count += 1
        elif is_obviously_low_value(description):
            print(f"  Rule-filtered (skipped AI): {record.get('address')}")
            leads.append(rule_based_lead(record, "Filtered by rule (simple reroof, no complexity signals) - no AI call needed."))
            rule_filtered_count += 1
        else:
            print(f"  Classifying with AI: {record.get('address')}")
            leads.append(classify_permit(record))
            ai_classified_count += 1
            if ai_classified_count > 0:
                time.sleep(pace_seconds)

    print(f"  ({rule_filtered_count} filtered by rule, {ai_classified_count} classified by AI)")
    return leads


def latest_raw_file() -> str:
    """Finds the most recently saved raw data file from ingest.py."""
    files = glob.glob("output/raw_permits_*.json")
    return max(files, key=os.path.getctime)


if __name__ == "__main__":
    raw_path = latest_raw_file()
    print(f"Reading raw data from {raw_path}")

    with open(raw_path) as f:
        raw_records = json.load(f)

    leads = classify_permits(raw_records)

    out_path = "output/qualified_leads.json"
    with open(out_path, "w") as f:
        json.dump(leads, f, indent=2)

    print(f"Saved {len(leads)} classified leads to {out_path}")