# RidgeLine – Hiking Advisor

AI trail guide for ~36k US hiking trails: a chat agent that retrieves trails
with hybrid RAG (metadata filters + FAISS semantic search), shows them on a
map, and fetches live weather through an MCP server.

## Architecture

```mermaid
flowchart LR
    UI["Browser UI<br/>chat · filters · map"] -- "HTTP / SSE" --> API["FastAPI"]
    API --> G{"Guardrail<br/>(pre-LLM)"}
    G -- blocked --> UI
    G -- allowed --> A["HikingAgent<br/>tool-calling loop"]
    A <--> LLM["OpenAI<br/>gpt-4.1-mini"]
    A -- search_trails --> R["TrailSearch (RAG)<br/>filters → MiniLM → FAISS"]
    R --- D[("CSV + FAISS index")]
    A -- get_weather --> C["MCP client"]
    C -- "Streamable HTTP" --> S["Weather MCP server"]
    S --> W["Open-Meteo"]
```

## How it works

- **RAG (`search_trails`)**: metadata filters (state, miles, grade, surface,
  motorized) narrow `hiking_trails_cleaned.csv`; the query is embedded with
  `all-MiniLM-L6-v2` and ranked by FAISS inner product over the remaining
  trails. UI filters are enforced server-side, so the model cannot loosen them.
- **Agent**: OpenAI tool calling (max 5 rounds). It may recommend only trails
  returned by `search_trails`.
- **Weather (`get_weather`)**: the app calls a separate MCP server
  (`backend/app/services/weather_mcp_server.py`), which queries Open-Meteo.
- **Guardrail**: regex check before the LLM blocks investment-advice and
  bomb-making requests.
- **Streaming**: `/api/chat/stream` sends tool start/complete events over SSE
  to the chat activity feed (no model reasoning is exposed).

## Run locally

```bash
.venv/bin/pip install -e '.[dev]'
cp .env.example .env   # set OPENAI_API_KEY

# terminal 1 – weather MCP server (127.0.0.1:8003/mcp)
.venv/bin/python -m app.services.weather_mcp_server

# terminal 2 – website at http://127.0.0.1:8000
.venv/bin/uvicorn app.main:app --app-dir backend --reload
```

Config (`.env`): `OPENAI_API_KEY`, `OPENAI_MODEL`, `WEATHER_MCP_URL`,
`MCP_HOST`, `MCP_PORT`. Never commit `.env`.

Tests: `.venv/bin/pytest`

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Health check |
| `GET /api/filters` | Available filter values |
| `GET /api/trails/locations` | All trailheads for the map |
| `GET /api/trails/{slug}` | Trail details |
| `POST /api/search` | Filtered semantic search |
| `POST /api/chat` | Agent chat |
| `POST /api/chat/stream` | Agent chat with SSE tool events |
| `POST /api/weather/{slug}` | Current weather for a trail |

## Deployment note

For Cloud Run, deploy the MCP server as a separate private service bound to
`0.0.0.0` (it reads `PORT`) and point `WEATHER_MCP_URL` at it. The local MCP
server has no authentication; add service-to-service auth before exposing it.
