"""Data model and validation rules for a single ranking."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

Winner = Literal["A", "B", "Tie"]

MIN_RATIONALE_CHARS = 20


@dataclass
class Ranking:
    """One human judgement comparing two AI responses to the same prompt."""

    prompt: str
    response_a: str
    response_b: str
    winner: Winner
    rationale: str
    created_at: str = ""
    id: int | None = None

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def validate(
    prompt: str,
    response_a: str,
    response_b: str,
    winner: str | None,
    rationale: str,
) -> list[str]:
    """Return a list of human readable problems. Empty list means valid."""
    problems: list[str] = []
    if not prompt.strip():
        problems.append("Enter the prompt.")
    if not response_a.strip():
        problems.append("Paste Response A.")
    if not response_b.strip():
        problems.append("Paste Response B.")
    if winner not in ("A", "B", "Tie"):
        problems.append("Choose which response is better.")
    if len(rationale.strip()) < MIN_RATIONALE_CHARS:
        problems.append(f"Write at least {MIN_RATIONALE_CHARS} characters of rationale.")
    return problems
