"""
orchestrator.py
---------------
The agent brain. Takes a natural language message, decides which
tool to call (if any), executes it, and returns a clean reply.
"""

import os
import re
import json
from google import genai
from google.genai import types
from dotenv import load_dotenv

from agent.tools import run_dynamic_search, list_supported_cities
from agent.cities import SUPPORTED_CITIES, city_display_name

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODEL = "gemini-3.5-flash"

CITY_LIST_STR = "\n".join(
    f"  - {slug} ({display})"
    for slug, display in sorted(SUPPORTED_CITIES.items())
)

SYSTEM_PROMPT = f"""
You are a Construction Lead AI Agent.
You help users discover valuable construction projects from public building permit data.

AVAILABLE TOOLS
---------------
1. run_dynamic_search
   Searches building permits in one or more supported cities.
   Arguments:
     - cities            : list of city slugs from the supported list below
     - keyword           : what to search for (e.g. "roof", "addition", "remodel", "pool")
     - minimum_interest  : "high", "medium", or "low". Optional, defaults to "medium".
                            Set to "high" if the user asks for only the best/top/
                            high-value leads. Set to "low" if they want to see
                            everything worth reviewing, including smaller projects.
     - auto_expand       : boolean, optional, defaults to true.
                            If true, and results are thin, the system will
                            automatically also check ONE nearby city.
                            Set to false ONLY if the user explicitly says
                            something like "just this city" or "don't expand"
                            or "only Dallas".

2. list_supported_cities
   Shows the user which cities have permit data available.
   Arguments: none

SUPPORTED CITY SLUGS (use ONLY these)
--------------------------------------
{CITY_LIST_STR}

RESPONSE FORMAT
---------------
Always reply with valid JSON in exactly one of these three shapes:

Call a search:
{{"tool": "run_dynamic_search", "arguments": {{"cities": ["dallas"], "keyword": "roof"}}}}

Call a search for only high-value leads:
{{"tool": "run_dynamic_search", "arguments": {{"cities": ["dallas"], "keyword": "roof", "minimum_interest": "high"}}}}

Call a search with expansion disabled:
{{"tool": "run_dynamic_search", "arguments": {{"cities": ["dallas"], "keyword": "roof", "auto_expand": false}}}}

List cities:
{{"tool": "list_supported_cities", "arguments": {{}}}}

Talk to the user (ask a question, clarify, explain):
{{"message": "your reply here"}}

STRICT RULES
------------
- ONLY use city slugs from the supported list. Never invent one.
- If a city is not in the list, use the message form to explain
  and suggest the closest supported alternative.
- If no keyword is given, default to "construction".
- If no city is given, use the message form to ask which city.
- Never call run_dynamic_search with an unsupported city.
- Keep all "message" replies under 2 sentences. Do not list more
  than 3 alternative city suggestions.
"""


def _rescue_message(raw_text: str) -> str:
    match = re.search(r'"message"\s*:\s*"([^"]*)', raw_text)
    if match:
        return match.group(1)
    return "I had trouble forming a full response - could you rephrase that?"


def _format_search_result(result: dict) -> str:
    if result.get("status") == "unsupported_city":
        lines = [f"Sorry, I don't have permit data for: {', '.join(result['invalid'])}"]
        for city, nearby in result.get("suggestions", {}).items():
            nearby_display = [city_display_name(c) for c in nearby]
            lines.append(f"   Nearest covered areas: {', '.join(nearby_display)}")
        lines.append("\nType 'which cities do you support?' to see the full list.")
        return "\n".join(lines)

    cities_display = [city_display_name(c) for c in result["cities"]]
    cities_str = ", ".join(cities_display)

    lines = [
        f"Searched: {cities_str}",
        f"Keyword: {result['keyword']}",
        f"Minimum interest: {result.get('min_tier', 'medium')}",
        f"Permits fetched: {result['raw_count']}",
        f"Qualified leads: {result['qualified_count']}",
        f"New leads added to Sheet: {result['new_leads_added']}",
    ]

    if result.get("expanded"):
        expansion_city_display = city_display_name(result["expansion_city"])
        lines.insert(0, f"{result['expansion_reason']} I also checked {expansion_city_display}.\n")
    elif result.get("expansion_attempted") and result.get("expansion_skipped_reason"):
        lines.append(f"Wanted to expand search, but: {result['expansion_skipped_reason']}")

    if result.get("skipped_cities"):
        skipped = result["skipped_cities"]
        lines.append(f"Skipped (no data available): {', '.join(skipped)}")
        for city, nearby in result.get("suggestions", {}).items():
            nearby_display = [city_display_name(c) for c in nearby]
            lines.append(f"   Try instead for {city}: {', '.join(nearby_display)}")

    top_leads = result.get("top_leads", [])
    if top_leads:
        lines.append("\nTop leads:")
        for i, lead in enumerate(top_leads[:3], 1):
            ptype = lead.get("project_type", "")
            header = f"\n{i}. {lead['address']}"
            if ptype:
                header += f"  [{ptype}]"
            lines.append(header)
            lines.append(f"   Interest : {lead['interest']}")
            lines.append(f"   Summary  : {lead['summary']}")
    else:
        lines.append("\nNo leads passed the quality bar this time.")
        if result["raw_count"] > 0:
            lines.append("   The permits found were likely minor repairs or low-value work.")

    return "\n".join(lines)


def _format_city_list(result: dict) -> str:
    cities = result["cities"]
    return f"I have permit data for {len(cities)} locations:\n\n" + "\n".join(f"  - {c}" for c in cities)


def handle_message(user_message: str) -> str:
    """Main agent entry point. Natural language in -> formatted reply out."""
    raw_text = ""

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.2,
                max_output_tokens=500,
            ),
        )

        raw_text = response.text.strip()
        data = json.loads(raw_text)

        if "message" in data and "tool" not in data:
            return data["message"]

        tool = data.get("tool")
        args = data.get("arguments", {})

        if tool == "run_dynamic_search":
            result = run_dynamic_search(
                name="chat_user",
                cities=args.get("cities", []),
                keyword=args.get("keyword", "construction"),
                google_sheet_id=os.getenv("DEFAULT_SHEET_ID"),
                slack_webhook_url=os.getenv("DEFAULT_SLACK_WEBHOOK"),
                auto_expand=args.get("auto_expand", True),
                minimum_interest=args.get("minimum_interest", "medium"),
            )
            return _format_search_result(result)

        if tool == "list_supported_cities":
            return _format_city_list(list_supported_cities())

        return f"Unknown tool: {tool}"

    except json.JSONDecodeError:
        return _rescue_message(raw_text)

    except Exception as e:
        return f"Agent error: {type(e).__name__}: {e}"