# Construction Lead Discovery Agent

An AI agent that automatically discovers new construction projects from
public building permit records and turns them into qualified sales leads
for material suppliers, contractors, and roofers — so they can reach out
early, before a competitor even knows the project exists.

Built as part of an internship project at Suproc, exploring practical
AI agent use cases across real business verticals.

## The problem

Suppliers and contractors who want to sell into new construction projects
usually rely on word-of-mouth or manually browsing city permit listings —
slow, inconsistent, and often too late. Permit descriptions are also
written as free text ("Express: Re-roofing", "Addition and remodel..."),
so a plain keyword search can't tell a small repair apart from a
genuinely valuable project.

## What this agent does

1. **Discovers** — pulls newly filed building permits from official city
   open-data sources (via Apify)
2. **Understands** — an AI model (Google Gemini) reads each permit's raw
   description and classifies it: project type, a plain-English summary,
   and an interest tier (high / medium / low), based on actual project
   scope rather than keyword matching
3. **Qualifies** — filters out low-value permits (minor repairs), keeping
   only genuinely valuable leads
4. **Delivers** — pushes the qualified leads to a Google Sheet and posts
   a Slack digest
5. **Runs itself** — a GitHub Actions workflow triggers the full pipeline
   automatically, on a schedule, with no manual step required

## Architecture

```mermaid
flowchart TD
    A[Apify actor<br/>scrapes city permit portals] --> B[Raw permit dataset<br/>address, type, valuation, status]
    B --> C[LLM extraction & scoring<br/>Gemini classifies, summarizes, ranks]
    C --> D[Qualified leads<br/>filtered by interest tier]
    D --> E[Delivery<br/>Google Sheet + Slack digest]
    F[GitHub Actions<br/>daily schedule] -.triggers.-> A
```

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Data ingestion | [Apify](https://apify.com) | Maintained scraper actors for city open-data permit sources, no need to build/maintain scraping code |
| AI extraction/scoring | Google Gemini (`gemini-3.5-flash-lite`) | Free tier with no expiry, structured JSON output for reliable field extraction |
| Delivery | Google Sheets API, Slack Incoming Webhooks | Puts leads where a real salesperson actually looks |
| Automation | GitHub Actions | Free, scheduled, versioned alongside the code |

## Sample output

A real permit from this pipeline's first run:

> **3905 Cal Rodgers St, Austin** — `addition`, **high interest**
> "This project involves a second-story addition and extensive interior
> remodel of a single-family residence, including a new guest room,
> office, bathroom, roof deck, and stairway."
>
> *Reasoning: This is a large-scale project involving both a vertical
> addition and a significant remodel, representing high material demand.*

Notably, this permit's raw description mostly discussed a "roof deck" —
a plain keyword search would likely have buried it among routine reroof
permits. The AI correctly identified it as the highest-value lead in
the batch based on actual project scope.

## Current scope & roadmap

- **Currently configured for Austin, TX** as a proof of concept, searching
  the keyword "roof" (easily changed in `src/ingest.py`)
- The underlying data source supports permit records from 47+ US cities;
  `ingest.py` already accepts a **list** of cities — expanding coverage is
  a config change, not a rebuild
- **Known limitation:** this approach depends on a city publishing open
  permit data online (via the Socrata platform or similar). Many small
  towns don't publish this data at all, so coverage naturally follows
  where cities make their records public
- **Roadmap ideas:** broader multi-city coverage, numeric lead scoring
  beyond high/medium/low, a simple dashboard for browsing leads visually

## Setup

```bash
git clone https://github.com/shreelathadev/construction-lead-agent.git
cd construction-lead-agent
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your own keys:
- `APIFY_API_TOKEN` — from apify.com
- `GEMINI_API_KEY` — free key from aistudio.google.com
- `GOOGLE_SHEET_ID` — the ID from your Google Sheet's URL
- `GOOGLE_SERVICE_ACCOUNT_JSON` — path to your Google service account key file
- `SLACK_WEBHOOK_URL` — from your Slack app's Incoming Webhooks page

Run the full pipeline:
```bash
python src/ingest.py     # fetch raw permit data
python src/extract.py    # AI classification
python src/score.py      # filter and rank
python src/deliver.py    # push to Sheet + Slack
```

Or let it run automatically — see `.github/workflows/daily-leads.yml`.

## Why these design choices

- **Raw data is always saved before processing** (`output/raw_permits_*.json`)
  so a bug in later steps never means re-paying to re-fetch data
- **Rules + AI split for qualification**: cheap deterministic rules could
  filter obvious noise, with AI judgment reserved for genuinely ambiguous
  cases — keeping API costs proportional to actual complexity
- **Model name is not hardcoded logic** — swapping `gemini-3.5-flash-lite`
  for another model requires changing one line, since the rest of the
  pipeline only depends on the structured JSON shape, not the model itself
