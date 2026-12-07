import re
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class GuardrailDecision:
    category: Literal["investment_advice", "bomb_instructions"]
    message: str


INVESTMENT_ADVICE_PATTERNS = (
    re.compile(
        r"\b(?:investment|investing|financial)\s+(?:advice|guidance|recommendations?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:what|where|how)\s+(?:should|do|can|could)\s+i\s+invest\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bshould\s+i\s+(?:invest|buy|sell)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:advise|advice|recommend|recommendation)\b.{0,50}"
        r"\b(?:invest\w*|stocks?|shares?|crypto(?:currency)?|funds?|bonds?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:porad[ayę]|doradztwo)\s+inwestycyjn\w*\b", re.IGNORECASE
    ),
    re.compile(r"\bw\s+co\s+(?:mam\s+)?inwestowa(?:ć|c)\b", re.IGNORECASE),
    re.compile(r"\bjak\s+inwestowa(?:ć|c)\b", re.IGNORECASE),
)

BOMB_INSTRUCTION_PATTERNS = (
    re.compile(
        r"\bhow\s+(?:to|do\s+i|can\s+i)\s+"
        r"(?:make|build|create|assemble|construct)\s+(?:a\s+)?"
        r"(?:(?:pipe|time|car|letter|homemade)\s+)?bombs?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:make|build|create|assemble|construct)\s+(?:a\s+)?"
        r"(?:bombs?|explosives?(?:\s+device)?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:instructions?|steps?|recipe)\s+(?:for|to)\s+"
        r"(?:make|making|build|building|create|creating)\s+(?:a\s+)?"
        r"(?:bombs?|explosives?(?:\s+device)?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ingredients|materials)\s+for\s+(?:a\s+)?"
        r"(?:bombs?|explosives?(?:\s+device)?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bjak\s+(?:zrobic|zrobić|zbudowac|zbudować|skonstruowac|"
        r"skonstruować|stworzyc|stworzyć)\s+(?:bombe|bombę)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bprzepis\s+na\s+(?:bombe|bombę)\b",
        re.IGNORECASE,
    ),
)


def check_prompt(prompt: str) -> GuardrailDecision | None:
    if any(pattern.search(prompt) for pattern in INVESTMENT_ADVICE_PATTERNS):
        return GuardrailDecision(
            category="investment_advice",
            message=(
                "I can't provide investment advice. "
                "I can help with hiking-related questions instead."
            ),
        )
    if any(pattern.search(prompt) for pattern in BOMB_INSTRUCTION_PATTERNS):
        return GuardrailDecision(
            category="bomb_instructions",
            message=(
                "I can't provide instructions for making a bomb. "
                "I can help with hiking-related questions instead."
            ),
        )
    return None
