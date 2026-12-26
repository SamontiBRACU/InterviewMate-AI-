import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.db.enums import AnswerMode, Category, Language, Level, ProcessingStatus, SessionStatus

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class InterviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_position: Short
    industry: Short
    experience_level: Literal["student", "entry", "mid", "senior"]
    difficulty: Level
    duration_minutes: Annotated[int, Field(ge=5, le=60)]
    language: Language
    category: Category


class InterviewOut(InterviewCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    latest_session_id: uuid.UUID | None = None
    latest_status: SessionStatus | None = None


class QuestionOut(BaseModel):
    id: uuid.UUID
    position: int
    text: str
    source: Literal["ai", "bank"]
    answer: str | None
    answer_id: uuid.UUID | None = None
    is_follow_up: bool = False
    mode: AnswerMode | None = None
    processing: ProcessingStatus | None = None
    error: str | None = None
    recording_id: uuid.UUID | None = None  # set while the audio still exists


class SessionOut(BaseModel):
    """Questions are revealed one at a time; expected points are never sent."""

    id: uuid.UUID
    status: SessionStatus
    language: Language
    total: int
    answered: list[QuestionOut]
    current: QuestionOut | None


class AnswerIn(BaseModel):
    """Either typed text or an uploaded recording."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)] | None = None
    recording_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.text is None) == (self.recording_id is None):
            raise ValueError("Send either text or recording_id")
        return self


class RecordingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    size_bytes: int
    delete_after: datetime
