"""
tools.py
--------
Wraps the existing pipeline as callable tools the agent can invoke.
Includes dynamic city expansion: if a search returns too few
qualified leads, automatically tries ONE nearby supported city
before reporting back - capped hard at one extra city, always
disclosed to the user.
"""

from main import run_for_client
from agent.cities import (
    validate_cities,
    get_all_display_names,
    get_expansion_candidate,
)

DEFAULT_EXPANSION_THRESHOLD = 3
MAX_EXPANSION_CITIES = 1  # hard safety cap - never more than one extra city


def _merge_results(base: dict, expansion: dict, expansion_city: str) -> dict:
    """Combines two run_for_client() summaries into one, re-ranking
    leads so the strongest ones (by interest tier) surface first
    regardless of which city they came from."""
    interest_rank = {"high": 0, "medium": 1, "low": 2, "N/A": 3}

    combined_leads = base["top_leads"] + expansion["top_leads"]
    combined_leads.sort(key=lambda lead: interest_rank.get(lead.get("interest", "N/A"), 3))

    return {
        "cities": base["cities"] + expansion["cities"],
        "keyword": base["keyword"],
        "min_tier": base["min_tier"],
        "raw_count": base["raw_count"] + expansion["raw_count"],
        "classified_count": base["classified_count"] + expansion["classified_count"],
        "qualified_count": base["qualified_count"] + expansion["qualified_count"],
        "new_leads_added": base["new_leads_added"] + expansion["new_leads_added"],
        "top_leads": combined_leads,
        "expanded": True,
        "expansion_city": expansion_city,
        "expansion_reason": (
            f"Only {base['qualified_count']} qualified lead(s) found in "
            f"{', '.join(base['cities'])}, so I also checked a nearby area."
        ),
    }


def run_dynamic_search(
    name: str,
    cities: list[str],
    keyword: str,
    google_sheet_id: str,
    slack_webhook_url: str,
    max_results_per_city: int = 10,
    auto_expand: bool = True,
    expansion_threshold: int = DEFAULT_EXPANSION_THRESHOLD,
    minimum_interest: str = "medium",
) -> dict:
    """
    Validates cities, runs the pipeline, and - if results are thin
    and auto_expand is enabled - automatically tries ONE nearby
    supported city before returning.

    minimum_interest ("high" / "medium" / "low") controls how
    selective the results are - this is what makes a request like
    "only show me high-value projects" actually filter correctly,
    instead of always defaulting to medium+.
    """

    check = validate_cities(cities)

    if not check["valid"]:
        return {
            "status": "unsupported_city",
            "requested": cities,
            "invalid": check["invalid"],
            "suggestions": check["suggestions"],
        }

    base_config = {
        "name": name,
        "cities": check["valid"],
        "keyword": keyword,
        "google_sheet_id": google_sheet_id,
        "slack_webhook_url": slack_webhook_url,
        "max_results_per_city": max_results_per_city,
        "minimum_interest": minimum_interest,
        "active": True,
    }

    base_result = run_for_client(base_config)
    base_result["status"] = "completed"
    base_result["skipped_cities"] = check["invalid"]
    base_result["suggestions"] = check["suggestions"]
    base_result["expanded"] = False

    if not auto_expand:
        return base_result

    if base_result["qualified_count"] >= expansion_threshold:
        return base_result

    candidate = get_expansion_candidate(check["valid"])

    if candidate is None:
        base_result["expansion_attempted"] = True
        base_result["expansion_skipped_reason"] = "No nearby supported city available."
        return base_result

    expansion_config = {
        "name": name,
        "cities": [candidate],
        "keyword": keyword,
        "google_sheet_id": google_sheet_id,
        "slack_webhook_url": slack_webhook_url,
        "max_results_per_city": max_results_per_city,
        "minimum_interest": minimum_interest,
        "active": True,
    }

    expansion_result = run_for_client(expansion_config)
    expansion_result["cities"] = [candidate]

    return _merge_results(base_result, expansion_result, candidate)


def list_supported_cities() -> dict:
    """Tool: returns all cities with permit data available."""
    return {
        "status": "city_list",
        "cities": get_all_display_names(),
    }