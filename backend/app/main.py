import json
from queue import Queue
from threading import Thread
from typing import Any, Callable

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import APIError, APITimeoutError
import requests

from app.config import FRONTEND_PATH
from app.models import ChatRequest, ChatResponse, FilterOptions, SearchRequest, TrailResult
from app.services.agent import HikingAgent
from app.services.guardrail import check_prompt
from app.services.search import get_trail_search
from app.services.weather_mcp_client import WeatherMCPError, get_weather_from_mcp


app = FastAPI(title="Hiking Advisor API", version="1.0.0")
if FRONTEND_PATH.exists():
    app.mount(
        "/static",
        StaticFiles(directory=str(FRONTEND_PATH / "static")),
        name="static",
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/filters", response_model=FilterOptions)
def filters() -> dict:
    return get_trail_search().filter_options()


@app.get("/api/trails/locations")
def trail_locations() -> dict:
    return {"trails": get_trail_search().locations()}


@app.get("/api/trails/{slug}", response_model=TrailResult)
def trail_details(slug: str) -> dict:
    trail = get_trail_search().get_by_slug(slug)
    if not trail:
        raise HTTPException(status_code=404, detail="Trail not found.")
    return trail


@app.post("/api/search")
def search(request: SearchRequest) -> dict:
    try:
        trails = get_trail_search().search(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"trails": trails}


@app.post("/api/weather/{slug}")
def weather(slug: str) -> dict:
    trail = get_trail_search().get_by_slug(slug)
    if not trail:
        raise HTTPException(status_code=404, detail="Trail not found.")
    try:
        return {
            "weather": get_weather_from_mcp(
                trail["start_lat"], trail["start_lon"]
            )
        }
    except WeatherMCPError as exc:
        raise HTTPException(
            status_code=502, detail="The weather service is unavailable."
        ) from exc
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502, detail="The weather service is unavailable."
        ) from exc


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> dict:
    return _get_chat_response(request)


def _get_chat_response(
    request: ChatRequest,
    on_event: Callable[[dict[str, str]], None] | None = None,
) -> dict[str, Any]:
    for message in request.messages:
        if message.role != "user":
            continue
        decision = check_prompt(message.content)
        if decision:
            if on_event:
                on_event(
                    {"type": "guardrail_block", "category": decision.category}
                )
            return {
                "message": decision.message,
                "trails": [],
                "weather": None,
                "tools_used": [],
                "guardrail_blocked": True,
            }

    try:
        agent = HikingAgent(get_trail_search())
        response = agent.chat(
            history=[message.model_dump() for message in request.messages],
            filters=request.filters,
            trail_context=request.trail_context,
            on_event=on_event,
        )
        return {**response, "guardrail_blocked": False}
    except APITimeoutError as exc:
        raise HTTPException(
            status_code=504, detail="The OpenAI request timed out."
        ) from exc
    except APIError as exc:
        raise HTTPException(
            status_code=502, detail="The OpenAI service is unavailable."
        ) from exc
    except WeatherMCPError as exc:
        raise HTTPException(
            status_code=502, detail="The weather service is unavailable."
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502, detail="An external service is unavailable."
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/chat/stream")
def stream_chat(request: ChatRequest) -> StreamingResponse:
    def event_stream():
        events: Queue[object] = Queue()
        finished = object()

        def run_chat() -> None:
            try:
                result = _get_chat_response(request, on_event=events.put)
                events.put({"type": "done", "response": result})
            except HTTPException as exc:
                events.put({"type": "error", "message": str(exc.detail)})
            finally:
                events.put(finished)

        Thread(target=run_chat, daemon=True).start()
        while True:
            event = events.get()
            if event is finished:
                break
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/{file_path:path}", include_in_schema=False)
def frontend(file_path: str) -> FileResponse:
    requested = (FRONTEND_PATH / file_path).resolve()
    frontend_root = FRONTEND_PATH.resolve()
    if requested != frontend_root and frontend_root not in requested.parents:
        raise HTTPException(status_code=404)
    if requested.is_file():
        return FileResponse(requested)
    index = FRONTEND_PATH / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Frontend is not available.")
    return FileResponse(index)
