"""
ingest.py
---------
This file's ONE job: go fetch raw construction permit data from Apify,
and save it to disk exactly as we received it (before any cleaning).

Why save the raw version first? If something goes wrong later while we're
organizing/cleaning the data, we can always re-run from this saved file
instead of paying to fetch it all over again from Apify.
"""

import os
import json
from datetime import datetime
from dotenv import load_dotenv
from apify_client import ApifyClient

load_dotenv()  # reads the secret values out of your local .env file

APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")

ACTOR_ID = "pink_comic/building-permits-construction-leads"


def fetch_permits(actor_input: dict) -> list[dict]:
    """
    Runs the Apify actor ONCE, for ONE city's input, waits for it to
    finish, and returns the list of raw records it collected.
    """
    client = ApifyClient(APIFY_TOKEN)

    run = client.actor(ACTOR_ID).call(run_input=actor_input)

    dataset_id = run.default_dataset_id
    items = list(client.dataset(dataset_id).iterate_items())
    return items


def fetch_permits_for_cities(cities: list[str], keyword: str, max_results_per_city: int) -> list[dict]:
    """
    Loops through a LIST of cities, running the actor once per city,
    and combines all their results into one list.

    Cost note: each city is a separate actor run, so cost scales with
    how many cities you add (roughly maxResults x price-per-result,
    per city). Start with 1-2 cities while testing, add more once
    you're happy with the results.
    """
    all_records = []
    for city in cities:
        print(f"Fetching permits for {city}...")
        actor_input = {
            "city": city,
            "keyword": keyword,
            "maxResults": max_results_per_city,
        }
        records = fetch_permits(actor_input)
        print(f"  Got {len(records)} records for {city}.")
        all_records.extend(records)
    return all_records


def save_raw(records: list[dict], label: str = "run") -> str:
    """Saves the raw records to a timestamped JSON file in output/.
    'label' identifies which client/run this came from, so multiple
    clients running in the same day don't overwrite each other's files."""
    os.makedirs("output", exist_ok=True)
    filename = f"output/raw_permits_{label}_{datetime.now():%Y%m%d_%H%M%S}.json"
    with open(filename, "w") as f:
        json.dump(records, f, indent=2)
    print(f"Saved raw data to {filename}")
    return filename


if __name__ == "__main__":
    # Add more cities here as you want to expand coverage. Check the
    # actor's "Supported Cities" list on its Apify page for valid values.
    # Keep this list short while testing - cost scales per city.
    CITIES = ["austin"]
    KEYWORD = "roof"
    MAX_RESULTS_PER_CITY = 10

    records = fetch_permits_for_cities(CITIES, KEYWORD, MAX_RESULTS_PER_CITY)
    print(f"Got {len(records)} total records across {len(CITIES)} city(ies).")
    save_raw(records)