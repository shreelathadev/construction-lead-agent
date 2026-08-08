# """
# score.py
# --------
# This file's job: take the AI-classified leads from Phase 2, throw away
# the low-value ones, and sort the good ones with the best leads on top -
# producing the final list a salesperson would actually want to see.
# """

# import json

# # Higher number = more valuable lead
# TIER_RANK = {"high": 3, "medium": 2, "low": 1}

# # Drop anything ranked below this
# MIN_TIER = "medium"


# def load_leads(path="output/qualified_leads.json") -> list[dict]:
#     with open(path) as f:
#         return json.load(f)


# def filter_and_rank(leads: list[dict]) -> list[dict]:
#     """Keeps only medium/high leads, best ones first."""
#     keep = [lead for lead in leads if TIER_RANK[lead["interest_tier"]] >= TIER_RANK[MIN_TIER]]
#     keep.sort(key=lambda lead: TIER_RANK[lead["interest_tier"]], reverse=True)
#     return keep


# if __name__ == "__main__":
#     leads = load_leads()
#     good_leads = filter_and_rank(leads)

#     print(f"Started with {len(leads)} classified leads.")
#     print(f"Kept {len(good_leads)} after filtering out low-value ones.")

#     with open("output/final_leads.json", "w") as f:
#         json.dump(good_leads, f, indent=2)

#     print("Saved to output/final_leads.json")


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


def filter_and_rank(leads: list[dict], min_tier: str = "medium") -> list[dict]:
    """Keeps only leads at or above min_tier, best ones first.

    min_tier can come from a client's plan (their own minimum_interest
    setting) instead of always being fixed - so a client asking for
    only the best leads gets a stricter bar than one who wants to see
    everything worth reviewing."""
    keep = [lead for lead in leads if TIER_RANK[lead["interest_tier"]] >= TIER_RANK[min_tier]]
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