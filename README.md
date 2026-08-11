# Construction Lead Discovery Agent

An AI agent that discovers new construction projects from public building
permit records, judges which ones are genuinely valuable leads, and
delivers them automatically to clients on a daily schedule - plus a
conversational interface for on-demand, plain-English queries.

Built as part of an AI Engineering internship at Suproc, under the
"Automate Real Estate Construction Site Discovery" use case.

## The problem

Suppliers and contractors who want to sell into new construction projects
usually rely on word-of-mouth or manually browsing city permit listings -
slow, inconsistent, and often too late. Permit descriptions are also
written as free text ("Express: Re-roofing", "Addition and remodel..."),
so a plain keyword search can't reliably tell a small repair apart from
a genuinely valuable project.

## Part A - the automated pipeline (the primary deliverable)

1. **Discovers** - pulls newly filed building permits from official city
   open-data sources (via Apify)
2. **Pre-filters cheaply** - a rule-based check catches obviously
   low-value permits, and permits whose own status shows they're
   cancelled/withdrawn/expired, *before* spending an AI call on them
3. **Understands** - for anything the rules aren't confident about,
   Google Gemini reads the permit's raw description and classifies it:
   project type, a plain-English summary, and an interest tier
   (high/medium/low) - judging actual project scope, not keyword matching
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
   client's failure never blocks the others, and an internal Slack
   alert fires if a run genuinely fails

This is a **managed service, not self-serve software** - Suproc holds all
API keys centrally. A client provides only a Google Sheet (shared with
our service account) and a Slack channel. They never see an API key,
never run code, never touch configuration. See `ONBOARDING.md` for the
full runbook on adding a new client.

Validated with: 5 cities tested with real data, a 5-client load test
with no rate-limit failures, a fixed classification-consistency issue
(pinned AI temperature), and a real data-quality bug found and fixed
(cancelled/withdrawn permits were sometimes scored as good leads before
their status field was passed to the AI - now filtered by rule before
any AI call).

## Part B - the conversational agent

A natural-language interface for on-demand queries - "find roofing
projects in Dallas", "only show high-value leads" - built on top of
an LLM orchestrator that decides which backend tool to call, validates
its own actions before spending API calls (e.g. rejecting unsupported
cities with real alternatives), and makes capped, transparent judgment
calls (like auto-expanding to a nearby city when results are thin).
Reuses the exact same pipeline as Part A - this is a new front door,
not a new backend.

**Interface: a deployed web chat UI** (`src/web_app.py` +
`src/templates/chat.html`), not WhatsApp. WhatsApp was prototyped first
(`src/whatsapp_server.py` is a working, tested integration via Twilio)
but hit two real platform constraints on a trial account: a hard
15-second webhook timeout that our multi-step AI pipeline can't reliably
meet, and a requirement that trial accounts use pre-approved message
templates for outbound replies rather than free-form AI-generated text.
A browser-based chat UI avoids both - no timeout, no template
restriction - so it's the current interface. The WhatsApp code is kept
in the repo as a working prototype; revisiting it would need a paid
Twilio account (which removes the trial template restriction).

## Architecture

```mermaid
flowchart TD
    CY[config/clients.yaml<br/>scheduled clients] --> GA[GitHub Actions<br/>daily schedule]
    GA --> MAIN[main.py<br/>runs pipeline per client]
    MAIN --> ING[ingest.py<br/>Apify permit data]
    ING --> EXT[extract.py<br/>rule/status pre-filter + Gemini classify]
    EXT --> SC[score.py<br/>filter by min_tier, rank]
    SC --> DEL[deliver.py<br/>Sheet + Slack, deduplicated]

    WEB[src/web_app.py<br/>deployed chat UI] --> ORCH[agent/orchestrator.py]
    ORCH --> TOOLS[agent/tools.py]
    TOOLS --> MAIN
```

Both entry points converge on the same, unchanged core pipeline.

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| Data ingestion | Apify | Maintained scraper actors for city open-data permit sources |
| AI classification | Google Gemini (`gemini-3.5-flash-lite`) | Free tier with no expiry, structured JSON output, temperature pinned low for consistent results |
| Agent orchestration | Google Gemini, JSON tool-call mode | Interprets plain-English input and decides which backend tool to invoke |
| Delivery | Google Sheets API, Slack Incoming Webhooks | Puts leads where a real salesperson actually looks |
| Automation | GitHub Actions | Free, scheduled, versioned alongside the code |
| Web chat UI | Flask, Gunicorn, deployed on Render | Simple, no timeout constraints, free tier available |
| Multi-client config | `config/clients.yaml` | Each client's cities/keyword/destinations, independent of API keys |

## Current scope & honest limitations

- **United States only.** The data source is public city permit records,
  mostly via the Socrata open-data platform. Other regions (e.g. India)
  were researched and found feasible but not fast - fragmented per-state
  portals, no unified API, would need a separate custom integration.
- **City coverage within the US**: 40+ cities supported, with alias
  resolution (e.g. "New York" -> `nyc`) and nearby-city suggestions for
  unsupported ones. Still depends on a given city publishing open data.
- **Free-tier hosting latency**: the deployed web UI (Render free tier)
  spins down after inactivity and takes 30-60 seconds to wake on the
  first request - fine for a demo, worth knowing before a live showcase.
- **Conversation memory**: not yet implemented - each chat message is
  handled independently.
- **"Monitor a city continuously" via chat**: not yet persisted - a chat
  request runs once; it doesn't yet write a new entry into
  `config/clients.yaml` for the scheduled automation to pick up.

## Setup - Part A (scheduled, multi-client)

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

```bash
python src/main.py
```

For daily automation, add the same secrets under the repo's Settings ->
Secrets and variables -> Actions (see `.github/workflows/daily-leads.yml`
for exact secret names, including `CLIENTS_YAML`).

## Setup - Part B (conversational web chat)

Same `.env`, plus `DEFAULT_SHEET_ID` and `DEFAULT_SLACK_WEBHOOK` -
**a dedicated dev/test destination, separate from any real client's**,
so chat experiments never write into a real client's Sheet or Slack.

```bash
python src/web_app.py
```
Open `http://127.0.0.1:5000`.

To deploy: push to GitHub, connect the repo to Render (or similar),
build command `pip install -r requirements.txt`, start command
`cd src && gunicorn web_app:app --bind 0.0.0.0:$PORT`, and add every
`.env` secret as an environment variable in the hosting dashboard.

## Why these design choices

- **Raw data is always saved before processing** so a bug in later steps
  never means re-paying to re-fetch data
- **Rules + status + AI, in that order**: cheapest/most certain checks
  run first (is the permit status dead? is the description an obvious
  simple reroof?), and only what's left goes to the AI - the system
  decides *when* AI is needed, not just what it decides
- **Expansion logic is deterministic, not LLM-decided**: a fixed, capped
  rule (not open-ended AI reasoning) decides whether to check a nearby
  city - a deliberate safety choice for predictable cost and behavior
- **One client's failure never blocks another's** - the multi-client loop
  catches errors per client and continues; a Slack alert fires only when
  the run genuinely fails
- **The interface can change without touching the backend** - WhatsApp,
  the web chat UI, and the scheduled pipeline all call the exact same
  `orchestrator`/`tools`/`ingest`/`extract`/`score`/`deliver` functions.
  Swapping WhatsApp for a web UI when a real platform constraint showed
  up cost zero backend changes.