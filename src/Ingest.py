"""
ingest.py
---------
This file's ONE job is to go fetch raw construction permit data from Apify,
and save it to disk exactly as we received it (before any cleaning).

Why save the raw version first is bcz, If something goes wrong later while we're
organizing/cleaning the data, we can always re-run from this saved file
instead of paying to fetch it all over again from Apify.
"""

import os
import json
from datetime import datetime
from dotenv import load_dotenv
from apify_client import ApifyClient

load_dotenv()  # reads the secret values out of our local .env file

APIFY_TOKEN = os.getenv("APIFY_API_TOKEN")

ACTOR_ID = "pink_comic/building-permits-construction-leads"


def fetch_permits(actor_input: dict) -> list[dict]:
    """
    Runs the Apify actor with the given input, waits for it to finish,
    and returns the list of raw records it collected.
    """
    client = ApifyClient(APIFY_TOKEN)

    print("Starting the Apify actor... this can take a minute or two.")
    run = client.actor(ACTOR_ID).call(run_input=actor_input)

    dataset_id = run.default_dataset_id
    items = list(client.dataset(dataset_id).iterate_items())
    print(f"Got {len(items)} raw records back.")
    return items


def save_raw(records: list[dict]) -> str:
    """Saves the raw records to a timestamped JSON file in output/."""
    os.makedirs("output", exist_ok=True)
    filename = f"output/raw_permits_{datetime.now():%Y%m%d_%H%M%S}.json"
    with open(filename, "w") as f:
        json.dump(records, f, indent=2)
    print(f"Saved raw data to {filename}")
    return filename


if __name__ == "__main__":
    # This is the actor's own documented "fast first run" example -
    # keeps the test run cheap (~$0.02) while we confirm it works.
    actor_input = {
        "city": "austin",
        "keyword": "roof",
        "maxResults": 10,
    }

    records = fetch_permits(actor_input)
    save_raw(records)