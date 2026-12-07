from types import SimpleNamespace

from app.models import TrailFilters
from app.services.agent import HikingAgent


def _response(*, content=None, tool_calls=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=content,
                    tool_calls=tool_calls,
                )
            )
        ]
    )


def _tool_call(call_id, name, arguments):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


class FakeCompletions:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return next(self.responses)


class FakeSearch:
    def __init__(self):
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return [
            {
                "slug": "test-trail",
                "name": "Test Trail",
                "forest_name": "Test Forest",
                "state_names": "Colorado",
                "miles": 2.5,
                "grade": "0-5 percent",
                "surfaces": "native material",
                "wilderness": "Unknown",
                "motorized": "N",
                "start_lat": 39.0,
                "start_lon": -106.0,
                "similarity_score": 0.75,
            }
        ]

    def get_by_slug(self, slug):
        return self.search(query="weather")[0] if slug == "test-trail" else None


def test_agent_search_enforces_ui_filters(monkeypatch):
    fake_completions = FakeCompletions(
        [
            _response(
                tool_calls=[
                    _tool_call(
                        "call-1",
                        "search_trails",
                        '{"query":"easy trail","state":"CA","max_miles":50}',
                    )
                ]
            ),
            _response(content="I found a matching trail."),
        ]
    )
    monkeypatch.setattr(
        "app.services.agent.OpenAI",
        lambda api_key: SimpleNamespace(
            chat=SimpleNamespace(completions=fake_completions)
        ),
    )
    monkeypatch.setattr("app.services.agent.OPENAI_API_KEY", "test-key")
    search = FakeSearch()

    result = HikingAgent(search).chat(
        history=[{"role": "user", "content": "Find an easy trail."}],
        filters=TrailFilters(state="Colorado", max_miles=4),
        trail_context=[],
    )

    assert search.calls[0]["state"] == "Colorado"
    assert search.calls[0]["max_miles"] == 4
    assert "accessible" not in search.calls[0]
    assert result["message"] == "I found a matching trail."
    assert result["tools_used"] == ["search_trails"]
    assert result["trails"][0]["slug"] == "test-trail"


def test_agent_calls_weather_for_known_trail(monkeypatch):
    fake_completions = FakeCompletions(
        [
            _response(
                tool_calls=[
                    _tool_call(
                        "call-1",
                        "get_weather",
                        '{"trail_slug":"test-trail"}',
                    )
                ]
            ),
            _response(content="It is 12 C with light wind."),
        ]
    )
    monkeypatch.setattr(
        "app.services.agent.OpenAI",
        lambda api_key: SimpleNamespace(
            chat=SimpleNamespace(completions=fake_completions)
        ),
    )
    monkeypatch.setattr("app.services.agent.OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        "app.services.agent.get_weather_from_mcp",
        lambda latitude, longitude: {
            "time": "2026-01-01T12:00",
            "temperature_c": 12.0,
            "precipitation_mm": 0.0,
            "wind_kmh": 5.0,
        },
    )

    events = []
    result = HikingAgent(FakeSearch()).chat(
        history=[{"role": "user", "content": "What is the weather?"}],
        filters=TrailFilters(),
        trail_context=[],
        on_event=events.append,
    )

    assert result["weather"]["temperature_c"] == 12.0
    assert result["tools_used"] == ["get_weather"]
    assert events == [
        {"type": "thinking"},
        {"type": "tool_start", "tool": "get_weather", "via": "MCP"},
        {"type": "tool_complete", "tool": "get_weather", "via": "MCP"},
        {"type": "thinking"},
    ]


def test_agent_emits_tool_execution_events(monkeypatch):
    fake_completions = FakeCompletions(
        [
            _response(
                tool_calls=[
                    _tool_call("call-1", "search_trails", '{"query":"easy trail"}')
                ]
            ),
            _response(content="I found a matching trail."),
        ]
    )
    monkeypatch.setattr(
        "app.services.agent.OpenAI",
        lambda api_key: SimpleNamespace(
            chat=SimpleNamespace(completions=fake_completions)
        ),
    )
    monkeypatch.setattr("app.services.agent.OPENAI_API_KEY", "test-key")
    events = []

    HikingAgent(FakeSearch()).chat(
        history=[{"role": "user", "content": "Find an easy trail."}],
        filters=TrailFilters(),
        trail_context=[],
        on_event=events.append,
    )

    assert events == [
        {"type": "thinking"},
        {"type": "tool_start", "tool": "search_trails"},
        {"type": "tool_complete", "tool": "search_trails"},
        {"type": "thinking"},
    ]
