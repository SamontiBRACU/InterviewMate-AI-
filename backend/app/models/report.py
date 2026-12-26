import uuid

from sqlalchemy import CheckConstraint, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_type, fk
from app.db.enums import Dimension, ScoreSource


class EvaluationReport(Base):
    """One report per answer and one per session."""

    __tablename__ = "evaluation_reports"
    __table_args__ = (
        CheckConstraint("num_nonnulls(session_id, answer_id) = 1", name="one_target"),
        CheckConstraint("overall_score BETWEEN 0 AND 100", name="overall"),
    )

    session_id: Mapped[uuid.UUID | None] = fk("interview_sessions.id", nullable=True, unique=True)
    answer_id: Mapped[uuid.UUID | None] = fk("user_answers.id", nullable=True, unique=True)
    rubric_version: Mapped[str] = mapped_column(String(20))
    overall_score: Mapped[float | None] = mapped_column(Numeric(5, 2))  # NULL: not enough to score
    feedback: Mapped[dict] = mapped_column(JSONB, default=dict)  # improved answer, tips, topics


class EvaluationScore(Base):
    __tablename__ = "evaluation_scores"
    __table_args__ = (
        UniqueConstraint("report_id", "dimension"),
        CheckConstraint("score BETWEEN 0 AND 100", name="score"),
    )

    report_id: Mapped[uuid.UUID] = fk("evaluation_reports.id")
    dimension: Mapped[Dimension] = mapped_column(enum_type(Dimension))
    score: Mapped[float | None] = mapped_column(Numeric(5, 2))  # NULL: not applicable
    weight: Mapped[float] = mapped_column(Numeric(4, 3))
    source: Mapped[ScoreSource] = mapped_column(enum_type(ScoreSource))
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict)


class GrammarError(Base):
    __tablename__ = "grammar_errors"

    answer_id: Mapped[uuid.UUID] = fk("user_answers.id", index=True)
    user_id: Mapped[uuid.UUID] = fk("users.id")
    error_type: Mapped[str] = mapped_column(String(50))
    original: Mapped[str] = mapped_column(Text)
    correction: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)


Index("ix_grammar_errors_user_id_error_type", GrammarError.user_id, GrammarError.error_type)


class VocabularyRecord(Base):
    __tablename__ = "vocabulary_records"
    __table_args__ = (UniqueConstraint("user_id", "word"),)

    user_id: Mapped[uuid.UUID] = fk("users.id")
    word: Mapped[str] = mapped_column(String(80))
    suggestion: Mapped[str | None] = mapped_column(String(200))
    times_seen: Mapped[int] = mapped_column(default=1)
