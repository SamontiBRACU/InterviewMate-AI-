"""Measured metrics and score formulas (rubric v1). No model is involved, so results are repeatable."""
import re
import string

MIN_WORDS = 15
LONG_PAUSE_MS = 2000
PACE_RANGE = (110, 160)  # comfortable English words per minute
FILLER = re.compile(r"\b(um+|uh+|uhm+|erm+|er|hmm+|you know|i mean|sort of|kind of)\b", re.IGNORECASE)
STRIP = string.punctuation + "।॥“”‘’…—–"


def words(text: str) -> list[str]:
    """Split on spaces, which keeps Bengali vowel signs attached to their letters."""
    return [w for w in (t.strip(STRIP).lower() for t in text.split()) if w]


def clamp(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def _mtld_pass(tokens: list[str]) -> float:
    factors, seen, length, ratio = 0.0, set(), 0, 1.0
    for token in tokens:
        length += 1
        seen.add(token)
        ratio = len(seen) / length
        if ratio < 0.72:
            factors, seen, length, ratio = factors + 1, set(), 0, 1.0
    factors += (1 - ratio) / (1 - 0.72)
    return len(tokens) / factors if factors else float(len(tokens))


def mtld(tokens: list[str]) -> float | None:
    """Lexical diversity that depends little on length. Too unreliable under 50 words."""
    if len(tokens) < 50:
        return None
    return round((_mtld_pass(tokens) + _mtld_pass(tokens[::-1])) / 2, 1)


def measure(text: str, timings: list[dict], language: str) -> dict:
    tokens = words(text)
    result: dict = {"word_count": len(tokens), "mtld": mtld(tokens)}
    if language == "en":
        fillers = [m.group(0).lower() for m in FILLER.finditer(text)]
        result["fillers"] = {w: fillers.count(w) for w in sorted(set(fillers))}
        result["fillers_per_100_words"] = round(100 * len(fillers) / len(tokens), 1) if tokens else 0
    if len(timings) > 1:
        minutes = (timings[-1]["end_ms"] - timings[0]["start_ms"]) / 60000
        if minutes > 0:
            gaps = [b["start_ms"] - a["end_ms"] for a, b in zip(timings, timings[1:], strict=False)]
            result["words_per_minute"] = round(len(timings) / minutes)
            result["long_pauses"] = sum(g >= LONG_PAUSE_MS for g in gaps)
            result["long_pauses_per_minute"] = round(result["long_pauses"] / minutes, 1)
    return result


def fluency_score(metrics: dict, language: str) -> float | None:
    """Needs audio timings. Pace and filler norms are English, so Bengali uses pauses only."""
    if "words_per_minute" not in metrics:
        return None
    pauses = clamp(100 - 15 * metrics["long_pauses_per_minute"])
    if language != "en":
        return pauses
    wpm, (low, high) = metrics["words_per_minute"], PACE_RANGE
    pace = clamp(100 - max(low - wpm, wpm - high, 0))
    filler = clamp(100 - 10 * metrics["fillers_per_100_words"])
    return clamp(0.4 * pace + 0.35 * filler + 0.25 * pauses)


def grammar_score(error_count: int, word_count: int) -> float:
    return clamp(100 - 8 * (100 * error_count / word_count))


def diversity_score(value: float | None) -> float | None:
    return None if value is None else clamp((value - 20) * 2)
