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


def test_search_endpoint_returns_service_results(monkeypatch):
    expected = [{"slug": "one", "name": "One"}]

    class FakeSearch:
        def search(self, **kwargs):
            assert kwargs["query"] == "quiet hike"
            assert kwargs["state"] == "WA"
            return expected

    monkeypatch.setattr(main, "get_trail_search", lambda: FakeSearch())
    response = client.post(
        "/api/search",
        json={"query": "quiet hike", "state": "wa", "top_k": 2},
    )
    assert response.status_code == 200
    assert response.json() == {"trails": expected}
