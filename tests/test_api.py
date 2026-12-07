import json

from fastapi.testclient import TestClient
import app.main as main


client = TestClient(main.app)


def test_health_and_frontend_are_available():
    assert client.get("/health").json() == {"status": "ok"}
    response = client.get("/")
    assert response.status_code == 200
    assert "RidgeLine" in response.text
    assert "American Trail Atlas" in response.text


def test_search_validates_filter_ranges():
    response = client.post(
        "/api/search",
        json={"query": "mountain trail", "top_k": 0},
    )
    assert response.status_code == 422


def test_trail_locations_returns_lightweight_records(monkeypatch):
    expected = [
        {
            "slug": "test-trail",
            "name": "Test Trail",
            "state_names": "Oregon",
            "start_lat": 44.0,
            "start_lon": -121.0,
        }
    ]

    class FakeSearch:
        def locations(self):
            return expected

    monkeypatch.setattr(main, "get_trail_search", lambda: FakeSearch())
    response = client.get("/api/trails/locations")
    assert response.status_code == 200
    assert response.json() == {"trails": expected}


def test_search_endpoint_returns_service_results(monkeypatch):
    expected = [{"slug": "one", "name": "One"}]

    class FakeSearch:
        def search(self, **kwargs):
            assert kwargs["query"] == "quiet hike"
            assert kwargs["state"] == "Washington"
            return expected

    monkeypatch.setattr(main, "get_trail_search", lambda: FakeSearch())
    response = client.post(
        "/api/search",
        json={"query": "quiet hike", "state": "Washington", "top_k": 2},
    )
    assert response.status_code == 200
    assert response.json() == {"trails": expected}


def test_chat_stream_emits_tool_activity_and_response(monkeypatch):
    class FakeAgent:
        def __init__(self, search):
            pass

        def chat(self, history, filters, trail_context, on_event=None):
            on_event({"type": "thinking"})
            on_event({"type": "tool_start", "tool": "search_trails"})
            on_event({"type": "tool_complete", "tool": "search_trails"})
            return {
                "message": "I found a matching trail.",
                "trails": [],
                "weather": None,
                "tools_used": ["search_trails"],
            }

    monkeypatch.setattr(main, "get_trail_search", lambda: object())
    monkeypatch.setattr(main, "HikingAgent", FakeAgent)

    response = client.post(
        "/api/chat/stream",
        json={"messages": [{"role": "user", "content": "Find an easy trail."}]},
    )

    assert response.status_code == 200
    events = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [event["type"] for event in events] == [
        "thinking",
        "tool_start",
        "tool_complete",
        "done",
    ]
    assert events[1]["tool"] == "search_trails"
    assert events[3]["response"]["message"] == "I found a matching trail."


