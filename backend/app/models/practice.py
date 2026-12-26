import uuid
from datetime import date

from sqlalchemy import Index, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_type, fk
from app.db.enums import Category, ExerciseType, ItemStatus, Level, ProcessingStatus


class PracticeExercise(Base):
    __tablename__ = "practice_exercises"
    __table_args__ = (Index("ix_practice_exercises_lookup", "exercise_type", "level", "is_active"),)

    exercise_type: Mapped[ExerciseType] = mapped_column(enum_type(ExerciseType))
    level: Mapped[Level] = mapped_column(enum_type(Level))
    title: Mapped[str] = mapped_column(String(150))
    content: Mapped[dict] = mapped_column(JSONB)
    explanation_bn: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)


class ExerciseAttempt(Base):
    __tablename__ = "exercise_attempts"

    user_id: Mapped[uuid.UUID] = fk("users.id")
    exercise_id: Mapped[uuid.UUID] = fk("practice_exercises.id", ondelete="RESTRICT", index=True)
    status: Mapped[ProcessingStatus] = mapped_column(enum_type(ProcessingStatus), default=ProcessingStatus.DRAFT)
    response_text: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict | None] = mapped_column(JSONB)
    score: Mapped[float | None] = mapped_column(Numeric(5, 2))


Index("ix_exercise_attempts_user_id_exercise_id", ExerciseAttempt.user_id, ExerciseAttempt.exercise_id)


class LearningProgress(Base):
    __tablename__ = "learning_progress"

    user_id: Mapped[uuid.UUID] = fk("users.id")
    session_id: Mapped[uuid.UUID | None] = fk("interview_sessions.id", nullable=True, index=True)
    metric: Mapped[str] = mapped_column(String(40))
    value: Mapped[float] = mapped_column(Numeric(8, 2))
    measured_on: Mapped[date]
    # Values are comparable only when these three match.
    rubric_version: Mapped[str] = mapped_column(String(20))
    category: Mapped[Category] = mapped_column(enum_type(Category))
    difficulty: Mapped[Level] = mapped_column(enum_type(Level))


Index(
    "ix_learning_progress_user_metric_date",
    LearningProgress.user_id,
    LearningProgress.metric,
    LearningProgress.measured_on,
)


class UserRecommendation(Base):
    __tablename__ = "user_recommendations"

    user_id: Mapped[uuid.UUID] = fk("users.id")
    exercise_id: Mapped[uuid.UUID | None] = fk("practice_exercises.id", ondelete="SET NULL", nullable=True, index=True)
    week_start: Mapped[date]
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[ItemStatus] = mapped_column(enum_type(ItemStatus), default=ItemStatus.OPEN)


Index("ix_user_recommendations_user_id_week_start", UserRecommendation.user_id, UserRecommendation.week_start)
