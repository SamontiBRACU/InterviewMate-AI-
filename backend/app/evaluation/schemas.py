import uuid
from typing import Literal

from pydantic import BaseModel


class AnswerResult(BaseModel):
    position: int
    question: str
    answer: str | None
    answer_id: uuid.UUID
    overall: float | None
    state: Literal["scored", "too_short", "waiting", "no_ai", "failed"]
    improved_answer: str | None = None


class DimensionResult(BaseModel):
    dimension: str
    score: float | None
    weight: float
    answers: int


class Report(BaseModel):
    status: Literal["waiting", "partial", "ready"]
    rubric_version: str
    overall: float | None
    technical: float | None
    communication: float | None
    grammar: float | None
    fluency: float | None
    relevance: float | None
    total_questions: int
    answered: int
    scored: int
    dimensions: list[DimensionResult]
    strongest: list[int]  # question positions
    weakest: list[int]
    improve: list[str]
    grammar_patterns: dict[str, int]
    practice_topics: list[str]
    answers: list[AnswerResult]
