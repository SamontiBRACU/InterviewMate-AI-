import uuid

from pydantic import BaseModel


class ExerciseOut(BaseModel):
    """Public content only: the right choice and expected key words are never included."""

    id: uuid.UUID
    type: str
    level: str
    title: str
    kind: str  # "speak" or "choice"
    content: dict
    explanation_bn: str | None
    done_today: bool = False


class ChoiceIn(BaseModel):
    choice: int


class AttemptOut(BaseModel):
    id: uuid.UUID
    status: str
    heard: str | None
    score: float | None
    result: dict | None
