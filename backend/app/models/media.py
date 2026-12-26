import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, fk


class AudioRecording(Base):
    """Belongs to an interview answer OR a practice attempt, never both."""

    __tablename__ = "audio_recordings"
    __table_args__ = (
        CheckConstraint("num_nonnulls(answer_id, attempt_id) = 1", name="one_owner"),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 10485760", name="size"),
        CheckConstraint("duration_ms > 0 AND duration_ms <= 180000", name="duration"),
    )

    answer_id: Mapped[uuid.UUID | None] = fk("user_answers.id", nullable=True, index=True)
    attempt_id: Mapped[uuid.UUID | None] = fk("exercise_attempts.id", nullable=True, index=True)
    storage_key: Mapped[str] = mapped_column(String(300), unique=True)
    mime_type: Mapped[str] = mapped_column(String(50))
    size_bytes: Mapped[int]
    duration_ms: Mapped[int | None]  # unknown until the worker probes the file
    is_final: Mapped[bool] = mapped_column(default=False)
    delete_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index(
    "uq_audio_recordings_final_answer",
    AudioRecording.answer_id,
    unique=True,
    postgresql_where=text("is_final"),
)


class Transcription(Base):
    """Kept after the audio itself is deleted by the retention job."""

    __tablename__ = "transcriptions"

    recording_id: Mapped[uuid.UUID] = fk("audio_recordings.id", unique=True)
    text: Mapped[str] = mapped_column(Text)
    words: Mapped[list] = mapped_column(JSONB, default=list)  # [{word, start_ms, end_ms}]
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80))
