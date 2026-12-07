# Hiking Advisor

A local FastAPI website with an OpenAI tool-calling agent for hiking-trail
recommendations, FAISS hybrid search, metadata filters, and current weather.

## Local setup

```bash
.venv/bin/pip install -e '.[dev]'
.venv/bin/uvicorn app.main:app --app-dir backend --reload
```

Open <http://127.0.0.1:8000>.

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`. Never commit `.env`.

## API

- `GET /health`
- `GET /api/filters`
- `POST /api/search`
- `POST /api/chat`
- `POST /api/weather/{slug}`

## How search works

Trail metadata filters are applied to `hiking_trails_cleaned.csv` first. The
remaining rows are ranked semantically against the saved
`hiking_trails.index` vectors using `all-MiniLM-L6-v2`.

The agent exposes two server-side tools:

1. `search_trails` for hybrid trail retrieval
2. `get_weather` for current Open-Meteo conditions at a selected trail

During chat, the activity feed shows request progress and when each tool starts
and completes. It does not display internal model reasoning.

Investment-advice and bomb-making requests are blocked by a separate
pre-LLM guardrail.

## Tests

```bash
.venv/bin/pytest
```
