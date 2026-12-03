# EchoRate: agent rules

## Project
Reputation dashboard for hotel managers (INFO 4A project, ENSIM).
Pipeline: TripAdvisor reviews (StayAPI) -> raw -> clean -> enriched -> score/KPIs -> dashboard.
Scope decisions (frozen): managers only (no consumer view), TripAdvisor only.
MVP KPIs: 1) total review count, 2) satisfaction score, 3) EchoRate score (0-100).
Scientific core: score with uncertainty (Bayesian), adversarial stress-test (fake 5-star injection), NLP benchmark (TF-IDF+LogReg vs pretrained vs LLM).
Intermediate defense: 2027-01-14.

## Layout
- src/echorate/{ingest,clean,enrich,scoring}/  code
- scripts/  CLI entry points
- data/{raw,clean,enriched}/  gitignored, never committed
- tests/  pytest
- docs/  specs and decisions (score formula, KPI mockups)

## Rules
- Raw data is never overwritten by cleaned data.
- Never read, print or commit .env or API keys. Use STAYAPI_KEY from environment; keep .env.example up to date.
- One task per session. Propose a plan first; wait for approval before editing.
- Small commits, one logical change each. Run tests before proposing a commit.
- Python 3.10, type hints, no new dependency without asking.
- Do not change scope or score formulas without being told. Ask instead.

## Commands
- Install: python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
- Install test dependencies (in the activated venv): python -m pip install -r requirements-dev.txt
- Test: python -m pytest

## Current milestone
M0: clean repo skeleton. No behavior change to existing scripts.
