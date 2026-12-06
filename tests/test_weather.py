import pytest

from app.services.weather import get_weather


def test_weather_rejects_invalid_coordinates():
    with pytest.raises(ValueError, match="Latitude"):
        get_weather(91, 0)
    with pytest.raises(ValueError, match="Longitude"):
        get_weather(0, 181)


def test_weather_maps_open_meteo_response(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "current": {
                    "time": "2026-01-01T12:00",
                    "temperature_2m": 8.5,
                    "precipitation": 0.2,
                    "wind_speed_10m": 13.4,
                }
            }

    monkeypatch.setattr(
        "app.services.weather.requests.get",
        lambda *args, **kwargs: FakeResponse(),
    )

    assert get_weather(39.0, -106.0) == {
        "time": "2026-01-01T12:00",
        "temperature_c": 8.5,
        "precipitation_mm": 0.2,
        "wind_kmh": 13.4,
    }
