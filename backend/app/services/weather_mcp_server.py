from mcp.server import MCPServer

from app.config import MCP_HOST, MCP_PORT
from app.models import WeatherResult
from app.services.weather import get_weather


mcp = MCPServer("RidgeLine Weather")


@mcp.tool()
def get_current_weather(latitude: float, longitude: float) -> WeatherResult:
    """Get current weather for a latitude and longitude."""
    return WeatherResult.model_validate(get_weather(latitude, longitude))


def main() -> None:
    mcp.run(
        transport="streamable-http",
        host=MCP_HOST,
        port=MCP_PORT,
        stateless_http=True,
    )


if __name__ == "__main__":
    main()
