# Construction Lead Discovery Agent

An AI agent that automatically finds new construction projects (from public
building permit records) and turns them into a clean, scored list of leads
for material suppliers and contractors — so they can pitch early, before
their competitors even know a project exists.

## Status
🚧 Work in progress — building this step by step.

## How it works (short version)
1. Pull new building permit data from city open-data sources (via Apify)
2. Use an AI model to read each messy record and organize it into clean fields
   (location, project type, stage, estimated value)
3. Filter out low-value / irrelevant permits, keep the good leads
4. Send the good leads to a Google Sheet / Slack digest
5. Run automatically on a daily schedule

## Setup
(coming soon, once the code is in place)
