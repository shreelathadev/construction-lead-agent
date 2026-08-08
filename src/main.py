# """
# main.py
# -------
# This is the orchestrator. Instead of running the pipeline once for one
# fixed city/sheet/Slack channel, this loops through every ACTIVE client
# in config/clients.yaml, and runs the full pipeline separately for each
# one - using OUR shared API keys, but delivering to THEIR own Sheet and
# Slack channel.

# This is what makes the agent a managed service: a client never sees an
# API key, never runs code, never touches config. They just receive leads.
# """

# import os
# from datetime import date
# import yaml
# from dotenv import load_dotenv

# from ingest import fetch_permits_for_cities, save_raw
# from extract import classify_permits
# from score import filter_and_rank
# from deliver import push_to_sheet, send_slack_digest

# load_dotenv()

# CLIENTS_CONFIG_PATH = os.getenv("CLIENTS_CONFIG_PATH", "config/clients.yaml")
# GOOGLE_CREDS_PATH = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "service_account.json")


# def load_clients(path: str) -> list[dict]:
#     with open(path) as f:
#         data = yaml.safe_load(f)
#     return data.get("clients", [])


# def is_client_active(client: dict) -> bool:
#     """A client only runs if their 'active' flag is on AND (if they
#     have a subscription end date at all) that date hasn't passed yet."""
#     if not client.get("active", False):
#         return False

#     end_date = client.get("subscription_end")
#     if end_date and date.fromisoformat(str(end_date)) < date.today():
#         return False

#     return True


# def run_for_client(client: dict) -> None:
#     """Runs the full 4-phase pipeline for exactly one client."""
#     name = client["name"]
#     print(f"\n=== Running pipeline for client: {name} ===")

#     # Phase 1: ingest
#     raw_records = fetch_permits_for_cities(
#         cities=client["cities"],
#         keyword=client.get("keyword", ""),
#         max_results_per_city=client.get("max_results_per_city", 10),
#     )
#     save_raw(raw_records, label=name)
#     print(f"[{name}] Fetched {len(raw_records)} raw permits.")

#     # Phase 2: extract & classify - paced to respect Gemini's rate limit
#     leads = classify_permits(raw_records)
#     print(f"[{name}] Classified {len(leads)} leads.")

#     # Phase 3: score & filter
#     good_leads = filter_and_rank(leads)
#     print(f"[{name}] {len(good_leads)} leads passed the quality bar.")

#     # Phase 4: deliver, to THIS client's own destinations
#     new_leads = push_to_sheet(
#         good_leads,
#         sheet_id=client["google_sheet_id"],
#         creds_path=GOOGLE_CREDS_PATH,
#     )
#     send_slack_digest(new_leads, webhook_url=client["slack_webhook_url"])


# if __name__ == "__main__":
#     clients = load_clients(CLIENTS_CONFIG_PATH)
#     active_clients = [c for c in clients if is_client_active(c)]

#     print(f"Found {len(clients)} client(s) configured, {len(active_clients)} currently active.")

#     for client in active_clients:
#         try:
#             run_for_client(client)
#         except Exception as error:
#             # One client's failure should never stop the others from running
#             print(f"[{client['name']}] FAILED: {error}")
#             continue



"""
main.py
-------
This is the orchestrator. Instead of running the pipeline once for one
fixed city/sheet/Slack channel, this loops through every ACTIVE client
in config/clients.yaml, and runs the full pipeline separately for each
one - using OUR shared API keys, but delivering to THEIR own Sheet and
Slack channel.

This is what makes the agent a managed service: a client never sees an
API key, never runs code, never touches config. They just receive leads.
"""

import os
from datetime import date
import yaml
from dotenv import load_dotenv

from ingest import fetch_permits_for_cities, save_raw
from extract import classify_permits
from score import filter_and_rank
from deliver import push_to_sheet, send_slack_digest

load_dotenv()

