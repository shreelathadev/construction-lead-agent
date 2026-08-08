# Construction Lead Discovery Agent

An AI agent that discovers new construction projects from public building
permit records, judges which ones are genuinely valuable leads, and
delivers them automatically to clients on a daily schedule.

Built as part of an AI Engineering internship at Suproc, under the
"Automate Real Estate Construction Site Discovery" use case.

**Status: actively hardening the core automated pipeline (Part A) before
extending the conversational agent layer (Part B) - see "Project status"
below.**

## The problem

Suppliers and contractors who want to sell into new construction projects
usually rely on word-of-mouth or manually browsing city permit listings -
slow, inconsistent, and often too late. Permit descriptions are also
written as free text ("Express: Re-roofing", "Addition and remodel..."),
so a plain keyword search can't reliably tell a small repair apart from
a genuinely valuable project.

## What the pipeline does (Part A - the primary deliverable)

1. **Discovers** - pulls newly filed building permits from official city
   open-data sources (via Apify)
2. **Pre-filters cheaply** - a rule-based check catches obviously
   low-value permits *before* spending an AI call on them
3. **Understands** - for anything the rule isn't confident about, Google
   Gemini reads the permit's raw description and classifies it: project
   type, a plain-English summary, and an interest tier (high/medium/low)
   - judging actual project scope, not keyword matching
4. **Qualifies** - filters to a client-specific minimum interest tier,
   ranks the rest, and never re-adds a permit already delivered before
5. **Expands automatically, within a hard limit** - if a search returns
   too few qualified leads, the system tries exactly one nearby
   supported city and is transparent about why - capped so it can never
   cascade into an unbounded search
6. **Delivers** - pushes qualified leads to a Google Sheet and posts a
   Slack digest (skipped entirely if nothing's new)
7. **Runs itself, for every client** - a GitHub Actions workflow loops
   through every active client in `config/clients.yaml` daily; one
   client's failure never blocks the others

This is a **managed service, not self-serve software** - Suproc holds all
API keys centrally. A client provides only a Google Sheet (shared with
our service account) and a Slack channel. They never see an API key,
never run code, never touch configuration.

## Project status

Per direct stakeholder guidance, this project is being developed in two
sequenced parts:

- **Part A (current focus): the automated, multi-client pipeline above.**
  Working and tested with 2 simulated clients running independently and
  correctly isolated. Currently being hardened further: broader city/
  keyword coverage, tuning the rule pre-filter across more cities,
  load-testing with more simultaneous clients, and a written client
  onboarding runbook.
- **Part B (paused, resume after A is solid): a conversational agent
  layer** (`src/chat.py`) that takes natural-language requests ("find
  roofing in Dallas", "only show high-value leads"), decides which
  backend tool to call, and applies the same safety-capped logic as
  Part A. Fully built and tested via command line. The natural next
  step, once resumed, is a real messaging interface (e.g. WhatsApp)
  instead of a terminal.

## Architecture

```mermaid
flowchart TD
    CY[config/clients.yaml<br/>scheduled clients] --> GA[GitHub Actions<br/>daily schedule]
    GA --> MAIN[main.py<br/>runs pipeline per client]
    MAIN --> ING[ingest.py<br/>Apify permit data]
    ING --> EXT[extract.py<br/>rule pre-filter + Gemini classify]
    EXT --> SC[score.py<br/>filter by min_tier, rank]
    SC --> DEL[deliver.py<br/>Sheet + Slack, deduplicated]

    CHAT[src/chat.py - Part B, paused<br/>natural language input] -.-> ORCH[agent/orchestrator.py]
    ORCH -.-> TOOLS[agent/tools.py]
    TOOLS -.-> MAIN
```

Part B is dotted intentionally - it's built and working, but not the
current priority.

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Data ingestion | Apify | Maintained scraper actors for city open-data permit sources |
| AI classification | Google Gemini (`gemini-3.5-flash-lite`) | Free tier with no expiry, structured JSON output |
| Delivery | Google Sheets API, Slack Incoming Webhooks | Puts leads where a real salesperson actually looks |
| Automation | GitHub Actions | Free, scheduled, versioned alongside the code |
| Multi-client config | `config/clients.yaml` | Each client's cities/keyword/destinations, independent of API keys |

## Current scope & honest limitations

- **United States only.** The data source is public city permit records,
  mostly via the Socrata open-data platform - this kind of unified,
  publicly queryable permit data is largely a US phenomenon. Most other
  countries, including India, have no equivalent single feed; supporting
  another country would mean a genuinely different data source, not a
  config change. Flagged to stakeholder for a scope decision.
- **City coverage within the US**: 40+ cities supported today, with alias
  resolution (e.g. "New York" -> `nyc`) and nearby-city suggestions for
  unsupported ones. Still depends on a given city publishing open data at
  all - some towns simply don't.
- **Tested at small scale so far** - 2-3 cities, 2 simulated clients.
  Broader real-world testing is the current focus (see "Project status").
- **Conversation memory and WhatsApp integration**: intentionally not
  built yet - part of Part B, currently paused.

## Setup

```bash
git clone https://github.com/shreelathadev/construction-lead-agent.git
cd construction-lead-agent
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in real values. Copy
`config/clients.example.yaml` to `config/clients.yaml` and add real
client entries. Neither file is committed to git.

Run it:
```bash
python src/main.py
```

For daily automation, add the same secrets under the repo's Settings ->
Secrets and variables -> Actions (see `.github/workflows/daily-leads.yml`
for exact secret names, including `CLIENTS_YAML`).

To try the paused conversational layer: `python src/chat.py` (needs
`DEFAULT_SHEET_ID` and `DEFAULT_SLACK_WEBHOOK` in `.env` as a dev/test
destination).

## Why these design choices

- **Raw data is always saved before processing** so a bug in later steps
  never means re-paying to re-fetch data
- **Rules + AI split for qualification**: cheap deterministic rules filter
  obvious noise before an AI call is made - the system decides *when* AI
  is needed, not just what it decides
- **Expansion logic is deterministic, not LLM-decided**: a fixed, capped
  rule (not open-ended AI reasoning) decides whether to check a nearby
  city - a deliberate safety choice for predictable cost and behavior
- **One client's failure never blocks another's** - the multi-client loop
  catches errors per client and continues; a Slack alert fires only when
  the run genuinely fails