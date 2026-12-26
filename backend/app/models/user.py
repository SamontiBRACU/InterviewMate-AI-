import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_type, fk
from app.db.enums import Language, Level, Role, TokenType


class User(Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(enum_type(Role), default=Role.LEARNER)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True)
    daily_ai_limit: Mapped[int] = mapped_column(default=50)


Index("uq_users_email_lower", func.lower(User.email), unique=True)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = fk("users.id", unique=True)
    target_role: Mapped[str | None] = mapped_column(String(120))
    level: Mapped[Level] = mapped_column(enum_type(Level), default=Level.BEGINNER)
    explanation_language: Mapped[Language] = mapped_column(enum_type(Language), default=Language.EN)
    recording_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ai_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    audio_retention_days: Mapped[int] = mapped_column(default=30)


class AuthToken(Base):
    __tablename__ = "auth_tokens"

    user_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    token_type: Mapped[TokenType] = mapped_column(enum_type(TokenType))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 hex, never the token
    family_id: Mapped[uuid.UUID | None]  # refresh rotation: revoke the whole family on reuse
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