CLIENTS_CONFIG_PATH = os.getenv("CLIENTS_CONFIG_PATH", "config/clients.yaml")
GOOGLE_CREDS_PATH   = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "service_account.json")


def load_clients(path: str) -> list[dict]:
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("clients", [])


def is_client_active(client: dict) -> bool:
    """A client only runs if active flag is on AND subscription hasn't expired."""
    if not client.get("active", False):
        return False
    end_date = client.get("subscription_end")
    if end_date and date.fromisoformat(str(end_date)) < date.today():
        return False
    return True


def _extract_lead_display(lead: dict) -> dict:
    """Safely pulls display fields from a classified lead dict."""
    address = lead.get("address") or lead.get("project_address") or lead.get("location") or "N/A"
    interest = lead.get("interest") or lead.get("interest_level") or lead.get("interest_tier") or lead.get("tier") or "N/A"
    project_type = lead.get("project_type") or lead.get("type") or lead.get("permit_type") or ""
    summary = lead.get("summary") or lead.get("plain_english_summary") or lead.get("description") or "N/A"

    return {
        "address": address,
        "interest": interest,
        "project_type": project_type,
        "summary": summary,
    }


def run_for_client(client: dict) -> dict:
    """
    Runs the full 4-phase pipeline for exactly one client.
    Returns a summary dict so the agent can read results cleanly.
    """
    name = client["name"]
    print(f"\n=== Running pipeline for client: {name} ===")

    # Phase 1: ingest
    raw_records = fetch_permits_for_cities(
        cities=client["cities"],
        keyword=client.get("keyword", ""),
        max_results_per_city=client.get("max_results_per_city", 10),
    )
    save_raw(raw_records, label=name)
    print(f"[{name}] Fetched {len(raw_records)} raw permits.")

    # Phase 2: extract & classify
    leads = classify_permits(raw_records)
    print(f"[{name}] Classified {len(leads)} leads.")

    # Phase 3: score & filter - now respects a per-request minimum tier,
    # e.g. a chat request for "only high-value projects" flows all the
    # way down to here instead of silently always using "medium".
    min_tier = client.get("minimum_interest", "medium")
    good_leads = filter_and_rank(leads, min_tier=min_tier)
    print(f"[{name}] {len(good_leads)} leads passed the quality bar (min_tier={min_tier}).")

    # Phase 4: deliver
    new_leads = push_to_sheet(
        good_leads,
        sheet_id=client["google_sheet_id"],
        creds_path=GOOGLE_CREDS_PATH,
    )

    if new_leads:
        send_slack_digest(new_leads, webhook_url=client["slack_webhook_url"])
    else:
        print(f"[{name}] No new leads — skipping Slack digest.")

    return {
        "cities": client["cities"],
        "keyword": client.get("keyword", ""),
        "min_tier": min_tier,
        "raw_count": len(raw_records),
        "classified_count": len(leads),
        "qualified_count": len(good_leads),
        "new_leads_added": len(new_leads),
        "top_leads": [_extract_lead_display(lead) for lead in good_leads],
    }


if __name__ == "__main__":
    clients        = load_clients(CLIENTS_CONFIG_PATH)
    active_clients = [c for c in clients if is_client_active(c)]

    print(f"Found {len(clients)} client(s) configured, "
          f"{len(active_clients)} currently active.")

    for client in active_clients:
        try:
            run_for_client(client)
        except Exception as error:
            print(f"[{client['name']}] FAILED: {error}")
            continue


if __name__ == "__main__":
    clients = load_clients(CLIENTS_CONFIG_PATH)
    active_clients = [c for c in clients if is_client_active(c)]

    print(f"Found {len(clients)} client(s) configured, {len(active_clients)} currently active.")

    for client in active_clients:
        try:
            run_for_client(client)
        except Exception as error:
            # One client's failure should never stop the others from running
            print(f"[{client['name']}] FAILED: {error}")
            continue