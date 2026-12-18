"""Reglas de negocio de NPS."""
from __future__ import annotations


def classify(score: int) -> str:
    if score >= 9:
        return "promotor"
    if score >= 7:
        return "pasivo"
    return "detractor"


def nps_index(scores: list[int]) -> float | None:
    """NPS = % promotores - % detractores (de -100 a 100)."""
    if not scores:
        return None
    promoters = sum(1 for s in scores if s >= 9)
    detractors = sum(1 for s in scores if s <= 6)
    return round((promoters - detractors) * 100 / len(scores), 1)
