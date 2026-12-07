import json
from collections.abc import Callable
from typing import Any

from openai import OpenAI

from app.config import OPENAI_API_KEY, OPENAI_MODEL
from app.models import TrailFilters, TrailResult
from app.services.search import TrailSearch
from app.services.weather_mcp_client import get_weather_from_mcp


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_trails",
            "description": "Search hiking trails using semantic relevance and trail metadata filters.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "state": {
                        "type": ["string", "null"],
                        "description": "Full US state name.",
                    },
                    "min_miles": {"type": ["number", "null"]},
                    "max_miles": {"type": ["number", "null"]},
                    "max_grade": {"type": ["number", "null"]},
                    "motorized": {
                        "type": ["string", "null"],
                        "enum": ["Y", "N", None],
                    },
                    "surface": {"type": ["string", "null"]},
                    "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a previously returned hiking trail.",
            "parameters": {
                "type": "object",
                "properties": {"trail_slug": {"type": "string"}},
                "required": ["trail_slug"],
                "additionalProperties": False,
            },
        },
    },
]


class HikingAgent:
    def __init__(self, search: TrailSearch) -> None:
        if not OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        self.client = OpenAI(api_key=OPENAI_API_KEY)
        self.search = search

    def chat(
        self,
        history: list[dict[str, str]],
        filters: TrailFilters,
        trail_context: list[TrailResult],
        on_event: Callable[[dict[str, str]], None] | None = None,
    ) -> dict[str, Any]:
        context = [
            {
                "slug": trail.slug,
                "name": trail.name,
                "state": trail.state_names,
                "miles": trail.miles,
                "start_lat": trail.start_lat,
                "start_lon": trail.start_lon,
            }
            for trail in trail_context
        ]
        active_filters = filters.model_dump(exclude_none=True)
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are the Hiking Advisor. Recommend only trails returned by "
                    "the search_trails tool. Use get_weather only when the user asks "
                    "about current weather for a trail. Explain the metadata that "
                    "supports each recommendation. Active UI filters must be enforced "
                    "and cannot be removed or broadened. Current result context: "
                    f"{json.dumps(context)}. Enforced filters: "
                    f"{json.dumps(active_filters)}."
                ),
            },
            *history,
        ]
        trails: list[dict] = []
        weather: dict | None = None
        tools_used: list[str] = []

        for _ in range(5):
            if on_event:
                on_event({"type": "thinking"})
            response = self.client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.3,
            )
            model_message = response.choices[0].message
            if not model_message.tool_calls:
                return {
                    "message": model_message.content or "",
                    "trails": trails,
                    "weather": weather,
                    "tools_used": tools_used,
                }

            messages.append(model_message)
            for tool_call in model_message.tool_calls:
                name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments or "{}")
                result: Any

                if name == "search_trails":
                    if on_event:
                        on_event({"type": "tool_start", "tool": name})
                    tools_used.append(name)
                    arguments.update(active_filters)
                    arguments["query"] = str(arguments.get("query") or history[-1]["content"])
                    result = self.search.search(**arguments)
                    trails = result
                    if on_event:
                        on_event({"type": "tool_complete", "tool": name})
                elif name == "get_weather":
                    tools_used.append(name)
                    slug = str(arguments["trail_slug"])
                    known = self.search.get_by_slug(slug)
                    if not known:
                        result = {"error": "Trail slug was not found."}
                    else:
                        if on_event:
                            on_event(
                                {"type": "tool_start", "tool": name, "via": "MCP"}
                            )
                        result = get_weather_from_mcp(
                            known["start_lat"], known["start_lon"]
                        )
                        weather = result
                        if on_event:
                            on_event(
                                {"type": "tool_complete", "tool": name, "via": "MCP"}
                            )
                else:
                    result = {"error": f"Unsupported tool: {name}"}

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result),
                    }
                )

        raise RuntimeError("The agent exceeded the tool-call limit.")
