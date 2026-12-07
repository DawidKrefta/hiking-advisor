import asyncio

from mcp import Client

import app.services.weather_mcp_server as weather_mcp_server


def test_weather_mcp_tool_returns_structured_weather(monkeypatch):
    expected = {
        "time": "2026-01-01T12:00",
        "temperature_c": 8.5,
        "precipitation_mm": 0.2,
        "wind_kmh": 13.4,
    }
    monkeypatch.setattr(
        weather_mcp_server,
        "get_weather",
        lambda latitude, longitude: expected,
    )

    async def call_tool():
        async with Client(weather_mcp_server.mcp) as client:
            return await client.call_tool(
                "get_current_weather",
                {"latitude": 39.0, "longitude": -106.0},
            )

    result = asyncio.run(call_tool())

    assert result.is_error is False
    assert result.structured_content == expected
