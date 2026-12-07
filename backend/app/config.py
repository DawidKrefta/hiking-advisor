from pathlib import Path
import os

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = PROJECT_ROOT / "hiking_trails_cleaned.csv"
INDEX_PATH = PROJECT_ROOT / "hiking_trails.index"
FRONTEND_PATH = PROJECT_ROOT / "frontend"

load_dotenv(PROJECT_ROOT / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
WEATHER_MCP_URL = os.getenv(
    "WEATHER_MCP_URL",
    "http://127.0.0.1:8003/mcp",
)
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("PORT", os.getenv("MCP_PORT", "8003")))
