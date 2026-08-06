"""
score.py
--------
This file's job: take the AI-classified leads from Phase 2, throw away
the low-value ones, and sort the good ones with the best leads on top -
producing the final list a salesperson would actually want to see.
"""

import json

# Higher number = more valuable lead
TIER_RANK = {"high": 3, "medium": 2, "low": 1}

# Drop anything ranked below this
MIN_TIER = "medium"


def load_leads(path="output/qualified_leads.json") -> list[dict]:
    with open(path) as f:
        return json.load(f)


def filter_and_rank(leads: list[dict]) -> list[dict]:
    """Keeps only medium/high leads, best ones first."""
    keep = [lead for lead in leads if TIER_RANK[lead["interest_tier"]] >= TIER_RANK[MIN_TIER]]
    keep.sort(key=lambda lead: TIER_RANK[lead["interest_tier"]], reverse=True)
    return keep


if __name__ == "__main__":
    leads = load_leads()
    good_leads = filter_and_rank(leads)

    print(f"Started with {len(leads)} classified leads.")
    print(f"Kept {len(good_leads)} after filtering out low-value ones.")

    with open("output/final_leads.json", "w") as f:
        json.dump(good_leads, f, indent=2)

    print("Saved to output/final_leads.json")