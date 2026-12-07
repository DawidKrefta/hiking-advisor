import asyncio

import httpx2
from mcp import Client, MCPError
from pydantic import ValidationError

from app.config import WEATHER_MCP_URL
from app.models import WeatherResult


class WeatherMCPError(RuntimeError):
    pass


async def _call_weather_tool(latitude: float, longitude: float) -> WeatherResult:
    async with Client(WEATHER_MCP_URL) as client:
        result = await client.call_tool(
            "get_current_weather",
            {"latitude": latitude, "longitude": longitude},
        )

    if result.is_error:
        raise WeatherMCPError("The weather MCP tool failed.")
    try:
        return WeatherResult.model_validate(result.structured_content)
    except ValidationError as exc:
        raise WeatherMCPError("The weather MCP tool returned invalid data.") from exc


def get_weather_from_mcp(latitude: float, longitude: float) -> dict:
    try:
        return asyncio.run(_call_weather_tool(latitude, longitude)).model_dump()
    except (MCPError, httpx2.HTTPError, ValueError) as exc:
        raise WeatherMCPError("The weather MCP service is unavailable.") from exc
