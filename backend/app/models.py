from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.state_names import normalize_state


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12_000)


class TrailFilters(BaseModel):
    state: str | None = Field(default=None, min_length=2, max_length=30)
    min_miles: float | None = Field(default=None, ge=0)
    max_miles: float | None = Field(default=None, ge=0)
    max_grade: float | None = Field(default=None, ge=0)
    motorized: Literal["Y", "N"] | None = None
    surface: str | None = Field(default=None, max_length=80)
    top_k: int = Field(default=3, ge=1, le=10)

    @field_validator("state")
    @classmethod
    def normalize_state_value(cls, value: str | None) -> str | None:
        normalized = normalize_state(value)
        if value and normalized is None:
            raise ValueError("state must be a valid US state name")
        return normalized


class SearchRequest(TrailFilters):
    query: str = Field(min_length=1, max_length=1_000)


class TrailResult(BaseModel):
    slug: str
    name: str
    forest_name: str
    state_names: str
    miles: float | None
    grade: str
    surfaces: str
    wilderness: str
    motorized: str
    start_lat: float
    start_lon: float
    similarity_score: float | None = None


class WeatherResult(BaseModel):
    time: str
    temperature_c: float
    precipitation_mm: float
    wind_kmh: float


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)
    filters: TrailFilters = Field(default_factory=TrailFilters)
    trail_context: list[TrailResult] = Field(default_factory=list, max_length=10)


class ChatResponse(BaseModel):
    message: str
    trails: list[TrailResult] = Field(default_factory=list)
    weather: WeatherResult | None = None
    tools_used: list[str] = Field(default_factory=list)
    guardrail_blocked: bool = False


class FilterOptions(BaseModel):
    state_names: list[str]
    surfaces: list[str]
    motorized: list[str]
