"""Data model and validation rules for a single ranking."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

Winner = Literal["A", "B", "Tie"]

MIN_RATIONALE_CHARS = 20
RUBRIC = ("Accuracy", "Completeness", "Clarity")
DEFAULT_REVIEWER = "Reviewer 1"


def item_key(prompt: str, response_a: str, response_b: str) -> str:
    """Stable id for a comparison, so two reviewers judging the same texts can be matched."""
    text = "\x1f".join(re.sub(r"\s+", " ", t.strip().lower()) for t in (prompt, response_a, response_b))
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


@dataclass
class Ranking:
    """One human judgement comparing two AI responses to the same prompt."""

    prompt: str
    response_a: str
    response_b: str
    winner: Winner
    rationale: str
    reviewer: str = DEFAULT_REVIEWER
    scores_a: dict[str, int] | None = None
    scores_b: dict[str, int] | None = None
    created_at: str = ""
    id: int | None = None
    key: str = field(default="", init=False)

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        self.key = item_key(self.prompt, self.response_a, self.response_b)


def validate(
    prompt: str,
    response_a: str,
    response_b: str,
    winner: str | None,
    rationale: str,
    reviewer: str = DEFAULT_REVIEWER,
) -> list[str]:
    """Return a list of human readable problems. Empty list means valid."""
    problems: list[str] = []
    if not reviewer.strip():
        problems.append("Enter your reviewer name.")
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
