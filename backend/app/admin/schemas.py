import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.db.enums import Category, ItemStatus, Language, Level, Role


class Patch(BaseModel):
    """Only listed fields can change, and null is not a value unless a model says so."""

    model_config = ConfigDict(extra="forbid")
    nullable: tuple = ()

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - set(type(self).model_fields["nullable"].default):
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty")
        return self


class UserRow(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool
    verified: bool
    daily_ai_limit: int
    ai_requests_24h: int
    created_at: datetime


class UserPatch(Patch):
    is_active: bool | None = None
    role: Role | None = None
    daily_ai_limit: Annotated[int, Field(ge=0, le=1000)] | None = None


QuestionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=400)]
Points = Annotated[list[Annotated[str, StringConstraints(max_length=200)]], Field(max_length=6)]
JobRole = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: QuestionText
    category: Category
    difficulty: Level
    language: Language = Language.EN
    job_role: JobRole | None = None  # "software", "teaching", "research" or empty for any job
    expected_points: Points = []


class QuestionPatch(Patch):
    nullable: tuple = ("job_role",)
    text: QuestionText | None = None
    category: Category | None = None
    difficulty: Level | None = None
    language: Language | None = None
    job_role: JobRole | None = None
    expected_points: Points | None = None
    is_active: bool | None = None


class QuestionRow(QuestionIn):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: uuid.UUID
    is_active: bool


class AIRow(BaseModel):
    created_at: datetime
    email: str | None
    operation: str
    provider: str
    model: str
    latency_ms: int
    succeeded: bool
    error_code: str | None


class Day(BaseModel):
    date: date
    succeeded: int
    failed: int


class Operation(BaseModel):
    operation: str
    provider: str
    requests: int
    failures: int
    average_latency_ms: int
    input_units: int
    output_units: int


class Usage(BaseModel):
    users: int
    verified_users: int
    active_users_7d: int
    interviews_completed: int
    exercise_attempts: int
    open_feedback: int
    days: list[Day]
    operations: list[Operation]


class FeedbackRow(BaseModel):
    id: uuid.UUID
    email: str
    subject: str
    message: str
    status: ItemStatus
    admin_note: str | None
    created_at: datetime


class FeedbackPatch(Patch):
    nullable: tuple = ("admin_note",)
    status: ItemStatus | None = None
    admin_note: Annotated[str, Field(max_length=2000)] | None = None
