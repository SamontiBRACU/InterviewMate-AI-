import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_type, fk
from app.db.enums import AnswerMode, Category, Language, Level, ProcessingStatus, SessionStatus


class Interview(Base):
    __tablename__ = "interviews"
    __table_args__ = (CheckConstraint("duration_minutes BETWEEN 5 AND 60", name="duration"),)

    user_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    job_position: Mapped[str] = mapped_column(String(120))
    industry: Mapped[str] = mapped_column(String(120))
    experience_level: Mapped[str] = mapped_column(String(40))
    difficulty: Mapped[Level] = mapped_column(enum_type(Level))
    duration_minutes: Mapped[int]
    language: Mapped[Language] = mapped_column(enum_type(Language))
    category: Mapped[Category] = mapped_column(enum_type(Category))


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    interview_id: Mapped[uuid.UUID] = fk("interviews.id", index=True)
    user_id: Mapped[uuid.UUID] = fk("users.id")
    status: Mapped[SessionStatus] = mapped_column(enum_type(SessionStatus), default=SessionStatus.IN_PROGRESS)
    rubric_version: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index("ix_interview_sessions_user_id_started_at", InterviewSession.user_id, InterviewSession.started_at)


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (Index("ix_questions_lookup", "category", "difficulty", "language", "is_active"),)

    text: Mapped[str] = mapped_column(Text)
    category: Mapped[Category] = mapped_column(enum_type(Category))
    difficulty: Mapped[Level] = mapped_column(enum_type(Level))
    language: Mapped[Language] = mapped_column(enum_type(Language), default=Language.EN)
    job_role: Mapped[str | None] = mapped_column(String(120))
    expected_points: Mapped[list] = mapped_column(JSONB, default=list)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_by: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL", nullable=True)


class InterviewQuestion(Base):
    """A snapshot of the question as asked, so later bank edits do not rewrite history."""

    __tablename__ = "interview_questions"
    __table_args__ = (UniqueConstraint("session_id", "position"),)

    session_id: Mapped[uuid.UUID] = fk("interview_sessions.id")
    question_id: Mapped[uuid.UUID | None] = fk("questions.id", ondelete="SET NULL", nullable=True, index=True)
    parent_id: Mapped[uuid.UUID | None] = fk("interview_questions.id", nullable=True, index=True)
    position: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    expected_points: Mapped[list] = mapped_column(JSONB, default=list)


class UserAnswer(Base):
    __tablename__ = "user_answers"

    interview_question_id: Mapped[uuid.UUID] = fk("interview_questions.id", unique=True)
    mode: Mapped[AnswerMode] = mapped_column(enum_type(AnswerMode))
    text: Mapped[str | None] = mapped_column(Text)  # typed, or filled from the transcript
    status: Mapped[ProcessingStatus] = mapped_column(enum_type(ProcessingStatus), default=ProcessingStatus.DRAFT)
    error_message: Mapped[str | None] = mapped_column(String(500))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
