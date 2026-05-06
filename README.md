# User Lifecycle Growth System

A behavioral decision engine for fintech platforms — built around how users actually move through a product, not how we wish they did.

---

## Overview

Most growth tools show you what happened. This system tells you what to do next.

The User Lifecycle Growth System models the full user journey on a trading platform — from the moment someone signs up to the point they either become a loyal trader or churn. It classifies each user by lifecycle stage and behavioral profile, identifies the friction point holding them back, and outputs a recommended action with a channel and message type.

On top of that, it simulates campaign performance, runs controlled experiments across segments, and surfaces strategy insights — so you can see not just what to do, but whether it's working.

---

## Key Features

**Lifecycle Classification**
Every user is assigned to one of seven stages: `acquisition → onboarding → activation → engagement → retention → inactive → win_back`. Classification is driven by trading behavior, funding status, and recency — not arbitrary time buckets.

**Decision Engine**
Each combination of lifecycle stage and user type (beginner, active trader, passive investor) maps to a specific pain point, recommended action, outreach channel, and message type. The engine makes a concrete call for every user — not a generic segment recommendation.

**Support Risk Detection**
Users with high support ticket volume or slow response times are flagged as at-risk and routed to an escalation path before any marketing action runs.

**AI-Personalized Messaging**
Connects to the OpenAI API to generate 1–2 sentence messages tailored to each user's stage, type, and pain point. Falls back to curated static messages if no API key is provided.

**Campaign Simulation**
Simulates open rate, click rate, and conversion rate per user based on lifecycle stage and risk profile. Engaged and retained users convert at higher rates; inactive and at-risk users are penalized accordingly.

**Experimentation Layer**
Runs a structured A/B experiment for every (stage × user type) segment. Each segment gets a baseline conversion rate and an improved rate, with uplift calculated and a pass/fail status against a defined threshold.

**Growth Impact Dashboard**
Aggregates campaign and experiment results into four top-line metrics: average conversion rate, best-performing stage, average experiment uplift, and estimated activation lift for onboarding users.

**Strategy Feedback Loop**
Automatically surfaces 2–4 actionable insights based on experiment results and user risk distribution — identifying what to scale, what to fix, and where to shift resources.

---

## System Architecture

```
app.py                  — UI orchestration (Streamlit)
src/
├── simulation.py       — Campaign performance simulation
├── experiment.py       — A/B experiment logic and segment aggregation
└── insights.py         — Strategy insight generation
```

**`app.py`** owns the full UI and wires together the pipeline: raw user generation → lifecycle enrichment → campaign simulation → experiment runs → insight display. It imports behavior from `src/` and delegates all business logic there.

**`simulation.py`** takes the enriched user dataframe and produces per-user campaign metrics. Conversion rates are adjusted based on lifecycle stage and at-risk status.

**`experiment.py`** runs a deterministic A/B simulation for every segment combination, returning baseline vs. improved conversion and uplift percentage. The `run_experiments()` function provides a clean one-call interface.

**`insights.py`** consumes experiment results and the enriched user data to produce a ranked list of strategic recommendations — identifying the highest-uplift segment to double down on, the lowest-performing segment to rethink, and systemic flags like a high at-risk rate.

---

## Example Insights

> **Onboarding · beginner** segments show low conversion uplift — the primary blocker is fear of the first trade, not product awareness. Improve the guided first-trade flow and reduce funding friction before running any outreach campaign.

> **Retention · active_trader** responds best to analytics-driven content. Sharing personalized trading reports outperforms generic retention messages by a significant margin — this is the highest-uplift segment in the system.

---

## Tech Stack

| Layer | Tool |
|---|---|
| UI & orchestration | Streamlit |
| Data processing | Pandas |
| Business logic | Python |
| Message generation | OpenAI API (optional) |

---

## How to Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

To enable AI-generated messages, set your OpenAI API key:

```bash
export OPENAI_API_KEY=your_key_here
```

Or enter it directly in the sidebar when the app is running. If omitted, the system uses curated fallback messages — all other functionality remains the same.

---

## Why This Exists

Standard analytics dashboards show you a funnel. They tell you 30% of users never make a first trade. What they don't tell you is which of those users to contact, through what channel, with what message, and whether the intervention is actually working.

This system closes that loop. It turns behavioral signals into decisions, simulates the outcome of those decisions, and evaluates performance by segment — so growth strategy becomes something you can measure and iterate on, not just describe.

---

## What's Next

- **Live user data** — connect to a real database or data warehouse instead of simulated users
- **Live A/B testing** — replace simulated uplift with actual experiment tracking (e.g. Statsig, GrowthBook)
- **CRM integration** — push recommended actions and messages directly to a marketing platform (Braze, Iterable, Klaviyo)
- **Cohort tracking** — measure how lifecycle stage distribution shifts week-over-week as interventions take effect
