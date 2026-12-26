"""Rubric v1 aggregation. Pure functions: the same stored scores always give the same result."""
from app.db.enums import Dimension

WEIGHTS = {Dimension.RELEVANCE: 0.25, Dimension.KNOWLEDGE: 0.20, Dimension.COMPLETENESS: 0.20,
           Dimension.GRAMMAR: 0.15, Dimension.FLUENCY: 0.10, Dimension.VOCABULARY: 0.10}
# An overall score needs the content ratings. Pace or fillers alone say nothing about the answer.
REQUIRED = (Dimension.RELEVANCE, Dimension.COMPLETENESS)
COMMUNICATION = (Dimension.COMPLETENESS, Dimension.VOCABULARY, Dimension.FLUENCY)


def weighted(scores: dict, dimensions=tuple(WEIGHTS)) -> float | None:
    """Weighted mean of the dimensions that have a score; their weights are rescaled to sum to 1."""
    present = [d for d in dimensions if scores.get(d) is not None]
    if not present:
        return None
    return round(sum(scores[d] * WEIGHTS[d] for d in present) / sum(WEIGHTS[d] for d in present), 2)


def overall(scores: dict) -> float | None:
    if any(scores.get(d) is None for d in REQUIRED):
        return None
    return weighted(scores)


def combine(answers: list[dict]) -> tuple[dict, dict]:
    """Average each dimension over the answers that have it. Returns (means, answer counts)."""
    means, counts = {}, {}
    for dimension in WEIGHTS:
        values = [a[dimension] for a in answers if a.get(dimension) is not None]
        counts[dimension] = len(values)
        means[dimension] = round(sum(values) / len(values), 2) if values else None
    return means, counts
