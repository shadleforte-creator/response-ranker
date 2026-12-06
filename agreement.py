"""How much two reviewers agree. Pure functions, no database or UI code."""

from __future__ import annotations

from collections import Counter


def percent_agreement(first: list[str], second: list[str]) -> float:
    """Share of items where both reviewers picked the same winner."""
    if not first or len(first) != len(second):
        raise ValueError("Need two equal length, non empty lists.")
    return sum(a == b for a, b in zip(first, second)) / len(first)


def cohens_kappa(first: list[str], second: list[str]) -> float | None:
    """Agreement corrected for chance. 1 is perfect, 0 is what guessing would give.

    Returns None when kappa is undefined (both reviewers always chose one identical label).
    """
    observed = percent_agreement(first, second)
    n = len(first)
    count_a, count_b = Counter(first), Counter(second)
    expected = sum(count_a[label] * count_b[label] for label in set(first) | set(second)) / (n * n)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def kappa_label(kappa: float | None) -> str:
    """Plain words for a kappa value (Landis and Koch bands)."""
    if kappa is None:
        return "not defined"
    if kappa < 0:
        return "worse than chance"
    for limit, name in ((0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")):
        if kappa <= limit:
            return name
    return "almost perfect"
