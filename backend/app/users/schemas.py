import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.auth.schemas import Name, Password
from app.db.enums import Language, Level, Role


class Me(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    target_role: str | None
    level: Level
    explanation_language: Language
    audio_retention_days: int
    recording_consent: bool
    ai_consent: bool


class UpdateMe(BaseModel):
    """Only these fields can be changed; role and email cannot be set here."""

    model_config = ConfigDict(extra="forbid")

    full_name: Name | None = None
    target_role: Annotated[str, Field(max_length=120)] | None = None
    level: Level | None = None
    explanation_language: Language | None = None
    audio_retention_days: Annotated[int, Field(ge=1, le=30)] | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set - {"target_role"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be empty")
        return self


class ChangePassword(BaseModel):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: Password


class DeleteAccount(BaseModel):
    password: Annotated[str, Field(max_length=128)]
