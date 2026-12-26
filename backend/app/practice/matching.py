"""Compare a transcript with what should have been said. This checks recognised words, not pronunciation."""
from difflib import SequenceMatcher

from app.analysis.metrics import words

NUMBERS = dict(zip("0 1 2 3 4 5 6 7 8 9 10".split(),
                   "zero one two three four five six seven eight nine ten".split(), strict=True))


def _tokens(text: str) -> list[str]:
    return [NUMBERS.get(w, w) for w in words(text.replace("’", "'"))]


def read_match(target: str, heard: str) -> dict:
    wanted, got = _tokens(target), _tokens(heard)
    found = set()
    for block in SequenceMatcher(a=wanted, b=got, autojunk=False).get_matching_blocks():
        found.update(range(block.a, block.a + block.size))
    return {"matched": len(found), "total": len(wanted),
            "missed": [w for i, w in enumerate(wanted) if i not in found]}


def keyword_match(keywords: list[str], heard: str) -> dict:
    got = set(_tokens(heard))
    missed = [k for k in keywords if k not in got]
    return {"matched": len(keywords) - len(missed), "total": len(keywords), "missed": missed}
