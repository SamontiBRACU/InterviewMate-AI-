import uuid
from datetime import date, datetime

from pydantic import BaseModel


class Recent(BaseModel):
    session_id: uuid.UUID
    job_position: str
    category: str
    status: str
    started_at: datetime
    score: float | None


class Week(BaseModel):
    week_start: date
    interviews: int
    exercises: int
    speaking_minutes: float


class PracticeStat(BaseModel):
    type: str
    attempts: int
    average: float


class Summary(BaseModel):
    interviews_completed: int
    scored_interviews: int
    average_score: float | None
    speaking_minutes: float
    recent: list[Recent]
    weeks: list[Week]
    practice: list[PracticeStat]


class Point(BaseModel):
    date: date
    overall: float
    grammar: float | None = None
    fluency: float | None = None
    vocabulary: float | None = None


class Series(BaseModel):
    """Interviews that can be compared: same rubric, category, difficulty and language."""

    rubric_version: str
    category: str
    difficulty: str
    language: str
    points: list[Point]


class Mistake(BaseModel):
    error_type: str
    count: int
    original: str
    correction: str


class Word(BaseModel):
    word: str
    suggestion: str | None
    times_seen: int


class Trends(BaseModel):
    series: list[Series]  # most recently used first
    recurring_mistakes: list[Mistake]
    words: list[Word]
